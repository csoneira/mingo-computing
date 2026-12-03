"""Audit signed slowness and angular closure using already fitted Task 4 products."""
import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm
import pyarrow.parquet as pq

from compare_slowness import (
    REPO, SIM, STATIONS, GEOMETRY, PdfPages, plt, check_identity, require_identity,
    embedded_task4_record, metadata, truth_speed, text_page,
)

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import (
    timing_truth_residuals,
)

METHODS = {"Detached": "det_", "TimTrack": "tim_", "Combined": ""}
VERSIONS = ("Previous", "Corrected")
THETA = np.arange(0, 81, 10)
PHI = np.arange(-180, 181, 45)
DTHETA = [-90, -30, -20, -10, -5, 0, 5, 10, 20, 30, 90]
SLOWNESS = np.arange(-20, 30.51, 0.5)
MIN_N = 30
PLANE_TIMES = [f"p{i}_tsum_task3" for i in range(1, 5)]
C_REF = 299.792458
AZ_MIN = 5
AZ_MAP_MIN = 10
RATIO_MIN = .5
RNG = np.random.default_rng(413)
VERSION_LABELS = {}


def wrap(deg):
    return (deg + 180) % 360 - 180


def vectors(theta, phi):
    return np.column_stack((np.sin(theta) * np.cos(phi), np.sin(theta) * np.sin(phi),
                            np.cos(theta)))


def location(detail, records):
    original = REPO / detail["artifact"]
    record_rows = records.loc[records.filename_base.eq(detail["file"])]
    match = record_rows.loc[
        record_rows.execution_timestamp.eq(detail["task4_execution"])
        & record_rows.code_commit_id.eq(detail["sha"])
        & record_rows.config_snapshot_id.eq(detail["snapshot"])
    ]
    if match.empty:
        raise ValueError(f"{detail['file']}: original Task 4 execution record is unavailable")
    paths = sorted(original.parents[1].glob(f"*/{original.name}"))
    verified, compatible = [], []
    for path in paths:
        embedded = embedded_task4_record(path)
        if embedded is None:
            compatible.append(path)
            continue
        if (embedded["code_commit_id"], embedded["config_snapshot_id"]) != (
            detail["sha"], detail["snapshot"]
        ):
            continue
        timestamp = embedded.get("execution_timestamp")
        if timestamp is None:
            compatible.append(path)
        elif timestamp == detail["task4_execution"]:
            verified.append(path)
    if len(verified) == 1:
        return verified[0], "Embedded Task 4 provenance"
    paths = compatible
    expected = pd.Timestamp(detail["artifact_mtime_utc"]).value
    exact = [p for p in paths if p.stat().st_mtime_ns == expected]
    if len(exact) == 1:
        return exact[0], "Original artifact timestamp"
    if len(paths) == 1 and len(record_rows[["code_commit_id", "config_snapshot_id"]].drop_duplicates()) == 1:
        return paths[0], "Unique Task 4 provenance pair and relocated product"
    raise ValueError(f"{detail['file']}: ambiguous relocated product")


