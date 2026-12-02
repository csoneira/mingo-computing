"""Study how Task 2 signed-log slewing slopes depend on their centering pivot.

This analysis is deliberately outside the production Task 2 code. It refits the
four archived calibration-pair samples with (1) the production centered,
zero-intercept-per-strip model and (2) a diagnostic model with free strip time
offsets. The latter separates an additive Tsum change from the charge response.
"""
from __future__ import annotations

from pathlib import Path
import argparse

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
PIVOTS = ("mean", "q10", "q25", "median", "q75", "q90")
REFERENCE_X = 2.5  # common signed-log1p(Qsum) coordinate for curve overlays
CV_FOLDS = 5
CV_SEED = 20261202


def load_pair(path: Path):
    frame = pd.read_parquet(path)
    required = {"label1", "label2", "Q_sum_1_log", "Q_sum_2_log", "delta_t_corrected"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"{path} lacks {sorted(missing)}")
    for column in ("Q_sum_1_log", "Q_sum_2_log", "delta_t_corrected"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    ok = np.isfinite(frame[["Q_sum_1_log", "Q_sum_2_log", "delta_t_corrected"]]).all(axis=1)
    frame = frame.loc[ok].reset_index(drop=True)
    labels = sorted(set(frame.label1) | set(frame.label2))
    index = {label: i for i, label in enumerate(labels)}
    i1 = frame.label1.map(index).to_numpy(int)
    i2 = frame.label2.map(index).to_numpy(int)
    x1, x2 = frame.Q_sum_1_log.to_numpy(), frame.Q_sum_2_log.to_numpy()
    y = frame.delta_t_corrected.to_numpy()
    coords = [[] for _ in labels]
    for i, x in zip(i1, x1): coords[i].append(x)
    for i, x in zip(i2, x2): coords[i].append(x)
    coords = [np.asarray(c) for c in coords]
    pivots = {"mean": np.array([c.mean() for c in coords])}
    for name, quantile in zip(PIVOTS[1:], (.10, .25, .50, .75, .90)):
        pivots[name] = np.array([np.quantile(c, quantile) for c in coords])
    return frame, labels, i1, i2, x1, x2, y, pivots


def fit_slopes(labels, i1, i2, x1, x2, y, pivot, with_offsets=False):
    n = len(labels)
    n_offset = n - 1 if with_offsets else 0  # P1s1 is the harmless time-offset gauge
    design = np.zeros((len(y), n + n_offset))
    rows = np.arange(len(y))
    design[rows, i2] += x2 - pivot[i2]
    design[rows, i1] -= x1 - pivot[i1]
    if with_offsets:
        design[rows, n + i2 - 1] += (i2 > 0)
        design[rows, n + i1 - 1] -= (i1 > 0)
    beta, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    if rank != design.shape[1]:
        raise RuntimeError(f"rank deficient: {rank}/{design.shape[1]}")
    resid = y - design @ beta
    return beta[:n], beta[n:], float(np.sqrt(np.mean(resid**2))), rank


def mean_pivot_for_rows(labels, i1, i2, x1, x2, train):
    coords = [[] for _ in labels]
    for channel, values in ((i1, x1), (i2, x2)):
        for i in range(len(labels)):
            coords[i].extend(values[train & (channel == i)])
    return np.asarray([np.mean(values) for values in coords])


def predict_rows(i1, i2, x1, x2, pivot, slopes, offsets):
    prediction = slopes[i2] * (x2 - pivot[i2]) - slopes[i1] * (x1 - pivot[i1])
    if len(offsets):
        channel_offsets = np.r_[0.0, offsets]
        prediction += channel_offsets[i2] - channel_offsets[i1]
    return prediction


def event_heldout_rmse(frame, labels, i1, i2, x1, x2, y):
    events = frame.row_index.to_numpy()
    unique_events = np.unique(events)
    shuffled = np.random.default_rng(CV_SEED).permutation(unique_events)
    fold_by_event = {event: i % CV_FOLDS for i, event in enumerate(shuffled)}
    folds = np.fromiter((fold_by_event[event] for event in events), dtype=int, count=len(events))
    residuals = {"production": np.full(len(frame), np.nan),
                 "free_offsets": np.full(len(frame), np.nan)}
    for fold in range(CV_FOLDS):
        train, test = folds != fold, folds == fold
        pivot = mean_pivot_for_rows(labels, i1, i2, x1, x2, train)
        for name, with_offsets in (("production", False), ("free_offsets", True)):
            slopes, offsets, _, _ = fit_slopes(
                labels, i1[train], i2[train], x1[train], x2[train], y[train],
                pivot, with_offsets=with_offsets
            )
            residuals[name][test] = y[test] - predict_rows(
                i1[test], i2[test], x1[test], x2[test], pivot, slopes, offsets
            )
    return {name: float(np.sqrt(np.mean(values**2)))
            for name, values in residuals.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair_tables", nargs=4, type=Path,
                        help="P1, P2, P3 and P4 HV-scan calibration pair tables")
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--metadata", type=Path,
                        help="Task 2 calibration metadata from the same replay (optional)")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    offset_output = args.output / "slewing_slopes_and_tsum_offsets.csv"
    if offset_output.exists():
        offset_output.unlink()

    slope_rows, curve_rows, cv_rows = [], [], []
    loaded = []
    for path in args.pair_tables:
        data = load_pair(path)
        loaded.append((path, data))
        frame, labels, i1, i2, x1, x2, y, pivots = data
        run = path.name.split("_")[0]
        cv = event_heldout_rmse(frame, labels, i1, i2, x1, x2, y)
        cv_rows.append({"run": run, "folds": CV_FOLDS,
                        "production_oof_rmse_ns": cv["production"],
                        "free_offsets_oof_rmse_ns": cv["free_offsets"],
                        "oof_rmse_gain_pct": 100 * (cv["production"] - cv["free_offsets"])
                        / cv["production"],
                        "pairs": len(frame),
                        "events": int(frame.row_index.nunique())})
        base_slopes, _, base_rmse, _ = fit_slopes(labels, i1, i2, x1, x2, y, pivots["mean"])
        for label, a in zip(labels, base_slopes):
            slope_rows.append({"run": run, "channel": label, "model": "production_mean_centered",
                               "pivot": "mean", "slope_ns_per_logQ": a,
                               "rmse_ns": base_rmse, "pairs": len(y)})
        for pivot_name, pivot in pivots.items():
            slopes, _, rmse, _ = fit_slopes(labels, i1, i2, x1, x2, y, pivot)
            free_slopes, _, free_rmse, _ = fit_slopes(
                labels, i1, i2, x1, x2, y, pivot, with_offsets=True
            )
            for label, a, p in zip(labels, slopes, pivot):
                slope_rows.append({"run": run, "channel": label,
                                   "model": "production_centered_no_intercept",
                                   "pivot": pivot_name, "slope_ns_per_logQ": a,
                                   "rmse_ns": rmse, "pairs": len(y), "channel_pivot": p})
                for x in np.linspace(0.0, 4.1, 100):
                    curve_rows.append({"run": run, "channel": label, "pivot": pivot_name,
                                       "x_signed_log1p_Qsum": x,
                                       "correction_at_x_ns": a * (x - p),
                                       "shape_at_common_reference_ns": a * (x - REFERENCE_X)})
            for label, a in zip(labels, free_slopes):
                slope_rows.append({"run": run, "channel": label,
                                   "model": "free_strip_offsets",
                                   "pivot": pivot_name, "slope_ns_per_logQ": a,
                                   "rmse_ns": free_rmse, "pairs": len(y)})

    slopes = pd.DataFrame(slope_rows)
    curves = pd.DataFrame(curve_rows)
    slopes.to_csv(args.output / "slewing_pivot_sensitivity.csv", index=False)
    curves.to_csv(args.output / "slewing_curve_overlays_by_file.csv", index=False)
    cv_result = pd.DataFrame(cv_rows)
    cv_result.to_csv(args.output / "slewing_offset_cross_validation.csv", index=False)

    # Quantify how much the *shape* changes when only the pivot is changed.
    current = slopes.query("model == 'production_mean_centered'").set_index(["run", "channel"])
    free = slopes.query(
        "model == 'free_strip_offsets' and pivot == 'mean'"
    ).set_index(["run", "channel"]).sort_index()
    pivoted = slopes.query("model == 'production_centered_no_intercept'")
    comparisons = []
    for (run, channel), base in current.iterrows():
        f = free.loc[(run, channel), "slope_ns_per_logQ"]
        row = {"run": run, "channel": channel,
               "mean_slope": base.slope_ns_per_logQ,
               "free_offset_slope": f,
               "free_offset_vs_current_pct": 100 * (f / base.slope_ns_per_logQ - 1)
               if base.slope_ns_per_logQ else np.nan}
        these = pivoted[(pivoted.run == run) & (pivoted.channel == channel)]
        for _, v in these.iterrows():
            row[v.pivot + "_slope"] = v.slope_ns_per_logQ
            row[v.pivot + "_vs_mean_pct"] = 100 * (
                v.slope_ns_per_logQ / base.slope_ns_per_logQ - 1
            ) if base.slope_ns_per_logQ else np.nan
        comparisons.append(row)
    pd.DataFrame(comparisons).to_csv(args.output / "slewing_pivot_slope_changes.csv", index=False)

    # Summary plot: coefficient sensitivity plus fitted correction curves for P2.
    fig, axes = plt.subplots(1, 2, figsize=(14, 6), layout="constrained")
    p2_runs = [path.name.split("_")[0] for path, _ in loaded]
    colors = dict(zip(p2_runs, plt.cm.viridis(np.linspace(.08, .92, len(p2_runs)))))
    p2 = slopes.query("model == 'production_centered_no_intercept' and channel.str.startswith('P2s')", engine="python")
    for run in p2_runs:
        g = p2[p2.run == run]
        means = g[g["pivot"] == "mean"].set_index("channel").slope_ns_per_logQ
        errors = []
        for channel, slope in means.items():
            vals = g[g.channel == channel].slope_ns_per_logQ
            errors.append((vals.max() - vals.min()) / abs(slope) * 100 if slope else np.nan)
        axes[0].plot(np.arange(len(errors)), errors, marker="o", label=run, color=colors[run])
    axes[0].set_xticks(range(len(means)), list(means.index), rotation=45)
    axes[0].set_ylabel("Slope range across pivots (% of mean-pivot slope)")
    axes[0].set_title("Pivot sensitivity · Plane 2 strips")
    axes[0].grid(alpha=.25)
    axes[0].legend(title="Calibration file", fontsize=8)

    # Show each calibration file's fitted P2 curves with a common zero at x=2.5.
    xs = np.linspace(.5, 4.0, 100)
    for run in p2_runs:
        g = p2[(p2.run == run) & (p2["pivot"] == "mean")]
        slopes_by_channel = dict(zip(g.channel, g.slope_ns_per_logQ))
        # Plot representative plane-2 strip slopes as a band of per-strip lines.
        for channel, slope in slopes_by_channel.items():
            axes[1].plot(xs, slope * (xs - REFERENCE_X), color=colors[run], alpha=.22)
        avg = np.mean(list(slopes_by_channel.values()))
        axes[1].plot(xs, avg * (xs - REFERENCE_X), color=colors[run], lw=2,
                     label=f"{run} mean P2-strip slope")
    axes[1].axhline(0, color=".4", lw=.8)
    axes[1].axvline(REFERENCE_X, color=".4", lw=.8, ls="--")
    axes[1].set_xlabel("signed_log1p(Qsum)")
    axes[1].set_ylabel("S(Q) − S(Q at common reference) [ns]")
    axes[1].set_title("Per-file slewing shape on a shared pivot")
    axes[1].grid(alpha=.25)
    axes[1].legend(fontsize=8)
    fig.suptitle("Task 2 slewing: pivot changes versus additive Tsum offsets")
    fig.savefig(args.output / "slewing_pivot_sensitivity.png", dpi=200)
    plt.close(fig)

    # One common charge axis and one panel per strip: compare the fitted shape
    # across files while making each curve pass through zero at the same x.
    labels = sorted({row["channel"] for row in comparisons})
    fig, axes = plt.subplots(4, 4, figsize=(15, 11), sharex=True, sharey=True)
    qgrid = np.linspace(-5.0, 60.0, 500)
    xgrid = np.sign(qgrid) * np.log1p(np.abs(qgrid))
    file_colors = dict(zip(p2_runs, plt.cm.tab10(np.arange(len(p2_runs)))))
    for ax, channel in zip(axes.flat, labels):
        for run in p2_runs:
            g = slopes[(slopes.run == run) & (slopes.channel == channel)
                       & (slopes.model == "production_centered_no_intercept")
                       & (slopes["pivot"] == "mean")]
            if g.empty:
                continue
            slope = float(g.iloc[0].slope_ns_per_logQ)
            ax.plot(qgrid, slope * (xgrid - REFERENCE_X), color=file_colors[run],
                    lw=1.5, label=run)
        ax.axhline(0, color=".4", lw=.6)
        ax.set_title(channel)
        ax.grid(alpha=.2)
    for ax in axes[-1, :]:
        ax.set_xlabel("Pedestal-corrected Qsum")
    for ax in axes[:, 0]:
        ax.set_ylabel("S(Q) − S(Q at common pivot) [ns]")
    handles, legend_labels = axes.flat[0].get_legend_handles_labels()
    fig.subplots_adjust(left=.07, right=.99, bottom=.08, top=.80,
                        wspace=.04, hspace=.24)
    fig.suptitle("Task 2 fitted curves by strip · all files share the same pivot", y=.985)
    fig.legend(handles, legend_labels, loc="upper center", bbox_to_anchor=(0.5, .94),
               ncol=4, fontsize=8, title="Calibration file")
    fig.savefig(args.output / "slewing_file_curves_shared_pivot.png", dpi=200)
    plt.close(fig)

    if args.metadata:
        metadata = pd.read_csv(args.metadata)
        # Metadata labels use P2_s1 while pair tables use P2s1.
        for run in p2_runs:
            matches = metadata.loc[metadata.filename_base.astype(str).eq(run)]
            if matches.empty:
                continue
            row = matches.iloc[-1]
            for label in labels:
                column = label.replace("s", "_s", 1) + "_T_sum"
                slope_match = slopes[(slopes.run == run) & (slopes.channel == label)
                                     & (slopes.model == "production_centered_no_intercept")
                                     & (slopes["pivot"] == "mean")]
                if column in metadata and not slope_match.empty:
                    slope = float(slope_match.iloc[0].slope_ns_per_logQ)
                    base = {"run": run, "channel": label, "Tsum_offset_ns": row[column],
                            "slope_ns_per_logQ": slope,
                            "slope_times_logQ_span_ns": slope * 1.0}
                    # Preserve the gauge explicitly; P1s1 is the zero reference.
                    pd.DataFrame([base]).to_csv(
                        offset_output,
                        mode="a", header=not offset_output.exists(),
                        index=False,
                    )

    print("Pivot range by run and channel (median and 90th percentile):")
    wide = pd.DataFrame(comparisons)
    pivot_cols = [f"{name}_slope" for name in PIVOTS]
    wide["relative_slope_range_pct"] = 100 * (
        wide[pivot_cols].max(axis=1) - wide[pivot_cols].min(axis=1)
    ) / wide["mean_slope"].abs()
    free_pivot = slopes.query("model == 'free_strip_offsets'").pivot_table(
        index=["run", "channel"], columns="pivot", values="slope_ns_per_logQ"
    )
    free_pivot["free_offset_slope_range_pct"] = 100 * (
        free_pivot.max(axis=1) - free_pivot.min(axis=1)
    ) / free_pivot["mean"].abs()
    wide = wide.merge(free_pivot[["free_offset_slope_range_pct"]],
                      left_on=["run", "channel"], right_index=True)
    wide.to_csv(args.output / "slewing_pivot_slope_changes.csv", index=False)
    pivot_summary = wide.groupby("run").relative_slope_range_pct.agg(
        median="median", p90=lambda x: x.quantile(.9)
    )
    print(pivot_summary.round(2))
    print("\nWith free per-strip time offsets, pivot-induced slope range (%):")
    free_summary = wide.groupby("run").free_offset_slope_range_pct.agg(
        median="median", p90=lambda x: x.quantile(.9)
    )
    print(free_summary.round(4))
    print("\nEvent-held-out RMSE with vs without free strip offsets:")
    print(cv_result[["run", "production_oof_rmse_ns", "free_offsets_oof_rmse_ns",
                     "oof_rmse_gain_pct"]].round(4).to_string(index=False))
    print(f"\nWrote CSV summaries and {args.output / 'slewing_pivot_sensitivity.png'}")


if __name__ == "__main__":
    main()
