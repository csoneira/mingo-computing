"""Compare Task 2 slew fits only where measured HV and charge coverage match.

Historical calibration metadata is read from the archived and current product
trees. Repeated source files are reduced to their latest execution, then rows
sharing an execution timestamp are collapsed to one fit sample. Code/config
known and legacy untracked comparisons are reported separately.
"""
from __future__ import annotations

from pathlib import Path
import argparse

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.spatial import cKDTree
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
ARCHIVE_META = Path(
    "/home/mingo/.MINGO_ANALYSIS_STATIONS.preoffload-2026-11-05/MINGO01/"
    "STAGE_1_PRODUCTS/EVENT_DATA/METADATA/TASK_2"
)
CURRENT_META = REPO / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/"
CURRENT_META /= "STAGE_1_PRODUCTS/EVENT_DATA/METADATA/TASK_2"
HV_LOG = REPO / "PIPELINE/MINGO_COMPARISONS/MINGO_DATA_VS_DATA/"
HV_LOG /= "task3_efficiency_charge_fwhm/hv_environment_logs_aug_to_latest.csv"

# Strict local matching: all four planes within 15 V, this strip's fit mean
# within 0.10 signed-log units, and at least 80% overlap of the smaller fit domain.
HV_TOL_KV = 0.015
CHARGE_MEAN_TOL = 0.10
MIN_DOMAIN_OVERLAP = 0.80
MAX_HV_AGE_MIN = 10.0
PLANE_COLORS = ["#2864a5", "#df4b37", "#2e8b57", "#7b4ab5"]


def load_metadata_directory(path: Path) -> pd.DataFrame:
    calibration_path = path / "task_2_metadata_calibration.csv"
    execution_path = path / "task_2_metadata_execution.csv"
    if not calibration_path.exists() or not execution_path.exists():
        return pd.DataFrame()
    header = pd.read_csv(calibration_path, nrows=0).columns
    requested = ["filename_base", "execution_timestamp"]
    for plane in range(1, 5):
        for strip in range(1, 5):
            prefix = f"P{plane}_s{strip}_"
            requested += [
                prefix + "T_slew_coeffs__0", prefix + "T_slew_basis_means__0",
                prefix + "T_slew_domain__0", prefix + "T_slew_domain__1",
                prefix + "T_slew_degree", prefix + "T_slew_coordinate",
                prefix + "T_sum",
            ]
    columns = [name for name in requested if name in header]
    calibration = pd.read_csv(calibration_path, usecols=columns, low_memory=False)
    execution_header = pd.read_csv(execution_path, nrows=0).columns
    exec_requested = ["filename_base", "execution_timestamp"] + [
        name for name in (
            "code_commit_id", "config_snapshot_id", "analysis_mode",
            "time_calibration_mode", "charge_side_mode", "charge_front_back_mode",
        ) if name in execution_header
    ]
    execution = pd.read_csv(execution_path, usecols=exec_requested, low_memory=False)
    execution = execution.drop_duplicates(["filename_base", "execution_timestamp"], keep="last")
    return calibration.merge(
        execution, on=["filename_base", "execution_timestamp"], how="left",
        validate="many_to_one",
    )


def load_fit_samples() -> pd.DataFrame:
    frames = [load_metadata_directory(path) for path in (ARCHIVE_META, CURRENT_META)]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        raise FileNotFoundError("No MINGO01 Task 2 calibration metadata found")
    data = pd.concat(frames, ignore_index=True)
    data["execution_time"] = pd.to_datetime(
        data.execution_timestamp, format="%Y-%m-%d_%H.%M.%S", errors="coerce"
    )
    # File IDs encode YY + day-of-year + HHMMSS. Use acquisition time for HV,
    # not execution time: old data can be recalibrated much later.
    data["acquisition_time"] = pd.to_datetime(
        data.filename_base.astype(str).str[4:], format="%y%j%H%M%S", errors="coerce"
    )
    data = data.dropna(subset=["execution_time", "acquisition_time"])
    data = data.sort_values("execution_time")
    # Some source files were reprocessed. Keep their latest fit assignment so
    # one physical input sample cannot appear twice in the comparison.
    data = data.loc[data.groupby("filename_base").execution_time.transform("max").eq(
        data.execution_time
    )].copy()
    # Each execution can repeat the same fit metadata for multiple joined input
    # files. Collapse that execution to one observation and use median input time.
    numeric = [column for column in data if any(token in column for token in (
        "_T_slew_coeffs__0", "_T_slew_basis_means__0", "_T_slew_domain__0",
        "_T_slew_domain__1", "_T_slew_degree",
    )) or column.endswith("_T_sum")]
    first_cols = [column for column in data if column not in numeric and column != "acquisition_time"]
    fits = data.groupby("execution_timestamp", sort=False).agg(
        {**{column: "first" for column in first_cols},
         **{column: "median" for column in numeric},
         "acquisition_time": "median"}
    ).reset_index(drop=True)
    fits["source_files_in_fit"] = data.groupby("execution_timestamp").filename_base.nunique().to_numpy()
    fits["provenance"] = np.where(
        fits.code_commit_id.notna() & fits.config_snapshot_id.notna(), "tracked", "untracked"
    )
    return fits