def read_product(detail, records, sim_params=None):
    path, match_basis = location(detail, records)
    columns = ["event_id", "param_hash", "tt_task0_acq", "tt_task3_list",
               "event_tim_timtrack_converged", "event_det_tt_task3_list", "event_tim_tt_task3_list",
               *[f"p{i}_qsum_fc" for i in range(1, 5)],
               *[f"event_{prefix}{name}" for prefix in METHODS.values() for name in ("s", "theta", "phi")]]
    if sim_params is not None:
        columns += PLANE_TIMES
    stamp = path.stat()
    frame = pd.read_parquet(path, columns=columns)
    if path.stat().st_mtime_ns != stamp.st_mtime_ns or len(frame) != detail["rows"]:
        raise ValueError(f"{detail['file']}: artifact changed or row count differs")
    check_identity(frame, detail["file"])
    corrected = detail["version"] == "Corrected"
    timing = [f"event_{prefix}s" for prefix in METHODS.values()]
    angles = [f"event_{prefix}{angle}" for prefix in METHODS.values() for angle in ("theta", "phi")]
    base = frame.tt_task0_acq.eq(1234) & frame.event_tim_timtrack_converged.eq(int(corrected))
    positive = base & np.isfinite(frame[[*timing, "event_theta"]]).all(axis=1)
    positive &= frame[timing].gt(0).all(axis=1) & frame.event_theta.between(0, np.pi / 2)
    if "events" in detail and int(positive.sum()) != detail["events"]:
        raise ValueError(f"{detail['file']}: original validation event count differs")
    valid = (base & np.isfinite(frame[timing + angles]).all(axis=1)
             & frame.event_det_tt_task3_list.ge(12) & frame.event_tim_tt_task3_list.ge(12))
    for prefix in METHODS.values():
        valid &= frame[f"event_{prefix}theta"].between(0, np.pi / 2)
    frame = frame.loc[valid].copy()
    frame["file"] = detail["file"]
    frame["geometry"] = "/".join(f"{z:g}" for z in detail["geometry_gaps_mm"])
    frame["charge"] = frame[[f"p{i}_qsum_fc" for i in range(1, 5)]].sum(axis=1)
    frame["topology"] = frame.tt_task3_list.astype(str)
    frame["version"] = detail["version"]
    if sim_params is not None:
        match = sim_params.loc[sim_params.file_name.eq(f"{detail['file']}.dat")]
        if len(match) != 1:
            raise ValueError(f"{detail['file']}: expected one STEP FINAL acquisition record")
        entry = match.iloc[0]
        truth_columns = ["event_id", "file_name", "param_hash", "Theta_gen", "Phi_gen"]
        truth = pd.read_parquet(REPO / SIM / "FILES_SIDECARS" / entry.sidecar_file_name)
        check_identity(truth, entry.sidecar_file_name)
        for column in ("file_name", "param_hash", "file_id", "simulation_run_id"):
            if column in truth:
                require_identity(truth, column, entry[column])
        require_identity(frame, "param_hash", entry.param_hash)
        frame = frame.merge(truth[truth_columns[:1] + truth_columns[3:]],
                            on="event_id", how="left", validate="one_to_one")
        if not (np.isfinite(frame[["Theta_gen", "Phi_gen"]]).all().all()
                and frame.Theta_gen.between(0, np.pi / 2).all()):
            raise ValueError(f"{detail['file']}: absent or invalid truth angles")
        c, _ = truth_speed(entry)
        frame["truth_s"] = 1000 / c
        frame["gzen"] = np.rad2deg(frame.Theta_gen)
        frame["gazi"] = wrap(np.rad2deg(frame.Phi_gen))
    physics_info = {}
    if sim_params is not None:
        sigma = entry.get("rpc_time_sigma_ns")
        if pd.notna(sigma):
            physics_info["rpc_time_sigma_ns"] = float(sigma)
    return frame, {**detail, **physics_info, "events": int(positive.sum()), "path": str(path.relative_to(REPO)),
                   "match_basis": match_basis, "signed_sample": len(frame)}


def method_data(frame, method, sim):
    prefix = METHODS[method]
    get = lambda key: frame[f"event_{prefix}{key}"].to_numpy()
    theta, phi = get("theta"), get("phi")
    data = frame[["file", "version", "geometry", "topology", "charge"]].copy()
    data["slowness"] = get("s") * 1000
    data["rzen"], data["razi"] = np.rad2deg(theta), wrap(np.rad2deg(phi))
    if sim:
        data[["gzen", "gazi"]] = frame[["gzen", "gazi"]]
        data["dzen"] = data.rzen - data.gzen
        data["dazi"] = wrap(data.razi - data.gazi)
        truth, rec = vectors(frame.Theta_gen, frame.Phi_gen), vectors(theta, phi)
        data["separation"] = np.rad2deg(np.arctan2(np.linalg.norm(np.cross(truth, rec), axis=1),
                                                   np.einsum("ij,ij->i", truth, rec)))
        data["dx"], data["dy"] = (rec - truth)[:, :2].T
        data["error"] = data.slowness / frame.truth_s - 1
        data["spatial"] = np.cos(theta) / np.cos(frame.Theta_gen)
        data["timing"] = (data.error + 1) / data.spatial
        data["az_valid"] = (data.gzen >= AZ_MIN) & (data.rzen >= AZ_MIN)
    else:
        data["error"] = data.slowness / (1000 / C_REF) - 1
        data["az_valid"] = data.rzen >= AZ_MIN
        detached = frame.event_det_s * 1000
        data["ratio"] = (frame.event_tim_s * 1000 / detached.where(detached >= RATIO_MIN))
    return data


