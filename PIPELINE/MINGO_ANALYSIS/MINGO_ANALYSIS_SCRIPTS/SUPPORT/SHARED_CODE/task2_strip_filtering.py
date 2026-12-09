"""Task 2 production strip gates and relationship offender selection."""

from collections.abc import Iterable

import numpy as np
import pandas as pd

from .reconstruction_activity import eligible_component_pair, positive_calibrated_strip
from .reconstruction_vertex_cover import select_exact_minimum_vertex_cover
from .task2_calibration_population import _task2_strip_component_columns_map


TASK2_SELECTED_OFFENDER_CARDINALITY_VALUES: tuple[int, ...] = tuple(range(0, 17))


TASK2_STRIP_COMBINATION_COMPONENT_LABELS: tuple[tuple[str, str], ...] = (
    ("q_sum_sum_low", "q_sum semisum lower-limit"),
    ("q_sum_sum_high", "q_sum semisum upper-limit"),
    ("q_sum_dif", "q_sum semidifference threshold"),
    ("q_dif_sum", "q_dif semisum threshold"),
    ("q_dif_dif", "q_dif semidifference threshold"),
    ("t_sum_sum_low", "t_sum semisum lower-limit"),
    ("t_sum_sum_high", "t_sum semisum upper-limit"),
    ("t_sum_dif", "t_sum semidifference threshold"),
    ("t_dif_sum", "t_dif semisum threshold"),
    ("t_dif_dif", "t_dif semidifference threshold"),
)


TASK2_STRIP_KEYS: tuple[tuple[int, int], ...] = tuple(
    (plane, strip)
    for plane in range(1, 5)
    for strip in range(1, 5)
)


TASK2_STRIP_COMBINATION_RELATION_TYPES: tuple[str, ...] = ("same_strip", "same_plane", "any")


TASK2_STRIP_VAR_ORDER: tuple[str, ...] = ("Q_sum", "Q_dif", "T_sum", "T_dif")