def attach_hv(fits: pd.DataFrame) -> pd.DataFrame:
    voltage_columns = [f"caen_vmon_ch{i}_v" for i in range(8)]
    hv = pd.read_csv(HV_LOG, usecols=["Time", *voltage_columns], low_memory=False)
    hv["Time"] = pd.to_datetime(hv.Time, errors="coerce")
    hv = hv.dropna(subset=["Time"]).sort_values("Time").reset_index(drop=True)
    for plane in range(1, 5):
        hv[f"plane_{plane}_hv_kv"] = hv[
            [f"caen_vmon_ch{plane - 1}_v", f"caen_vmon_ch{plane + 3}_v"]
        ].mean(axis=1) / 1000.0
    hv_times = hv.Time.to_numpy(dtype="datetime64[ns]")
    target_times = fits.acquisition_time.to_numpy(dtype="datetime64[ns]")
    right = np.searchsorted(hv_times, target_times).clip(1, len(hv_times) - 1)
    left = right - 1
    nearest = np.where(
        abs(hv_times[right] - target_times) < abs(hv_times[left] - target_times), right, left
    )
    age = abs(hv_times[nearest] - target_times) / np.timedelta64(1, "m")
    result = fits.copy()
    result["hv_match_age_min"] = age
    for plane in range(1, 5):
        result[f"plane_{plane}_hv_kv"] = hv.iloc[nearest][f"plane_{plane}_hv_kv"].to_numpy()
    return result.loc[result.hv_match_age_min.le(MAX_HV_AGE_MIN)].copy()