def metric(values, *, ci=False, circular=False):
    a = np.asarray(values, dtype=float)
    a = a[np.isfinite(a)]
    if not len(a):
        return {"n": 0}
    p = [.16, .50, .84]
    if circular:
        center = np.rad2deg(np.angle(np.exp(1j * np.deg2rad(a)).mean()))
        ordered = center + wrap(a - center)
    else:
        center, ordered = a.mean(), a
    q = np.quantile(ordered, p)
    sigma = ordered.std(ddof=1) if len(a) > 1 else 0
    result = dict(n=len(a), count_poisson_sd=float(np.sqrt(len(a))),
                  mean=float(center), mean_se=float(sigma / np.sqrt(len(a))),
                  rms=float(np.sqrt(np.mean(a*a))), sd=float(sigma),
                  q16=float(q[0]), median=float(q[1]), q84=float(q[2]))
    if ci and len(a) >= MIN_N:
        draws = np.quantile(RNG.choice(ordered, (120, len(a))), p, axis=1)
        result["quantile_68pct_bootstrap_ci"] = np.quantile(draws, [.16, .84], axis=1).T.tolist()
    return result


def profile(ax, frame, x, y, edges, catalog, key, *, az=False, reference=0):
    selected = frame.loc[frame.az_valid] if az else frame
    available = []
    for version, data in selected.groupby("version", sort=False):
        rows = [dict(low=float(edges[i]), high=float(edges[i + 1]),
                     **metric(bin_data[y], ci=True, circular=y == "dazi"))
                for i, (_, bin_data) in enumerate(data.groupby(
                    pd.cut(data[x], edges, include_lowest=True), observed=False))]
        catalog[f"{key}/{version}/{x}/{y}"] = rows
        shown = [r for r in rows if r["n"] >= MIN_N]
        if not shown:
            continue
        a = pd.DataFrame(shown)
        color = {"Previous": "#a64b37", "Corrected": "#166a80"}[version]
        center = (a.low + a.high) / 2
        ax.errorbar(center, a["mean"], yerr=a.mean_se, color=color, marker="o", ms=3,
                    capsize=2, label=version)
        ax.fill_between(center, a.q16, a.q84, color=color, alpha=.12)
        for xx, n in zip(center, a.n):
            ax.text(xx, .02 if version == "Previous" else .075, str(n), color=color,
                    ha="center", transform=ax.get_xaxis_transform(), fontsize=6)
        available.append(version)
    if not available:
        ax.text(.5, .5, "Fewer than 30 events per bin", ha="center", transform=ax.transAxes)
    ax.axhline(reference, color="0.35", ls=":", lw=1)
    ax.set_xlim(edges[0], edges[-1])
    ax.set(xlabel=AXIS[x], ylabel=AXIS[y])


AXIS = {"gzen": "Generated zenith [°]", "gazi": "Generated azimuth [°]",
        "rzen": "Reconstructed zenith [°]", "razi": "Reconstructed azimuth [°]",
        "dzen": "Zenith error [°]", "dazi": "Wrapped azimuth error [°]",
        "error": "Fractional slowness error", "ratio": "TimTrack / detached",
        "timing": "Timing factor", "spatial": "Spatial factor",
        "separation": "3D angular separation [°]", "dx": "Direction cosine error along strips (X)",
        "dy": "Direction cosine error across strips (Y)"}
EDGES = dict(gzen=THETA, rzen=THETA, gazi=PHI, razi=PHI, dzen=DTHETA, dazi=PHI)


