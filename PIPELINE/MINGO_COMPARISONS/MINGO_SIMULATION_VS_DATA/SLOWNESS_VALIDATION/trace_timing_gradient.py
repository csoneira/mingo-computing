"""Trace longitudinal timing using retained, identity-matched simulation products."""
import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from compare_slowness import (
    REPO, SIM, STATIONS, GEOMETRY, PdfPages, plt, check_identity, require_identity,
    load_product, locate_products, metadata, git, text_page,
)

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import (
    aggregate_strip_times, timing_truth_residuals,
)

PLANES = [f"p{i}" for i in range(1, 5)]
STRIPS = [f"{p}_s{s}" for p in PLANES for s in range(1, 5)]
STAGES = ["Raw endpoints", "Task 1 endpoints", "Task 2 calibrated", "Task 2 accepted",
          "Task 3 listed", "Task 4 input", "Task 4 TimTrack"]
TASK_FILES = [(1, "raw"), (2, "cleaned"), (3, "calibrated"), (4, "listed")]


def read_aligned(stage, task, prefix, name, columns, ids, param_hash):
    candidates = list(stage.glob(f"TASK_{task}/INPUT_FILES/COMPLETED_DIRECTORY/{prefix}_{name}.parquet"))
    if len(candidates) != 1:
        raise ValueError(f"{name}: retained {prefix} artifact unavailable or ambiguous")
    data = pd.read_parquet(candidates[0], columns=["event_id", "param_hash", *columns])
    check_identity(data, str(candidates[0]))
    require_identity(data, "param_hash", param_hash)
    return data.set_index("event_id").loc[ids]


def gradient(times, z):
    centered = z - z.mean(axis=1, keepdims=True)
    return np.sum((times - times.mean(axis=1, keepdims=True)) * centered, axis=1) / (
        centered**2).sum(axis=1)


def strip_matrix(data, suffix):
    return data[[f"{strip}_{suffix}" for strip in STRIPS]].to_numpy(dtype=float).reshape(-1, 4, 4)


def plane_matrix(data, suffix):
    return data[[f"{plane}_{suffix}" for plane in PLANES]].to_numpy(dtype=float)