def long_form(fits: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for record in fits.to_dict("records"):
        for plane in range(1, 5):
            for strip in range(1, 5):
                prefix = f"P{plane}_s{strip}_"
                coordinate = record.get(prefix + "T_slew_coordinate")
                degree = record.get(prefix + "T_slew_degree")
                if pd.notna(degree) and int(degree) != 1:
                    continue
                if pd.notna(coordinate) and str(coordinate) != "signed_log1p(Q_sum)":
                    continue
                rows.append({
                    "execution_timestamp": record["execution_timestamp"],
                    "acquisition_time": record["acquisition_time"],
                    "source_files_in_fit": record["source_files_in_fit"],
                    "provenance": record["provenance"],
                    "code_commit_id": record.get("code_commit_id"),
                    "config_snapshot_id": record.get("config_snapshot_id"),
                    "plane": plane,
                    "strip": strip,
                    "slope_ns_per_logQ": record.get(prefix + "T_slew_coeffs__0"),
                    "charge_mean_logQ": record.get(prefix + "T_slew_basis_means__0"),
                    "charge_domain_min": record.get(prefix + "T_slew_domain__0"),
                    "charge_domain_max": record.get(prefix + "T_slew_domain__1"),
                    "tsum_offset_ns": record.get(prefix + "T_sum"),
                    **{f"plane_{p}_hv_kv": record.get(f"plane_{p}_hv_kv") for p in range(1, 5)},
                })
    data = pd.DataFrame(rows)
    required = ["slope_ns_per_logQ", "charge_mean_logQ", "charge_domain_min",
                "charge_domain_max", "tsum_offset_ns"] + [f"plane_{p}_hv_kv" for p in range(1, 5)]
    for column in required:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    return data.dropna(subset=required).reset_index(drop=True)


def match_pairs(data: pd.DataFrame) -> pd.DataFrame:
    """Find disjoint, closest comparisons under strict HV/charge overlap cuts."""
    pairs_out = []
    tolerance = np.array([HV_TOL_KV] * 4 + [CHARGE_MEAN_TOL])
    columns = [f"plane_{p}_hv_kv" for p in range(1, 5)] + ["charge_mean_logQ"]
    for (plane, strip), group in data.groupby(["plane", "strip"], sort=True):
        group = group.reset_index(drop=True)
        values = group[columns].to_numpy(float)
        candidates = cKDTree(values / tolerance).query_pairs(
            np.sqrt(len(columns)), output_type="ndarray"
        )
        if not len(candidates):
            continue
        delta = values[candidates[:, 0]] - values[candidates[:, 1]]
        valid = (np.abs(delta[:, :4]).max(axis=1) <= HV_TOL_KV) & (
            np.abs(delta[:, 4]) <= CHARGE_MEAN_TOL
        )
        left, right = candidates[:, 0], candidates[:, 1]
        overlap = np.minimum(
            group.charge_domain_max.to_numpy()[left],
            group.charge_domain_max.to_numpy()[right],
        ) - np.maximum(
            group.charge_domain_min.to_numpy()[left],
            group.charge_domain_min.to_numpy()[right],
        )
        width = np.minimum(
            (group.charge_domain_max - group.charge_domain_min).to_numpy()[left],
            (group.charge_domain_max - group.charge_domain_min).to_numpy()[right],
        )
        overlap_ratio = overlap / width
        valid &= overlap_ratio >= MIN_DOMAIN_OVERLAP
        if not np.any(valid):
            continue
        candidates = candidates[valid]
        overlap_ratio = overlap_ratio[valid]
        left, right = candidates[:, 0], candidates[:, 1]
        # Keep comparisons inside a known, exact code+config cohort. Untracked
        # legacy samples are a separate exploratory cohort, never mixed with it.
        prov_left = group.provenance.to_numpy()[left]
        prov_right = group.provenance.to_numpy()[right]
        commit_left = group.code_commit_id.fillna("").astype(str).to_numpy()[left]
        commit_right = group.code_commit_id.fillna("").astype(str).to_numpy()[right]
        config_left = group.config_snapshot_id.fillna("").astype(str).to_numpy()[left]
        config_right = group.config_snapshot_id.fillna("").astype(str).to_numpy()[right]
        exact_version = (commit_left == commit_right) & (config_left == config_right)
        both_untracked = (prov_left == "untracked") & (prov_right == "untracked")
        valid_version = exact_version & (both_untracked | (prov_left == "tracked"))
        candidates, overlap_ratio = candidates[valid_version], overlap_ratio[valid_version]
        if not len(candidates):
            continue

        left, right = candidates[:, 0], candidates[:, 1]
        # Prefer the nearest HV/charge match, then the closer acquisition dates.
        pair_delta = (values[left] - values[right]) / tolerance
        score = np.sum(pair_delta**2, axis=1)
        days = np.abs(
            (group.acquisition_time.iloc[left].to_numpy() -
             group.acquisition_time.iloc[right].to_numpy()) / np.timedelta64(1, "D")
        )
        order = np.lexsort((days, score))
        used = set()
        for idx in order:
            i, j = int(left[idx]), int(right[idx])
            if i in used or j in used:
                continue
            used.update((i, j))
            a, b = group.iloc[i], group.iloc[j]
            if a.acquisition_time <= b.acquisition_time:
                earlier, later = a, b
            else:
                earlier, later = b, a
            pairs_out.append({
                "plane": plane, "strip": strip,
                "comparison_cohort": "untracked_legacy" if a.provenance == "untracked" else "same_code_config",
                "earlier_execution": earlier.execution_timestamp,
                "later_execution": later.execution_timestamp,
                "earlier_acquisition": earlier.acquisition_time,
                "later_acquisition": later.acquisition_time,
                "separation_days": abs((later.acquisition_time - earlier.acquisition_time).total_seconds()) / 86400,
                "earlier_slope_ns_per_logQ": earlier.slope_ns_per_logQ,
                "later_slope_ns_per_logQ": later.slope_ns_per_logQ,
                "delta_slope_later_minus_earlier": later.slope_ns_per_logQ - earlier.slope_ns_per_logQ,
                "delta_tsum_later_minus_earlier_ns": later.tsum_offset_ns - earlier.tsum_offset_ns,
                "abs_delta_slope": abs(later.slope_ns_per_logQ - earlier.slope_ns_per_logQ),
                "abs_delta_tsum_ns": abs(later.tsum_offset_ns - earlier.tsum_offset_ns),
                "relative_abs_delta_slope_pct": 100 * abs(
                    later.slope_ns_per_logQ - earlier.slope_ns_per_logQ
                ) / max((abs(later.slope_ns_per_logQ) + abs(earlier.slope_ns_per_logQ)) / 2, 1e-9),
                "max_plane_hv_difference_kv": float(np.max(np.abs(
                    later[[f"plane_{p}_hv_kv" for p in range(1, 5)]].to_numpy(float) -
                    earlier[[f"plane_{p}_hv_kv" for p in range(1, 5)]].to_numpy(float)
                ))),
                "charge_mean_difference": abs(later.charge_mean_logQ - earlier.charge_mean_logQ),
                "domain_overlap_fraction": float(overlap_ratio[order[idx]]),
                "mean_charge_coordinate": float((later.charge_mean_logQ + earlier.charge_mean_logQ) / 2),
                "code_commit_id": later.code_commit_id if pd.notna(later.code_commit_id) else "untracked",
                "config_snapshot_id": later.config_snapshot_id if pd.notna(later.config_snapshot_id) else "untracked",
            })
    return pd.DataFrame(pairs_out)


def summarize_pairs(pairs: pd.DataFrame) -> pd.DataFrame:
    output = []
    for (cohort, plane, strip), group in pairs.groupby(
        ["comparison_cohort", "plane", "strip"], sort=True
    ):
        x = group.delta_tsum_later_minus_earlier_ns.to_numpy(float)
        y = group.delta_slope_later_minus_earlier.to_numpy(float)
        correlation = (spearmanr(x, y).statistic
                       if len(group) >= 5 and np.ptp(x) > 0 and np.ptp(y) > 0 else np.nan)
        output.append({
            "comparison_cohort": cohort, "plane": plane, "strip": strip,
            "matched_disjoint_pairs": len(group),
            "median_abs_delta_slope_ns_per_logQ": group.abs_delta_slope.median(),
            "p90_abs_delta_slope_ns_per_logQ": group.abs_delta_slope.quantile(.9),
            "median_relative_abs_delta_slope_pct": group.relative_abs_delta_slope_pct.median(),
            "p90_relative_abs_delta_slope_pct": group.relative_abs_delta_slope_pct.quantile(.9),
            "median_signed_delta_slope_ns_per_logQ": group.delta_slope_later_minus_earlier.median(),
            "median_abs_delta_tsum_ns": group.abs_delta_tsum_ns.median(),
            "p90_abs_delta_tsum_ns": group.abs_delta_tsum_ns.quantile(.9),
            "spearman_delta_slope_vs_delta_tsum": correlation,
            "median_all_plane_hv_diff_v": 1000 * group.max_plane_hv_difference_kv.median(),
            "median_charge_mean_diff_logQ": group.charge_mean_difference.median(),
            "median_domain_overlap": group.domain_overlap_fraction.median(),
            "median_pair_separation_days": group.separation_days.median(),
        })
    return pd.DataFrame(output)


def plot_results(pairs: pd.DataFrame, summary: pd.DataFrame, output: Path) -> None:
    cohorts = ("untracked_legacy", "same_code_config")
    for cohort in cohorts:
        # P1s1 fixes the calibration time gauge, so its Tsum-offset change is
        # identically zero and is excluded from offset-correlation plots.
        part = pairs[pairs.comparison_cohort.eq(cohort) &
                     ~((pairs.plane == 1) & (pairs.strip == 1))]
        fig, axes = plt.subplots(2, 2, figsize=(12, 9), sharex=True, sharey=True,
                                 layout="constrained")
        for plane, ax in enumerate(axes.flat, 1):
            g = part[part.plane.eq(plane)]
            color = PLANE_COLORS[plane - 1]
            if len(g):
                ax.scatter(g.delta_tsum_later_minus_earlier_ns,
                           g.delta_slope_later_minus_earlier, s=10, alpha=.25,
                           color=color, edgecolors="none")
                rho = spearmanr(g.delta_tsum_later_minus_earlier_ns,
                                g.delta_slope_later_minus_earlier).statistic
                ax.text(.04, .96, f"N={len(g):,} matched pairs\nSpearman ρ={rho:.2f}",
                        transform=ax.transAxes, ha="left", va="top", fontsize=9)
            else:
                ax.text(.5, .5, "No exact-version matched pairs",
                        transform=ax.transAxes, ha="center", va="center", fontsize=9)
            ax.axhline(0, color=".4", lw=.8)
            ax.axvline(0, color=".4", lw=.8)
            ax.set_title(f"Plane {plane}")
            ax.set_xlabel("Change in Tsum offset (later − earlier) [ns]")
            ax.set_ylabel("Change in slew slope [ns / signed-log Q]")
            ax.grid(alpha=.2)
        fig.suptitle(
            "Matched Task 2 slope changes vs Tsum-offset changes\n"
            f"{cohort.replace('_', ' ')} · all-plane HV ≤{1000*HV_TOL_KV:.0f} V, "
            f"charge mean ≤{CHARGE_MEAN_TOL:.2f}, domain overlap ≥{MIN_DOMAIN_OVERLAP:.0%}\n"
            "Tsum correlation excludes the P1s1 time-gauge reference"
        )
        fig.savefig(output / f"historical_matched_slew_offset_{cohort}.png", dpi=190)
        plt.close(fig)

    # Per-strip stability summary, keeping the two provenance groups visually distinct.
    fig, ax = plt.subplots(figsize=(11, 6), layout="constrained")
    for cohort, marker, offset in ((cohorts[0], "o", -.08), (cohorts[1], "s", .08)):
        g = summary[summary.comparison_cohort.eq(cohort)]
        for plane in range(1, 5):
            gp = g[g.plane.eq(plane)]
            if gp.empty:
                continue
            x = gp.median_abs_delta_tsum_ns.to_numpy(float) + offset
            y = gp.median_abs_delta_slope_ns_per_logQ.to_numpy(float)
            ax.scatter(x, y, marker=marker, s=55, color=PLANE_COLORS[plane - 1],
                       edgecolor="black", linewidth=.4,
                       label=f"P{plane} {cohort.replace('_', ' ')}")
            for xv, yv, strip in zip(x, y, gp.strip):
                ax.annotate(f"P{plane}s{strip}", (xv, yv), xytext=(3, 3),
                            textcoords="offset points", fontsize=7)
    ax.set_xlabel("Median |Δ Tsum offset| among matched pairs [ns]")
    ax.set_ylabel("Median |Δ slew slope| [ns / signed-log Q]")
    ax.set_title("Per-strip stability after matching measured HV and charge coverage")
    ax.grid(alpha=.25)
    ax.legend(fontsize=7, ncol=2)
    fig.savefig(output / "historical_matched_slew_offset_summary.png", dpi=190)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    fits = attach_hv(load_fit_samples())
    channels = long_form(fits)
    pairs = match_pairs(channels)
    summary = summarize_pairs(pairs)
    fits.to_csv(args.output / "historical_slew_fit_samples_with_hv.csv", index=False)
    channels.to_csv(args.output / "historical_slew_fit_channels_with_hv.csv", index=False)
    summary.to_csv(args.output / "historical_matched_slew_summary.csv", index=False)
    pairs.to_csv(args.output / "historical_matched_slew_pairs.csv", index=False)
    plot_results(pairs, summary, args.output)
    print(f"Fit samples with HV <= {MAX_HV_AGE_MIN:g} min old: {len(fits)}")
    print(f"Channel fit observations: {len(channels)}; matched disjoint comparisons: {len(pairs)}")
    if len(pairs):
        corr_pairs = pairs.loc[~((pairs.plane == 1) & (pairs.strip == 1))]
        print(corr_pairs.groupby("comparison_cohort").agg(
            matched_pairs=("plane", "size"),
            median_abs_slope_change=("abs_delta_slope", "median"),
            p90_abs_slope_change=("abs_delta_slope", lambda x: x.quantile(.9)),
            median_relative_slope_change_pct=("relative_abs_delta_slope_pct", "median"),
            p90_relative_slope_change_pct=("relative_abs_delta_slope_pct", lambda x: x.quantile(.9)),
            median_abs_tsum_change=("abs_delta_tsum_ns", "median"),
            delta_rho=("delta_slope_later_minus_earlier", lambda y: (
                spearmanr(
                    corr_pairs.loc[y.index, "delta_tsum_later_minus_earlier_ns"], y
                ).statistic if y.size > 5 and y.nunique() > 1
                and corr_pairs.loc[y.index, "delta_tsum_later_minus_earlier_ns"].nunique() > 1
                else np.nan
            )),
        ).round(4).to_string())
        print("\nPer-plane/strip matched stability summary:")
        print(summary.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    else:
        print("No samples passed the strict same-code/config and HV/charge/domain matching cuts.")
    print(f"Wrote historical matched-fit products under {args.output}")


if __name__ == "__main__":
    main()
