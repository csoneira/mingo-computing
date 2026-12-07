"""Numerical pair-fit slewing evaluation and event-wise mean-zero calibration.

Independent of plotting, file I/O and task-global configuration. Existing
pair orientation, interval closure, polynomial order and gauge are preserved.
"""
from collections import defaultdict
from typing import Mapping
import re

import numpy as np
import pandas as pd

from .task2_pedestal_application import build_task2_application_mask


def _slewing_fit_coefficients_from_row(
    fit_row: Mapping[str, object] | pd.Series,
) -> np.ndarray:
    coeff_items: list[tuple[int, float]] = []
    for column_name, value in fit_row.items():
        if not str(column_name).startswith("coeff_power_"):
            continue
        try:
            power = int(str(column_name).removeprefix("coeff_power_"))
            coeff_value = float(value)
        except (TypeError, ValueError):
            continue
        if np.isfinite(coeff_value):
            coeff_items.append((power, coeff_value))
    coeff_items.sort(key=lambda item: item[0], reverse=True)
    return np.asarray([coeff_value for _, coeff_value in coeff_items], dtype=float)


def _prepare_existing_pair_slewing_fits(
    fit_records: pd.DataFrame,
) -> tuple[tuple[float, float, str, np.ndarray], ...]:
    """Convert a small fit table into reusable numeric records once per pair."""
    prepared: list[tuple[float, float, str, np.ndarray]] = []
    for row in fit_records.to_dict(orient="records"):
        left = pd.to_numeric(row.get("qsum1_left"), errors="coerce")
        right = pd.to_numeric(row.get("qsum1_right"), errors="coerce")
        if not np.isfinite(left) or not np.isfinite(right):
            continue
        prepared.append(
            (
                float(left),
                float(right),
                str(row.get("qsum1_closed", "right")),
                _slewing_fit_coefficients_from_row(row),
            )
        )
    return tuple(prepared)


def _index_existing_pair_slewing_fits(
    fit_table: pd.DataFrame,
) -> dict[tuple[str, str], tuple[tuple[float, float, str, np.ndarray], ...]]:
    return {
        (str(label1), str(label2)): _prepare_existing_pair_slewing_fits(group)
        for (label1, label2), group in fit_table.groupby(
            ["label1", "label2"], observed=True, sort=False
        )
    }


def evaluate_existing_pair_slewing_fit(
    fit_records: tuple[tuple[float, float, str, np.ndarray], ...],
    *,
    qsum1: float,
    qsum2: float,
) -> float | None:
    if not fit_records or not np.isfinite(qsum1) or not np.isfinite(qsum2):
        return None
    for left, right, closed, coeffs in fit_records:
        left_ok = qsum1 >= left if closed in {"left", "both"} else qsum1 > left
        right_ok = qsum1 <= right if closed in {"right", "both"} else qsum1 < right
        if not (left_ok and right_ok):
            continue
        if coeffs.size == 0:
            return None
        try:
            value = float(np.polyval(coeffs, qsum2))
        except (TypeError, ValueError, FloatingPointError):
            return None
        return value if np.isfinite(value) else None
    return None


def _solve_slewing_mean_zero_values(
    active_labels: list[str],
    pair_values: dict[tuple[str, str], float],
) -> dict[str, float]:
    label_to_idx = {label: idx for idx, label in enumerate(active_labels)}
    rows: list[list[float]] = []
    rhs: list[float] = []
    seen_edges: set[tuple[str, str]] = set()
    for (label_i, label_j), value in pair_values.items():
        if label_i not in label_to_idx or label_j not in label_to_idx:
            continue
        edge_key = tuple(sorted((label_i, label_j)))
        if edge_key in seen_edges:
            continue
        seen_edges.add(edge_key)
        row = [0.0] * len(active_labels)
        row[label_to_idx[label_i]] = 1.0
        row[label_to_idx[label_j]] = -1.0
        rows.append(row)
        rhs.append(float(value))

    if not rows:
        return {}

    constraint_row = [1.0] * len(active_labels)
    rows.append(constraint_row)
    rhs.append(0.0)
    matrix = np.asarray(rows, dtype=float)
    vector = np.asarray(rhs, dtype=float)
    try:
        solution, _, rank, _ = np.linalg.lstsq(matrix, vector, rcond=None)
    except np.linalg.LinAlgError:
        return {}
    if rank != matrix.shape[1] or not np.all(np.isfinite(solution)):
        return {}
    return {
        label: float(solution[idx])
        for label, idx in label_to_idx.items()
    }

