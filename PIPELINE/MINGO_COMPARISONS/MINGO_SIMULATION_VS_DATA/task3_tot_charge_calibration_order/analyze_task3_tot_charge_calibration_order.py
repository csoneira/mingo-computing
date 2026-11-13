#!/usr/bin/env python3
"""Compare Task-3 charge spectra for the two ToT calibration orders."""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml


REPOSITORY_ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "CONTEXTUAL" / "CONFIG" / "config_paths.yaml").is_file()
        and (parent / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_SCRIPTS").is_dir()
    ),
    None,
)
if REPOSITORY_ROOT is None:
    raise RuntimeError(f"Could not locate repository root from {__file__}")
sys.path.insert(0, str(REPOSITORY_ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import (  # noqa: E402
    load_repo_paths,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_calibration import (  # noqa: E402
    TotChargeCalibration,
    default_tot_charge_calibration_path,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_order_comparison import (  # noqa: E402
    add_task3_charge_fc_columns,
    calibration_order_arrays,
    plot_calibration_order_comparison,
    plot_calibration_order_scatter,
    plot_calibrated_strip_charge_histograms,
    plot_calibrated_strip_charge_by_cluster_size,
    plot_plane_charge_by_cluster_size,
    plot_tot_charge_calibration_curve,
)
try:
    from .task2_prefilter_plots import (  # type: ignore[import-not-found] # noqa: E402
        plot_cluster_asymmetry_maps,
        plot_prefilter_asymmetry_maps,
        plot_prefilter_strip_charge_by_cluster_size,
        plot_prefilter_strip_charge_rate,
        plot_tdif_asymmetry_maps,
        plot_quality_cluster_charge_spectra,
        plot_true_cluster_rate_summary,
        plot_tsum_reference_and_strip_asymmetry,
        plot_tsum_vs_tdif_pair_differences,
        plot_cluster2_tsum_filter_stages,
    )
except ImportError:
    from task2_prefilter_plots import (  # noqa: E402
        plot_cluster_asymmetry_maps,
        plot_prefilter_asymmetry_maps,
        plot_prefilter_strip_charge_by_cluster_size,
        plot_prefilter_strip_charge_rate,
        plot_tdif_asymmetry_maps,
        plot_quality_cluster_charge_spectra,
        plot_true_cluster_rate_summary,
        plot_tsum_reference_and_strip_asymmetry,
        plot_tsum_vs_tdif_pair_differences,
        plot_cluster2_tsum_filter_stages,
    )


STUDY_ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = STUDY_ROOT / "config.yaml"


def _load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}
    if not isinstance(config, dict):
        raise ValueError(f"Study config must be a YAML mapping: {path}")
    return config


def _task2_tdif_abs_limit_ns(master_config_root: Path) -> float:
    config_path = (
        master_config_root
        / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_2"
        / "config_calibration_subsample_task_2.yaml"
    )
    config = _load_config(config_path)
    value = config["calibration_flow"]["t_dif"]["post_application_filter"]["tdif_abs_max"]
    limit = abs(float(value))
    if not np.isfinite(limit) or limit <= 0:
        raise ValueError(f"Invalid Task-2 calibrated TDIF limit in {config_path}: {value}")
    return limit


def _task5_successful_basenames(station_root: Path) -> set[str]:
    task5_root = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_5"
    completed_dir = task5_root / "INPUT_FILES" / "COMPLETED_DIRECTORY"
    completed_inputs = {
        path.stem.removeprefix("fitted_")
        for path in completed_dir.glob("fitted_*.parquet")
    }
    status_path = task5_root / "METADATA" / "task_5_metadata_status.csv"
    if not status_path.is_file():
        return set()
    status = pd.read_csv(
        status_path,
        usecols=lambda column: column in {"filename_base", "completion_fraction"},
    )
    if not {"filename_base", "completion_fraction"}.issubset(status.columns):
        return set()
    status["completion_fraction"] = pd.to_numeric(
        status["completion_fraction"], errors="coerce"
    )
    completed_status = set(
        status.loc[status["completion_fraction"] >= 1.0, "filename_base"].astype(str)
    )
    return completed_inputs & completed_status


def _task3_products(station_root: Path, successful_basenames: set[str]) -> list[Path]:
    step_root = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1"
    product_dirs = (
        step_root / "TASK_3" / "OUTPUT_FILES",
        step_root / "TASK_4" / "INPUT_FILES" / "COMPLETED_DIRECTORY",
    )
    by_basename: dict[str, Path] = {}
    for directory in product_dirs:
        if not directory.is_dir():
            continue
        for path in directory.glob("listed_*.parquet"):
            basename = path.stem.removeprefix("listed_")
            if basename in successful_basenames:
                by_basename.setdefault(basename, path)
    return [by_basename[key] for key in sorted(by_basename)]


def _columns_to_read(path: Path) -> list[str]:
    available = set(pq.ParquetFile(path).schema.names)
    requested = ["tt_task0_acq"]
    for plane in range(1, 5):
        requested.append(f"active_strips_P{plane}")
        for strip in range(1, 5):
            requested.extend(
                (
                    f"p{plane}_s{strip}_qsum_cal",
                    f"p{plane}_s{strip}_qsum",
                    f"p{plane}_s{strip}_qsum_fc",
                )
            )
        requested.append(f"p{plane}_qsum_fc")
    return [column for column in requested if column in available]


COINCIDENCE_TRIGGER_PAIRS = ({1, 2}, {1, 3}, {2, 3}, {3, 4})


def _coincidence_tt(value: object) -> str | None:
    """Normalize original acquisition TT and reject non-coincidence groups."""
    if pd.isna(value):
        return None
    try:
        code = str(int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return None
    if not code or code == "0" or any(digit not in "1234" for digit in code):
        return None
    planes = set(code)
    if len(planes) < 2:
        return None
    if not any({str(plane) for plane in pair}.issubset(planes) for pair in COINCIDENCE_TRIGGER_PAIRS):
        return None
    return code


def _task2_prefilter_paths(station_root: Path) -> tuple[Path, Path, Path]:
    task2_root = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_2"
    return (
        task2_root / "INPUT_FILES" / "COMPLETED_DIRECTORY",
        task2_root / "METADATA" / "task_2_metadata_calibration.csv",
        task2_root / "METADATA" / "task_2_metadata_rate_histogram.csv",
    )


def _task2_metadata_row(path: Path, basename: str, columns: set[str]) -> pd.Series:
    if not path.is_file():
        raise FileNotFoundError(f"Required Task-2 metadata file is missing: {path}")
    table = pd.read_csv(path, usecols=lambda column: column in columns, low_memory=False)
    if "filename_base" not in table:
        raise ValueError(f"Task-2 metadata has no filename_base column: {path}")
    rows = table.loc[table["filename_base"].astype(str).eq(basename)]
    if rows.empty:
        raise KeyError(f"No Task-2 metadata row for {basename} in {path}")
    if "execution_timestamp" in rows:
        rows = rows.sort_values("execution_timestamp", kind="stable")
    return rows.iloc[-1]


def _task2_prefilter_sample(
    station_root: Path,
    basename: str,
    calibration: TotChargeCalibration,
):
    """Read Task-1-cleaned input and derive offset-corrected, pre-filter qsum."""
    import pyarrow.parquet as _pq

    completed_dir, calibration_csv, rate_csv = _task2_prefilter_paths(station_root)
    source = completed_dir / f"cleaned_{basename}.parquet"
    if not source.is_file():
        raise FileNotFoundError(f"Task-2 completed input required for prefilter study: {source}")

    calibration_columns = {"filename_base", "execution_timestamp"}
    rate_columns = {"filename_base", "execution_timestamp", "count_rate_denominator_seconds"}
    for plane in range(1, 5):
        for strip in range(1, 5):
            for side in ("front", "back"):
                calibration_columns.add(f"P{plane}_s{strip}_Q_offset_applied_{side}")
                calibration_columns.add(
                    f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}"
                )
                calibration_columns.add(f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}")
            calibration_columns.add(f"P{plane}_s{strip}_T_dif")
            calibration_columns.add(f"P{plane}_s{strip}_T_sum")
    calibration_row = _task2_metadata_row(calibration_csv, basename, calibration_columns)
    rate_row = _task2_metadata_row(rate_csv, basename, rate_columns)
    exposure = pd.to_numeric(
        pd.Series([rate_row.get("count_rate_denominator_seconds")]), errors="coerce"
    ).iloc[0]
    if not np.isfinite(exposure) or exposure <= 0:
        raise ValueError(f"Invalid Task-2 active exposure for {basename}: {exposure}")

    available = set(_pq.ParquetFile(source).schema.names)
    source_columns = ["event_id", "tt_task0_acq"]
    for plane in range(1, 5):
        for strip in range(1, 5):
            source_columns.extend((
                f"p{plane}_s{strip}_ef_q", f"p{plane}_s{strip}_eb_q",
                f"p{plane}_s{strip}_ef_t", f"p{plane}_s{strip}_eb_t",
            ))
    missing = [column for column in source_columns if column not in available]
    if missing:
        raise ValueError(f"Task-2 cleaned input {source.name} lacks columns: {', '.join(missing)}")
    frame = pd.read_parquet(source, columns=source_columns)
    coincidence = frame["tt_task0_acq"].map(_coincidence_tt).notna().to_numpy()
    frame = frame.loc[coincidence]

    raw_ns: dict[tuple[int, int], np.ndarray] = {}
    calibrated_ns: dict[tuple[int, int], np.ndarray] = {}
    tdif_ns: dict[tuple[int, int], np.ndarray] = {}
    tsum_ns: dict[tuple[int, int], np.ndarray] = {}
    charge_active: dict[tuple[int, int], np.ndarray] = {}
    thresholds_ns: dict[tuple[int, int], float] = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            key = (plane, strip)
            front = pd.to_numeric(frame[f"p{plane}_s{strip}_ef_q"], errors="coerce").fillna(0).to_numpy(float)
            back = pd.to_numeric(frame[f"p{plane}_s{strip}_eb_q"], errors="coerce").fillna(0).to_numpy(float)
            raw = (front + back) / 2.0
            # Exclude gross transfer-corruption sentinels from this diagnostic's
            # hit definition; ordinary finite charge values retain their meaning.
            valid_charge = np.isfinite(front) & np.isfinite(back) & (np.abs(front) < 1e9) & (np.abs(back) < 1e9)
            charge_active[key] = valid_charge & ((front != 0) | (back != 0))
            front_offset = pd.to_numeric(
                pd.Series([calibration_row.get(f"P{plane}_s{strip}_Q_offset_applied_front")]),
                errors="coerce",
            ).iloc[0]
            back_offset = pd.to_numeric(
                pd.Series([calibration_row.get(f"P{plane}_s{strip}_Q_offset_applied_back")]),
                errors="coerce",
            ).iloc[0]
            if np.isfinite(front_offset) and np.isfinite(back_offset):
                calibrated = raw.copy()
                calibrated[raw != 0] -= (front_offset + back_offset) / 2.0
            else:
                calibrated = np.full_like(raw, np.nan)

            side_widths = []
            for side in ("front", "back"):
                width = pd.to_numeric(
                    pd.Series([calibration_row.get(
                        f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}"
                    )]), errors="coerce",
                ).iloc[0]
                if not np.isfinite(width) or width <= 0:
                    width = pd.to_numeric(
                        pd.Series([calibration_row.get(
                            f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}"
                        )]), errors="coerce",
                    ).iloc[0]
                if np.isfinite(width) and width > 0:
                    side_widths.append(float(width))
            thresholds_ns[key] = float(np.mean(side_widths) / 2.0) if side_widths else np.nan
            raw_ns[key] = raw
            calibrated_ns[key] = calibrated
            front_t = pd.to_numeric(
                frame[f"p{plane}_s{strip}_ef_t"], errors="coerce"
            ).to_numpy(float)
            back_t = pd.to_numeric(
                frame[f"p{plane}_s{strip}_eb_t"], errors="coerce"
            ).to_numpy(float)
            tdif_offset = pd.to_numeric(
                pd.Series([calibration_row.get(f"P{plane}_s{strip}_T_dif")]),
                errors="coerce",
            ).iloc[0]
            # Zero is the no-hit sentinel in the endpoint timing columns.
            tdif = (back_t - front_t) / 2.0 - tdif_offset
            valid_timing = (
                np.isfinite(front_t) & np.isfinite(back_t)
                & (front_t != 0) & (back_t != 0)
                & (np.abs(front_t) < 1e9) & (np.abs(back_t) < 1e9)
            )
            tdif[~valid_timing] = np.nan
            tdif_ns[key] = tdif
            front_t = pd.to_numeric(frame[f"p{plane}_s{strip}_ef_t"], errors="coerce").to_numpy(float)
            back_t = pd.to_numeric(frame[f"p{plane}_s{strip}_eb_t"], errors="coerce").to_numpy(float)
            tsum_offset = pd.to_numeric(
                pd.Series([calibration_row.get(f"P{plane}_s{strip}_T_sum")]), errors="coerce"
            ).iloc[0]
            tsum = (front_t + back_t) / 2.0 + tsum_offset if np.isfinite(tsum_offset) else np.full_like(front_t, np.nan)
            tsum[~valid_timing] = np.nan
            tsum_ns[key] = tsum

    return {
        "source": source,
        "exposure_seconds": float(exposure),
        "coincidence_events": len(frame),
        "event_id": frame["event_id"].to_numpy(),
        "tt_task0_acq": frame["tt_task0_acq"].to_numpy(),
        "calibrated_ns": calibrated_ns,
        "tdif_ns": tdif_ns,
        "tsum_ns": tsum_ns,
        "charge_active": charge_active,
        "thresholds_ns": thresholds_ns,
        "thresholds_fc": {
            key: float(np.asarray(calibration.width_ns_to_charge_fc(value)))
            if np.isfinite(value) else np.nan
            for key, value in thresholds_ns.items()
        },
        "converter": calibration,
    }


def _normalize_trigger_label(value: object) -> str | None:
    if pd.isna(value):
        return None
    try:
        digits = str(int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return None
    if digits == "0" or not digits or any(digit not in "1234" for digit in digits):
        return None
    if len(set(digits)) != len(digits):
        return None
    return "".join(sorted(digits))


def _quality_cluster_sizes_and_charge(
    charge_fc: np.ndarray,
    tdif_ns: np.ndarray,
    tsum_ns: np.ndarray,
    thresholds_fc: np.ndarray,
    *,
    tdif_limit_ns: float,
    minimum_adjacent_charge_ratio: float,
    require_contiguous: bool,
    tsum_average_below_ns: float,
    tsum_absolute_asymmetry_below: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Classify plane rows after per-strip timing, x90, Tsum, and smile checks.

    A weak adjacent strip below the configured charge-ratio fraction of its
    neighbour is treated as cross-talk and its topology bit is cleared. A pair
    with early, nearly equal Tsum is also reported and its weaker strip is
    cleared. Any resulting non-contiguous pattern is assigned size zero for
    this cluster study. The returned charge is summed only over retained bits.
    """
    charge_fc = np.asarray(charge_fc, dtype=float)
    tdif_ns = np.asarray(tdif_ns, dtype=float)
    thresholds_fc = np.asarray(thresholds_fc, dtype=float)
    tsum_ns = np.asarray(tsum_ns, dtype=float)
    if (charge_fc.ndim != 2 or charge_fc.shape[1] != 4
            or tdif_ns.shape != charge_fc.shape or tsum_ns.shape != charge_fc.shape):
        raise ValueError("charge_fc, tdif_ns, and tsum_ns must have shape (events, 4)")
    if thresholds_fc.shape != (4,):
        raise ValueError("thresholds_fc must have one x90 threshold per strip")

    accepted = (
        np.isfinite(charge_fc)
        & np.isfinite(tdif_ns)
        & np.isfinite(thresholds_fc)[None, :]
        & (charge_fc > thresholds_fc[None, :])
        & (charge_fc > 0)
        & (np.abs(tdif_ns) <= tdif_limit_ns)
    )

    # Similar, early Tsum on adjacent active strips is treated as a cross-talk
    # warning. Clear only the lower-charge strip and retain the other hit.
    tsum_remove = np.zeros_like(accepted)
    tsum_flagged_event = np.zeros(len(accepted), dtype=bool)
    for left in range(3):
        right = left + 1
        left_tsum, right_tsum = tsum_ns[:, left], tsum_ns[:, right]
        tsum_sum = left_tsum + right_tsum
        tsum_average = tsum_sum / 2.0
        tsum_asymmetry = np.full(len(charge_fc), np.nan, dtype=float)
        valid_pair = (
            accepted[:, left] & accepted[:, right]
            & np.isfinite(left_tsum) & np.isfinite(right_tsum)
            & np.isfinite(tsum_sum) & (np.abs(tsum_sum) > 1e-12)
        )
        np.divide(
            2.0 * (left_tsum - right_tsum), tsum_sum,
            out=tsum_asymmetry, where=valid_pair,
        )
        flagged = (
            valid_pair
            & (tsum_average < tsum_average_below_ns)
            & (np.abs(tsum_asymmetry) < tsum_absolute_asymmetry_below)
        )
        weaker_left = charge_fc[:, left] <= charge_fc[:, right]
        tsum_remove[:, left] |= flagged & weaker_left
        tsum_remove[:, right] |= flagged & ~weaker_left
        tsum_flagged_event |= flagged
    accepted &= ~tsum_remove

    # A charge pair must have finite positive total charge and a minimum
    # weaker/stronger ratio. In smile coordinates this is an absolute
    # asymmetry limit derived from the configured ratio, not a second tuned cut.
    remove = np.zeros_like(accepted)
    for left in range(3):
        right = left + 1
        pair_total = charge_fc[:, left] + charge_fc[:, right]
        pair_valid = (
            accepted[:, left]
            & accepted[:, right]
            & np.isfinite(pair_total)
            & (pair_total > 0)
        )
        smile = np.full(len(charge_fc), np.nan, dtype=float)
        np.divide(
            2.0 * (charge_fc[:, left] - charge_fc[:, right]),
            pair_total,
            out=smile,
            where=pair_valid,
        )
        ratio = np.full(len(charge_fc), np.nan, dtype=float)
        np.divide(
            np.minimum(charge_fc[:, left], charge_fc[:, right]),
            np.maximum(charge_fc[:, left], charge_fc[:, right]),
            out=ratio,
            where=pair_valid,
        )
        cross_talk_like = pair_valid & (
            ~np.isfinite(smile) | ~np.isfinite(ratio) | (ratio < minimum_adjacent_charge_ratio)
        )
        left_is_weaker = charge_fc[:, left] <= charge_fc[:, right]
        remove[:, left] |= cross_talk_like & left_is_weaker
        remove[:, right] |= cross_talk_like & ~left_is_weaker
    accepted &= ~remove

    sizes = accepted.sum(axis=1).astype(int)
    if require_contiguous:
        for row in np.flatnonzero(sizes > 1):
            active = np.flatnonzero(accepted[row])
            if active[-1] - active[0] + 1 != len(active):
                sizes[row] = 0
    plane_charge = np.where(accepted, charge_fc, 0.0).sum(axis=1)
    invalid_total = ~np.isfinite(plane_charge) | (plane_charge <= 0)
    sizes[invalid_total] = 0
    plane_charge[invalid_total | (sizes == 0)] = np.nan
    return sizes, plane_charge, tsum_flagged_event


def _quality_cluster_charge_by_tt(
    charge_fc: np.ndarray,
    tdif_ns: np.ndarray,
    tsum_ns: np.ndarray,
    thresholds_fc: dict[tuple[int, int], float],
    trigger_values: np.ndarray,
    *,
    tdif_limit_ns: float,
    minimum_adjacent_charge_ratio: float,
    require_contiguous: bool,
    tsum_average_below_ns: float,
    tsum_absolute_asymmetry_below: float,
) -> tuple[dict[int, dict[int, dict[str, np.ndarray]]], dict[int, dict[str, int]]]:
    """Collect plane charge by qualified cluster size/TT and Tsum warning count."""
    result: dict[int, dict[int, dict[str, list[np.ndarray]]]] = {
        plane: {size: defaultdict(list) for size in range(1, 5)}
        for plane in range(1, 5)
    }
    flagged_counts: dict[int, dict[str, int]] = {plane: defaultdict(int) for plane in range(1, 5)}
    labels = np.asarray([_normalize_trigger_label(value) for value in trigger_values], dtype=object)
    for plane in range(1, 5):
        columns = [(plane, strip) for strip in range(1, 5)]
        offsets = [(plane - 1) * 4 + strip - 1 for strip in range(1, 5)]
        plane_q = charge_fc[:, offsets]
        plane_t = tdif_ns[:, offsets]
        plane_tsum = tsum_ns[:, offsets]
        plane_thresholds = np.asarray([thresholds_fc[key] for key in columns], dtype=float)
        sizes, total_charge, tsum_flagged = _quality_cluster_sizes_and_charge(
            plane_q,
            plane_t,
            plane_tsum,
            plane_thresholds,
            tdif_limit_ns=tdif_limit_ns,
            minimum_adjacent_charge_ratio=minimum_adjacent_charge_ratio,
            require_contiguous=require_contiguous,
            tsum_average_below_ns=tsum_average_below_ns,
            tsum_absolute_asymmetry_below=tsum_absolute_asymmetry_below,
        )
        for trigger in sorted({value for value in labels if value is not None}, key=int):
            flagged_counts[plane][trigger] += int(np.count_nonzero(tsum_flagged & (labels == trigger)))
        for size in range(1, 5):
            selected_size = sizes == size
            for trigger in sorted({value for value in labels[selected_size] if value is not None}, key=int):
                selected = selected_size & (labels == trigger)
                values = total_charge[selected]
                if values.size:
                    result[plane][size][trigger].append(values)
    return {
        plane: {
            size: {
                trigger: np.concatenate(parts) if parts else np.array([], dtype=float)
                for trigger, parts in groups.items()
            }
            for size, groups in sizes.items()
        }
        for plane, sizes in result.items()
    }, flagged_counts


def _append_task2_prefilter_sample(sample, accumulators) -> None:
    exposure = sample["exposure_seconds"]
    calibrated_ns = sample["calibrated_ns"]
    tdif_ns = sample["tdif_ns"]
    thresholds_ns = sample["thresholds_ns"]
    converter = sample["converter"]
    charge_fc = {key: converter.width_ns_to_charge_fc(values) for key, values in calibrated_ns.items()}
    thresholds_fc = {
        key: float(converter.width_ns_to_charge_fc(value)) if np.isfinite(value) else np.nan
        for key, value in thresholds_ns.items()
    }
    accumulators["exposure"] += exposure
    accumulators["events"] += sample["coincidence_events"]
    for key, values in charge_fc.items():
        accumulators["charge"][key].append(values)
        accumulators["threshold_weighted"][key] += thresholds_fc[key] * exposure if np.isfinite(thresholds_fc[key]) else 0.0
        accumulators["threshold_weight"][key] += exposure if np.isfinite(thresholds_fc[key]) else 0.0

    counts = np.zeros((4, 4), dtype=int)
    for plane in range(1, 5):
        keys = [(plane, strip) for strip in range(1, 5)]
        plane_ns = np.column_stack([calibrated_ns[key] for key in keys])
        plane_thresholds = np.array([thresholds_ns[key] for key in keys], dtype=float)
        above = np.isfinite(plane_ns) & np.isfinite(plane_thresholds[None, :]) & (plane_ns > plane_thresholds[None, :])
        cluster_size = above.sum(axis=1)
        for size in range(1, 5):
            selected_events = cluster_size == size
            counts[plane - 1, size - 1] += int(np.count_nonzero(selected_events))
            for strip_idx, key in enumerate(keys):
                selected_strip = selected_events & above[:, strip_idx]
                if np.any(selected_strip):
                    accumulators["cluster_charge"][size][key].append(charge_fc[key][selected_strip])

        plane_fc = np.column_stack([charge_fc[key] for key in keys])
        plane_tdif = np.column_stack([tdif_ns[key] for key in keys])
        for pair_idx in range(3):
            left, right = pair_idx, pair_idx + 1
            pair_total = plane_fc[:, left] + plane_fc[:, right]
            valid_before = np.isfinite(pair_total) & (pair_total > 0)
            asym_before = np.full_like(pair_total, np.nan)
            np.divide(2.0 * (plane_fc[:, left] - plane_fc[:, right]), pair_total,
                      out=asym_before, where=valid_before)
            plane_total_before = np.nansum(np.where(np.isfinite(plane_fc) & (plane_fc > 0), plane_fc, 0.0), axis=1)
            accumulators["asymmetry"][plane]["before_x90"][0].append(plane_total_before[valid_before])
            accumulators["asymmetry"][plane]["before_x90"][1].append(asym_before[valid_before])

            valid_after = above[:, left] & above[:, right] & np.isfinite(pair_total) & (pair_total > 0)
            asym_after = np.full_like(pair_total, np.nan)
            np.divide(2.0 * (plane_fc[:, left] - plane_fc[:, right]), pair_total,
                      out=asym_after, where=valid_after)
            plane_total_after = np.nansum(np.where(above, plane_fc, 0.0), axis=1)
            accumulators["asymmetry"][plane]["after_x90"][0].append(plane_total_after[valid_after])
            accumulators["asymmetry"][plane]["after_x90"][1].append(asym_after[valid_after])
            for size in (2, 3, 4):
                exact_cluster = valid_after & (cluster_size == size)
                if size in accumulators["cluster_asymmetry"] and np.any(exact_cluster):
                    accumulators["cluster_asymmetry"][size][plane][pair_idx + 1][0].append(
                        plane_total_after[exact_cluster]
                    )
                    accumulators["cluster_asymmetry"][size][plane][pair_idx + 1][1].append(
                        asym_after[exact_cluster]
                    )
                tdif_left = plane_tdif[:, left]
                tdif_right = plane_tdif[:, right]
                tdif_valid = (
                    exact_cluster
                    & np.isfinite(tdif_left)
                    & np.isfinite(tdif_right)
                )
                if np.any(tdif_valid):
                    mean_tdif = (tdif_left + tdif_right) / 2.0
                    delta_tdif = tdif_left - tdif_right
                    accumulators["tdif_asymmetry"][size][plane][pair_idx + 1][0].append(
                        mean_tdif[tdif_valid]
                    )
                    accumulators["tdif_asymmetry"][size][plane][pair_idx + 1][1].append(
                        delta_tdif[tdif_valid]
                    )
                    accumulators["tdif_asymmetry"][size][plane][pair_idx + 1][2].append(
                        asym_after[tdif_valid]
                    )
    accumulators["cluster_counts"] += counts


def _append_tsum_diagnostic(sample, diagnostics) -> None:
    """Accumulate calibrated Tsum reference and adjacent-strip comparisons by TT."""
    labels = np.asarray(
        [_normalize_trigger_label(value) for value in sample["tt_task0_acq"]], dtype=object
    )
    charge_active = np.column_stack([
        sample["charge_active"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    tsum = np.column_stack([
        sample["tsum_ns"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)

    for trigger in sorted({value for value in labels if value is not None}, key=int):
        rows = np.flatnonzero(labels == trigger)
        active = charge_active[rows]
        times = tsum[rows]
        plane_active = active.any(axis=2)
        plane_tsum = np.full((len(rows), 4), np.nan, dtype=float)
        for plane in range(4):
            selected = active[:, plane, :] & np.isfinite(times[:, plane, :])
            counts = selected.sum(axis=1)
            totals = np.where(selected, times[:, plane, :], 0.0).sum(axis=1)
            np.divide(totals, counts, out=plane_tsum[:, plane], where=counts > 0)

        has_active_plane = plane_active.any(axis=1)
        first_plane = np.argmax(plane_active, axis=1)
        event_rows = np.flatnonzero(has_active_plane)
        if event_rows.size:
            references = plane_tsum[event_rows, first_plane[event_rows]]
            valid_reference = np.isfinite(references)
            for plane in range(4):
                values = plane_tsum[event_rows, plane]
                valid = valid_reference & np.isfinite(values)
                if np.any(valid):
                    diagnostics[trigger]["reference"][plane + 1][0].append(references[valid])
                    diagnostics[trigger]["reference"][plane + 1][1].append(values[valid])

        for plane in range(4):
            for pair in range(3):
                left_active = active[:, plane, pair]
                right_active = active[:, plane, pair + 1]
                left = times[:, plane, pair]
                right = times[:, plane, pair + 1]
                denominator = left + right
                valid = (
                    left_active & right_active
                    & np.isfinite(left) & np.isfinite(right)
                    & np.isfinite(denominator) & (np.abs(denominator) > 1e-12)
                )
                if np.any(valid):
                    average = denominator[valid] / 2.0
                    asymmetry = 2.0 * (left[valid] - right[valid]) / denominator[valid]
                    diagnostics[trigger]["pairs"][plane + 1][pair + 1][0].append(average)
                    diagnostics[trigger]["pairs"][plane + 1][pair + 1][1].append(asymmetry)


def _append_tsum_tdif_pair_samples(sample, accumulators) -> None:
    """Collect every valid adjacent nonzero-charge pair before Task-2 cuts."""
    converter = sample["converter"]
    charge_fc = np.column_stack([
        converter.width_ns_to_charge_fc(sample["calibrated_ns"][(plane, strip)])
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    tdif = np.column_stack([
        sample["tdif_ns"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    tsum = np.column_stack([
        sample["tsum_ns"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    active = np.column_stack([
        sample["charge_active"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    labels = np.asarray(
        [_normalize_trigger_label(value) for value in sample["tt_task0_acq"]], dtype=object
    )

    for trigger in sorted({value for value in labels if value is not None}, key=int):
        rows = np.flatnonzero(labels == trigger)
        for plane in range(4):
            for pair in range(3):
                q_left, q_right = charge_fc[rows, plane, pair], charge_fc[rows, plane, pair + 1]
                t_left, t_right = tsum[rows, plane, pair], tsum[rows, plane, pair + 1]
                d_left, d_right = tdif[rows, plane, pair], tdif[rows, plane, pair + 1]
                tsum_sum = t_left + t_right
                valid = (
                    active[rows, plane, pair] & active[rows, plane, pair + 1]
                    & np.isfinite(q_left) & np.isfinite(q_right)
                    & (q_left > 0) & (q_right > 0)
                    & np.isfinite(t_left) & np.isfinite(t_right)
                    & np.isfinite(d_left) & np.isfinite(d_right)
                    & np.isfinite(tsum_sum) & (np.abs(tsum_sum) > 1e-12)
                )
                if not np.any(valid):
                    continue
                q_left, q_right = q_left[valid], q_right[valid]
                t_left, t_right = t_left[valid], t_right[valid]
                d_left, d_right = d_left[valid], d_right[valid]
                total_charge = q_left + q_right
                asymmetry = 2.0 * (t_left - t_right) / (t_left + t_right)
                values = {
                    "delta_tsum_ns": t_left - t_right,
                    "delta_tdif_ns": d_left - d_right,
                    "total_charge_fc": total_charge,
                    "charge_ratio": np.minimum(q_left, q_right) / np.maximum(q_left, q_right),
                    "tsum_average_ns": (t_left + t_right) / 2.0,
                    "tsum_asymmetry": asymmetry,
                }
                for name, array in values.items():
                    accumulators[trigger][plane + 1][pair + 1][name].append(array)


def _append_cluster2_tsum_filter_samples(
    sample,
    accumulators,
    *,
    tdif_limit_ns: float,
    minimum_adjacent_charge_ratio: float,
    tsum_average_below_ns: float,
    tsum_absolute_asymmetry_below: float,
) -> None:
    """Collect adjacent-pair points labeled by the first Task-2 study filter."""
    converter = sample["converter"]
    charge = np.column_stack([
        converter.width_ns_to_charge_fc(sample["calibrated_ns"][(plane, strip)])
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    threshold = np.asarray([
        sample["thresholds_fc"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ], dtype=float).reshape(4, 4)
    tdif = np.column_stack([
        sample["tdif_ns"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    tsum = np.column_stack([
        sample["tsum_ns"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    raw_active = np.column_stack([
        sample["charge_active"][(plane, strip)]
        for plane in range(1, 5) for strip in range(1, 5)
    ]).reshape(-1, 4, 4)
    x90 = np.isfinite(charge) & np.isfinite(threshold)[None, :, :] & (charge > threshold[None, :, :])
    tdif_pass = np.isfinite(tdif) & (np.abs(tdif) <= tdif_limit_ns)
    before_pair_filters = x90 & tdif_pass
    base_size = before_pair_filters.sum(axis=2)

    for plane in range(4):
        for pair in range(3):
            q_left, q_right = charge[:, plane, pair], charge[:, plane, pair + 1]
            tsum_left, tsum_right = tsum[:, plane, pair], tsum[:, plane, pair + 1]
            tdif_left, tdif_right = tdif[:, plane, pair], tdif[:, plane, pair + 1]
            tsum_sum = tsum_left + tsum_right
            valid = (
                raw_active[:, plane, pair] & raw_active[:, plane, pair + 1]
                & np.isfinite(q_left) & np.isfinite(q_right)
                & (q_left > 0) & (q_right > 0)
                & np.isfinite(tsum_left) & np.isfinite(tsum_right)
                & np.isfinite(tdif_left) & np.isfinite(tdif_right)
                & np.isfinite(tsum_sum) & (np.abs(tsum_sum) > 1e-12)
            )
            if not np.any(valid):
                continue
            asymmetry = np.full(len(charge), np.nan, dtype=float)
            np.divide(
                2.0 * (tsum_left - tsum_right),
                tsum_sum,
                out=asymmetry,
                where=np.isfinite(tsum_sum) & (np.abs(tsum_sum) > 1e-12),
            )
            average = tsum_sum / 2.0
            tsum_veto = (
                (average < tsum_average_below_ns)
                & (np.abs(asymmetry) < tsum_absolute_asymmetry_below)
            )
            larger_charge = np.maximum(q_left, q_right)
            ratio = np.full(len(charge), np.nan, dtype=float)
            np.divide(
                np.minimum(q_left, q_right),
                larger_charge,
                out=ratio,
                where=np.isfinite(larger_charge) & (larger_charge > 0),
            )
            pair_x90 = x90[:, plane, pair] & x90[:, plane, pair + 1]
            pair_tdif = tdif_pass[:, plane, pair] & tdif_pass[:, plane, pair + 1]
            exact_pair_base_cluster = (
                (base_size[:, plane] == 2)
                & before_pair_filters[:, plane, pair]
                & before_pair_filters[:, plane, pair + 1]
            )

            category = np.full(len(charge), 2, dtype=np.int8)  # other base topology
            category[~pair_x90] = 0
            category[pair_x90 & ~pair_tdif] = 1
            category[exact_pair_base_cluster & tsum_veto] = 3
            category[
                exact_pair_base_cluster & ~tsum_veto
                & (ratio < minimum_adjacent_charge_ratio)
            ] = 4
            category[
                exact_pair_base_cluster & ~tsum_veto
                & (ratio >= minimum_adjacent_charge_ratio)
            ] = 5
            for field, values in (
                ("delta_tsum_ns", tsum_left - tsum_right),
                ("tsum_asymmetry", asymmetry),
                ("category", category),
            ):
                accumulators[plane + 1][pair + 1][field].append(np.asarray(values)[valid])


def analyze_station(
    station: int,
    *,
    max_files: int = 1,
    output_dir: Path | None = None,
    bins: int = 140,
) -> Path:
    paths = load_repo_paths()
    tdif_limit_ns = _task2_tdif_abs_limit_ns(paths.master_config_root)
    study_config = _load_config(DEFAULT_CONFIG)
    quality_config = study_config.get("quality_cluster_charge", {})
    minimum_adjacent_charge_ratio = float(
        quality_config.get("minimum_adjacent_charge_ratio", 0.1)
    )
    require_contiguous = bool(quality_config.get("require_contiguous_strips", True))
    tsum_cross_talk = quality_config.get("tsum_cross_talk_warning", {})
    tsum_cross_talk_enabled = bool(tsum_cross_talk.get("enabled", True))
    tsum_average_below_ns = float(tsum_cross_talk.get("average_below_ns", -115.0))
    tsum_absolute_asymmetry_below = float(
        tsum_cross_talk.get("absolute_asymmetry_below", 0.05)
    )
    if tsum_average_below_ns >= 0 or not 0 < tsum_absolute_asymmetry_below <= 2:
        raise ValueError("Invalid quality_cluster_charge.tsum_cross_talk_warning limits")
    if not tsum_cross_talk_enabled:
        tsum_average_below_ns = -np.inf
    if not 0 < minimum_adjacent_charge_ratio <= 1:
        raise ValueError("quality_cluster_charge.minimum_adjacent_charge_ratio must be in (0, 1]")
    station_root = paths.stations_root / f"MINGO{station:02d}"
    successful = _task5_successful_basenames(station_root)
    products = _task3_products(station_root, successful)
    if max_files < 1:
        raise ValueError("consecutive file count must be positive")
    # Products are sorted by acquisition basename; take the most recent
    # consecutive completed products, not every historical file.
    products = products[-max_files:]
    if not products:
        raise RuntimeError(
            f"No Task-3 listed parquet has a matching Task-5 COMPLETED input and "
            f"completion_fraction=1 for MINGO{station:02d}."
        )

    calibration = TotChargeCalibration.from_csv(
        default_tot_charge_calibration_path(paths.repo_root)
    )
    calibration_figure = plot_tot_charge_calibration_curve(calibration)
    target_dir = output_dir or (STUDY_ROOT / "PLOTS")
    target_dir.mkdir(parents=True, exist_ok=True)
    calibration_path = target_dir / f"task3_tot_charge_calibration_curve_mingo{station:02d}.png"
    calibration_figure.savefig(calibration_path, dpi=180, bbox_inches="tight")
    plt.close(calibration_figure)

    prefilter = {
        "exposure": 0.0,
        "events": 0,
        "charge": {(p, s): [] for p in range(1, 5) for s in range(1, 5)},
        "threshold_weighted": defaultdict(float),
        "threshold_weight": defaultdict(float),
        "cluster_charge": {
            size: {(p, s): [] for p in range(1, 5) for s in range(1, 5)}
            for size in range(1, 5)
        },
        "asymmetry": {
            plane: {
                state: ([], []) for state in ("before_x90", "after_x90")
            }
            for plane in range(1, 5)
        },
        "cluster_asymmetry": {
            size: {plane: {pair: ([], []) for pair in range(1, 4)} for plane in range(1, 5)}
            for size in (3, 4)
        },
        "tdif_asymmetry": {
            size: {plane: {pair: ([], [], []) for pair in range(1, 4)} for plane in range(1, 5)}
            for size in (2, 3, 4)
        },
        "cluster_counts": np.zeros((4, 4), dtype=int),
    }
    quality_cluster_charge = {
        basis: {
            plane: {size: defaultdict(list) for size in range(1, 5)}
            for plane in range(1, 5)
        }
        for basis in ("task0", "task4")
    }
    quality_cluster_exposure = 0.0
    tsum_diagnostics = defaultdict(lambda: {
        "reference": {plane: ([], []) for plane in range(1, 5)},
        "pairs": {
            plane: {pair: ([], []) for pair in range(1, 4)}
            for plane in range(1, 5)
        },
    })
    tsum_tdif_pair_samples = defaultdict(lambda: {
        plane: {
            pair: defaultdict(list) for pair in range(1, 4)
        }
        for plane in range(1, 5)
    })
    cluster2_tsum_filter_samples = {
        plane: {pair: defaultdict(list) for pair in range(1, 4)}
        for plane in range(1, 5)
    }
    for product in products:
        basename = product.stem.removeprefix("listed_")
        sample = _task2_prefilter_sample(station_root, basename, calibration)
        _append_task2_prefilter_sample(sample, prefilter)
        _append_tsum_diagnostic(sample, tsum_diagnostics)
        _append_tsum_tdif_pair_samples(sample, tsum_tdif_pair_samples)
        _append_cluster2_tsum_filter_samples(
            sample,
            cluster2_tsum_filter_samples,
            tdif_limit_ns=tdif_limit_ns,
            minimum_adjacent_charge_ratio=minimum_adjacent_charge_ratio,
            tsum_average_below_ns=tsum_average_below_ns,
            tsum_absolute_asymmetry_below=tsum_absolute_asymmetry_below,
        )
        fitted_path = (
            station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_5"
            / "INPUT_FILES" / "COMPLETED_DIRECTORY" / f"fitted_{basename}.parquet"
        )
        fitted_columns = ["event_id", "tt_task4_fit"]
        for plane in range(1, 5):
            for strip in range(1, 5):
                fitted_columns.extend((
                    f"p{plane}_s{strip}_qsum_cal",
                    f"p{plane}_s{strip}_tdif_cal",
                    f"p{plane}_s{strip}_tsum_cal",
                ))
        if not fitted_path.is_file():
            raise FileNotFoundError(
                f"Task-4 fitted output is required for post-filter cluster spectra: {fitted_path}"
            )
        fitted_frame = pd.read_parquet(fitted_path, columns=fitted_columns)
        source_ids = pd.to_numeric(pd.Series(sample["event_id"]), errors="coerce").astype("Int64")
        fitted_ids = pd.to_numeric(fitted_frame["event_id"], errors="coerce").astype("Int64")
        if source_ids.isna().any() or fitted_ids.isna().any() or fitted_ids.duplicated().any():
            raise ValueError(f"Invalid or duplicate event_id values for {basename}")
        fitted_frame = fitted_frame.assign(_event_key=fitted_ids).set_index("_event_key")
        aligned = fitted_frame.reindex(source_ids.to_numpy())
        missing_fitted = int(aligned["tt_task4_fit"].isna().sum())
        if missing_fitted:
            print(f"Warning: {missing_fitted} Task-1 events have no Task-4 row for {basename}")

        source_charge_fc = np.column_stack([
            calibration.width_ns_to_charge_fc(sample["calibrated_ns"][(plane, strip)])
            for plane in range(1, 5) for strip in range(1, 5)
        ])
        source_tdif_ns = np.column_stack([
            sample["tdif_ns"][(plane, strip)]
            for plane in range(1, 5) for strip in range(1, 5)
        ])
        final_width_ns = np.column_stack([
            pd.to_numeric(aligned[f"p{plane}_s{strip}_qsum_cal"], errors="coerce").to_numpy(float)
            for plane in range(1, 5) for strip in range(1, 5)
        ])
        final_charge_fc = calibration.width_ns_to_charge_fc(final_width_ns)
        final_tdif_ns = np.column_stack([
            pd.to_numeric(aligned[f"p{plane}_s{strip}_tdif_cal"], errors="coerce").to_numpy(float)
            for plane in range(1, 5) for strip in range(1, 5)
        ])
        source_tsum_ns = np.column_stack([
            sample["tsum_ns"][(plane, strip)]
            for plane in range(1, 5) for strip in range(1, 5)
        ])
        final_tsum_ns = np.column_stack([
            pd.to_numeric(aligned[f"p{plane}_s{strip}_tsum_cal"], errors="coerce").to_numpy(float)
            for plane in range(1, 5) for strip in range(1, 5)
        ])
        by_basis = {}
        flagged_by_basis = {}
        for basis, charge, tdif, tsum_values, trigger_values in (
            ("task0", source_charge_fc, source_tdif_ns, source_tsum_ns, sample["tt_task0_acq"]),
            ("task4", final_charge_fc, final_tdif_ns, final_tsum_ns, aligned["tt_task4_fit"].to_numpy()),
        ):
            by_basis[basis], flagged_by_basis[basis] = _quality_cluster_charge_by_tt(
                charge, tdif, tsum_values, sample["thresholds_fc"],
                trigger_values, tdif_limit_ns=tdif_limit_ns,
                minimum_adjacent_charge_ratio=minimum_adjacent_charge_ratio,
                require_contiguous=require_contiguous,
                tsum_average_below_ns=tsum_average_below_ns,
                tsum_absolute_asymmetry_below=tsum_absolute_asymmetry_below,
            )
        for basis, plane_counts in flagged_by_basis.items():
            for plane, trigger_counts in plane_counts.items():
                for trigger, count in sorted(trigger_counts.items(), key=lambda item: int(item[0])):
                    if count:
                        print(
                            f"WARNING: {basis} TT {trigger} plane {plane}: {count:,} events "
                            f"have adjacent-strip Tsum average < {tsum_average_below_ns:g} ns "
                            f"and |asymmetry| < {tsum_absolute_asymmetry_below:g}; "
                            "the lower-charge strip is excluded from study topology/charge."
                        )
        for basis, plane_data in by_basis.items():
            for plane, size_data in plane_data.items():
                for size, trigger_data in size_data.items():
                    for trigger, values in trigger_data.items():
                        quality_cluster_charge[basis][plane][size][trigger].append(values)
        quality_cluster_exposure += sample["exposure_seconds"]
        print(
            f"Loaded pre-Task-2-filter source {sample['source'].name}: "
            f"{sample['coincidence_events']:,} coincidence events, "
            f"{sample['exposure_seconds']:g} active seconds"
        )

    accumulated_by_tt: dict[str, dict[int, dict[str, list[np.ndarray]]]] = {}
    files_by_tt: dict[str, set[str]] = {}
    legacy_fallback_files = 0
    total_rows = 0
    coincidence_rows = 0
    strip_charge_by_channel: dict[tuple[int, int], list[np.ndarray]] = {
        (plane, strip): [] for plane in range(1, 5) for strip in range(1, 5)
    }
    strip_charge_by_cluster: dict[int, dict[tuple[int, int], list[np.ndarray]]] = {
        size: {(plane, strip): [] for plane in range(1, 5) for strip in range(1, 5)}
        for size in range(1, 5)
    }
    plane_charge_by_cluster: dict[int, dict[int, list[np.ndarray]]] = {
        size: {plane: [] for plane in range(1, 5)} for size in range(1, 5)
    }
    coincidence_events_by_cluster = {size: 0 for size in range(1, 5)}

    for index, product in enumerate(products, start=1):
        columns = _columns_to_read(product)
        frame = pd.read_parquet(product, columns=columns)
        total_rows += len(frame)
        if "tt_task0_acq" not in frame.columns:
            raise RuntimeError(
                f"Cannot verify coincidence acquisition TT in {product}; "
                "required column tt_task0_acq is missing."
            )
        if "p1_s1_qsum_fc" not in frame.columns:
            legacy_fallback_files += 1
        # Recalculate these derived values in memory so the study reflects the
        # current near-zero rule even when a parquet contains older fC columns.
        add_task3_charge_fc_columns(frame, calibration)
        tt_values = frame["tt_task0_acq"].map(_coincidence_tt)
        coincidence_rows += int(tt_values.notna().sum())
        coincidence_frame = frame.loc[tt_values.notna()]
        all_coincidence_spectra = calibration_order_arrays(coincidence_frame, calibration)
        for plane in range(1, 5):
            cluster_sizes = np.asarray(
                all_coincidence_spectra.get(plane, {}).get(
                    "cluster_size", np.zeros(len(coincidence_frame), dtype=int)
                ),
                dtype=int,
            )
            for size in range(1, 5):
                coincidence_events_by_cluster[size] += int(np.count_nonzero(cluster_sizes == size))
                plane_charge = np.asarray(
                    all_coincidence_spectra.get(plane, {}).get(
                        "calibrate_then_sum_fc", np.full(len(coincidence_frame), np.nan)
                    ),
                    dtype=float,
                )
                plane_charge_by_cluster[size][plane].append(plane_charge[cluster_sizes == size])
            for strip in range(1, 5):
                fc_column = f"p{plane}_s{strip}_qsum_fc"
                source_column = f"p{plane}_s{strip}_qsum_cal"
                if source_column not in coincidence_frame.columns:
                    source_column = f"p{plane}_s{strip}_qsum"
                if fc_column in coincidence_frame.columns:
                    values = pd.to_numeric(
                        coincidence_frame[fc_column], errors="coerce"
                    ).to_numpy(dtype=float)
                elif source_column in coincidence_frame.columns:
                    widths = pd.to_numeric(
                        coincidence_frame[source_column], errors="coerce"
                    ).to_numpy(dtype=float)
                    values = calibration.width_ns_to_charge_fc(widths)
                else:
                    continue
                strip_charge_by_channel[(plane, strip)].append(values)
                for size in range(1, 5):
                    strip_charge_by_cluster[size][(plane, strip)].append(
                        values[cluster_sizes == size]
                    )
        for trigger_combo in sorted(tt_values.dropna().unique(), key=lambda value: int(value)):
            selected = frame.loc[tt_values == trigger_combo]
            spectra = calibration_order_arrays(selected, calibration)
            if trigger_combo not in accumulated_by_tt:
                accumulated_by_tt[trigger_combo] = {
                    plane: {
                        "sum_ns": [],
                        "calibrate_then_sum_fc": [],
                        "sum_then_calibrate_fc": [],
                        "cluster_size": [],
                    }
                    for plane in range(1, 5)
                }
                files_by_tt[trigger_combo] = set()
            files_by_tt[trigger_combo].add(product.name)
            for plane, plane_spectra in spectra.items():
                for name, values in plane_spectra.items():
                    accumulated_by_tt[trigger_combo][plane][name].append(values)
        if index % 25 == 0 or index == len(products):
            print(f"Loaded {index}/{len(products)} Task-5-completed Task-3 products")

    if not accumulated_by_tt:
        raise RuntimeError("No valid coincidence acquisition TTs found in the selected files.")

    strip_charge_arrays = {
        channel: np.concatenate(parts) if parts else np.array([], dtype=float)
        for channel, parts in strip_charge_by_channel.items()
    }
    strip_figure = plot_calibrated_strip_charge_histograms(
        strip_charge_arrays,
        station=station,
        event_count=coincidence_rows,
        bins=bins,
    )
    strip_path = target_dir / f"task3_calibrated_strip_charge_4x4_mingo{station:02d}.png"
    strip_figure.savefig(strip_path, dpi=170, bbox_inches="tight")
    plt.close(strip_figure)

    strip_cluster_arrays = {
        size: {
            channel: np.concatenate(parts) if parts else np.array([], dtype=float)
            for channel, parts in channels.items()
        }
        for size, channels in strip_charge_by_cluster.items()
    }
    plane_cluster_arrays = {
        size: {
            plane: np.concatenate(parts) if parts else np.array([], dtype=float)
            for plane, parts in planes.items()
        }
        for size, planes in plane_charge_by_cluster.items()
    }
    cluster_figures = plot_calibrated_strip_charge_by_cluster_size(
        strip_cluster_arrays,
        station=station,
        event_counts=coincidence_events_by_cluster,
        plane_charges=plane_cluster_arrays,
        bins=bins,
    )
    cluster_paths = []
    for size, figure in cluster_figures.items():
        cluster_path = target_dir / f"task3_calibrated_strip_charge_cluster_size_{size}_4x5_mingo{station:02d}.png"
        figure.savefig(cluster_path, dpi=170, bbox_inches="tight")
        plt.close(figure)
        cluster_paths.append(cluster_path)

    prefilter_exposure = float(prefilter["exposure"])
    if prefilter_exposure <= 0:
        raise RuntimeError("No positive Task-2 active exposure accumulated for prefilter plots")
    prefilter_charge = {
        key: np.concatenate(parts) if parts else np.array([], dtype=float)
        for key, parts in prefilter["charge"].items()
    }
    prefilter_thresholds = {
        key: (
            prefilter["threshold_weighted"][key] / prefilter["threshold_weight"][key]
            if prefilter["threshold_weight"][key] > 0 else np.nan
        )
        for key in prefilter_charge
    }
    prefilter_path = target_dir / f"task2_prefilter_calibrated_strip_charge_rate_4x4_mingo{station:02d}.png"
    prefilter_figure = plot_prefilter_strip_charge_rate(
        prefilter_charge, prefilter_thresholds, station=station,
        coincidence_events=int(prefilter["events"]), exposure_seconds=prefilter_exposure, bins=bins,
    )
    prefilter_figure.savefig(prefilter_path, dpi=180, bbox_inches="tight")
    plt.close(prefilter_figure)

    prefilter_cluster_charge = {
        size: {
            key: np.concatenate(parts) if parts else np.array([], dtype=float)
            for key, parts in channels.items()
        }
        for size, channels in prefilter["cluster_charge"].items()
    }
    prefilter_cluster_figures = plot_prefilter_strip_charge_by_cluster_size(
        prefilter_cluster_charge, prefilter_thresholds, station=station,
        plane_event_counts={(plane, size): int(prefilter["cluster_counts"][plane - 1, size - 1])
                            for plane in range(1, 5) for size in range(1, 5)},
        exposure_seconds=prefilter_exposure, bins=bins,
    )
    prefilter_cluster_paths = []
    for size, figure in prefilter_cluster_figures.items():
        path = target_dir / f"task2_prefilter_x90_cluster_size_{size}_strip_charge_rate_4x4_mingo{station:02d}.png"
        figure.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(figure)
        prefilter_cluster_paths.append(path)

    asymmetry_samples = {
        plane: {
            state: tuple(
                np.concatenate(parts) if parts else np.array([], dtype=float)
                for parts in values
            )
            for state, values in states.items()
        }
        for plane, states in prefilter["asymmetry"].items()
    }
    asymmetry_path = target_dir / f"task2_prefilter_asymmetry_vs_total_plane_charge_mingo{station:02d}.png"
    asymmetry_figure = plot_prefilter_asymmetry_maps(
        asymmetry_samples, station=station, exposure_seconds=prefilter_exposure,
    )
    asymmetry_figure.savefig(asymmetry_path, dpi=180, bbox_inches="tight")
    plt.close(asymmetry_figure)

    cluster_asymmetry_paths = []
    for size in (3, 4):
        cluster_asymmetry_samples = {
            plane: {
                pair: tuple(
                    np.concatenate(parts) if parts else np.array([], dtype=float)
                    for parts in pair_values
                )
                for pair, pair_values in by_pair.items()
            }
            for plane, by_pair in prefilter["cluster_asymmetry"][size].items()
        }
        figure = plot_cluster_asymmetry_maps(
            cluster_asymmetry_samples, station=station, cluster_size=size,
            exposure_seconds=prefilter_exposure,
        )
        path = target_dir / f"task2_prefilter_smiles_cluster_size_{size}_4x3_mingo{station:02d}.png"
        figure.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(figure)
        cluster_asymmetry_paths.append(path)

    tdif_asymmetry_paths = []
    for size in (2, 3, 4):
        tdif_asymmetry_samples = {
            plane: {
                pair: tuple(
                    np.concatenate(parts) if parts else np.array([], dtype=float)
                    for parts in pair_values
                )
                for pair, pair_values in by_pair.items()
            }
            for plane, by_pair in prefilter["tdif_asymmetry"][size].items()
        }
        for subset in ("all", "large", "central"):
            figure = plot_tdif_asymmetry_maps(
                tdif_asymmetry_samples,
                station=station,
                cluster_size=size,
                exposure_seconds=prefilter_exposure,
                tdif_limit_ns=tdif_limit_ns,
                subset=subset,
            )
            suffix = "" if subset == "all" else f"_{subset}_tdif"
            path = target_dir / (
                f"task2_prefilter_tdif_charge_asymmetry_cluster_size_{size}{suffix}_4x6_mingo{station:02d}.png"
            )
            figure.savefig(path, dpi=180, bbox_inches="tight")
            plt.close(figure)
            tdif_asymmetry_paths.append(path)

    cluster_rate_path = target_dir / f"task2_prefilter_x90_cluster_rates_mingo{station:02d}.png"
    cluster_rate_figure = plot_true_cluster_rate_summary(
        prefilter["cluster_counts"], station=station, exposure_seconds=prefilter_exposure,
    )
    cluster_rate_figure.savefig(cluster_rate_path, dpi=180, bbox_inches="tight")
    plt.close(cluster_rate_figure)

    quality_cluster_charge_paths = []
    for basis, title in (
        ("task0", "original Task-0 acquisition TT"),
        ("task4", "post-filter Task-4 fitted TT"),
    ):
        samples = {
            plane: {
                size: {
                    trigger: np.concatenate(parts) if parts else np.array([], dtype=float)
                    for trigger, parts in trigger_data.items()
                }
                for size, trigger_data in size_data.items()
            }
            for plane, size_data in quality_cluster_charge[basis].items()
        }
        for selection_name, selected_tts in (
            ("all_tts", None),
            ("main_tts", ("12", "23", "34", "123", "234", "1234")),
        ):
            figure = plot_quality_cluster_charge_spectra(
                samples,
                station=station,
                trigger_basis=title,
                exposure_seconds=quality_cluster_exposure,
                minimum_adjacent_charge_ratio=minimum_adjacent_charge_ratio,
                tdif_limit_ns=tdif_limit_ns,
                tsum_average_below_ns=(
                    tsum_average_below_ns if tsum_cross_talk_enabled else None
                ),
                tsum_absolute_asymmetry_below=(
                    tsum_absolute_asymmetry_below if tsum_cross_talk_enabled else None
                ),
                selected_trigger_codes=selected_tts,
            )
            suffix = "" if selection_name == "all_tts" else f"_{selection_name}"
            path = target_dir / (
                f"task2_quality_cluster_total_plane_charge_by_{basis}_tt{suffix}_mingo{station:02d}.png"
            )
            figure.savefig(path, dpi=180, bbox_inches="tight")
            plt.close(figure)
            quality_cluster_charge_paths.append(path)

    tsum_diagnostic_config = study_config.get("tsum_diagnostic", {})
    tsum_max_points = int(tsum_diagnostic_config.get("max_points_per_panel", 12000))
    tsum_diagnostic_paths = []
    for trigger, values in sorted(tsum_diagnostics.items(), key=lambda item: int(item[0])):
        samples = {
            "reference": {
                plane: tuple(
                    np.concatenate(parts) if parts else np.array([], dtype=float)
                    for parts in plane_values
                )
                for plane, plane_values in values["reference"].items()
            },
            "pairs": {
                plane: {
                    pair: tuple(
                        np.concatenate(parts) if parts else np.array([], dtype=float)
                        for parts in pair_values
                    )
                    for pair, pair_values in pairs.items()
                }
                for plane, pairs in values["pairs"].items()
            },
        }
        figure = plot_tsum_reference_and_strip_asymmetry(
            samples, station=station, trigger=trigger,
            max_points_per_panel=tsum_max_points,
        )
        path = target_dir / f"task2_prefilter_tsum_reference_and_strip_asymmetry_tt_{trigger}_mingo{station:02d}.png"
        figure.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(figure)
        tsum_diagnostic_paths.append(path)

    tsum_tdif_config = study_config.get("tsum_tdif_diagnostic", {})
    central_zoom_percentile = float(tsum_tdif_config.get("central_zoom_percentile", 90.0))
    central_zoom_delta_tsum_xlim = tuple(
        float(value) for value in tsum_tdif_config.get("central_zoom_delta_tsum_xlim_ns", [-5, 5])
    )
    central_zoom_max_tdif = float(
        tsum_tdif_config.get("central_zoom_max_abs_delta_tdif_ns", 1.0)
    )
    if not 50 < central_zoom_percentile < 100:
        raise ValueError("tsum_tdif_diagnostic.central_zoom_percentile must be between 50 and 100")
    tsum_tdif_pair_paths = []
    tsum_pair_summary_rows = []
    for trigger, planes in sorted(tsum_tdif_pair_samples.items(), key=lambda item: int(item[0])):
        samples = {
            plane: {
                pair: {
                    name: np.concatenate(parts) if parts else np.array([], dtype=float)
                    for name, parts in pair_data.items()
                }
                for pair, pair_data in pairs.items()
            }
            for plane, pairs in planes.items()
        }
        figure = plot_tsum_vs_tdif_pair_differences(
            samples,
            station=station,
            trigger=trigger,
            tsum_average_below_ns=tsum_average_below_ns,
            tsum_absolute_asymmetry_below=tsum_absolute_asymmetry_below,
        )
        path = target_dir / f"task2_prefilter_tsum_vs_tdif_pair_differences_tt_{trigger}_mingo{station:02d}.png"
        figure.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(figure)
        tsum_tdif_pair_paths.append(path)
        zoom_figure = plot_tsum_vs_tdif_pair_differences(
            samples,
            station=station,
            trigger=trigger,
            tsum_average_below_ns=tsum_average_below_ns,
            tsum_absolute_asymmetry_below=tsum_absolute_asymmetry_below,
            central_percentile=central_zoom_percentile,
            delta_tsum_xlim_ns=central_zoom_delta_tsum_xlim,
            max_abs_delta_tdif_ns=central_zoom_max_tdif,
        )
        zoom_path = target_dir / (
            f"task2_prefilter_tsum_vs_tdif_pair_differences_central_zoom_"
            f"tt_{trigger}_mingo{station:02d}.png"
        )
        zoom_figure.savefig(zoom_path, dpi=180, bbox_inches="tight")
        plt.close(zoom_figure)
        tsum_tdif_pair_paths.append(zoom_path)

        for plane, pairs in samples.items():
            for pair, data in pairs.items():
                arrays = {
                    name: np.asarray(data.get(name, []), dtype=float)
                    for name in (
                        "delta_tsum_ns", "delta_tdif_ns", "total_charge_fc",
                        "charge_ratio", "tsum_average_ns", "tsum_asymmetry",
                    )
                }
                candidate = (
                    (arrays["tsum_average_ns"] < tsum_average_below_ns)
                    & (np.abs(arrays["tsum_asymmetry"]) < tsum_absolute_asymmetry_below)
                )
                for category, selected in (
                    ("inside_tsum_warning_region", candidate),
                    ("outside_tsum_warning_region", ~candidate),
                ):
                    if not np.any(selected):
                        continue
                    q = arrays["total_charge_fc"][selected]
                    delta_tdif = arrays["delta_tdif_ns"][selected]
                    delta_tsum = arrays["delta_tsum_ns"][selected]
                    ratio = arrays["charge_ratio"][selected]
                    tsum_pair_summary_rows.append({
                        "station": station,
                        "trigger": trigger,
                        "plane": plane,
                        "adjacent_strips": f"{pair}-{pair + 1}",
                        "tsum_region": category,
                        "count": int(np.count_nonzero(selected)),
                        "pair_charge_median_fc": float(np.median(q)),
                        "pair_charge_p10_fc": float(np.percentile(q, 10)),
                        "pair_charge_p90_fc": float(np.percentile(q, 90)),
                        "weaker_to_stronger_charge_ratio_median": float(np.median(ratio)),
                        "delta_tsum_median_ns": float(np.median(delta_tsum)),
                        "delta_tdif_median_ns": float(np.median(delta_tdif)),
                        "abs_delta_tdif_median_ns": float(np.median(np.abs(delta_tdif))),
                        "abs_delta_tdif_p90_ns": float(np.percentile(np.abs(delta_tdif), 90)),
                    })
    tsum_pair_summary_path = target_dir / f"task2_prefilter_tsum_vs_tdif_pair_summary_mingo{station:02d}.csv"
    pd.DataFrame(tsum_pair_summary_rows).to_csv(tsum_pair_summary_path, index=False)

    cluster2_tsum_config = study_config.get("cluster2_tsum_filter_diagnostic", {})
    cluster2_tsum_samples = {
        plane: {
            pair: {
                name: np.concatenate(parts) if parts else np.array([], dtype=float)
                for name, parts in pair_data.items()
            }
            for pair, pair_data in pairs.items()
        }
        for plane, pairs in cluster2_tsum_filter_samples.items()
    }
    cluster2_tsum_figure = plot_cluster2_tsum_filter_stages(
        cluster2_tsum_samples,
        station=station,
        exposure_seconds=prefilter_exposure,
        tdif_limit_ns=tdif_limit_ns,
        minimum_adjacent_charge_ratio=minimum_adjacent_charge_ratio,
        tsum_average_below_ns=tsum_average_below_ns,
        tsum_absolute_asymmetry_below=tsum_absolute_asymmetry_below,
        delta_tsum_xlim_ns=tuple(cluster2_tsum_config.get("delta_tsum_xlim_ns", [-5, 5])),
        tsum_asymmetry_ylim=tuple(cluster2_tsum_config.get("tsum_asymmetry_ylim", [-0.1, 0.1])),
    )
    cluster2_tsum_path = target_dir / f"task2_prefilter_cluster2_tsum_filter_stages_4x3_mingo{station:02d}.png"
    cluster2_tsum_figure.savefig(cluster2_tsum_path, dpi=180, bbox_inches="tight")
    plt.close(cluster2_tsum_figure)

    generated_paths = [
        calibration_path, prefilter_path, *prefilter_cluster_paths, asymmetry_path,
        *cluster_asymmetry_paths, *tdif_asymmetry_paths, *tsum_diagnostic_paths,
        *tsum_tdif_pair_paths, tsum_pair_summary_path, cluster2_tsum_path, cluster_rate_path,
        *quality_cluster_charge_paths, strip_path, *cluster_paths,
    ]
    for trigger_combo, by_plane in sorted(
        accumulated_by_tt.items(), key=lambda item: int(item[0])
    ):
        joined_spectra = {
            plane: {
                name: np.concatenate(parts) if parts else np.array([], dtype=float)
                for name, parts in series.items()
            }
            for plane, series in by_plane.items()
        }
        tt_dir = target_dir / f"TT_{trigger_combo}"
        tt_dir.mkdir(parents=True, exist_ok=True)
        group_file_count = len(files_by_tt[trigger_combo])
        figure = plot_calibration_order_comparison(
            joined_spectra,
            station=station,
            file_count=group_file_count,
            bins=bins,
            trigger_combo=trigger_combo,
        )
        output_path = tt_dir / f"task3_tot_charge_calibration_order_mingo{station:02d}_tt{trigger_combo}.png"
        figure.savefig(output_path, dpi=160, bbox_inches="tight")
        plt.close(figure)
        scatter = plot_calibration_order_scatter(
            joined_spectra,
            station=station,
            file_count=group_file_count,
            trigger_combo=trigger_combo,
        )
        scatter_path = tt_dir / f"task3_tot_charge_calibration_order_scatter_mingo{station:02d}_tt{trigger_combo}.png"
        scatter.savefig(scatter_path, dpi=160, bbox_inches="tight")
        plt.close(scatter)
        cluster_figure = plot_plane_charge_by_cluster_size(
            joined_spectra,
            station=station,
            file_count=group_file_count,
            bins=bins,
            trigger_combo=trigger_combo,
        )
        cluster_path = tt_dir / f"task3_total_plane_charge_by_cluster_size_mingo{station:02d}_tt{trigger_combo}.png"
        cluster_figure.savefig(cluster_path, dpi=160, bbox_inches="tight")
        plt.close(cluster_figure)
        generated_paths.extend((output_path, scatter_path, cluster_path))

    print(
        f"Saved {len(generated_paths)} plots including Task-2 prefilter rates, x90-defined "
        "cluster-size distributions, charge-asymmetry, TDIF-coherence, and Tsum/TDIF diagnostics; "
        f"coincidence acquisition rows={coincidence_rows:,}/{total_rows:,}, "
        f"TTs={', '.join(sorted(accumulated_by_tt, key=int))}; files={len(products)}, "
        f"legacy products recalculated from Task-3 ns columns={legacy_fallback_files}."
    )
    return prefilter_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--station", type=int, choices=range(5), default=None)
    parser.add_argument(
        "--max-files",
        type=int,
        default=None,
        help="override the configured number of newest consecutive Task-5-completed files",
    )
    parser.add_argument("--bins", type=int, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    config = _load_config(args.config)
    station = args.station if args.station is not None else int(config.get("station", 1))
    max_files = (
        args.max_files
        if args.max_files is not None
        else int(config.get("consecutive_files", 1))
    )
    bins = args.bins if args.bins is not None else int(config.get("histogram_bins", 140))
    analyze_station(
        station,
        max_files=max_files,
        output_dir=args.output_dir,
        bins=bins,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
