"""Task 3 local and inter-plane selection; no task runtime or plotting dependencies."""

from itertools import combinations

import numpy as np
import pandas as pd

from .step1_shared import select_exact_minimum_vertex_cover


TASK3_SELECTED_OFFENDER_CARDINALITY_VALUES: tuple[int, ...] = tuple(range(0, 5))

TASK3_PLANE_KEYS: tuple[int, ...] = (1, 2, 3, 4)
TASK3_PLANE_COMBINATION_LIMIT_LABELS: dict[str, str] = {
    "q_sum_sum_low": "Q_sum semisum below lower limit",
    "q_sum_sum_high": "Q_sum semisum above upper limit",
    "q_sum_dif_low": "Q_sum semidifference below lower limit",
    "q_sum_dif_high": "Q_sum semidifference above upper limit",
    "q_dif_sum_low": "Q_dif semisum below lower limit",
    "q_dif_sum_high": "Q_dif semisum above upper limit",
    "q_dif_dif_low": "Q_dif semidifference below lower limit",
    "q_dif_dif_high": "Q_dif semidifference above upper limit",
    "t_sum_sum_low": "T_sum semisum below lower limit",
    "t_sum_sum_high": "T_sum semisum above upper limit",
    "t_sum_dif_low": "T_sum semidifference below lower limit",
    "t_sum_dif_high": "T_sum semidifference above upper limit",
    "t_dif_sum_low": "T_dif semisum below lower limit",
    "t_dif_sum_high": "T_dif semisum above upper limit",
    "t_dif_dif_low": "T_dif semidifference below lower limit",
    "t_dif_dif_high": "T_dif semidifference above upper limit",
    "y_sum_low": "Y semisum below lower limit",
    "y_sum_high": "Y semisum above upper limit",
    "y_dif_low": "Y semidifference below lower limit",
    "y_dif_high": "Y semidifference above upper limit",
}
TASK3_PLANE_COMBINATION_LIMIT_KEYS: tuple[str, ...] = tuple(
    TASK3_PLANE_COMBINATION_LIMIT_LABELS
)
TASK3_PLANE_SELF_LIMIT_LABELS: dict[str, str] = {
    "q_sum_sum_low": "Plane Q_sum below lower limit",
    "q_sum_sum_high": "Plane Q_sum above upper limit",
    "q_dif_sum_low": "Plane Q_dif below lower limit",
    "q_dif_sum_high": "Plane Q_dif above upper limit",
    "t_sum_sum_low": "Plane T_sum below lower limit",
    "t_sum_sum_high": "Plane T_sum above upper limit",
    "t_dif_sum_low": "Plane T_dif below lower limit",
    "t_dif_sum_high": "Plane T_dif above upper limit",
    "y_sum_low": "Plane Y below lower limit",
    "y_sum_high": "Plane Y above upper limit",
}
TASK3_PLANE_SELF_LIMIT_KEYS: tuple[str, ...] = tuple(
    TASK3_PLANE_SELF_LIMIT_LABELS
)
TASK3_PLANE_SELF_OBSERVABLE_LIMIT_KEYS: dict[str, tuple[str, str]] = {
    "q_sum_sum": ("q_sum_sum_low", "q_sum_sum_high"),
    "q_dif_sum": ("q_dif_sum_low", "q_dif_sum_high"),
    "t_sum_sum": ("t_sum_sum_low", "t_sum_sum_high"),
    "t_dif_sum": ("t_dif_sum_low", "t_dif_sum_high"),
    "y_sum": ("y_sum_low", "y_sum_high"),
}

def collect_task3_plane_final_map(df: pd.DataFrame) -> dict[int, dict[str, str]]:
    """Return the available plane-level final columns grouped by plane."""
    plane_map: dict[int, dict[str, str]] = {}
    for plane in range(1, 5):
        cols = {
            "T_sum": f"p{plane}_tsum",
            "T_dif": f"p{plane}_tdif",
            "Q_sum": f"p{plane}_qsum",
            "Q_dif": f"p{plane}_qdif",
            "Y": f"p{plane}_ypos",
        }
        if all(col in df.columns for col in cols.values()):
            plane_map[plane] = cols
    return plane_map