def plots(pdf, title, frame, fields, catalog, *, note):
    fig, axes = plt.subplots((len(fields)+1)//2, 2, layout="constrained",
                             figsize=(11.7, 3.05*((len(fields)+1)//2)+.7), squeeze=False)
    for ax, (x, y, az, ref) in zip(axes.flat, fields):
        profile(ax, frame, x, y, EDGES[x], catalog, title, az=az, reference=ref)
    for ax in list(axes.flat)[len(fields):]:
        ax.remove()
    fig.suptitle(f"{title}\nPrevious (rust) · Corrected (blue)\n{note}", fontsize=11)
    pdf.savefig(fig)
    plt.close(fig)


def histograms(pdf, kind, frame, sim, catalog):
    fig, axes = plt.subplots(1, 2, layout="constrained", figsize=(11.7, 4.8), sharey=True)
    for ax, version in zip(axes, VERSIONS):
        subset = frame.loc[frame.version.eq(version)]
        for (method, prefix), color in zip(METHODS.items(), ("#95522d", "#21748b", "#494f87")):
            values = subset[f"event_{prefix}s"] * 1000
            stats = metric(values)
            stats["outside_plot"] = int((~values.between(SLOWNESS[0], SLOWNESS[-1])).sum())
            catalog[f"{kind}/{version}/{method}/slowness"] = stats
            if len(values):
                counts = np.histogram(values, SLOWNESS)[0]
                ax.stairs(counts / len(values) / np.diff(SLOWNESS), SLOWNESS, color=color,
                          label=f"{method} μ {stats['mean']:.2f} · med {stats['median']:.2f} · "
                                f"SD {stats['sd']:.2f} · n={stats['n']:,}")
        ax.axvline(1000/C_REF, color="black", ls=":", label=f"Relativistic reference {1000/C_REF:.3f}")
        if sim and len(subset):
            stats = metric(subset.truth_s)
            catalog[f"{kind}/{version}/Generated truth/slowness"] = stats
            ax.stairs(np.histogram(subset.truth_s, SLOWNESS)[0] / len(subset) / np.diff(SLOWNESS),
                      SLOWNESS, color="#429348", ls="--",
                      label=f"Generated truth μ {stats['mean']:.3f} · med {stats['median']:.3f} · "
                            f"SD {stats['sd']:.3f} · n={stats['n']:,}")
        ax.set(xlabel="Signed slowness [ns/m]", ylabel="Probability density [(ns/m)⁻¹]",
               title=f"{version}\n{VERSION_LABELS[version]}", xlim=(SLOWNESS[0], SLOWNESS[-1]))
        ax.legend(fontsize=7)
    fig.suptitle(f"{kind} slowness distributions · denominators include events beyond the plotted range")
    pdf.savefig(fig)
    plt.close(fig)


def angular_closure(pdf, method, frame, catalog):
    fig, axes = plt.subplots(2, 3, layout="constrained", figsize=(12, 7.5))
    for row, version in enumerate(VERSIONS):
        data = frame.loc[frame.version.eq(version)]
        for col, (x, y, edges, az) in enumerate((
            ("gzen", "rzen", np.arange(0, 91, 3), False),
            ("gazi", "razi", np.arange(-180, 181, 15), True),
        )):
            view = data.loc[data.az_valid] if az else data
            counts = np.histogram2d(view[x], view[y], bins=(edges, edges))[0]
            max_count = max(2, len(frame))
            axes[row, col].pcolormesh(edges, edges, np.ma.masked_less(counts.T, 1),
                                       norm=LogNorm(1, max_count), cmap="Blues")
            axes[row, col].plot(edges, edges, "k:", lw=.8)
            axes[row, col].set(xlabel=AXIS[x], ylabel=AXIS[y], title=f"{version} · n={len(view):,}")
        a = data.separation
        stats = metric(a, ci=True)
        catalog[f"Simulation/{method}/{version}/3D separation"] = stats
        if len(a):
            grid = np.sort(a)
            axes[row, 2].plot(grid, np.arange(1, len(grid)+1)/len(grid), color="#166a80")
            axes[row, 2].axvline(stats["median"], ls=":", color="0.3")
        axes[row, 2].set(xlabel=AXIS["separation"], ylabel="Cumulative fraction",
                         title=f"{version} · {VERSION_LABELS[version]}")
        axes[row, 2].title.set_fontsize(8)
    fig.suptitle(f"{method} simulation angular closure · azimuth requires both zeniths ≥ {AZ_MIN}°")
    pdf.savefig(fig)
    plt.close(fig)


def maps(pdf, kind, method, data, catalog, *, sim):
    x, y = ("gzen", "gazi") if sim else ("rzen", "razi")
    data = data.loc[data[x].ge(AZ_MAP_MIN)].copy()
    value = "error"
    fig, axes = plt.subplots(2, 3, figsize=(11.7, 7), layout="constrained")
    zen, azi = np.arange(10, 81, 10), np.arange(-180, 181, 60)
    for i, version in enumerate(VERSIONS):
        frame = data.loc[data.version.eq(version)]
        values = [[metric(frame.loc[frame[x].ge(x0) & frame[x].lt(x1)
                                    & frame[y].ge(y0) & frame[y].lt(y1), value], ci=True)
                   for y0, y1 in zip(azi[:-1], azi[1:])] for x0, x1 in zip(zen[:-1], zen[1:])]
        catalog[f"{kind}/{method}/{version}/map"] = dict(zenith=zen.tolist(), azimuth=azi.tolist(), cells=values)
        for j, (field, label, vmin, vmax, cmap) in enumerate((
            ("mean", "Mean fractional error", -.5, .5, "RdBu_r"),
            ("rms", "RMS fractional error", 0, 1, "magma"),
            ("n", "Events", 0, 500, "Blues"),
        )):
            a = np.array([[c.get(field, np.nan) if c["n"] >= MIN_N or field == "n" else np.nan
                           for c in row] for row in values])
            mesh = axes[i, j].pcolormesh(azi, zen, a, vmin=vmin, vmax=vmax, cmap=cmap)
            fig.colorbar(mesh, ax=axes[i,j], shrink=.8, extend="max" if field != "mean" else "both")
            for z, row in enumerate(values):
                for p, cell in enumerate(row):
                    n = cell["n"]
                    if n >= MIN_N and field == "mean":
                        label_text = f"{cell['mean']:+.2f}\n±{cell['mean_se']:.2f}"
                    elif n and field == "n":
                        label_text = str(n)
                    else:
                        continue
                    axes[i,j].text((azi[p] + azi[p+1])/2, (zen[z]+zen[z+1])/2, label_text,
                                   ha="center", va="center", fontsize=5, color="black",
                                   bbox=dict(facecolor="white", alpha=.67, pad=.15, edgecolor="none"))
            axes[i,j].set(xlabel=AXIS[y], ylabel=AXIS[x], title=f"{version} · {label}")
    fig.suptitle(f"{kind} · {method} angular slowness maps\n"
                 "Mean ± event-level standard error. Mean and RMS masked below 30 events.")
    pdf.savefig(fig)
    plt.close(fig)


def orientation(frame):
    """Compare two orthogonal generated directions within file, topology, zenith and charge."""
    d = frame.loc[frame.gzen.ge(AZ_MAP_MIN) & frame.az_valid & frame.charge.gt(0)].copy()
    axial = np.abs(wrap(d.gazi))
    relative = np.minimum(axial, 180-axial)
    d["direction"] = np.where(relative < 30, "Along", np.where(relative > 60, "Across", "Other"))
    d["theta_bin"] = pd.cut(d.gzen, THETA)
    d["charge_bin"] = pd.qcut(d.charge, 3, duplicates="drop")
    rows = []
    for keys, group in d.groupby(["file", "topology", "theta_bin", "charge_bin"], observed=True):
        along, across = (group.loc[group.direction.eq(label)] for label in ("Along", "Across"))
        if min(len(along), len(across)) < 10:
            continue
        row = dict(file=keys[0], topology=keys[1], zenith=str(keys[2]), charge=str(keys[3]),
                   along=len(along), across=len(across))
        for field in ("error", "timing", "spatial", "dzen", "separation", "dx", "dy"):
            a, b = along[field], across[field]
            row[field] = dict(difference=float(b.mean()-a.mean()),
                              se=float(np.sqrt(a.var()/len(a)+b.var()/len(b))),
                              along_sd=float(a.std()), across_sd=float(b.std()))
        rows.append(row)
    summaries = {}
    if rows:
        for field in ("error", "timing", "spatial", "dzen", "separation", "dx", "dy"):
            file_mean = {file: float(np.mean([r[field]["difference"] for r in rows if r["file"] == file]))
                         for file in sorted({r["file"] for r in rows})}
            n = len(rows)
            summaries[field] = dict(difference=float(np.mean([r[field]["difference"] for r in rows])),
                                    conditional_se=float(np.linalg.norm([r[field]["se"] for r in rows])/n),
                                    file_mean=file_mean,
                                    along_sd=float(np.mean([r[field]["along_sd"] for r in rows])),
                                    across_sd=float(np.mean([r[field]["across_sd"] for r in rows])))
    return dict(strata=rows, summary=summaries)


def four_plane_benchmark(frame, details):
    """Compare observed gradient scatter with an equal, independent plane-noise model."""
    rows = []
    for detail in details:
        if detail["version"] != "Corrected":
            continue
        selected = frame.loc[frame.file.eq(detail["file"])
                             & frame.event_tim_tt_task3_list.eq(1234)
                             & frame.event_det_tt_task3_list.eq(1234)]
        times = selected[PLANE_TIMES].to_numpy(dtype=float)
        selected = selected.loc[np.isfinite(times).all(axis=1)]
        times = selected[PLANE_TIMES].to_numpy(dtype=float)
        if len(times) < MIN_N:
            continue
        z = np.r_[0, np.cumsum(detail["geometry_gaps_mm"])]
        dz = z - z.mean()
        centered = times - times.mean(axis=1, keepdims=True)
        leverage = dz @ dz
        slope = centered @ dz / leverage
        residual = centered - slope[:, None] * dz
        sigma_ns = np.sqrt(np.sum(residual**2) / (len(times) * (len(z) - 2)))
        scale = np.cos(selected.Theta_gen).to_numpy() / (selected.truth_s.to_numpy()/1000)
        error = slope * scale - 1
        expected = sigma_ns * np.sqrt(np.mean(scale**2)/leverage)
        truth_residual = timing_truth_residuals(times, z, 1 / scale)
        covariance = np.cov(truth_residual, rowvar=False)
        rows.append(dict(file=detail["file"], n=len(times), span_mm=float(z[-1]),
                         plane_noise_ns=float(sigma_ns), expected_std=float(expected),
                         truth_centered_plane_covariance_ns2=covariance.tolist(),
                         truth_centered_plane_mean_ns=truth_residual.mean(axis=0).tolist(),
                         longitudinal_truth_residual_std_ns_per_mm=float(
                             np.sqrt(max(0, dz @ covariance @ dz)) / leverage
                         ),
                         observed=metric(error, ci=True)))
    return rows


def expanded_inventory(stage, records, inventory, accepted_shas, simulation_names):
    """Add existing fitted products with an unambiguous Task 4 provenance pair."""
    eligible_names = set(records.loc[records.code_commit_id.isin(accepted_shas), "filename_base"])
    by_file = dict(tuple(records.loc[records.filename_base.isin(eligible_names)].groupby("filename_base")))
    existing = {d["file"] for d in inventory}
    paths = {}
    for path in stage.glob("TASK_5/INPUT_FILES/*/fitted_*.parquet"):
        paths.setdefault(path.stem.removeprefix("fitted_"), []).append(path)
    additional = []
    for name in sorted(set(by_file) & set(paths) - existing):
        if simulation_names is not None and name not in simulation_names:
            continue
        if simulation_names is None and name.startswith("mi00"):
            continue
        if len(paths[name]) != 1:
            continue
        path, = paths[name]
        history = by_file[name]
        try:
            stamp = path.stat()
            mtime = pd.Timestamp(stamp.st_mtime_ns, unit="ns", tz="UTC")
            rows = history.loc[(history.time - mtime).dt.total_seconds().abs().le(90)]
            if rows.empty:
                rows = history
            pairs = rows[["code_commit_id", "config_snapshot_id"]].drop_duplicates()
            if len(pairs) != 1 or pairs.iloc[0].code_commit_id not in accepted_shas:
                continue
            row = rows.sort_values("time").iloc[-1]
            parquet = pq.ParquetFile(path)
            z = parquet.read(columns=GEOMETRY).to_pandas().drop_duplicates()
            if len(z) != 1 or not np.isfinite(z.to_numpy(dtype=float)).all():
                continue
        except (OSError, ValueError, KeyError):
            continue
        additional.append(dict(file=name, version="Corrected", geometry_gaps_mm=np.diff(
            z.iloc[0].to_numpy(dtype=float)).tolist(), rows=parquet.metadata.num_rows,
            snapshot=row.config_snapshot_id, sha=row.code_commit_id,
            task4_execution=row.execution_timestamp, artifact_mtime_utc=mtime.isoformat(),
            artifact=str(path.relative_to(REPO))))
    return additional


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--add-corrected-sha", action="append", default=[],
                        help="Also discover retained Task 4 artifacts from this corrected full SHA")
    parser.add_argument("--timing-report", type=Path, help="Prior timing report PDF to append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--details", type=Path, required=True)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    params = pd.read_csv(REPO / SIM / "step_final_simulation_params.csv")
    samples, products, rejected = {}, {}, []
    catalog, contrasts = {}, {}
    for kind, station in (("Experimental", "01"), ("Simulation", "00")):
        stage = REPO / STATIONS / f"MINGO{station}/STAGE_1/EVENT_DATA/STEP_1"
        records = metadata(stage, 4)
        accepted, products[kind] = [], []
        seed = inventory["products"][kind]
        sim_names = {Path(name).stem for name in params.file_name.dropna()} if kind == "Simulation" else None
        added = expanded_inventory(stage, records, seed, set(args.add_corrected_sha), sim_names)
        for detail in [*seed, *added]:
            try:
                frame, updated = read_product(detail, records, params if kind == "Simulation" else None)
            except (OSError, ValueError, KeyError) as exc:
                rejected.append(dict(file=detail["file"], reason=str(exc)))
                continue
            accepted.append(frame)
            products[kind].append(updated)
        if not accepted:
            raise ValueError(f"No {kind} products passed identity checks: {rejected}")
        samples[kind] = pd.concat(accepted, ignore_index=True)
    for version in VERSIONS:
        VERSION_LABELS[version] = "\n".join(sorted({
            f"{d['snapshot']} · {d['sha'][:7]}" for values in products.values()
            for d in values if d["version"] == version
        }))
    data = {}
    for kind, frame in samples.items():
        data[kind] = {method: method_data(frame, method, kind == "Simulation") for method in METHODS}
    lines = [
        "Existing, identity-matched Task 4 products. Same acquisition trigger and fit-quality "
        "requirements in both versions. Successful fits with signed slowness are retained; "
        "the earlier 307-event study used positive slowness and required all four fitted planes.",
        *[f"{kind} {version}: {sum(d['version']==version for d in products[kind])} files, "
          f"{int(frame.version.eq(version).sum()):,} events. {VERSION_LABELS[version]}."
          for kind, frame in samples.items() for version in VERSIONS],
        "Truth projects +z with dx/dz = tan θ cos φ and dy/dz = tan θ sin φ. Task 4 "
        "uses the same +z slope convention. X is along the strips (endpoint time difference); "
        "Y is across the strips (strip coordinate). Inputs are radians; display is degrees. "
        "Azimuth and azimuth residuals are wrapped to [−180°, 180°). Azimuth profiles exclude "
        "either zenith below 5°; 2D generated-coordinate maps exclude zenith below 10°.",
        "Histograms retain signed estimates and show 1/c as the experimental reference and "
        "generated truth for simulation. Experimental ratios require detached slowness ≥0.5 ns/m. "
        "Lines show signed means ± event-level standard error and shading shows central 68%. "
        "Bin counts and sqrt(n) count-scale uncertainty, plus bootstrap intervals for percentiles, "
        "are in the companion JSON. Correlated events and between-acquisition systematic errors "
        "are outside those conditional uncertainties.",
        "Timing factor is the stored slowness divided by cos(reconstructed zenith) and normalized "
        "by the STEP 2 gradient. For the old TimTrack and the combined estimator this is an "
        "effective factor. The previous timing report contains the direct plane-time cross-check. "
        "Small samples and detector-condition differences limit inference about intrinsic timing resolution.",
        f"{len(rejected)} candidate artifacts failed reuse checks. The companion JSON records each exclusion.",
    ]
    benchmark = four_plane_benchmark(samples["Simulation"], products["Simulation"])
    orientation_lines = []
    for method, frame in data["Simulation"].items():
        corrected = frame.loc[frame.version.eq("Corrected")]
        side = orientation(corrected)
        contrasts[method] = side
        stats = {f: metric(corrected[f], ci=True) for f in ("error", "dx", "dy", "separation", "dzen")}
        stats["dazi"] = metric(corrected.loc[corrected.az_valid, "dazi"], ci=True, circular=True)
        for f in ("timing", "spatial"):
            stats[f] = metric(corrected[f]-1, ci=True)
        catalog[f"Simulation/Corrected/{method}/summary"] = stats
        orientation_lines.append(
            f"{method}. Corrected timing bias/RMS {stats['timing']['mean']:+.3f}/{stats['timing']['rms']:.3f}; "
            f"spatial bias/RMS {stats['spatial']['mean']:+.3f}/{stats['spatial']['rms']:.3f}. "
            f"Zenith mean error {stats['dzen']['mean']:+.2f}°, "
            f"3D separation median {stats['separation']['median']:.2f}°. "
            f"Direction-component RMS along/across strips {stats['dx']['rms']:.3f}/{stats['dy']['rms']:.3f}.")
        if side["strata"]:
            result = side["summary"]["timing"]
            spatial = side["summary"]["spatial"]
            file_values = list(result["file_mean"].values())
            file_timing = f"{min(file_values):+.3f} to {max(file_values):+.3f} across {len(file_values)} files"
            orientation_lines.append(
                f"Across-minus-along contrast in {len(side['strata'])} matched strata. "
                f"Timing {result['difference']:+.3f} ± {result['conditional_se']:.3f}; "
                f"spatial {spatial['difference']:+.3f} ± {spatial['conditional_se']:.3f}. "
                f"File-level timing contrasts: {file_timing}.")
    orientation_lines.extend([
        "Matched orientation strata use acquisition (therefore fixed geometry), fitted trigger "
        "topology, generated zenith band and charge tercile. Along and across sectors lie within "
        "30° of the respective strip axes. At least 10 events in each sector are required. The "
        "conditional standard errors show event statistics. File contrasts document between-acquisition variation.",
        "A small signed mean can coexist with a large RMS. Compare the signed profiles and the "
        "dispersion separately. This analysis does not measure intrinsic timing resolution in isolation. "
        "The preceding timing report identifies the residual at calibrated strip level, where detector "
        "timing, electronics, and calibration effects can all contribute.",
    ])
    expected_noise = np.array([row["expected_std"] for row in benchmark])
    observed_noise = np.array([row["observed"]["sd"] for row in benchmark])
    benchmark_summary = (f"{len(benchmark)} acquisitions and {sum(row['n'] for row in benchmark):,} "
                         "four-plane events. Median expected and measured gradient standard "
                         f"deviations per file are {np.median(expected_noise):.3f} and "
                         f"{np.median(observed_noise):.3f}. Full per-file results are in the JSON."
                         if benchmark else "No acquisition has enough qualifying four-plane events.")
    noise_lines = [
        "Independent plane-noise benchmark for corrected simulation. For four fitted planes, "
        "estimate a common per-plane time scatter from the residual around each event's straight "
        "time-versus-z fit (two residual degrees of freedom). Propagate it through the same "
        "plane geometry to predict the standard deviation of B/B_true. This allows signed slowness.",
        *[f"{row['file']} ({row['n']} events, {row['span_mm']:g} mm z span). Residual plane "
          f"scatter {row['plane_noise_ns']:.3f} ns; predicted gradient SD {row['expected_std']:.3f}; "
          f"observed SD {row['observed']['sd']:.3f}, signed mean {row['observed']['mean']:+.3f}."
          for row in benchmark[:2]],
        benchmark_summary,
        "This is an internal benchmark from calibrated times, with the fitted offset and slope "
        "removed. It cannot measure intrinsic detector resolution independently. Common-mode, "
        "correlated or z-dependent errors may affect the observed gradient without appearing in "
        "the plane residuals. The companion JSON also contains the covariance relative to "
        "generated times, with only the event-common origin removed. This retains longitudinal "
        "timing error. Geometry and acquisition conditions can vary together.",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.details.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix=".angular-") as work:
        report = Path(work) / "extension.pdf"
        with PdfPages(report) as pdf:
            text_page(pdf, "TimTrack and timing-gradient angular validation", lines)
            text_page(pdf, "Timing and strip-orientation findings", orientation_lines)
            text_page(pdf, "Can plane-time scatter account for gradient dispersion?", noise_lines)
            for kind, frame in samples.items():
                sim = kind == "Simulation"
                histograms(pdf, kind, frame, sim, catalog)
                for method, df in data[kind].items():
                    if sim:
                        angular_closure(pdf, method, df, catalog)
                        plots(pdf, f"Simulation · {method} angular errors", df,
                              [("gzen", "dzen", False, 0), ("gazi", "dazi", True, 0),
                               ("gzen", "separation", False, 0), ("gazi", "separation", True, 0)],
                              catalog, note="Azimuth means are circular; bands show central 68%.")
                        plots(pdf, f"Simulation · {method} fractional slowness error", df,
                              [(x, "error", "azi" in x, 0) for x in
                               ("gzen", "rzen", "gazi", "razi", "dzen", "dazi")],
                              catalog, note="Mean ± SE, central 68%, and bin populations.")
                        plots(pdf, f"Simulation · {method} timing and spatial factors", df,
                              [(x, y, "azi" in x, 1) for x in ("gzen", "gazi")
                               for y in ("timing", "spatial")],
                              catalog, note="Timing × spatial = reconstructed / true slowness.")
                    else:
                        fields = [(x, "error", x == "razi", 0) for x in ("rzen", "razi")]
                        if method == "Combined":
                            fields += [(x, "ratio", x == "razi", 1) for x in ("rzen", "razi")]
                        plots(pdf, f"Experimental · {method} relativistic reference", df, fields,
                              catalog, note="Fractional deviation from 1/c; no event-level truth.")
                    maps(pdf, kind, method, df, catalog, sim=sim)
        if args.timing_report:
            import subprocess
            combined = Path(work) / "combined.pdf"
            subprocess.run(["pdfunite", report, args.timing_report, combined], check=True)
            report = combined
        args.details.write_text(json.dumps(dict(products=products, exclusions=rejected,
                                                statistics=catalog, orientation=contrasts,
                                                independent_plane_noise=benchmark),
                                           indent=2, allow_nan=False) + "\n")
        report.chmod(0o644)
        os.replace(report, args.output)
    print("\n".join(lines[:5] + orientation_lines + noise_lines))


if __name__ == "__main__":
    main()