def solve_pair_slewing_events(
    pair_residuals_df: pd.DataFrame,
    calibration_slewing_fit_df: pd.DataFrame,
    *,
    q_fit_1_column: str,
    q_fit_2_column: str,
    diagnostics: dict[str, object],
) -> tuple[dict[object, dict[str, float]], dict[str, object], pd.DataFrame]:
    """Solve event corrections from prepared pair residuals and fit records.

    Update the caller's initialized diagnostic counts and return the input
    pair table unchanged, together with the per-event corrections.
    """
    fit_records_by_pair = _index_existing_pair_slewing_fits(calibration_slewing_fit_df)
    if not fit_records_by_pair:
        return {}, diagnostics, pair_residuals_df

    work_columns = [
        "row_index",
        "label1",
        "label2",
        q_fit_1_column,
        q_fit_2_column,
        "Q_sum_1",
        "Q_sum_2",
        "T_sum_1",
        "T_sum_2",
    ]
    work_columns = list(dict.fromkeys(work_columns))
    work_df = pair_residuals_df.loc[:, work_columns].copy()
    for column in [q_fit_1_column, q_fit_2_column, "Q_sum_1", "Q_sum_2", "T_sum_1", "T_sum_2"]:
        work_df[column] = pd.to_numeric(work_df[column], errors="coerce")
    work_df = work_df.replace([np.inf, -np.inf], np.nan).dropna(
        subset=[q_fit_1_column, q_fit_2_column, "Q_sum_1", "Q_sum_2", "T_sum_1", "T_sum_2"]
    )
    if work_df.empty:
        return {}, diagnostics, pair_residuals_df

    event_solutions: dict[object, dict[str, float]] = {}
    per_strip_values: dict[str, list[float]] = defaultdict(list)
    for row_index, event_df in work_df.groupby("row_index", sort=False):
        charges: dict[str, float] = {}
        pair_values: dict[tuple[str, str], float] = {}
        event_had_valid_pair = False

        for row in event_df.itertuples(index=False):
            label1 = str(row.label1)
            label2 = str(row.label2)
            qfit1 = float(getattr(row, q_fit_1_column))
            qfit2 = float(getattr(row, q_fit_2_column))
            qplot1 = float(row.Q_sum_1)
            qplot2 = float(row.Q_sum_2)
            tsum1 = float(row.T_sum_1)
            tsum2 = float(row.T_sum_2)
            if (
                not np.isfinite(qfit1)
                or not np.isfinite(qfit2)
                or not np.isfinite(qplot1)
                or not np.isfinite(qplot2)
                or not np.isfinite(tsum1)
                or not np.isfinite(tsum2)
                or qplot1 == 0
                or qplot2 == 0
                or tsum1 == 0
                or tsum2 == 0
            ):
                diagnostics["skipped_pairs_zero_charge"] = int(diagnostics["skipped_pairs_zero_charge"]) + 1
                continue
            charges[label1] = max(charges.get(label1, -np.inf), qplot1)
            charges[label2] = max(charges.get(label2, -np.inf), qplot2)

            fit_records = fit_records_by_pair.get((label1, label2))
            if fit_records is None:
                diagnostics["skipped_pairs_missing_fit"] = int(diagnostics["skipped_pairs_missing_fit"]) + 1
                continue
            pair_fit_value = evaluate_existing_pair_slewing_fit(
                fit_records,
                qsum1=qfit1,
                qsum2=qfit2,
            )
            if pair_fit_value is None:
                diagnostics["skipped_pairs_missing_fit"] = int(diagnostics["skipped_pairs_missing_fit"]) + 1
                continue
            pair_values[(label1, label2)] = pair_fit_value
            pair_values[(label2, label1)] = -pair_fit_value
            event_had_valid_pair = True

        if event_had_valid_pair:
            diagnostics["events_with_valid_pair_correction"] = (
                int(diagnostics["events_with_valid_pair_correction"]) + 1
            )
        active_labels = [label for label, charge in charges.items() if np.isfinite(charge)]
        if len(active_labels) < 2:
            continue
        slewing_values_by_label = _solve_slewing_mean_zero_values(active_labels, pair_values)
        if len(slewing_values_by_label) < 2:
            continue
        event_solutions[row_index] = slewing_values_by_label
        diagnostics["events_with_successful_mean_zero_solution"] = (
            int(diagnostics["events_with_successful_mean_zero_solution"]) + 1
        )
        for label, value in slewing_values_by_label.items():
            if np.isfinite(value):
                per_strip_values[label].append(float(value))

    per_strip_counts = {label: len(values) for label, values in per_strip_values.items()}
    per_strip_median = {
        label: float(np.median(values))
        for label, values in per_strip_values.items()
        if values
    }
    per_strip_std = {
        label: float(np.std(values, ddof=0))
        for label, values in per_strip_values.items()
        if values
    }
    diagnostics["per_strip_counts"] = per_strip_counts
    diagnostics["per_strip_median"] = per_strip_median
    diagnostics["per_strip_std"] = per_strip_std
    return event_solutions, diagnostics, pair_residuals_df