def collect(stage, product, params, *, allow_legacy_masks=False):
    path, stamp, record = product
    rows, detail = load_product(path, stamp, record, params, "Corrected", True)
    fitted_columns = ["event_id", "event_tim_theta", "event_det_theta",
                      "event_tim_tt_task3_list", "event_det_tt_task3_list",
                      *[f"{p}_{s}" for p in PLANES for s in ("tsum_task3", "qsum_fc")]]
    fitted = pd.read_parquet(path, columns=fitted_columns)
    check_identity(fitted, str(path))
    fitted = fitted.set_index("event_id").loc[rows.event_id]
    rows = rows.set_index("event_id")
    four = fitted.event_tim_tt_task3_list.eq(1234) & fitted.event_det_tt_task3_list.eq(1234)
    rows, fitted = rows.loc[four], fitted.loc[four]
    if rows.empty:
        raise ValueError("No four-plane fitted events")
    match = dict(ids=rows.index, name=detail["file"], param_hash=rows.param_hash.iloc[0])
    raw_cols = [f"{s}_{e}_t" for s in STRIPS for e in ("ef", "eb")]
    clean_cols = [f"{c}_task1" for c in raw_cols]
    cal_cols = [f"{s}_{v}" for s in STRIPS for v in ("tsum_cal", "tsum_task2", "qsum_task2")]
    list_cols = [f"{p}_tsum_task3" for p in PLANES]
    mask_cols = [f"task3_active_strip_bits_{p}" for p in PLANES]
    listed_path = stage / f"TASK_4/INPUT_FILES/COMPLETED_DIRECTORY/listed_{detail['file']}.parquet"
    from pyarrow.parquet import ParquetFile
    names = set(ParquetFile(listed_path).schema.names)
    exact = {*mask_cols, "task3_charge_weighted_timing"} <= names
    if not exact and not allow_legacy_masks:
        raise ValueError(f"{detail['file']}: exact Task 3 strip masks and timing weights were not recorded")
    if exact:
        list_cols += [*mask_cols, "task3_charge_weighted_timing"]
    raw, clean, cal, listed = [
        read_aligned(stage, task, prefix, columns=columns, **match)
        for (task, prefix), columns in zip(TASK_FILES, (raw_cols, clean_cols, cal_cols, list_cols))
    ]
    weights = strip_matrix(cal, "qsum_task2").clip(min=0)
    weighted = True
    if exact:
        codes = listed[mask_cols].to_numpy(dtype=np.uint8)
        active = (codes[:, :, None] & np.array([8, 4, 2, 1], dtype=np.uint8)) != 0
        modes = listed.task3_charge_weighted_timing.drop_duplicates()
        if len(modes) != 1 or pd.isna(modes.iloc[0]):
            raise ValueError("Mixed or missing Task 3 timing weight mode")
        weighted = bool(modes.iloc[0])
    else:
        active = np.isfinite(weights) & (weights > 0)
    detail["task3_mask_basis"] = "recorded effective mask" if exact else "legacy Q > 0 approximation"
    detail["task3_charge_weighted_timing"] = weighted
    endpoints = [(strip_matrix(raw, "ef_t"), strip_matrix(raw, "eb_t")),
                 (strip_matrix(clean, "ef_t_task1"), strip_matrix(clean, "eb_t_task1"))]
    valid = active.any(axis=2).all(axis=1)
    for pair in endpoints:
        for endpoint in pair:
            valid &= (((endpoint != 0) & np.isfinite(endpoint)) | ~active).all(axis=(1, 2))
    times_fitted = plane_matrix(fitted, "tsum_task3")
    times_listed = plane_matrix(listed, "tsum_task3")
    def aggregate(strip_times):
        return np.column_stack([
            aggregate_strip_times(strip_times[:, plane], weights[:, plane], active[:, plane],
                                  weighted=weighted)
            for plane in range(4)
        ])

    planes = [aggregate((front + back) / 2) for front, back in endpoints]
    planes += [aggregate(strip_matrix(cal, name)) for name in ("tsum_cal", "tsum_task2")]
    planes += [times_listed, times_fitted]
    truth_cos = np.cos(np.deg2rad(rows.generated.to_numpy()))
    tim_cos = np.cos(fitted.event_tim_theta.to_numpy())
    det_cos = np.cos(fitted.event_det_theta.to_numpy())
    z = rows[GEOMETRY].to_numpy(dtype=float)
    b_true = detail["true_slowness_ns_per_mm"] / truth_cos
    result = pd.DataFrame(index=rows.index)
    for label, times in zip(STAGES, planes):
        result[label] = gradient(times, z) / b_true
    for method, cosine in (("TimTrack", tim_cos), ("Detached", det_cos)):
        result[f"{method} slowness"] = rows[f"{method} / truth"]
        result[f"{method} spatial"] = cosine / truth_cos
        result[f"Task 4 {method}"] = result[f"{method} slowness"] / result[f"{method} spatial"]
    result["Generated zenith"] = rows.generated
    result["TimTrack zenith"] = np.rad2deg(fitted.event_tim_theta)
    result["Detached zenith"] = np.rad2deg(fitted.event_det_theta)
    result["Plane mean charge"] = plane_matrix(fitted, "qsum_fc").mean(axis=1)
    result["file"] = detail["file"]
    result = result.loc[valid & np.isfinite(result.drop(columns="file")).all(axis=1)]
    # Center across planes so the unknown absolute event time cancels.
    residual = timing_truth_residuals(times_listed, z, b_true)
    retained = rows.index.isin(result.index)
    truth_residual = residual[retained]
    detail["truth_centered_timing"] = {
        "n": len(truth_residual),
        "plane_mean_ns": truth_residual.mean(axis=0).tolist() if len(truth_residual) else None,
        "plane_covariance_ns2": np.cov(truth_residual, rowvar=False).tolist()
        if len(truth_residual) > 1 else None,
    }
    single = active.sum(axis=2) == 1
    strip_records = [
        pd.DataFrame({"plane": plane + 1, "strip": strip + 1,
                      "residual_ns": residual[mask, plane]})
        for plane in range(4) for strip in range(4)
        if (mask := rows.index.isin(result.index) & single[:, plane] & active[:, plane, strip]).any()
    ]
    detail["four_plane_fit_rows"] = len(rows)
    detail["matched_rows"] = len(result)
    detail["span_mm"] = float(np.diff(z, axis=1).sum(axis=1)[0])
    detail["stage_paths"] = {
        str(task - 1): str(next(stage.glob(
            f"TASK_{task}/INPUT_FILES/COMPLETED_DIRECTORY/{prefix}_{detail['file']}.parquet"
        )).relative_to(REPO))
        for task, prefix in TASK_FILES
    }
    return result, detail, pd.concat(strip_records, ignore_index=True)



