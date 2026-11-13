#!/usr/bin/env python3
"""Compare per-plane Task-3 efficiencies with pooled charge-spectrum widths."""

from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import pearsonr
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_calibration import (
    TotChargeCalibration,
    default_tot_charge_calibration_path,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_order_comparison import (
    calibration_order_arrays,
)


STATION = "MINGO01"
BASE = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS" / STATION / "STAGE_1/EVENT_DATA/STEP_1/TASK_3"
SPECIFIC = BASE / "METADATA/task_3_metadata_specific.csv"
TRIGGERS = BASE / "METADATA/task_3_metadata_trigger_type.csv"
CALIBRATED = BASE / "INPUT_FILES/COMPLETED_DIRECTORY"
OUT = Path(__file__).resolve().parent
PLANES = (1, 2, 3, 4)
CLUSTER_SIZES = (1, 2, 3, 4)
TIME_BIN = "12h"
HISTOGRAM_EDGES = np.linspace(0.0, 4000.0, 201)
MIN_SPECTRUM_ENTRIES = 1000
BOOTSTRAPS = 200
FILE_BOOTSTRAPS = 100
RNG = np.random.default_rng(39104)
MISSING_TT = {1: "234", 2: "134", 3: "124", 4: "123"}


def acquisition_time(name: str) -> datetime | None:
    match = re.search(r"mi\d{2}(\d{11})$", name)
    if not match:
        return None
    stamp = match.group(1)
    try:
        return datetime(2000 + int(stamp[:2]), 1, 1) + timedelta(
            days=int(stamp[2:5]) - 1, hours=int(stamp[5:7]),
            minutes=int(stamp[7:9]), seconds=int(stamp[9:11]),
        )
    except ValueError:
        return None


def fwhm_from_histogram(counts: np.ndarray) -> float:
    centers = (HISTOGRAM_EDGES[:-1] + HISTOGRAM_EDGES[1:]) / 2
    peak = int(np.argmax(counts))
    if counts[peak] <= 0:
        return np.nan
    half = counts[peak] / 2
    left = peak
    while left > 0 and counts[left] >= half:
        left -= 1
    right = peak
    while right < len(counts) - 1 and counts[right] >= half:
        right += 1
    if left == peak or right == peak:
        return np.nan

    def crossing(i0: int, i1: int) -> float:
        y0, y1 = float(counts[i0]), float(counts[i1])
        if y0 == y1:
            return float(centers[i0])
        fraction = (half - y0) / (y1 - y0)
        return float(centers[i0] + fraction * (centers[i1] - centers[i0]))

    return crossing(right - 1, right) - crossing(left, left + 1)


def fwhm_and_error(counts: np.ndarray, bootstrap_count: int = BOOTSTRAPS) -> tuple[float, float]:
    width = fwhm_from_histogram(counts)
    entries = int(np.sum(counts))
    if not np.isfinite(width) or entries < MIN_SPECTRUM_ENTRIES:
        return np.nan, np.nan
    probabilities = counts / entries
    samples = RNG.multinomial(entries, probabilities, size=bootstrap_count)
    widths = np.asarray([fwhm_from_histogram(sample) for sample in samples], dtype=float)
    widths = widths[np.isfinite(widths)]
    error = float(np.std(widths, ddof=1)) if widths.size > bootstrap_count // 2 else np.nan
    return width, error


def main() -> None:
    specific = pd.read_csv(SPECIFIC, low_memory=False)
    triggers = pd.read_csv(TRIGGERS, low_memory=False)
    specific = specific.sort_values("execution_timestamp").drop_duplicates("filename_base", keep="last")
    triggers = triggers.sort_values("execution_timestamp").drop_duplicates("filename_base", keep="last")
    data = specific.merge(triggers, on="filename_base", how="inner", suffixes=("", "_trigger"))
    calibration = TotChargeCalibration.from_csv(default_tot_charge_calibration_path(ROOT))

    records: list[dict[str, object]] = []
    spectra: dict[tuple[pd.Timestamp, int, int], np.ndarray] = {}
    spectrum_entries: dict[tuple[pd.Timestamp, int, int], int] = {}
    for _, row in data.iterrows():
        name = str(row["filename_base"])
        dt = acquisition_time(name)
        if dt is None:
            continue
        denominator_seconds = pd.to_numeric(
            pd.Series([row.get("count_rate_denominator_seconds")]), errors="coerce"
        ).iloc[0]
        rec: dict[str, object] = {"filename_base": name, "acquisition_datetime": dt}
        for plane in PLANES:
            for size in CLUSTER_SIZES:
                width_col = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
                entries_col = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}_entries"
                rec[f"metadata_{width_col}"] = pd.to_numeric(pd.Series([row.get(width_col)]), errors="coerce").iloc[0]
                rec[f"metadata_{entries_col}"] = pd.to_numeric(pd.Series([row.get(entries_col)]), errors="coerce").iloc[0]
                rec[f"file_{width_col}"] = rec[f"metadata_{width_col}"]
                rec[f"file_{width_col}_error"] = np.nan
                rec[f"file_charge_plane_fc_entries_cluster_{size}_plane_{plane}"] = rec[f"metadata_{entries_col}"]
                rec[f"file_{width_col}_source"] = "task3_metadata" if np.isfinite(rec[f"metadata_{width_col}"]) else "unavailable"
        for plane, missing_tt in MISSING_TT.items():
            n4_rate = pd.to_numeric(pd.Series([row.get("tt_task3_list_1234_rate_hz")]), errors="coerce").iloc[0]
            n3_rate = pd.to_numeric(pd.Series([row.get(f"tt_task3_list_{missing_tt}_rate_hz")]), errors="coerce").iloc[0]
            n4 = n4_rate * denominator_seconds if np.isfinite(n4_rate) and np.isfinite(denominator_seconds) else np.nan
            n3 = n3_rate * denominator_seconds if np.isfinite(n3_rate) and np.isfinite(denominator_seconds) else np.nan
            rec[f"tt1234_count_plane_{plane}"] = n4
            rec[f"tt{missing_tt}_count_plane_{plane}"] = n3
            rec[f"efficiency_plane_{plane}"] = 1 - n3 / n4 if n4 > 0 and np.isfinite(n3) else np.nan
            rec[f"efficiency_error_plane_{plane}"] = np.sqrt(n3 / n4**2 + n3**2 / n4**3) if n4 > 0 and n3 >= 0 else np.nan
        bucket = pd.Timestamp(dt).floor(TIME_BIN)
        rec["time_bin"] = bucket
        file_path = CALIBRATED / f"calibrated_{name}.parquet"
        has_cached = any(
            np.isfinite(rec[f"metadata_charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"])
            for plane in PLANES for size in CLUSTER_SIZES
        )
        rec["charge_spectrum_source"] = (
            "calibrated_input_manual" if file_path.is_file()
            else ("task3_metadata_fwhm" if has_cached else "unavailable")
        )
        records.append(rec)
        if not file_path.is_file():
            continue

        parquet = pq.ParquetFile(file_path)
        schema = set(parquet.schema.names)
        candidates = [
            *(f"p{p}_s{s}_qsum_cal" for p in PLANES for s in range(1, 5)),
            *(f"p{p}_s{s}_qsum" for p in PLANES for s in range(1, 5)),
            *(f"active_strips_P{p}" for p in PLANES),
            *(f"p{p}_s{s}_qsum_fc" for p in PLANES for s in range(1, 5)),
            *(f"p{p}_qsum_fc" for p in PLANES),
        ]
        frame = parquet.read(columns=[column for column in candidates if column in schema], use_threads=False).to_pandas()
        file_spectra = calibration_order_arrays(frame, calibration)
        for plane, plane_spectrum in file_spectra.items():
            charge = np.asarray(plane_spectrum["calibrate_then_sum_fc"], dtype=float)
            multiplicity = np.asarray(plane_spectrum["cluster_size"], dtype=int)
            valid = np.isfinite(charge) & (charge > 0) & (charge <= HISTOGRAM_EDGES[-1])
            for size in CLUSTER_SIZES:
                selected = charge[valid & (multiplicity == size)]
                hist, _ = np.histogram(selected, bins=HISTOGRAM_EDGES)
                key = (bucket, plane, size)
                spectra[key] = spectra.get(key, np.zeros(200, dtype=np.int64)) + hist
                spectrum_entries[key] = spectrum_entries.get(key, 0) + int(selected.size)
                width_col = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
                file_entries_col = f"file_charge_plane_fc_entries_cluster_{size}_plane_{plane}"
                width, width_error = fwhm_from_histogram(hist), np.nan
                if selected.size >= MIN_SPECTRUM_ENTRIES and np.isfinite(width):
                    _, width_error = fwhm_and_error(hist, bootstrap_count=FILE_BOOTSTRAPS)
                if np.isfinite(width):
                    rec[f"file_{width_col}"] = width
                    rec[f"file_{width_col}_error"] = width_error
                    rec[file_entries_col] = int(selected.size)
                    rec[f"file_{width_col}_source"] = "calibrated_input_manual_preselection"

    per_file = pd.DataFrame(records).sort_values("acquisition_datetime")
    if per_file.empty:
        raise SystemExit("No Task-3 metadata rows had valid acquisition timestamps.")
    per_file.to_csv(OUT / "efficiency_charge_fwhm_records.csv", index=False)
    file_level: list[dict[str, object]] = []
    for _, row in per_file.iterrows():
        for plane in PLANES:
            for size in CLUSTER_SIZES:
                width_col = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
                file_level.append({
                    "filename_base": row.filename_base,
                    "acquisition_datetime": row.acquisition_datetime,
                    "time_bin": row.time_bin,
                    "plane": plane,
                    "cluster_size": size,
                    "efficiency": row.get(f"efficiency_plane_{plane}", np.nan),
                    "efficiency_error": row.get(f"efficiency_error_plane_{plane}", np.nan),
                    "efficiency_denominator_count": row.get(f"tt1234_count_plane_{plane}", np.nan),
                    "fwhm_fc": row.get(f"file_{width_col}", np.nan),
                    "fwhm_error_fc": row.get(f"file_{width_col}_error", np.nan),
                    "spectrum_entries": row.get(f"file_charge_plane_fc_entries_cluster_{size}_plane_{plane}", np.nan),
                    "width_source": row.get(f"file_{width_col}_source", "unavailable"),
                })
    file_level_df = pd.DataFrame(file_level)
    file_level_df.to_csv(OUT / "efficiency_fwhm_file_level_long.csv", index=False)

    # Pool rates/counts and histograms over the same 12-hour bins, so each
    # efficiency-width point refers to the same acquisition period.
    aggregate: list[dict[str, object]] = []
    for bucket, group in per_file.groupby("time_bin", sort=True):
        out: dict[str, object] = {"time_bin": bucket, "files": len(group),
                                  "files_with_spectra": int(group.charge_spectrum_source.ne("unavailable").sum()),
                                  "files_with_raw_spectra": int(group.charge_spectrum_source.eq("calibrated_input_manual").sum())}
        for plane, missing_tt in MISSING_TT.items():
            n4 = float(group[f"tt1234_count_plane_{plane}"].sum(min_count=1))
            n3 = float(group[f"tt{missing_tt}_count_plane_{plane}"].sum(min_count=1))
            efficiency = 1 - n3 / n4 if n4 > 0 and np.isfinite(n3) else np.nan
            error = np.sqrt(n3 / n4**2 + n3**2 / n4**3) if n4 > 0 and n3 >= 0 else np.nan
            out[f"efficiency_plane_{plane}"] = efficiency
            out[f"efficiency_error_plane_{plane}"] = error
            out[f"tt1234_count_plane_{plane}"] = n4
            out[f"tt{missing_tt}_count_plane_{plane}"] = n3
            for size in CLUSTER_SIZES:
                key = (bucket, plane, size)
                hist = spectra.get(key, np.zeros(200, dtype=np.int64))
                entries = spectrum_entries.get(key, 0)
                width, width_error = fwhm_and_error(hist)
                source = "pooled_histogram"
                if not np.isfinite(width):
                    width_col = f"metadata_charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
                    entries_col = f"metadata_charge_plane_fc_fwhm_cluster_{size}_plane_{plane}_entries"
                    cached = group[[width_col, entries_col]].apply(pd.to_numeric, errors="coerce").dropna()
                    cached = cached.loc[(cached[width_col] > 0) & (cached[entries_col] > 0)]
                    if not cached.empty:
                        weights = cached[entries_col].to_numpy(dtype=float)
                        widths = cached[width_col].to_numpy(dtype=float)
                        width = float(np.average(widths, weights=weights))
                        effective_n = weights.sum() ** 2 / np.sum(weights**2)
                        variance = np.average((widths - width) ** 2, weights=weights)
                        width_error = float(np.sqrt(variance / max(effective_n, 1.0)))
                        entries = int(weights.sum())
                        source = "metadata_entry_weighted_mean"
                out[f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"] = width
                out[f"charge_plane_fc_fwhm_error_cluster_{size}_plane_{plane}"] = width_error
                out[f"charge_plane_fc_entries_cluster_{size}_plane_{plane}"] = entries
                out[f"charge_plane_fc_fwhm_source_cluster_{size}_plane_{plane}"] = source if np.isfinite(width) else "unavailable"
        aggregate.append(out)
    binned = pd.DataFrame(aggregate).sort_values("time_bin")
    binned.to_csv(OUT / "efficiency_charge_fwhm_12h_bins.csv", index=False)

    # Each plane's efficiency is paired with that same plane's four width series.
    fig, axes = plt.subplots(4, 1, figsize=(15, 13), sharex=True, squeeze=False)
    for plane, ax in zip(PLANES, axes[:, 0]):
        times = pd.to_datetime(binned.time_bin)
        eff = 100 * binned[f"efficiency_plane_{plane}"]
        eff_err = 100 * binned[f"efficiency_error_plane_{plane}"]
        ax.errorbar(times, eff, yerr=eff_err, fmt="o-", ms=3, lw=.8, color="black", label=f"P{plane} efficiency")
        wax = ax.twinx()
        for size in CLUSTER_SIZES:
            col = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
            err_col = f"charge_plane_fc_fwhm_error_cluster_{size}_plane_{plane}"
            wax.errorbar(times, binned[col], yerr=binned[err_col], fmt=".-", ms=3, lw=.7, capsize=1,
                         label=f"size {size} ({int(binned[f'charge_plane_fc_entries_cluster_{size}_plane_{plane}'].sum()):,} entries")
        ax.set_ylabel(f"P{plane} eff. [%]")
        wax.set_ylabel("Qsum FWHM")
        ax.grid(alpha=.22)
        lines, labels = ax.get_legend_handles_labels()
        lines2, labels2 = wax.get_legend_handles_labels()
        ax.legend(lines + lines2, labels + labels2, loc="best", fontsize=7, ncol=3)
        ax.set_title(f"Plane {plane}: efficiency 1 − TT{MISSING_TT[plane]}/TT1234 and pooled charge widths")
    axes[-1, 0].xaxis.set_major_formatter(mdates.DateFormatter("%b %d %H:%M"))
    fig.suptitle(f"{STATION}: 12-hour pooled Task-3 efficiency and charge spectra", y=.995)
    fig.tight_layout()
    fig.savefig(OUT / "efficiency_and_fwhm_time_series.png", dpi=180)
    plt.close(fig)

    correlations = []
    fig, axes = plt.subplots(4, 4, figsize=(16, 13), squeeze=False, sharex=True, sharey=True)
    all_point_x: list[np.ndarray] = []
    all_point_y: list[np.ndarray] = []
    for plane in PLANES:
        ycol = f"efficiency_plane_{plane}"
        for size in CLUSTER_SIZES:
            xcol = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
            entries_col = f"charge_plane_fc_entries_cluster_{size}_plane_{plane}"
            valid = binned[[xcol, ycol, entries_col]].dropna()
            valid = valid.loc[valid[entries_col] >= MIN_SPECTRUM_ENTRIES]
            ax = axes[plane - 1, size - 1]
            all_point_x.append(valid[xcol].to_numpy(dtype=float))
            all_point_y.append((100 * valid[ycol]).to_numpy(dtype=float))
            ax.errorbar(valid[xcol], 100 * valid[ycol], xerr=binned.loc[valid.index, f"charge_plane_fc_fwhm_error_cluster_{size}_plane_{plane}"],
                        fmt="o", ms=4, alpha=.75, capsize=2)
            if len(valid) >= 3:
                corr_result = pearsonr(valid[xcol], valid[ycol])
                corr = float(corr_result.statistic)
                corr_p = float(corr_result.pvalue)
                ci = corr_result.confidence_interval(confidence_level=0.95)
                corr_low, corr_high = float(ci.low), float(ci.high)
            else:
                corr = corr_p = corr_low = corr_high = np.nan
            correlations.append({"plane": plane, "cluster_size": size, "time_bins": len(valid), "pearson_r": corr,
                                 "pearson_p_value": corr_p, "pearson_r_95ci_low": corr_low, "pearson_r_95ci_high": corr_high,
                                 "minimum_spectrum_entries": int(valid[entries_col].min()) if len(valid) else 0})
            ax.set(title=f"P{plane}, size {size} · bins={len(valid)}, r={corr:.2f}" if np.isfinite(corr) else f"P{plane}, size {size} · bins={len(valid)}",
                   xlabel="Pooled charge FWHM [fC]", ylabel=f"P{plane} efficiency [%]")
            ax.grid(alpha=.2)
    point_x = np.concatenate([values for values in all_point_x if values.size])
    point_y = np.concatenate([values for values in all_point_y if values.size])
    x_pad = max(float(np.ptp(point_x)) * 0.04, 1.0)
    y_pad = max(float(np.ptp(point_y)) * 0.04, 0.1)
    for ax in axes.ravel():
        ax.set_xlim(float(np.min(point_x)) - x_pad, float(np.max(point_x)) + x_pad)
        ax.set_ylim(float(np.min(point_y)) - y_pad, float(np.max(point_y)) + y_pad)
    fig.suptitle("Per-plane efficiency versus same-plane pooled charge width (12-hour bins)")
    fig.tight_layout()
    fig.savefig(OUT / "efficiency_vs_fwhm_12h_binned.png", dpi=180)
    plt.close(fig)
    corr = pd.DataFrame(correlations)
    corr.to_csv(OUT / "efficiency_fwhm_correlations.csv", index=False)
    print(f"Metadata rows: {len(per_file)}; bins: {len(binned)}; bins with charge spectra: {int((binned.files_with_spectra > 0).sum())}")
    print(corr.to_string(index=False))


if __name__ == "__main__":
    main()