def normalize_task3_plane_component_blocks(
    df_input: pd.DataFrame,
    *,
    snapshot_originals=None,
    apply_changes: bool = True,
) -> dict[str, int]:
    """Zero each final plane block when any core Q/T component is zero."""
    plane_map = collect_task3_plane_final_map(df_input)
    if not plane_map:
        return {
            "rows_affected": 0,
            "values_zeroed": 0,
            "planes_affected": 0,
        }

    plane_keys = sorted(plane_map)
    q_sum_cols = [plane_map[plane]["Q_sum"] for plane in plane_keys]
    q_dif_cols = [plane_map[plane]["Q_dif"] for plane in plane_keys]
    t_sum_cols = [plane_map[plane]["T_sum"] for plane in plane_keys]
    t_dif_cols = [plane_map[plane]["T_dif"] for plane in plane_keys]
    y_cols = [plane_map[plane]["Y"] for plane in plane_keys]

    q_sum_values = df_input.loc[:, q_sum_cols].to_numpy(copy=True)
    q_dif_values = df_input.loc[:, q_dif_cols].to_numpy(copy=True)
    t_sum_values = df_input.loc[:, t_sum_cols].to_numpy(copy=True)
    t_dif_values = df_input.loc[:, t_dif_cols].to_numpy(copy=True)
    y_values = df_input.loc[:, y_cols].to_numpy(copy=True)

    any_core_zero = (
        (q_sum_values == 0)
        | (q_dif_values == 0)
        | (t_sum_values == 0)
        | (t_dif_values == 0)
    )
    all_core_zero = (
        (q_sum_values == 0)
        & (q_dif_values == 0)
        & (t_sum_values == 0)
        & (t_dif_values == 0)
    )
    partial_zero = any_core_zero & ~all_core_zero

    if snapshot_originals is not None:
        changed_cols: list[str] = []
        for idx, should_zero in enumerate(np.any(partial_zero, axis=0)):
            if not should_zero:
                continue
            changed_cols.extend(
                (
                    q_sum_cols[idx],
                    q_dif_cols[idx],
                    t_sum_cols[idx],
                    t_dif_cols[idx],
                    y_cols[idx],
                )
            )
        if changed_cols:
            snapshot_originals(df_input, changed_cols)

    values_zeroed = 0
    for idx in range(len(plane_keys)):
        plane_mask = partial_zero[:, idx]
        if not np.any(plane_mask):
            continue
        values_zeroed += int(np.count_nonzero(q_sum_values[plane_mask, idx]))
        values_zeroed += int(np.count_nonzero(q_dif_values[plane_mask, idx]))
        values_zeroed += int(np.count_nonzero(t_sum_values[plane_mask, idx]))
        values_zeroed += int(np.count_nonzero(t_dif_values[plane_mask, idx]))
        values_zeroed += int(np.count_nonzero(y_values[plane_mask, idx]))

    if apply_changes:
        q_sum_values[any_core_zero] = 0
        q_dif_values[any_core_zero] = 0
        t_sum_values[any_core_zero] = 0
        t_dif_values[any_core_zero] = 0
        y_values[any_core_zero] = 0

        df_input.loc[:, q_sum_cols] = q_sum_values
        df_input.loc[:, q_dif_cols] = q_dif_values
        df_input.loc[:, t_sum_cols] = t_sum_values
        df_input.loc[:, t_dif_cols] = t_dif_values
        df_input.loc[:, y_cols] = y_values
    return {
        "rows_affected": int(np.count_nonzero(np.any(partial_zero, axis=1))),
        "values_zeroed": int(values_zeroed),
        "planes_affected": int(np.count_nonzero(np.any(partial_zero, axis=0))),
    }


def _task3_plane_order_key(plane_key: int) -> tuple[int]:
    return (plane_key,)