def _task2_parse_strip_label(label: str) -> tuple[int, int] | None:
    match = re.fullmatch(r"P([1-4])s([1-4])", str(label))
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))

def apply_pair_slewing_solutions(
    target_df: pd.DataFrame,
    event_solutions: dict[object, dict[str, float]],
    application_config: dict[str, object],
    *,
    application_sign: float,
    snapshot_changes=None,
) -> dict[str, object]:
    application_masks: dict[tuple[int, int], pd.Series] = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            qsum_column = f"p{plane}_s{strip}_qsum"
            if f"{qsum_column}_cal" in target_df.columns:
                qsum_column = f"{qsum_column}_cal"
            application_masks[(plane, strip)] = pd.Series(
                build_task2_application_mask(
                    target_df, application_config, plane, strip, qsum_column=qsum_column
                ),
                index=target_df.index,
            )
    updates_by_column: dict[str, list[tuple[object, float]]] = defaultdict(list)
    applied_values_by_strip: dict[str, list[float]] = defaultdict(list)
    for row_index, values_by_label in event_solutions.items():
        if row_index not in target_df.index:
            continue
        for label, slewing_value in values_by_label.items():
            parsed = _task2_parse_strip_label(label)
            if parsed is None or not np.isfinite(slewing_value):
                continue
            plane, strip = parsed
            if not bool(application_masks[(plane, strip)].get(row_index, False)):
                continue
            column_name = f"p{plane}_s{strip}_tsum"
            cal_column_name = f"{column_name}_cal"
            if cal_column_name in target_df.columns:
                column_name = cal_column_name
            elif column_name not in target_df.columns:
                continue
            updates_by_column[column_name].append((row_index, float(slewing_value)))

    corrected_count = 0
    for column_name, updates in updates_by_column.items():
        valid_indices: list[object] = []
        valid_deltas: list[float] = []
        for row_index, slewing_value in updates:
            try:
                current_value = target_df.at[row_index, column_name]
            except (KeyError, ValueError):
                continue
            if isinstance(current_value, pd.Series):
                continue
            try:
                current_float = float(current_value)
            except (TypeError, ValueError):
                continue
            if not np.isfinite(current_float) or current_float == 0:
                continue
            delta = float(application_sign) * float(slewing_value)
            if not np.isfinite(delta):
                continue
            valid_indices.append(row_index)
            valid_deltas.append(delta)

        if not valid_indices:
            continue
        change_mask = pd.Series(False, index=target_df.index)
        change_mask.loc[valid_indices] = True
        if snapshot_changes:
            snapshot_changes(target_df, column_name, change_mask)
        current_values = pd.to_numeric(
            target_df.loc[valid_indices, column_name],
            errors="coerce",
        ).to_numpy(dtype=float)
        delta_values = np.asarray(valid_deltas, dtype=float)
        new_values = current_values + delta_values
        target_dtype = target_df[column_name].dtype
        if pd.api.types.is_float_dtype(target_dtype):
            new_values = np.asarray(new_values, dtype=target_dtype)
        target_df.loc[valid_indices, column_name] = new_values
        corrected_count += len(valid_indices)
        strip_label = column_name.removesuffix("_cal").replace("p", "P", 1).replace("_s", "s").replace("_tsum", "")
        applied_values_by_strip[strip_label].extend(delta_values.tolist())

    return {
        "corrected_strip_tsum_values": corrected_count,
        "per_strip_counts": {
            label: len(values)
            for label, values in applied_values_by_strip.items()
        },
        "per_strip_median": {
            label: float(np.median(values))
            for label, values in applied_values_by_strip.items()
            if values
        },
        "per_strip_std": {
            label: float(np.std(values, ddof=0))
            for label, values in applied_values_by_strip.items()
            if values
        },
    }

