"""Plot the observed Task 2 timing change on the pairs used in each calibration."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
COLORS = ("#2864a5", "#c44f0b")


def iqr(values):
    return np.diff(np.quantile(values, [.25, .75])).item()


def event_clustered_fit_band(frame, fit):
    """Return 95% uncertainty for each strip curve, clustered by event row."""
    labels = sorted(set(frame.label1) | set(frame.label2))
    index = {label: i for i, label in enumerate(labels)}
    q1 = frame.Q_sum_1_log.to_numpy(dtype=float)
    q2 = frame.Q_sum_2_log.to_numpy(dtype=float)
    means = {
        label: np.mean(np.r_[q1[frame.label1.eq(label)], q2[frame.label2.eq(label)]])
        for label in labels
    }
    design = np.zeros((len(frame), len(labels)), dtype=float)
    for label, column in index.items():
        design[:, column] = (
            np.where(frame.label2.eq(label), q2 - means[label], 0.0)
            - np.where(frame.label1.eq(label), q1 - means[label], 0.0)
        )
    response = frame.delta_t_corrected.to_numpy(dtype=float)
    beta, _, rank, _ = np.linalg.lstsq(design, response, rcond=None)
    if rank != len(labels):
        raise ValueError(f"Rank-deficient Task 2 fit design: rank={rank}, strips={len(labels)}")
    for label in labels:
        plane, strip = int(label[1]), int(label.split("s")[1])
        row = fit.loc[(plane, strip)]
        if not np.isclose(beta[index[label]], row.coefficient, rtol=1e-8, atol=1e-10):
            raise ValueError(f"Reconstructed fit coefficient disagrees with saved fit for {label}")

    residual = response - design @ beta
    bread = np.linalg.inv(design.T @ design)
    _, event_codes = np.unique(frame.row_index.to_numpy(), return_inverse=True)
    scores = np.zeros((event_codes.max() + 1, len(labels)), dtype=float)
    np.add.at(scores, event_codes, design * residual[:, None])
    covariance = bread @ (scores.T @ scores) @ bread
    n_events = len(scores)
    if n_events > 1 and len(response) > len(labels):
        covariance *= (n_events / (n_events - 1)) * ((len(response) - 1) / (len(response) - len(labels)))

    bands = {}
    for label, column in index.items():
        bands[label] = (means[label], max(float(covariance[column, column]), 0.0) ** .5)
    return bands


def plot_run(path, scan_plane):
    frame = pd.read_parquet(path)
    run = path.name.split("_")[0]
    fit_parameters = pd.read_csv(HERE / "calibration_slewing_fit_parameters.csv")
    run_fit = fit_parameters.loc[fit_parameters.run == run].set_index(["plane", "strip"])
    fit = run_fit.loc[scan_plane]
    if len(fit) != 4:
        raise ValueError(f"Expected four saved Task 2 strip fits for {run}, plane {scan_plane}")
    fit_bands = event_clustered_fit_band(frame, run_fit)
    before = frame.delta_t_corrected.to_numpy()
    after = frame.residual_after.to_numpy()
    if not np.isfinite([before, after]).all() or frame.duplicated(["row_index", "label1", "label2"]).any():
        raise ValueError(f"Invalid paired observations in {path}")
    fig, axes = plt.subplots(2, 4, figsize=(14, 7), layout="constrained")
    rows = []
    for strip, (top, bottom) in enumerate(axes.T, 1):
        label = f"P{scan_plane}s{strip}"
        first = frame.label1.eq(label).to_numpy()
        second = frame.label2.eq(label).to_numpy()
        q = np.r_[frame.Q_sum_1[first], frame.Q_sum_2[second]]
        # Orient every residual as target minus partner including signed flight time.
        left = np.r_[-before[first], before[second]]
        right = np.r_[-after[first], after[second]]
        if not len(q):
            raise ValueError(f"No accepted pairs for {label} in {run}")
        widths = [iqr(v) for v in (left, right)]
        fit_row = fit.loc[strip]
        low, high = np.quantile(q, [.2, .8])
        gaps = [np.median(v[q <= low]) - np.median(v[q >= high]) for v in (left, right)]
        rows.append(dict(run=run, plane=scan_plane, strip=strip, pairs=len(q),
                         iqr_before_ns=widths[0], iqr_after_ns=widths[1],
                         q_p20=low, q_p80=high, low_minus_high_before_ns=gaps[0],
                         low_minus_high_after_ns=gaps[1]))
        edges = np.unique(np.quantile(q, np.linspace(.005, .995, 26)))
        groups = np.digitize(q, edges)
        selected = np.random.default_rng(strip).choice(len(q), min(3000, len(q)), replace=False)
        tlim = np.quantile(np.r_[left, right], [.005, .995])
        bins = np.linspace(*tlim, 85)
        for values, color, name in zip((left, right), COLORS, ("Before", "After")):
            top.scatter(q[selected], values[selected], color=color, s=2, alpha=.07, linewidths=0)
            profile = pd.DataFrame({"q": q, "dt": values, "group": groups}).groupby("group").median()
            profile = profile.loc[(profile.index > 0) & (profile.index < len(edges))]
            top.plot(profile.q, profile.dt, color=color, lw=2, label=name)
            counts, _ = np.histogram(values, bins)
            bottom.stairs(counts / (len(q) * np.diff(bins)), bins, color=color, lw=1.6)
        fit_q = np.linspace(edges[0], edges[-1], 300)
        fit_x = np.sign(fit_q) * np.log1p(np.abs(fit_q))
        fit_x = np.clip(fit_x, fit_row.domain_min, fit_row.domain_max)
        fit_slew = fit_row.coefficient * (fit_x - fit_row.basis_mean)
        fit_mean, fit_slope_se = fit_bands[label]
        fit_se = np.abs(fit_x - fit_mean) * fit_slope_se
        fit_lower = fit_slew - 1.96 * fit_se
        fit_upper = fit_slew + 1.96 * fit_se
        top.fill_between(fit_q, fit_lower, fit_upper,
                         color="#43a899", alpha=.34, linewidth=0, zorder=2,
                         label="95% parameter-uncertainty band")
        top.plot(fit_q, fit_lower, color="#167568", lw=.8, ls=":", zorder=3)
        top.plot(fit_q, fit_upper, color="#167568", lw=.8, ls=":", zorder=3)
        top.plot(fit_q, fit_slew, color="#222222", lw=2.2, ls="--",
                 label=f"Task 2 fit: a={fit_row.coefficient:.2f} ns / log-charge", zorder=4)
        top.set(xlim=(edges[0], edges[-1]), ylim=tlim, title=f"{label}  ·  {len(q):,} pairs",
                xlabel="Strip Qsum (pedestal-corrected ToT)")
        top.axhline(0, color="0.4", lw=.6, zorder=0)
        bottom.set(xlabel="Signed pair residual (ns)",
                   title=f"IQR   {widths[0]:.3f} → {widths[1]:.3f} ns")
    axes[0, 0].set_ylabel("Signed pair residual (ns)")
    axes[1, 0].set_ylabel("Fraction per ns")
    axes[0, 0].legend()
    fig.suptitle(f"MINGO01  ·  Plane {scan_plane} scan  ·  {run}\n"
                 "Dashed: Task 2 fit in signed-log(Qsum); shade/dots: 95% parameter band; solid: medians")
    fig.savefig(HERE / f"p{scan_plane}_calibration_pairs_slewing.png", dpi=190)
    plt.close(fig)
    return rows, dict(run=run, plane=scan_plane, events=frame.row_index.nunique(), pairs=len(frame),
                      iqr_before_ns=iqr(before), iqr_after_ns=iqr(after))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", nargs=4, type=Path, help="Task 2 exports for P1, P2, P3, P4 in order")
    args = parser.parse_args()
    strips, runs = [], []
    for plane, path in enumerate(args.tables, 1):
        rows, run = plot_run(path, plane)
        strips.extend(rows)
        runs.append(run)
    pd.DataFrame(strips).to_csv(HERE / "calibration_pairs_by_strip.csv", index=False)
    pd.DataFrame(runs).to_csv(HERE / "calibration_pairs_by_run.csv", index=False)