def statistics(values, reference=1):
    values = np.asarray(values, dtype=float) - reference
    return dict(n=len(values), bias=float(values.mean()), mae=float(np.abs(values).mean()),
                rms=float(np.sqrt(np.mean(values**2))), median=float(np.median(values)),
                std=float(values.std()))


def binned(ax, frame, x, edges, fields, reference=1):
    for field in fields:
        values = [(group[x].median(), *np.quantile(group[field], [.16, .5, .84]))
                  for _, group in frame.groupby(pd.cut(frame[x], edges, include_lowest=True),
                                                observed=True) if len(group) >= 20]
        if values:
            centers, lo, med, hi = np.array(values).T
            line, = ax.plot(centers, med, marker="o", ms=3, label=field)
            ax.fill_between(centers, lo, hi, color=line.get_color(), alpha=.09)
    ax.axhline(reference, color="black", ls=":", lw=1)
    ax.set_xlabel(x)
    ax.legend(fontsize=8, ncol=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corrected", required=True)
    parser.add_argument("--files", nargs="+", required=True)
    parser.add_argument("--allow-legacy-masks", action="store_true",
                        help="Allow the explicitly labelled historical Q > 0 approximation")
    parser.add_argument("--prior-audit", type=Path, help="Validated artifact inventory before Task 5 moved files")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--details", type=Path, required=True)
    args = parser.parse_args()
    sha = git("rev-parse", args.corrected).decode().strip()
    stage = REPO / STATIONS / "MINGO00/STAGE_1/EVENT_DATA/STEP_1"
    params = pd.read_csv(REPO / SIM / "step_final_simulation_params.csv")
    products = locate_products(stage, metadata(stage, 4), {sha}, include_task5_errors=True)
    if len(set(args.files)) != len(args.files):
        parser.error("Choose distinct acquisitions")
    prior = {} if args.prior_audit is None else {
        d["file"]: d for d in json.loads(args.prior_audit.read_text())["products"]["Simulation"]
        if d["sha"] == sha
    }
    task4 = metadata(stage, 4)
    for name in args.files:
        if name in products:
            continue
        if name not in prior:
            raise ValueError(f"{name}: no verified Task 4 artifact")
        previous = prior[name]
        history = task4.loc[task4.filename_base.eq(name)].drop_duplicates(
            ["execution_timestamp", "code_commit_id", "config_snapshot_id"])
        if len(history) != 1 or history.iloc[0].execution_timestamp != previous["task4_execution"]:
            raise ValueError(f"{name}: ambiguous reconstruction history")
        paths = list(stage.glob(f"TASK_5/INPUT_FILES/*/fitted_{name}.parquet"))
        if len(paths) != 1:
            raise ValueError(f"{name}: relocated product is missing or ambiguous")
        products[name] = paths[0], paths[0].stat(), history.iloc[0]
    collected = [collect(stage, products[name], params, allow_legacy_masks=args.allow_legacy_masks)
                 for name in args.files]
    for _, detail, _ in collected:
        previous = prior.get(detail["file"])
        if previous is not None:
            if (detail["rows"], detail["events"]) != (previous["rows"], previous["events"]):
                raise ValueError(f"{detail['file']}: product populations changed since prior audit")
            detail["prior_audit_artifact_mtime"] = previous["artifact_mtime_utc"]
    data = pd.concat([frame for frame, _, _ in collected], ignore_index=True)
    details = [item for _, item, _ in collected]
    strips = pd.concat([frame for _, _, frame in collected], ignore_index=True)
    fields = [*STAGES, "Task 4 Detached", "TimTrack spatial", "Detached spatial",
              "TimTrack slowness", "Detached slowness"]
    stats = {field: statistics(data[field]) for field in fields}
    per_file = {name: {f: statistics(part[f]) for f in fields}
                for name, part in data.groupby("file")}
    strip_stats = [{"plane": int(p), "strip": int(s), **statistics(group.residual_ns, 0)}
                   for (p, s), group in strips.groupby(["plane", "strip"])]
    closures = {name: statistics(data[left] - data[right], 0) for name, left, right in (
        ("Task 2 accepted to Task 3", "Task 2 accepted", "Task 3 listed"),
        ("Task 3 to Task 4", "Task 3 listed", "Task 4 input"),
        ("Task 4 input to TimTrack", "Task 4 input", "Task 4 TimTrack"),
    )}
    angle_stats = {
        method: statistics(data[f"{method} zenith"] - data["Generated zenith"], 0)
        for method in ("TimTrack", "Detached")
    }
    charge_edges = np.unique(np.quantile(data["Plane mean charge"], np.linspace(0, 1, 5)))
    charge_stats = [
        dict(low=float(bounds.left), high=float(bounds.right),
             **statistics(group["Task 4 TimTrack"]))
        for bounds, group in data.groupby(pd.cut(data["Plane mean charge"], charge_edges,
                                                  include_lowest=True), observed=True)
    ]
    summary = [
        "Residual slowness error is dominated by timing in these two acquisitions. Task 2 removes "
        "most of the raw gradient bias. The remaining gradient error is already present in the "
        "Task 2 calibrated times and survives Task 3 aggregation and the corrected Task 4 fit.",
        f"{len(data):,} common events in {len(collected)} verified corrected Task 4 products ({sha[:7]}). "
        "Both fits used four planes and the selection retains positive fitted slowness. The results "
        "describe this conditional population. Task 5 status is outside the measurement.",
        "STEP 2 reference. B_true = 1/(c cos θ_gen), from the archived simulation speed and sidecar "
        "trajectory. No retained STEP 2 event table was found. The reference is analytical, and raw "
        "timing already includes simulation electronics and acquisition effects.",
        "Stage ratios below are B/B_true. For each stage the numbers are signed mean error, mean "
        "absolute error and RMS error around unity. Early stages use the same strips and Task 2 "
        "timing convention; Task 3 and Task 4 use their saved plane times. "
        "The truth-centered covariance in the companion JSON removes only a common time origin.",
        *[f"{d['file']}: {d['task3_mask_basis']}; charge-weighted timing "
          f"{d['task3_charge_weighted_timing']}." for d in details],
        "   |   ".join(f"{key} {stats[key]['bias']:+.3f} / {stats[key]['mae']:.3f} / "
                       f"{stats[key]['rms']:.3f}" for key in STAGES[:3]),
        "   |   ".join(f"{key} {stats[key]['bias']:+.3f} / {stats[key]['mae']:.3f} / "
                       f"{stats[key]['rms']:.3f}" for key in STAGES[3:]),
        f"TimTrack timing contribution RMS {stats['Task 4 TimTrack']['rms']:.3f}; "
        f"spatial contribution RMS {stats['TimTrack spatial']['rms']:.3f}; "
        f"slowness RMS {stats['TimTrack slowness']['rms']:.3f}. Signed zenith bias "
        f"{angle_stats['TimTrack']['bias']:+.2f}°, RMS {angle_stats['TimTrack']['rms']:.2f}°.",
        "Timing and spatial factors multiply event by event. Their errors may be correlated. "
        "Charge and strip patterns are observational and cannot isolate a slewing or calibration cause.",
        "Matched stage differences (RMS of the ratio difference). " +
        "; ".join(f"{name} {value['rms']:.4f}" for name, value in closures.items()) + ".",
        *[f"{d['file']}: {d['matched_rows']:,} events, {d['span_mm']:g} mm plane span. "
          f"TimTrack slowness RMS {per_file[d['file']]['TimTrack slowness']['rms']:.3f}. "
          f"{d['snapshot']}." for d in details],
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.details.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix=".gradient-") as work:
        report = Path(work) / "report.pdf"
        with PdfPages(report) as pdf:
            text_page(pdf, "Timing-gradient closure across reconstruction stages", summary)
            fig, axes = plt.subplots(2, 2, layout="constrained", figsize=(11.7, 8.3))
            binned(axes[0, 0], data, "Generated zenith", np.arange(0, 86, 5),
                   [STAGES[i] for i in (0, 2, 4, 6)])
            axes[0, 0].set_ylabel("Timing-gradient ratio")
            binned(axes[0, 1], data, "Plane mean charge",
                   np.unique(np.quantile(data["Plane mean charge"], np.linspace(0, 1, 9))),
                   [STAGES[i] for i in (0, 2, 4, 6)])
            axes[0, 1].set(xlabel="Mean plane charge [fC]", ylabel="Timing-gradient ratio")
            binned(axes[1, 0], data, "Generated zenith", np.arange(0, 86, 5),
                   ["TimTrack spatial", "Detached spatial", "TimTrack slowness"])
            axes[1, 0].set_ylabel("Spatial and slowness ratios")
            angular = data.assign(TimTrack=data["TimTrack zenith"]-data["Generated zenith"],
                                  Detached=data["Detached zenith"]-data["Generated zenith"])
            binned(axes[1, 1], angular, "Generated zenith", np.arange(0, 86, 5),
                   ["TimTrack", "Detached"], reference=0)
            axes[1, 1].set_ylabel("Reconstructed − generated zenith [deg]")
            fig.suptitle("Timing and spatial contributions · median and central 68%")
            pdf.savefig(fig)
            plt.close(fig)
            fig, axes = plt.subplots(1, 2, layout="constrained", figsize=(11.7, 4.8))
            for plane, group in pd.DataFrame(strip_stats).groupby("plane"):
                axes[0].plot(group.strip, group.bias, "o-", label=f"P{plane}")
                axes[1].plot(group.strip, group.rms, "o-", label=f"P{plane}")
                for ax, metric in zip(axes, ("bias", "rms")):
                    for row in group.itertuples():
                        ax.annotate(f"{row.n}", (row.strip, getattr(row, metric)),
                                    xytext=(3, 5), textcoords="offset points", fontsize=7)
            for ax, label in zip(axes, ("Signed mean residual [ns]", "RMS residual [ns]")):
                ax.set(xlabel="Strip", ylabel=label, xticks=range(1, 5))
                ax.legend()
            fig.suptitle("Task 3 time minus STEP 2 reference, centered per event · single-strip planes")
            pdf.savefig(fig)
            plt.close(fig)
            charge_lines = [
                "Charge-dependent timing errors are conditional on final four-plane fit selection. "
                "These bins mix geometries and charges across strips. The charge association does "
                "not single out slewing or distinguish correlated detector effects.",
                *[f"{row['low']:.1f}–{row['high']:.1f} fC (n={row['n']}): signed mean "
                  f"{row['bias']:+.3f}, MAE {row['mae']:.3f}, RMS {row['rms']:.3f}."
                  for row in charge_stats],
                "Plane-spacing comparison uses one acquisition per geometry. Detector spacing "
                "and acquisition-level conditions are confounded. Per-plane timing residuals "
                "subtract the event-mean offset and use single-strip planes for strip attribution.",
                *[f"{d['file']}: gaps {' / '.join(f'{x:g}' for x in d['geometry_gaps_mm'])} mm; "
                  f"TimTrack slowness standard deviation "
                  f"{per_file[d['file']]['TimTrack slowness']['std']:.3f} and RMS "
                  f"{per_file[d['file']]['TimTrack slowness']['rms']:.3f}." for d in details],
            ]
            text_page(pdf, "Charge and detector-spacing comparison", charge_lines)
        args.details.write_text(json.dumps(dict(files=details, metrics=stats, per_file=per_file,
                                                closures=closures, angle=angle_stats,
                                                strip_metrics=strip_stats, charge_metrics=charge_stats,
                                                summary=summary),
                                           indent=2) + "\n")
        report.chmod(0o644)
        os.replace(report, args.output)
    print("\n".join(summary))


if __name__ == "__main__":
    main()