def apply_task3_plane_combination_filter(
    df_input: pd.DataFrame,
    *,
    plane_q_sum_sum_left: float,
    plane_q_sum_sum_right: float,
    plane_q_dif_sum_threshold: float,
    plane_t_sum_sum_left: float,
    plane_t_sum_sum_right: float,
    plane_t_dif_sum_threshold: float,
    plane_y_sum_left: float,
    plane_y_sum_right: float,
    detector_q_sum_sum_left: float,
    detector_q_sum_sum_right: float,
    detector_q_sum_dif_threshold: float,
    detector_q_dif_sum_threshold: float,
    detector_q_dif_dif_threshold: float,
    detector_t_sum_sum_left: float,
    detector_t_sum_sum_right: float,
    detector_t_sum_dif_threshold: float,
    detector_t_dif_sum_threshold: float,
    detector_t_dif_dif_threshold: float,
    detector_y_sum_left: float,
    detector_y_sum_right: float,
    detector_y_dif_threshold: float,
    apply_changes: bool = True,
    eligible_planes: np.ndarray | None = None,
) -> dict[str, object]:
    """
    Apply the final Task 3 plane-consistency filter in one offender pass.

    Same-plane bounds (`plane_combination_plane_*`) create forced offender
    planes. Distinct-plane detector bounds (`plane_combination_detector_*`)
    create failed edges. Per event, forced planes are kept and the exact
    minimum-cardinality additional offender set is selected to cover the
    remaining failed detector edges. Plane blocks are zeroed only once, after
    the combined selection is resolved.
    """
    plane_map = collect_task3_plane_final_map(df_input)
    detector_limit_keys = TASK3_PLANE_COMBINATION_LIMIT_KEYS
    plane_limit_keys = TASK3_PLANE_SELF_LIMIT_KEYS
    plane_observable_keys = tuple(TASK3_PLANE_SELF_OBSERVABLE_LIMIT_KEYS)
    n_rows = len(df_input)
    if not plane_map:
        return {
            "input_rows": n_rows,
            "tracked_plane_count": len(plane_map),
            "valid_pair_observations": 0,
            "failed_pair_any": 0,
            "failed_pair_q_sum_sum": 0,
            "failed_pair_q_sum_dif": 0,
            "failed_pair_q_dif_sum": 0,
            "failed_pair_q_dif_dif": 0,
            "failed_pair_t_sum_sum": 0,
            "failed_pair_t_sum_dif": 0,
            "failed_pair_t_dif_sum": 0,
            "failed_pair_t_dif_dif": 0,
            "failed_pair_y_sum": 0,
            "failed_pair_y_dif": 0,
            **{f"failed_pair_{limit_key}": 0 for limit_key in detector_limit_keys},
            "plane_candidate_observations": {
                observable_key: 0 for observable_key in plane_observable_keys
            },
            "plane_failed_limits": {
                limit_key: 0 for limit_key in plane_limit_keys
            },
            "plane_rows_failed_limits": {
                limit_key: 0 for limit_key in plane_limit_keys
            },
            "plane_rows_affected": 0,
            "detector_rows_affected": 0,
            "rows_affected": 0,
            "values_zeroed": 0,
            "flagged_rows": 0,
            **{f"rows_failed_{limit_key}": 0 for limit_key in detector_limit_keys},
            "selected_offender_planes": 0,
            "rows_with_multiple_offenders": 0,
            "max_failed_pairs_in_row": 0,
            "max_selected_offenders_in_row": 0,
            "selected_offender_cardinality_counts": {
                selected_count: 0
                for selected_count in TASK3_SELECTED_OFFENDER_CARDINALITY_VALUES
            },
            "selected_offender_counts": {
                plane_key: 0 for plane_key in TASK3_PLANE_KEYS
            },
            "selected_offender_count_by_row": pd.Series(0, index=df_input.index, dtype=int),
            "resolution_exact_by_row": pd.Series(True, index=df_input.index, dtype=bool),
            "selected_offender_mask_by_plane": {
                plane_key: pd.Series(False, index=df_input.index, dtype=bool)
                for plane_key in TASK3_PLANE_KEYS
            },
        }

    plane_fail_masks = {
        plane_key: np.zeros(n_rows, dtype=bool)
        for plane_key in TASK3_PLANE_KEYS
    }
    summary = {
        "input_rows": n_rows,
        "tracked_plane_count": len(plane_map),
        "valid_pair_observations": 0,
        "failed_pair_any": 0,
        "failed_pair_q_sum_sum": 0,
        "failed_pair_q_sum_dif": 0,
        "failed_pair_q_dif_sum": 0,
        "failed_pair_q_dif_dif": 0,
        "failed_pair_t_sum_sum": 0,
        "failed_pair_t_sum_dif": 0,
        "failed_pair_t_dif_sum": 0,
        "failed_pair_t_dif_dif": 0,
        "failed_pair_y_sum": 0,
        "failed_pair_y_dif": 0,
        **{f"failed_pair_{limit_key}": 0 for limit_key in detector_limit_keys},
        "plane_candidate_observations": {
            observable_key: 0 for observable_key in plane_observable_keys
        },
        "plane_failed_limits": {
            limit_key: 0 for limit_key in plane_limit_keys
        },
        "plane_rows_failed_limits": {
            limit_key: 0 for limit_key in plane_limit_keys
        },
        "plane_rows_affected": 0,
        "detector_rows_affected": 0,
        "rows_affected": 0,
        "values_zeroed": 0,
        "flagged_rows": 0,
        **{f"rows_failed_{limit_key}": 0 for limit_key in detector_limit_keys},
        "selected_offender_planes": 0,
        "rows_with_multiple_offenders": 0,
        "max_failed_pairs_in_row": 0,
        "max_selected_offenders_in_row": 0,
        "selected_offender_cardinality_counts": {
            selected_count: 0
            for selected_count in TASK3_SELECTED_OFFENDER_CARDINALITY_VALUES
        },
    }
    row_failed_edges: dict[int, list[tuple[int, int, float]]] = {}
    row_forced_planes: dict[int, set[int]] = {}
    offender_hit_counts = {
        plane_key: 0
        for plane_key in TASK3_PLANE_KEYS
    }
    row_limit_fail_masks = {
        limit_key: np.zeros(n_rows, dtype=bool)
        for limit_key in detector_limit_keys
    }
    row_plane_limit_fail_masks = {
        limit_key: np.zeros(n_rows, dtype=bool)
        for limit_key in plane_limit_keys
    }
    row_detector_failure_any = np.zeros(n_rows, dtype=bool)
    row_plane_failure_any = np.zeros(n_rows, dtype=bool)
    selected_offender_count_by_row = np.zeros(n_rows, dtype=int)
    resolution_exact_by_row = np.ones(n_rows, dtype=bool)

    plane_q_dif_sum_abs = abs(float(plane_q_dif_sum_threshold))
    plane_t_dif_sum_abs = abs(float(plane_t_dif_sum_threshold))

    detector_q_sum_dif_abs = abs(float(detector_q_sum_dif_threshold))
    detector_q_dif_sum_abs = abs(float(detector_q_dif_sum_threshold))
    detector_q_dif_dif_abs = abs(float(detector_q_dif_dif_threshold))
    detector_t_sum_dif_abs = abs(float(detector_t_sum_dif_threshold))
    detector_t_dif_sum_abs = abs(float(detector_t_dif_sum_threshold))
    detector_t_dif_dif_abs = abs(float(detector_t_dif_dif_threshold))
    detector_y_dif_abs = abs(float(detector_y_dif_threshold))

    for plane_key in sorted(plane_map):
        cols = plane_map[plane_key]
        q_sum = pd.to_numeric(df_input[cols["Q_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        q_dif = pd.to_numeric(df_input[cols["Q_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_sum = pd.to_numeric(df_input[cols["T_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_dif = pd.to_numeric(df_input[cols["T_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        y = pd.to_numeric(df_input[cols["Y"]], errors="coerce").fillna(0).to_numpy(dtype=float)

        valid_q_sum = np.isfinite(q_sum) & (q_sum != 0)
        valid_q_dif = np.isfinite(q_dif) & (q_dif != 0)
        valid_t_sum = np.isfinite(t_sum) & (t_sum != 0)
        valid_t_dif = np.isfinite(t_dif) & (t_dif != 0)
        valid_y = np.isfinite(y) & (y != 0)

        if eligible_planes is not None:
            eligible = (eligible_planes & (1 << (plane_key - 1))) != 0
            valid_q_sum = valid_q_dif = valid_t_sum = valid_t_dif = valid_y = eligible

        fail_q_sum_sum_low = valid_q_sum & (q_sum < float(plane_q_sum_sum_left))
        fail_q_sum_sum_high = valid_q_sum & (q_sum > float(plane_q_sum_sum_right))
        fail_q_dif_sum_low = valid_q_dif & (q_dif < -plane_q_dif_sum_abs)
        fail_q_dif_sum_high = valid_q_dif & (q_dif > plane_q_dif_sum_abs)
        fail_t_sum_sum_low = valid_t_sum & (t_sum < float(plane_t_sum_sum_left))
        fail_t_sum_sum_high = valid_t_sum & (t_sum > float(plane_t_sum_sum_right))
        fail_t_dif_sum_low = valid_t_dif & (t_dif < -plane_t_dif_sum_abs)
        fail_t_dif_sum_high = valid_t_dif & (t_dif > plane_t_dif_sum_abs)
        fail_y_sum_low = valid_y & (y < float(plane_y_sum_left))
        fail_y_sum_high = valid_y & (y > float(plane_y_sum_right))

        summary["plane_candidate_observations"]["q_sum_sum"] += int(np.count_nonzero(valid_q_sum))
        summary["plane_candidate_observations"]["q_dif_sum"] += int(np.count_nonzero(valid_q_dif))
        summary["plane_candidate_observations"]["t_sum_sum"] += int(np.count_nonzero(valid_t_sum))
        summary["plane_candidate_observations"]["t_dif_sum"] += int(np.count_nonzero(valid_t_dif))
        summary["plane_candidate_observations"]["y_sum"] += int(np.count_nonzero(valid_y))

        plane_fail_masks_by_limit = {
            "q_sum_sum_low": fail_q_sum_sum_low,
            "q_sum_sum_high": fail_q_sum_sum_high,
            "q_dif_sum_low": fail_q_dif_sum_low,
            "q_dif_sum_high": fail_q_dif_sum_high,
            "t_sum_sum_low": fail_t_sum_sum_low,
            "t_sum_sum_high": fail_t_sum_sum_high,
            "t_dif_sum_low": fail_t_dif_sum_low,
            "t_dif_sum_high": fail_t_dif_sum_high,
            "y_sum_low": fail_y_sum_low,
            "y_sum_high": fail_y_sum_high,
        }
        fail_any = np.zeros(n_rows, dtype=bool)
        for limit_key, limit_fail_mask in plane_fail_masks_by_limit.items():
            summary["plane_failed_limits"][limit_key] += int(np.count_nonzero(limit_fail_mask))
            row_plane_limit_fail_masks[limit_key] |= limit_fail_mask
            fail_any |= limit_fail_mask
        row_plane_failure_any |= fail_any

        for row_pos in np.flatnonzero(fail_any):
            row_forced_planes.setdefault(int(row_pos), set()).add(plane_key)

    for plane_a, plane_b in combinations(sorted(plane_map), 2):
        cols_a = plane_map[plane_a]
        cols_b = plane_map[plane_b]
        q_sum_a = pd.to_numeric(df_input[cols_a["Q_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        q_sum_b = pd.to_numeric(df_input[cols_b["Q_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        q_dif_a = pd.to_numeric(df_input[cols_a["Q_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        q_dif_b = pd.to_numeric(df_input[cols_b["Q_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_sum_a = pd.to_numeric(df_input[cols_a["T_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_sum_b = pd.to_numeric(df_input[cols_b["T_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_dif_a = pd.to_numeric(df_input[cols_a["T_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        t_dif_b = pd.to_numeric(df_input[cols_b["T_dif"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        y_a = pd.to_numeric(df_input[cols_a["Y"]], errors="coerce").fillna(0).to_numpy(dtype=float)
        y_b = pd.to_numeric(df_input[cols_b["Y"]], errors="coerce").fillna(0).to_numpy(dtype=float)

        valid_mask = (
            np.isfinite(q_sum_a)
            & np.isfinite(q_sum_b)
            & np.isfinite(q_dif_a)
            & np.isfinite(q_dif_b)
            & np.isfinite(t_sum_a)
            & np.isfinite(t_sum_b)
            & np.isfinite(t_dif_a)
            & np.isfinite(t_dif_b)
            & np.isfinite(y_a)
            & np.isfinite(y_b)
            & (q_sum_a != 0)
            & (q_sum_b != 0)
            & (q_dif_a != 0)
            & (q_dif_b != 0)
            & (t_sum_a != 0)
            & (t_sum_b != 0)
            & (t_dif_a != 0)
            & (t_dif_b != 0)
            & (y_a != 0)
            & (y_b != 0)
        )
        if eligible_planes is not None:
            required = (1 << (plane_a - 1)) | (1 << (plane_b - 1))
            valid_mask = (eligible_planes & required) == required
        if not np.any(valid_mask):
            continue

        summary["valid_pair_observations"] += int(np.count_nonzero(valid_mask))
        pair_q_sum_sum = 0.5 * (q_sum_a + q_sum_b)
        pair_q_sum_dif = 0.5 * (q_sum_a - q_sum_b)
        pair_q_dif_sum = 0.5 * (q_dif_a + q_dif_b)
        pair_q_dif_dif = 0.5 * (q_dif_a - q_dif_b)
        pair_t_sum_sum = 0.5 * (t_sum_a + t_sum_b)
        pair_t_sum_dif = 0.5 * (t_sum_a - t_sum_b)
        pair_t_dif_sum = 0.5 * (t_dif_a + t_dif_b)
        pair_t_dif_dif = 0.5 * (t_dif_a - t_dif_b)
        pair_y_sum = 0.5 * (y_a + y_b)
        pair_y_dif = 0.5 * (y_a - y_b)

        fail_q_sum_sum_low = valid_mask & (pair_q_sum_sum < float(detector_q_sum_sum_left))
        fail_q_sum_sum_high = valid_mask & (pair_q_sum_sum > float(detector_q_sum_sum_right))
        fail_q_sum_sum = fail_q_sum_sum_low | fail_q_sum_sum_high
        fail_q_sum_dif_low = valid_mask & (pair_q_sum_dif < -detector_q_sum_dif_abs)
        fail_q_sum_dif_high = valid_mask & (pair_q_sum_dif > detector_q_sum_dif_abs)
        fail_q_sum_dif = fail_q_sum_dif_low | fail_q_sum_dif_high
        fail_q_dif_sum_low = valid_mask & (pair_q_dif_sum < -detector_q_dif_sum_abs)
        fail_q_dif_sum_high = valid_mask & (pair_q_dif_sum > detector_q_dif_sum_abs)
        fail_q_dif_sum = fail_q_dif_sum_low | fail_q_dif_sum_high
        fail_q_dif_dif_low = valid_mask & (pair_q_dif_dif < -detector_q_dif_dif_abs)
        fail_q_dif_dif_high = valid_mask & (pair_q_dif_dif > detector_q_dif_dif_abs)
        fail_q_dif_dif = fail_q_dif_dif_low | fail_q_dif_dif_high
        fail_t_sum_sum_low = valid_mask & (pair_t_sum_sum < float(detector_t_sum_sum_left))
        fail_t_sum_sum_high = valid_mask & (pair_t_sum_sum > float(detector_t_sum_sum_right))
        fail_t_sum_sum = fail_t_sum_sum_low | fail_t_sum_sum_high
        fail_t_sum_dif_low = valid_mask & (pair_t_sum_dif < -detector_t_sum_dif_abs)
        fail_t_sum_dif_high = valid_mask & (pair_t_sum_dif > detector_t_sum_dif_abs)
        fail_t_sum_dif = fail_t_sum_dif_low | fail_t_sum_dif_high
        fail_t_dif_sum_low = valid_mask & (pair_t_dif_sum < -detector_t_dif_sum_abs)
        fail_t_dif_sum_high = valid_mask & (pair_t_dif_sum > detector_t_dif_sum_abs)
        fail_t_dif_sum = fail_t_dif_sum_low | fail_t_dif_sum_high
        fail_t_dif_dif_low = valid_mask & (pair_t_dif_dif < -detector_t_dif_dif_abs)
        fail_t_dif_dif_high = valid_mask & (pair_t_dif_dif > detector_t_dif_dif_abs)
        fail_t_dif_dif = fail_t_dif_dif_low | fail_t_dif_dif_high
        fail_y_sum_low = valid_mask & (pair_y_sum < float(detector_y_sum_left))
        fail_y_sum_high = valid_mask & (pair_y_sum > float(detector_y_sum_right))
        fail_y_sum = fail_y_sum_low | fail_y_sum_high
        fail_y_dif_low = valid_mask & (pair_y_dif < -detector_y_dif_abs)
        fail_y_dif_high = valid_mask & (pair_y_dif > detector_y_dif_abs)
        fail_y_dif = fail_y_dif_low | fail_y_dif_high

        fail_masks_by_limit = {
            "q_sum_sum_low": fail_q_sum_sum_low,
            "q_sum_sum_high": fail_q_sum_sum_high,
            "q_sum_dif_low": fail_q_sum_dif_low,
            "q_sum_dif_high": fail_q_sum_dif_high,
            "q_dif_sum_low": fail_q_dif_sum_low,
            "q_dif_sum_high": fail_q_dif_sum_high,
            "q_dif_dif_low": fail_q_dif_dif_low,
            "q_dif_dif_high": fail_q_dif_dif_high,
            "t_sum_sum_low": fail_t_sum_sum_low,
            "t_sum_sum_high": fail_t_sum_sum_high,
            "t_sum_dif_low": fail_t_sum_dif_low,
            "t_sum_dif_high": fail_t_sum_dif_high,
            "t_dif_sum_low": fail_t_dif_sum_low,
            "t_dif_sum_high": fail_t_dif_sum_high,
            "t_dif_dif_low": fail_t_dif_dif_low,
            "t_dif_dif_high": fail_t_dif_dif_high,
            "y_sum_low": fail_y_sum_low,
            "y_sum_high": fail_y_sum_high,
            "y_dif_low": fail_y_dif_low,
            "y_dif_high": fail_y_dif_high,
        }
        fail_any = (
            fail_q_sum_sum
            | fail_q_sum_dif
            | fail_q_dif_sum
            | fail_q_dif_dif
            | fail_t_sum_sum
            | fail_t_sum_dif
            | fail_t_dif_sum
            | fail_t_dif_dif
            | fail_y_sum
            | fail_y_dif
        )

        summary["failed_pair_q_sum_sum"] += int(np.count_nonzero(fail_q_sum_sum))
        summary["failed_pair_q_sum_dif"] += int(np.count_nonzero(fail_q_sum_dif))
        summary["failed_pair_q_dif_sum"] += int(np.count_nonzero(fail_q_dif_sum))
        summary["failed_pair_q_dif_dif"] += int(np.count_nonzero(fail_q_dif_dif))
        summary["failed_pair_t_sum_sum"] += int(np.count_nonzero(fail_t_sum_sum))
        summary["failed_pair_t_sum_dif"] += int(np.count_nonzero(fail_t_sum_dif))
        summary["failed_pair_t_dif_sum"] += int(np.count_nonzero(fail_t_dif_sum))
        summary["failed_pair_t_dif_dif"] += int(np.count_nonzero(fail_t_dif_dif))
        summary["failed_pair_y_sum"] += int(np.count_nonzero(fail_y_sum))
        summary["failed_pair_y_dif"] += int(np.count_nonzero(fail_y_dif))
        for limit_key, limit_fail_mask in fail_masks_by_limit.items():
            summary[f"failed_pair_{limit_key}"] += int(np.count_nonzero(limit_fail_mask))
            row_limit_fail_masks[limit_key] |= limit_fail_mask
        summary["failed_pair_any"] += int(np.count_nonzero(fail_any))
        row_detector_failure_any |= fail_any

        if np.any(fail_any):
            q_sum_sum_width = max(abs(float(detector_q_sum_sum_right) - float(detector_q_sum_sum_left)), 1e-9)
            q_sum_dif_scale = max(abs(float(detector_q_sum_dif_threshold)), 1e-9)
            q_dif_sum_scale = max(abs(float(detector_q_dif_sum_threshold)), 1e-9)
            q_dif_dif_scale = max(abs(float(detector_q_dif_dif_threshold)), 1e-9)
            t_sum_sum_width = max(abs(float(detector_t_sum_sum_right) - float(detector_t_sum_sum_left)), 1e-9)
            t_sum_dif_scale = max(abs(float(detector_t_sum_dif_threshold)), 1e-9)
            t_dif_sum_scale = max(abs(float(detector_t_dif_sum_threshold)), 1e-9)
            t_dif_dif_scale = max(abs(float(detector_t_dif_dif_threshold)), 1e-9)
            y_sum_width = max(abs(float(detector_y_sum_right) - float(detector_y_sum_left)), 1e-9)
            y_dif_scale = max(abs(float(detector_y_dif_threshold)), 1e-9)

            q_sum_sum_excess = np.maximum.reduce(
                [
                    np.zeros_like(pair_q_sum_sum, dtype=float),
                    float(detector_q_sum_sum_left) - pair_q_sum_sum,
                    pair_q_sum_sum - float(detector_q_sum_sum_right),
                ]
            ) / q_sum_sum_width
            q_sum_dif_excess = (
                np.maximum(np.abs(pair_q_sum_dif) - abs(float(detector_q_sum_dif_threshold)), 0.0)
                / q_sum_dif_scale
            )
            q_dif_sum_excess = (
                np.maximum(np.abs(pair_q_dif_sum) - abs(float(detector_q_dif_sum_threshold)), 0.0)
                / q_dif_sum_scale
            )
            q_dif_dif_excess = (
                np.maximum(np.abs(pair_q_dif_dif) - abs(float(detector_q_dif_dif_threshold)), 0.0)
                / q_dif_dif_scale
            )
            t_sum_sum_excess = np.maximum.reduce(
                [
                    np.zeros_like(pair_t_sum_sum, dtype=float),
                    float(detector_t_sum_sum_left) - pair_t_sum_sum,
                    pair_t_sum_sum - float(detector_t_sum_sum_right),
                ]
            ) / t_sum_sum_width
            t_sum_dif_excess = (
                np.maximum(np.abs(pair_t_sum_dif) - abs(float(detector_t_sum_dif_threshold)), 0.0)
                / t_sum_dif_scale
            )
            t_dif_sum_excess = (
                np.maximum(np.abs(pair_t_dif_sum) - abs(float(detector_t_dif_sum_threshold)), 0.0)
                / t_dif_sum_scale
            )
            t_dif_dif_excess = (
                np.maximum(np.abs(pair_t_dif_dif) - abs(float(detector_t_dif_dif_threshold)), 0.0)
                / t_dif_dif_scale
            )
            y_sum_excess = np.maximum.reduce(
                [
                    np.zeros_like(pair_y_sum, dtype=float),
                    float(detector_y_sum_left) - pair_y_sum,
                    pair_y_sum - float(detector_y_sum_right),
                ]
            ) / y_sum_width
            y_dif_excess = (
                np.maximum(np.abs(pair_y_dif) - abs(float(detector_y_dif_threshold)), 0.0)
                / y_dif_scale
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
                + y_sum_excess
                + y_dif_excess
            )
            pair_severity = np.where(fail_any, pair_severity, 0.0)
            pair_severity = np.where(fail_any & (pair_severity <= 0), 1.0, pair_severity)
            for row_pos in np.flatnonzero(fail_any):
                row_failed_edges.setdefault(int(row_pos), []).append(
                    (plane_a, plane_b, float(pair_severity[row_pos]))
                )

    flagged_row_positions = sorted(set(row_failed_edges) | set(row_forced_planes))
    any_row_affected = np.zeros(n_rows, dtype=bool)
    summary["flagged_rows"] = len(flagged_row_positions)
    summary["plane_rows_affected"] = int(np.count_nonzero(row_plane_failure_any))
    summary["detector_rows_affected"] = int(np.count_nonzero(row_detector_failure_any))

    for row_pos in flagged_row_positions:
        forced_planes = sorted(
            row_forced_planes.get(row_pos, set()),
            key=_task3_plane_order_key,
        )
        edge_list = row_failed_edges.get(row_pos, [])
        uncovered_edges = [
            (plane_a, plane_b, severity)
            for plane_a, plane_b, severity in edge_list
            if plane_a not in forced_planes and plane_b not in forced_planes
        ]
        selected_planes = forced_planes + select_exact_minimum_vertex_cover(
            uncovered_edges,
            _task3_plane_order_key,
        )
        selected_plane_set = set(selected_planes)
        unresolved_edges = [
            (plane_a, plane_b, severity)
            for plane_a, plane_b, severity in edge_list
            if plane_a not in selected_plane_set and plane_b not in selected_plane_set
        ]
        resolution_exact_by_row[row_pos] = len(unresolved_edges) == 0

        summary["max_failed_pairs_in_row"] = max(
            summary["max_failed_pairs_in_row"],
            len(edge_list) + len(forced_planes),
        )
        summary["max_selected_offenders_in_row"] = max(
            summary["max_selected_offenders_in_row"],
            len(selected_planes),
        )
        summary["selected_offender_planes"] += len(selected_planes)
        if len(selected_planes) > 1:
            summary["rows_with_multiple_offenders"] += 1
        summary["selected_offender_cardinality_counts"][len(selected_planes)] = (
            int(summary["selected_offender_cardinality_counts"].get(len(selected_planes), 0)) + 1
        )
        selected_offender_count_by_row[row_pos] = len(selected_planes)
        for plane_key in selected_planes:
            plane_fail_masks[plane_key][row_pos] = True
            offender_hit_counts[plane_key] += 1

    summary["selected_offender_cardinality_counts"][0] = max(
        int(summary["input_rows"]) - int(summary["flagged_rows"]),
        0,
    )
    for limit_key, row_fail_mask in row_limit_fail_masks.items():
        summary[f"rows_failed_{limit_key}"] = int(np.count_nonzero(row_fail_mask))
    for limit_key, row_fail_mask in row_plane_limit_fail_masks.items():
        summary["plane_rows_failed_limits"][limit_key] = int(np.count_nonzero(row_fail_mask))

    for plane_key in plane_map:
        fail_mask = plane_fail_masks[plane_key]
        if not np.any(fail_mask):
            continue
        cols = plane_map[plane_key]
        for variable_name in ("T_sum", "T_dif", "Q_sum", "Q_dif", "Y"):
            values = pd.to_numeric(df_input[cols[variable_name]], errors="coerce").fillna(0)
            summary["values_zeroed"] += int((values[fail_mask] != 0).sum())
        any_row_affected |= fail_mask
        if apply_changes:
            # Legacy destructive mode only; final working_df calls use apply_changes=False.
            df_input.loc[fail_mask, list(cols.values())] = 0

    summary["rows_affected"] = int(np.count_nonzero(any_row_affected))
    top_offenders = sorted(
        (
            (plane_key, count)
            for plane_key, count in offender_hit_counts.items()
            if count > 0
        ),
        key=lambda item: (-item[1], *_task3_plane_order_key(item[0])),
    )[:8]
    if top_offenders:
        top_offenders_str = ", ".join(
            f"P{plane}:{count}"
            for plane, count in top_offenders
        )
        print(
            "[plane-combination-offenders] "
            f"flagged_rows={summary['flagged_rows']} "
            f"plane_rows={summary['plane_rows_affected']} "
            f"detector_rows={summary['detector_rows_affected']} "
            f"selected_offenders={summary['selected_offender_planes']} "
            f"multi_offender_rows={summary['rows_with_multiple_offenders']} "
            f"max_failed_pairs_in_row={summary['max_failed_pairs_in_row']} "
            f"top={top_offenders_str}"
        )

    summary["selected_offender_mask_by_plane"] = {
        plane_key: pd.Series(plane_fail_masks.get(plane_key, np.zeros(len(df_input), dtype=bool)), index=df_input.index, dtype=bool)
        for plane_key in TASK3_PLANE_KEYS
    }
    summary["selected_offender_counts"] = {
        plane_key: int(offender_hit_counts.get(plane_key, 0))
        for plane_key in TASK3_PLANE_KEYS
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