def _coerce_config_bool(value: object, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    return bool(value)


def _task2_empty_strip_combination_relation_summary() -> dict[str, int]:
    return {
        "valid_pair_observations": 0,
        "failed_pair_any": 0,
        "failed_pair_q_sum_sum": 0,
        "failed_pair_t_sum_sum": 0,
        **{
            f"failed_pair_{component_key}": 0
            for component_key, _ in TASK2_STRIP_COMBINATION_COMPONENT_LABELS
        },
        **{
            f"rows_failed_{component_key}": 0
            for component_key, _ in TASK2_STRIP_COMBINATION_COMPONENT_LABELS
        },
        "rows_affected": 0,
    }


def apply_task2_final_calibrated_strip_gate(
    df: pd.DataFrame,
    gate_config: dict[str, object],
    *,
    candidate_activity: np.ndarray | None = None,
) -> dict[str, int]:
    """Evaluate local bounds without modifying calibrated measurements.

    With an explicit candidate mask, only condition flags are published.
    Legacy standalone callers may still request the historical masked copies.
    """
    summary = {
        "strip_blocks_tested": 0,
        "strip_blocks_zeroed": 0,
        "rows_affected": 0,
        "values_zeroed": 0,
    }
    enabled = _coerce_config_bool(gate_config.get("enabled"), default=True)
    if not enabled:
        for plane in range(1, 5):
            for strip in range(1, 5):
                for variable in ("qsum", "qdif", "tsum", "tdif"):
                    source = f"p{plane}_s{strip}_{variable}_cal"
                    if candidate_activity is None and source in df.columns:
                        df.loc[:, f"p{plane}_s{strip}_{variable}_task2"] = df[source]
                df.loc[:, f"filter_task2_calibrated_strip_P{plane}_s{strip}_pass"] = True
        return summary

    variables = ("qsum", "qdif", "tsum", "tdif")
    limits = gate_config.get("limits")
    if not isinstance(limits, dict):
        raise ValueError("final_calibrated_strip_gate.limits must be a mapping.")
    for variable in variables:
        variable_limits = limits.get(variable)
        if not isinstance(variable_limits, dict) or "min" not in variable_limits or "max" not in variable_limits:
            raise KeyError(
                "final_calibrated_strip_gate requires min/max limits for "
                f"{variable}."
            )

    affected_rows = np.zeros(len(df), dtype=bool)
    for plane in range(1, 5):
        for strip in range(1, 5):
            columns = [f"p{plane}_s{strip}_{variable}_cal" for variable in variables]
            missing_columns = [column for column in columns if column not in df.columns]
            if missing_columns:
                raise KeyError(
                    "Final calibrated strip gate cannot run before all four "
                    "calibrated columns exist; missing: "
                    + ", ".join(missing_columns)
                )

            values = np.column_stack([
                pd.to_numeric(df[column], errors="coerce").to_numpy(dtype=float)
                for column in columns
            ])
            if candidate_activity is None:
                eligible = ~np.all(np.isfinite(values) & (values == 0), axis=1)
            else:
                eligible = (candidate_activity & (1 << (4 * (plane - 1) + strip - 1))) != 0
            failed = eligible & ~np.all(np.isfinite(values), axis=1)
            for variable_index, variable in enumerate(variables):
                variable_limits = limits[variable]
                lower = float(variable_limits["min"])
                upper = float(variable_limits["max"])
                if lower > upper:
                    raise ValueError(
                        f"final_calibrated_strip_gate {variable} min exceeds max."
                    )
                failed |= (
                    eligible
                    & (
                        (values[:, variable_index] < lower)
                        | (values[:, variable_index] > upper)
                    )
                )

            summary["strip_blocks_tested"] += int(np.count_nonzero(eligible))
            failed_count = int(np.count_nonzero(failed))
            strip_pass = ~failed
            if candidate_activity is None:
                for variable_index, variable in enumerate(variables):
                    source_column = columns[variable_index]
                    output_column = f"p{plane}_s{strip}_{variable}_task2"
                    source_values = pd.to_numeric(df[source_column], errors="coerce")
                    df.loc[:, output_column] = source_values.where(strip_pass, 0)
            df.loc[:, f"filter_task2_calibrated_strip_P{plane}_s{strip}_pass"] = strip_pass
            if failed_count:
                nonzero_before = np.count_nonzero(values[failed] != 0)
                summary["strip_blocks_zeroed"] += failed_count
                summary["values_zeroed"] += int(nonzero_before)
                affected_rows |= failed

    summary["rows_affected"] = int(np.count_nonzero(affected_rows))
    return summary


def build_task2_combined_strip_pass_bits(df, offender_masks):
    """Combine the preceding calibrated gate and the unified offender solve."""
    bits = np.full(len(df), np.uint16(0xFFFF), dtype=np.uint16)
    for bit_index, (plane, strip) in enumerate(TASK2_STRIP_KEYS):
        gate_column = f"filter_task2_calibrated_strip_P{plane}_s{strip}_pass"
        gate_pass = df[gate_column].fillna(False).to_numpy(dtype=bool)
        offender = offender_masks[(plane, strip)].reindex(
            df.index, fill_value=False
        ).to_numpy(dtype=bool)
        bits[~gate_pass | offender] &= np.uint16(~(1 << bit_index) & 0xFFFF)
    return bits


def _task2_strip_order_key(strip_key: tuple[int, int]) -> tuple[int, int]:
    return strip_key


def _task2_strip_relation_type(
    strip_a: tuple[int, int],
    strip_b: tuple[int, int],
) -> str:
    if strip_a == strip_b:
        return "same_strip"
    if strip_a[0] == strip_b[0]:
        return "same_plane"
    return "any"


def _iter_task2_strip_relation_pairs(
    strip_map: dict[tuple[int, int], dict[str, str]],
) -> Iterable[tuple[tuple[int, int], tuple[int, int], str]]:
    ordered_strips = sorted(strip_map, key=_task2_strip_order_key)
    for idx, strip_a in enumerate(ordered_strips):
        yield strip_a, strip_a, "same_strip"
        for strip_b in ordered_strips[idx + 1 :]:
            yield strip_a, strip_b, _task2_strip_relation_type(strip_a, strip_b)


def apply_task2_unified_strip_combination_filter(
    df_input: pd.DataFrame,
    *,
    limits_by_relation: dict[str, dict[str, float | None]],
    snapshot_originals=None,
    apply_changes: bool = True,
    eligible_strips: np.ndarray | None = None,
) -> dict[str, object]:
    """Apply same-strip, same-plane, and detector strip logic in one offender solve.

    Production supplies the explicit surviving candidate mask. The numerical
    occupancy convention is retained only for legacy standalone callers.
    """
    if eligible_strips is not None and apply_changes:
        raise ValueError("Mask-based strip comparisons must not modify measurements")
    strip_map = _task2_strip_component_columns_map(
        df_input, accepted_only=eligible_strips is None, calibrated_only=eligible_strips is not None)

    relation_stats = {
        relation_type: _task2_empty_strip_combination_relation_summary()
        for relation_type in TASK2_STRIP_COMBINATION_RELATION_TYPES
    }
    if not strip_map:
        return {
            "input_rows": len(df_input),
            "tracked_strip_count": 0,
            **_task2_empty_strip_combination_relation_summary(),
            "values_zeroed": 0,
            "flagged_rows": 0,
            "selected_offender_strips": 0,
            "rows_with_multiple_offenders": 0,
            "max_failed_pairs_in_row": 0,
            "max_selected_offenders_in_row": 0,
            "selected_offender_cardinality_counts": {
                selected_count: 0
                for selected_count in TASK2_SELECTED_OFFENDER_CARDINALITY_VALUES
            },
            "selected_offender_counts": {
                strip_key: 0 for strip_key in TASK2_STRIP_KEYS
            },
            "selected_offender_count_by_row": pd.Series(0, index=df_input.index, dtype=int),
            "resolution_exact_by_row": pd.Series(True, index=df_input.index, dtype=bool),
            "selected_offender_mask_by_strip": {
                strip_key: pd.Series(False, index=df_input.index, dtype=bool)
                for strip_key in TASK2_STRIP_KEYS
            },
            "relation_stats": relation_stats,
        }

    strip_fail_masks = {
        strip_key: np.zeros(len(df_input), dtype=bool)
        for strip_key in TASK2_STRIP_KEYS
    }
    summary = {
        "input_rows": len(df_input),
        "tracked_strip_count": len(strip_map),
        **_task2_empty_strip_combination_relation_summary(),
        "values_zeroed": 0,
        "flagged_rows": 0,
        "selected_offender_strips": 0,
        "rows_with_multiple_offenders": 0,
        "max_failed_pairs_in_row": 0,
        "max_selected_offenders_in_row": 0,
        "selected_offender_cardinality_counts": {
            selected_count: 0
            for selected_count in TASK2_SELECTED_OFFENDER_CARDINALITY_VALUES
        },
        "relation_stats": relation_stats,
    }
    relation_failed_rows = {
        relation_type: set()
        for relation_type in TASK2_STRIP_COMBINATION_RELATION_TYPES
    }
    relation_metric_failed_rows = {
        relation_type: {
            component_key: set()
            for component_key, _ in TASK2_STRIP_COMBINATION_COMPONENT_LABELS
        }
        for relation_type in TASK2_STRIP_COMBINATION_RELATION_TYPES
    }
    metric_failed_rows = {
        component_key: set()
        for component_key, _ in TASK2_STRIP_COMBINATION_COMPONENT_LABELS
    }
    row_failed_edges: dict[int, list[tuple[tuple[int, int], tuple[int, int], float]]] = {}
    row_forced_strips: dict[int, set[tuple[int, int]]] = {}
    offender_hit_counts = {
        strip_key: 0
        for strip_key in TASK2_STRIP_KEYS
    }
    selected_offender_count_by_row = np.zeros(len(df_input), dtype=int)
    resolution_exact_by_row = np.ones(len(df_input), dtype=bool)

    for strip_a, strip_b, relation_type in _iter_task2_strip_relation_pairs(strip_map):
        thresholds = limits_by_relation.get(relation_type)
        if thresholds is None:
            continue

        cols_a = strip_map[strip_a]
        q_sum_a = pd.to_numeric(df_input[cols_a["Q_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        q_dif_a = pd.to_numeric(df_input[cols_a["Q_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_sum_a = pd.to_numeric(df_input[cols_a["T_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_dif_a = pd.to_numeric(df_input[cols_a["T_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)

        if relation_type == "same_strip":
            valid_mask = (
                np.isfinite(q_sum_a)
                & np.isfinite(q_dif_a)
                & np.isfinite(t_sum_a)
                & np.isfinite(t_dif_a)
                & (q_sum_a != 0)
                & (q_dif_a != 0)
                & (t_sum_a != 0)
                & (t_dif_a != 0)
            )
            pair_q_sum_sum = q_sum_a
            pair_q_sum_dif = np.zeros_like(q_sum_a, dtype=float)
            pair_q_dif_sum = q_dif_a
            pair_q_dif_dif = np.zeros_like(q_dif_a, dtype=float)
            pair_t_sum_sum = t_sum_a
            pair_t_sum_dif = np.zeros_like(t_sum_a, dtype=float)
            pair_t_dif_sum = t_dif_a
            pair_t_dif_dif = np.zeros_like(t_dif_a, dtype=float)
        else:
            cols_b = strip_map[strip_b]
            q_sum_b = pd.to_numeric(df_input[cols_b["Q_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
            q_dif_b = pd.to_numeric(df_input[cols_b["Q_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
            t_sum_b = pd.to_numeric(df_input[cols_b["T_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
            t_dif_b = pd.to_numeric(df_input[cols_b["T_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)

            valid_mask = (
                np.isfinite(q_sum_a)
                & np.isfinite(q_sum_b)
                & np.isfinite(q_dif_a)
                & np.isfinite(q_dif_b)
                & np.isfinite(t_sum_a)
                & np.isfinite(t_sum_b)
                & np.isfinite(t_dif_a)
                & np.isfinite(t_dif_b)
                & (q_sum_a != 0)
                & (q_sum_b != 0)
                & (q_dif_a != 0)
                & (q_dif_b != 0)
                & (t_sum_a != 0)
                & (t_sum_b != 0)
                & (t_dif_a != 0)
                & (t_dif_b != 0)
            )
            pair_q_sum_sum = 0.5 * (q_sum_a + q_sum_b)
            pair_q_sum_dif = 0.5 * (q_sum_a - q_sum_b)
            pair_q_dif_sum = 0.5 * (q_dif_a + q_dif_b)
            pair_q_dif_dif = 0.5 * (q_dif_a - q_dif_b)
            pair_t_sum_sum = 0.5 * (t_sum_a + t_sum_b)
            pair_t_sum_dif = 0.5 * (t_sum_a - t_sum_b)
            pair_t_dif_sum = 0.5 * (t_dif_a + t_dif_b)
            pair_t_dif_dif = 0.5 * (t_dif_a - t_dif_b)

        if eligible_strips is not None:
            bit_a = 4 * (strip_a[0] - 1) + strip_a[1] - 1
            bit_b = 4 * (strip_b[0] - 1) + strip_b[1] - 1
            valid_mask = eligible_component_pair(eligible_strips, bit_a, bit_b)
        if not np.any(valid_mask):
            continue

        relation_summary = relation_stats[relation_type]
        n_valid = int(np.count_nonzero(valid_mask))
        summary["valid_pair_observations"] += n_valid
        relation_summary["valid_pair_observations"] += n_valid

        q_sum_sum_left = float(thresholds["q_sum_sum_left"])
        q_sum_sum_right = float(thresholds["q_sum_sum_right"])
        q_sum_dif_threshold = float(thresholds["q_sum_dif_threshold"])
        q_dif_sum_threshold = float(thresholds["q_dif_sum_threshold"])
        q_dif_dif_threshold = float(thresholds["q_dif_dif_threshold"])
        t_sum_sum_left = thresholds["t_sum_sum_left"]
        t_sum_sum_right = thresholds["t_sum_sum_right"]
        t_sum_dif_threshold = float(thresholds["t_sum_dif_threshold"])
        t_dif_sum_threshold = float(thresholds["t_dif_sum_threshold"])
        t_dif_dif_threshold = float(thresholds["t_dif_dif_threshold"])

        fail_q_sum_sum_low = valid_mask & (pair_q_sum_sum < q_sum_sum_left)
        fail_q_sum_sum_high = valid_mask & (pair_q_sum_sum > q_sum_sum_right)
        fail_q_sum_sum = fail_q_sum_sum_low | fail_q_sum_sum_high
        fail_q_sum_dif = valid_mask & (np.abs(pair_q_sum_dif) > abs(q_sum_dif_threshold))
        fail_q_dif_sum = valid_mask & (np.abs(pair_q_dif_sum) > abs(q_dif_sum_threshold))
        fail_q_dif_dif = valid_mask & (np.abs(pair_q_dif_dif) > abs(q_dif_dif_threshold))
        if t_sum_sum_left is None or t_sum_sum_right is None:
            fail_t_sum_sum_low = np.zeros(len(df_input), dtype=bool)
            fail_t_sum_sum_high = np.zeros(len(df_input), dtype=bool)
            fail_t_sum_sum = np.zeros(len(df_input), dtype=bool)
        else:
            fail_t_sum_sum_low = valid_mask & (pair_t_sum_sum < float(t_sum_sum_left))
            fail_t_sum_sum_high = valid_mask & (pair_t_sum_sum > float(t_sum_sum_right))
            fail_t_sum_sum = fail_t_sum_sum_low | fail_t_sum_sum_high
        fail_t_sum_dif = valid_mask & (np.abs(pair_t_sum_dif) > abs(t_sum_dif_threshold))
        fail_t_dif_sum = valid_mask & (np.abs(pair_t_dif_sum) > abs(t_dif_sum_threshold))
        fail_t_dif_dif = valid_mask & (np.abs(pair_t_dif_dif) > abs(t_dif_dif_threshold))
        fail_any = (
            fail_q_sum_sum
            | fail_q_sum_dif
            | fail_q_dif_sum
            | fail_q_dif_dif
            | fail_t_sum_sum
            | fail_t_sum_dif
            | fail_t_dif_sum
            | fail_t_dif_dif
        )

        for metric_key, fail_mask in (
            ("failed_pair_q_sum_sum_low", fail_q_sum_sum_low),
            ("failed_pair_q_sum_sum_high", fail_q_sum_sum_high),
            ("failed_pair_q_sum_sum", fail_q_sum_sum),
            ("failed_pair_q_sum_dif", fail_q_sum_dif),
            ("failed_pair_q_dif_sum", fail_q_dif_sum),
            ("failed_pair_q_dif_dif", fail_q_dif_dif),
            ("failed_pair_t_sum_sum_low", fail_t_sum_sum_low),
            ("failed_pair_t_sum_sum_high", fail_t_sum_sum_high),
            ("failed_pair_t_sum_sum", fail_t_sum_sum),
            ("failed_pair_t_sum_dif", fail_t_sum_dif),
            ("failed_pair_t_dif_sum", fail_t_dif_sum),
            ("failed_pair_t_dif_dif", fail_t_dif_dif),
            ("failed_pair_any", fail_any),
        ):
            failed_count = int(np.count_nonzero(fail_mask))
            summary[metric_key] += failed_count
            relation_summary[metric_key] += failed_count

        for component_key, fail_mask in (
            ("q_sum_sum_low", fail_q_sum_sum_low),
            ("q_sum_sum_high", fail_q_sum_sum_high),
            ("q_sum_dif", fail_q_sum_dif),
            ("q_dif_sum", fail_q_dif_sum),
            ("q_dif_dif", fail_q_dif_dif),
            ("t_sum_sum_low", fail_t_sum_sum_low),
            ("t_sum_sum_high", fail_t_sum_sum_high),
            ("t_sum_dif", fail_t_sum_dif),
            ("t_dif_sum", fail_t_dif_sum),
            ("t_dif_dif", fail_t_dif_dif),
        ):
            failed_rows = np.flatnonzero(fail_mask)
            if failed_rows.size == 0:
                continue
            relation_metric_failed_rows[relation_type][component_key].update(
                int(row_pos) for row_pos in failed_rows
            )
            metric_failed_rows[component_key].update(int(row_pos) for row_pos in failed_rows)

        if not np.any(fail_any):
            continue

        relation_failed_rows[relation_type].update(int(row_pos) for row_pos in np.flatnonzero(fail_any))
        q_sum_sum_width = max(abs(q_sum_sum_right - q_sum_sum_left), 1e-9)
        q_sum_dif_scale = max(abs(q_sum_dif_threshold), 1e-9)
        q_dif_sum_scale = max(abs(q_dif_sum_threshold), 1e-9)
        q_dif_dif_scale = max(abs(q_dif_dif_threshold), 1e-9)
        t_sum_sum_width = (
            max(abs(float(t_sum_sum_right) - float(t_sum_sum_left)), 1e-9)
            if (t_sum_sum_left is not None and t_sum_sum_right is not None)
            else None
        )
        t_sum_dif_scale = max(abs(t_sum_dif_threshold), 1e-9)
        t_dif_sum_scale = max(abs(t_dif_sum_threshold), 1e-9)
        t_dif_dif_scale = max(abs(t_dif_dif_threshold), 1e-9)

        q_sum_sum_excess = np.maximum.reduce(
            [
                np.zeros_like(pair_q_sum_sum, dtype=float),
                q_sum_sum_left - pair_q_sum_sum,
                pair_q_sum_sum - q_sum_sum_right,
            ]
        ) / q_sum_sum_width
        q_sum_dif_excess = (
            np.maximum(np.abs(pair_q_sum_dif) - abs(q_sum_dif_threshold), 0.0)
            / q_sum_dif_scale
        )
        q_dif_sum_excess = (
            np.maximum(np.abs(pair_q_dif_sum) - abs(q_dif_sum_threshold), 0.0)
            / q_dif_sum_scale
        )
        q_dif_dif_excess = (
            np.maximum(np.abs(pair_q_dif_dif) - abs(q_dif_dif_threshold), 0.0)
            / q_dif_dif_scale
        )
        if t_sum_sum_width is None:
            t_sum_sum_excess = np.zeros_like(pair_t_sum_sum, dtype=float)
        else:
            t_sum_sum_excess = np.maximum.reduce(
                [
                    np.zeros_like(pair_t_sum_sum, dtype=float),
                    float(t_sum_sum_left) - pair_t_sum_sum,
                    pair_t_sum_sum - float(t_sum_sum_right),
                ]
            ) / t_sum_sum_width
        t_sum_dif_excess = (
            np.maximum(np.abs(pair_t_sum_dif) - abs(t_sum_dif_threshold), 0.0)
            / t_sum_dif_scale
        )
        t_dif_sum_excess = (
            np.maximum(np.abs(pair_t_dif_sum) - abs(t_dif_sum_threshold), 0.0)
            / t_dif_sum_scale
        )
        t_dif_dif_excess = (
            np.maximum(np.abs(pair_t_dif_dif) - abs(t_dif_dif_threshold), 0.0)
            / t_dif_dif_scale
        )
        pair_severity = (
            q_sum_sum_excess
            + q_sum_dif_excess
            + q_dif_sum_excess
            + q_dif_dif_excess
            + t_sum_sum_excess
            + t_sum_dif_excess
            + t_dif_sum_excess
            + t_dif_dif_excess
        )
        pair_severity = np.where(fail_any, pair_severity, 0.0)
        pair_severity = np.where(fail_any & (pair_severity <= 0), 1.0, pair_severity)
        for row_pos in np.flatnonzero(fail_any):
            row_pos_int = int(row_pos)
            if relation_type == "same_strip":
                row_forced_strips.setdefault(row_pos_int, set()).add(strip_a)
            else:
                row_failed_edges.setdefault(row_pos_int, []).append(
                    (strip_a, strip_b, float(pair_severity[row_pos]))
                )

    for relation_type, row_positions in relation_failed_rows.items():
        relation_stats[relation_type]["rows_affected"] = len(row_positions)
        for component_key, _ in TASK2_STRIP_COMBINATION_COMPONENT_LABELS:
            relation_stats[relation_type][f"rows_failed_{component_key}"] = len(
                relation_metric_failed_rows[relation_type][component_key]
            )
        relation_stats[relation_type]["rows_failed_q_sum_sum"] = len(
            relation_metric_failed_rows[relation_type]["q_sum_sum_low"]
            | relation_metric_failed_rows[relation_type]["q_sum_sum_high"]
        )
        relation_stats[relation_type]["rows_failed_t_sum_sum"] = len(
            relation_metric_failed_rows[relation_type]["t_sum_sum_low"]
            | relation_metric_failed_rows[relation_type]["t_sum_sum_high"]
        )

    for component_key, _ in TASK2_STRIP_COMBINATION_COMPONENT_LABELS:
        summary[f"rows_failed_{component_key}"] = len(metric_failed_rows[component_key])
    summary["rows_failed_q_sum_sum"] = len(
        metric_failed_rows["q_sum_sum_low"] | metric_failed_rows["q_sum_sum_high"]
    )
    summary["rows_failed_t_sum_sum"] = len(
        metric_failed_rows["t_sum_sum_low"] | metric_failed_rows["t_sum_sum_high"]
    )

    flagged_row_positions = sorted(set(row_failed_edges) | set(row_forced_strips))
    summary["flagged_rows"] = len(flagged_row_positions)
    for row_pos in flagged_row_positions:
        forced_strips = sorted(
            row_forced_strips.get(row_pos, set()),
            key=_task2_strip_order_key,
        )
        edge_list = row_failed_edges.get(row_pos, [])
        uncovered_edges = [
            (strip_a, strip_b, severity)
            for strip_a, strip_b, severity in edge_list
            if strip_a not in forced_strips and strip_b not in forced_strips
        ]
        selected_strips = forced_strips + select_exact_minimum_vertex_cover(
            uncovered_edges,
            _task2_strip_order_key,
        )
        selected_strip_set = set(selected_strips)
        unresolved_edges = [
            (strip_a, strip_b, severity)
            for strip_a, strip_b, severity in edge_list
            if strip_a not in selected_strip_set and strip_b not in selected_strip_set
        ]
        resolution_exact_by_row[row_pos] = len(unresolved_edges) == 0

        summary["max_failed_pairs_in_row"] = max(
            summary["max_failed_pairs_in_row"],
            len(edge_list) + len(forced_strips),
        )
        summary["max_selected_offenders_in_row"] = max(
            summary["max_selected_offenders_in_row"],
            len(selected_strips),
        )
        summary["selected_offender_strips"] += len(selected_strips)
        if len(selected_strips) > 1:
            summary["rows_with_multiple_offenders"] += 1
        summary["selected_offender_cardinality_counts"][len(selected_strips)] = (
            int(summary["selected_offender_cardinality_counts"].get(len(selected_strips), 0)) + 1
        )
        selected_offender_count_by_row[row_pos] = len(selected_strips)
        for strip_key in selected_strips:
            strip_fail_masks[strip_key][row_pos] = True
            offender_hit_counts[strip_key] += 1

    summary["selected_offender_cardinality_counts"][0] = max(
        int(summary["input_rows"]) - int(summary["flagged_rows"]),
        0,
    )

    changed_columns: list[str] = []
    any_row_affected = np.zeros(len(df_input), dtype=bool)
    for strip_key in strip_map:
        fail_mask = strip_fail_masks[strip_key]
        if not np.any(fail_mask):
            continue
        cols = strip_map[strip_key]
        for variable_name in TASK2_STRIP_VAR_ORDER:
            values = pd.to_numeric(df_input[cols[variable_name]], errors="coerce").fillna(0)
            summary["values_zeroed"] += int((values[fail_mask] != 0).sum())
        any_row_affected |= fail_mask
        changed_columns.extend(cols.values())

    summary["rows_affected"] = int(np.count_nonzero(any_row_affected))
    if apply_changes and changed_columns and snapshot_originals is not None:
        snapshot_originals(df_input, list(dict.fromkeys(changed_columns)))

    if apply_changes:
        for strip_key, fail_mask in strip_fail_masks.items():
            if strip_key not in strip_map or not np.any(fail_mask):
                continue
            cols = strip_map[strip_key]
            # Only accepted Task-2 columns are eligible for masking.
            df_input.loc[fail_mask, list(cols.values())] = 0

    top_offenders = sorted(
        (
            (strip_key, count)
            for strip_key, count in offender_hit_counts.items()
            if count > 0
        ),
        key=lambda item: (-item[1], *_task2_strip_order_key(item[0])),
    )[:8]
    if top_offenders:
        top_offenders_str = ", ".join(
            f"P{plane}s{strip}:{count}"
            for (plane, strip), count in top_offenders
        )
        print(
            "[strip-combination-offenders] "
            f"flagged_rows={summary['flagged_rows']} "
            f"selected_offenders={summary['selected_offender_strips']} "
            f"multi_offender_rows={summary['rows_with_multiple_offenders']} "
            f"max_failed_pairs_in_row={summary['max_failed_pairs_in_row']} "
            f"top={top_offenders_str}"
        )

    summary["selected_offender_mask_by_strip"] = {
        strip_key: pd.Series(strip_fail_masks.get(strip_key, np.zeros(len(df_input), dtype=bool)), index=df_input.index, dtype=bool)
        for strip_key in TASK2_STRIP_KEYS
    }
    summary["selected_offender_counts"] = {
        strip_key: int(offender_hit_counts.get(strip_key, 0))
        for strip_key in TASK2_STRIP_KEYS
    }
    summary["selected_offender_count_by_row"] = pd.Series(
        selected_offender_count_by_row,
        index=df_input.index,
        dtype=int,
    )
    summary["resolution_exact_by_row"] = pd.Series(
        resolution_exact_by_row,
        index=df_input.index,
        dtype=bool,
    )
    return summary


def evaluate_local_strip_conditions(
    df: pd.DataFrame, pre_strip_activity: np.ndarray, gate_config: dict[str, object],
) -> tuple[np.ndarray, dict[str, int]]:
    """Publish local condition flags; return pass bits and diagnostic counts.

    Noncandidate strips are not tested. No calibrated measurements are
    modified, and relationship/offender conditions are evaluated separately.
    """
    summary = apply_task2_final_calibrated_strip_gate(
        df, gate_config, candidate_activity=pre_strip_activity,
    )
    strip_input_pass = np.full(len(df), np.uint16(0xFFFF), dtype=np.uint16)
    for bit, (plane, strip) in enumerate(TASK2_STRIP_KEYS):
        prefix = f"p{plane}_s{strip}"
        columns = [f"{prefix}_{name}_cal" for name in ("qsum", "qdif", "tsum", "tdif")]
        calibrated = df.loc[:, columns].to_numpy(dtype=float)
        eligible = (pre_strip_activity & np.uint16(1 << bit)) != 0
        gate_pass = df[f"filter_task2_calibrated_strip_P{plane}_s{strip}_pass"].to_numpy(dtype=bool)
        local_pass = gate_pass & positive_calibrated_strip(calibrated)
        strip_input_pass[eligible & ~local_pass] &= np.uint16(0xFFFF ^ (1 << bit))
    return strip_input_pass, summary


def publish_accepted_strip_observables(df: pd.DataFrame, pos_strip_activity: np.ndarray) -> None:
    """Materialize accepted copies from the authoritative finalized strip mask."""
    for bit, (plane, strip) in enumerate(TASK2_STRIP_KEYS):
        accepted = (pos_strip_activity & np.uint16(1 << bit)) != 0
        for variable in ("qsum", "qdif", "tsum", "tdif"):
            name = f"p{plane}_s{strip}_{variable}_task2"
            source = f"p{plane}_s{strip}_{variable}_cal"
            df[name] = df[source].where(accepted, 0)
