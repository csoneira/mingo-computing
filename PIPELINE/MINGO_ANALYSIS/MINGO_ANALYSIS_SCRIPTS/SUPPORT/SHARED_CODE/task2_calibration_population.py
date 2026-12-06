"""Task 2 calibration subsamples and their temporary charge selections.

These functions select the calibration population. The production acceptance
masks are applied separately.
"""

from collections.abc import Iterable

import numpy as np
import pandas as pd


def _task2_active_strip_matrix_from_raw(df: pd.DataFrame) -> dict[int, np.ndarray]:
    """Return active strips using finite, non-zero raw strip Q_sum values."""
    n_rows = len(df)
    active_by_plane: dict[int, np.ndarray] = {}
    for plane in range(1, 5):
        strip_masks: list[np.ndarray] = []
        for strip in range(1, 5):
            raw_columns = (
                f"p{plane}_s{strip}_ef_q",
                f"p{plane}_s{strip}_eb_q",
                f"p{plane}_s{strip}_ef_t",
                f"p{plane}_s{strip}_eb_t",
            )
            if not all(col in df.columns for col in raw_columns):
                strip_masks.append(np.zeros(n_rows, dtype=bool))
                continue
            qsum_values = _task2_plane_strip_qsum_from_raw(df, plane)[:, strip - 1]
            active_mask = np.isfinite(qsum_values) & (qsum_values != 0)
            strip_masks.append(active_mask)
        active_by_plane[plane] = np.column_stack(strip_masks)
    return active_by_plane


def _task2_active_strip_matrix_from_components(df: pd.DataFrame) -> dict[int, np.ndarray]:
    """Return per-plane active-strip matrices from strip-component columns."""
    n_rows = len(df)
    active_by_plane: dict[int, np.ndarray] = {}
    strip_map = _task2_strip_component_columns_map(df)
    for plane in range(1, 5):
        strip_masks: list[np.ndarray] = []
        for strip in range(1, 5):
            cols = strip_map.get((plane, strip))
            if cols is None:
                strip_masks.append(np.zeros(n_rows, dtype=bool))
                continue
            qsum_values = pd.to_numeric(df[cols["Q_sum"]], errors="coerce").fillna(0).to_numpy(dtype=float)
            active_mask = np.isfinite(qsum_values) & (qsum_values != 0)
            strip_masks.append(active_mask)
        active_by_plane[plane] = np.column_stack(strip_masks)
    return active_by_plane


def _task2_plane_topology_labels_from_active(active_by_plane: dict[int, np.ndarray]) -> dict[int, np.ndarray]:
    """Encode per-plane active-strip matrices as 4-bit topology labels."""
    topology_labels: dict[int, np.ndarray] = {}
    for plane, active_matrix in active_by_plane.items():
        if active_matrix.size == 0:
            topology_labels[plane] = np.array([], dtype=object)
            continue
        topology_labels[plane] = np.array(
            ["".join("1" if flag else "0" for flag in row) for row in active_matrix],
            dtype=object,
        )
    return topology_labels


def _task2_active_plane_combination_labels(
    active_by_plane: dict[int, np.ndarray],
) -> np.ndarray:
    """Return each event's exact active-plane label from a strip mask."""
    n_rows = len(active_by_plane[1])
    plane_active = {
        plane: np.any(active_by_plane[plane], axis=1)
        for plane in range(1, 5)
    }
    return np.asarray(
        [
            "".join(
                str(plane)
                for plane in range(1, 5)
                if plane_active[plane][row]
            )
            for row in range(n_rows)
        ],
        dtype=object,
    )


def _task2_exact_topology_mask_from_active(
    active_by_plane: dict[int, np.ndarray],
    *,
    plane_combinations: tuple[tuple[int, ...], ...],
    strip_topologies: tuple[str, ...],
    target_plane: int | None = None,
    target_strip: int | None = None,
) -> np.ndarray:
    """Build a topology mask from an explicitly chosen, unmodified strip mask."""
    allowed_plane_labels = {
        "".join(str(plane) for plane in combination)
        for combination in plane_combinations
    }
    active_plane_labels = _task2_active_plane_combination_labels(active_by_plane)
    keep_mask = np.isin(active_plane_labels, tuple(allowed_plane_labels))
    plane_active = {
        plane: np.any(active_by_plane[plane], axis=1)
        for plane in range(1, 5)
    }
    topology_labels = _task2_plane_topology_labels_from_active(active_by_plane)
    for plane in range(1, 5):
        keep_mask &= (~plane_active[plane]) | np.isin(
            topology_labels[plane], strip_topologies
        )
    if target_plane is not None and target_strip is not None:
        keep_mask &= active_by_plane[int(target_plane)][:, int(target_strip) - 1]
    return keep_mask


def _task2_plane_strip_qsum_from_raw(df: pd.DataFrame, plane: int) -> np.ndarray:
    """Return per-strip Q_sum matrix (N x 4) for one plane from raw front/back columns."""
    n_rows = len(df)
    strip_qsum: list[np.ndarray] = []
    for strip in range(1, 5):
        qf_col = f"p{plane}_s{strip}_ef_q"
        qb_col = f"p{plane}_s{strip}_eb_q"
        if qf_col not in df.columns or qb_col not in df.columns:
            strip_qsum.append(np.zeros(n_rows, dtype=float))
            continue
        qf_values = pd.to_numeric(df[qf_col], errors="coerce").fillna(0).to_numpy(dtype=float)
        qb_values = pd.to_numeric(df[qb_col], errors="coerce").fillna(0).to_numpy(dtype=float)
        qsum_values = 0.5 * (qf_values + qb_values)
        strip_qsum.append(np.where(np.isfinite(qsum_values), qsum_values, 0.0))
    return np.column_stack(strip_qsum)


def _task2_validate_strip_topologies(configured_topologies: Iterable[object]) -> tuple[str, ...]:
    topologies = tuple(str(value).strip() for value in configured_topologies)
    if not topologies or any(len(value) != 4 or set(value).difference({"0", "1"}) for value in topologies):
        raise ValueError("strip_topology must contain four-bit strings such as 1000 or 0110.")
    return topologies


def build_task2_initial_charge_gate_mask_from_raw(
    df: pd.DataFrame,
    *,
    detector_total_charge_min: float,
    active_plane_total_charge_min: float,
    highest_active_strip_charge_min: float,
) -> np.ndarray:
    """Apply the first river gate to every active plane, then to the detector."""
    n_rows = len(df)
    if n_rows == 0:
        return np.zeros(0, dtype=bool)
    active_by_plane = _task2_active_strip_matrix_from_raw(df)
    keep_mask = np.ones(n_rows, dtype=bool)
    any_active_plane = np.zeros(n_rows, dtype=bool)
    detector_total_charge = np.zeros(n_rows, dtype=float)
    for plane in range(1, 5):
        qsum_matrix = _task2_plane_strip_qsum_from_raw(df, plane)
        active_matrix = active_by_plane[plane]
        active_plane = np.any(active_matrix, axis=1)
        any_active_plane |= active_plane
        plane_total = np.sum(qsum_matrix, axis=1)
        detector_total_charge += plane_total
        highest_active_strip = np.max(
            np.where(active_matrix, qsum_matrix, -np.inf),
            axis=1,
        )
        keep_mask &= (
            ~active_plane
            | (
                (plane_total > float(active_plane_total_charge_min))
                & (highest_active_strip > float(highest_active_strip_charge_min))
            )
        )
    keep_mask &= any_active_plane
    keep_mask &= detector_total_charge > float(detector_total_charge_min)
    return keep_mask


def apply_task2_sequential_charge_zeroing(
    df: pd.DataFrame,
    *,
    charge_config: dict[str, object],
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Zero raw charge blocks in channel -> strip -> plane -> detector order."""
    n_rows = len(df)
    bounds = {
        level: (float(charge_config[level]["min"]), float(charge_config[level]["max"]))
        for level in ("channel", "strip", "plane", "detector")
    }

    def _raw_strip_columns(plane: int, strip: int) -> list[str]:
        return [
            f"p{plane}_s{strip}_ef_q",
            f"p{plane}_s{strip}_eb_q",
            f"p{plane}_s{strip}_ef_t",
            f"p{plane}_s{strip}_eb_t",
        ]

    def _channel_matrix() -> np.ndarray:
        columns: list[np.ndarray] = []
        for plane in range(1, 5):
            for strip in range(1, 5):
                for side in ("ef", "eb"):
                    column = f"p{plane}_s{strip}_{side}_q"
                    if column in df.columns:
                        values = pd.to_numeric(df[column], errors="coerce").to_numpy(dtype=float)
                    else:
                        values = np.zeros(n_rows, dtype=float)
                    columns.append(values)
        return np.column_stack(columns) if columns else np.empty((n_rows, 0), dtype=float)

    def _strip_matrix() -> np.ndarray:
        return np.column_stack([
            _task2_plane_strip_qsum_from_raw(df, plane)[:, strip - 1]
            for plane in range(1, 5)
            for strip in range(1, 5)
        ])

    def _plane_matrix() -> np.ndarray:
        strip_matrix = _strip_matrix()
        return np.column_stack([
            np.sum(strip_matrix[:, plane_index * 4:(plane_index + 1) * 4], axis=1)
            for plane_index in range(4)
        ])

    diagnostics: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    failure_counts: dict[str, int] = {}

    channel_pre = _channel_matrix()
    channel_failed_count = 0
    channel_min, channel_max = bounds["channel"]
    for plane in range(1, 5):
        for strip in range(1, 5):
            for side in ("ef", "eb"):
                q_column = f"p{plane}_s{strip}_{side}_q"
                t_column = f"p{plane}_s{strip}_{side}_t"
                if q_column not in df.columns:
                    continue
                values = pd.to_numeric(df[q_column], errors="coerce").to_numpy(dtype=float)
                active = np.isfinite(values) & (values != 0)
                failed = (~np.isfinite(values)) | (active & ((values < channel_min) | (values > channel_max)))
                if np.any(failed):
                    columns = [column for column in (q_column, t_column) if column in df.columns]
                    df.loc[failed, columns] = 0
                    channel_failed_count += int(np.count_nonzero(failed))
    diagnostics["channel"] = (channel_pre, _channel_matrix())
    failure_counts["channel"] = channel_failed_count

    # Recompute strip Q_sum only after failed channel charges/times are zeroed.
    strip_pre = _strip_matrix()
    strip_failed_count = 0
    strip_min, strip_max = bounds["strip"]
    for plane in range(1, 5):
        plane_strip_matrix = _task2_plane_strip_qsum_from_raw(df, plane)
        for strip in range(1, 5):
            values = plane_strip_matrix[:, strip - 1]
            active = np.isfinite(values) & (values != 0)
            failed = active & ((values < strip_min) | (values > strip_max))
            if np.any(failed):
                columns = [column for column in _raw_strip_columns(plane, strip) if column in df.columns]
                df.loc[failed, columns] = 0
                strip_failed_count += int(np.count_nonzero(failed))
    diagnostics["strip"] = (strip_pre, _strip_matrix())
    failure_counts["strip"] = strip_failed_count

    # Recompute plane totals only after failed strip blocks are zeroed.
    plane_pre = _plane_matrix()
    plane_failed_count = 0
    plane_min, plane_max = bounds["plane"]
    for plane_index, plane in enumerate(range(1, 5)):
        values = plane_pre[:, plane_index]
        active = np.isfinite(values) & (values != 0)
        failed = active & ((values < plane_min) | (values > plane_max))
        if np.any(failed):
            columns = [
                column
                for strip in range(1, 5)
                for column in _raw_strip_columns(plane, strip)
                if column in df.columns
            ]
            df.loc[failed, columns] = 0
            plane_failed_count += int(np.count_nonzero(failed))
    diagnostics["plane"] = (plane_pre, _plane_matrix())
    failure_counts["plane"] = plane_failed_count

    # Recompute detector totals only after failed plane blocks are zeroed.
    detector_pre = np.sum(_plane_matrix(), axis=1)
    detector_min, detector_max = bounds["detector"]
    active_detector = np.isfinite(detector_pre) & (detector_pre != 0)
    detector_failed = active_detector & ((detector_pre < detector_min) | (detector_pre > detector_max))
    if np.any(detector_failed):
        columns = [
            column
            for plane in range(1, 5)
            for strip in range(1, 5)
            for column in _raw_strip_columns(plane, strip)
            if column in df.columns
        ]
        df.loc[detector_failed, columns] = 0
    diagnostics["detector"] = (detector_pre, np.sum(_plane_matrix(), axis=1))
    failure_counts["detector"] = int(np.count_nonzero(detector_failed))
    print(f"[task2-charge-zeroing] failures={failure_counts}")
    return diagnostics


def build_task2_exact_topology_mask(
    df: pd.DataFrame,
    *,
    plane_combinations: tuple[tuple[int, ...], ...],
    strip_topologies: tuple[str, ...],
    component_source: str,
    target_plane: int | None = None,
    target_strip: int | None = None,
) -> np.ndarray:
    """Select exact active-plane and per-active-plane strip patterns."""
    if component_source == "raw":
        active_by_plane = _task2_active_strip_matrix_from_raw(df)
    elif component_source == "components":
        active_by_plane = _task2_active_strip_matrix_from_components(df)
    else:
        raise ValueError(f"Unknown Task 2 topology component_source={component_source!r}.")
    return _task2_exact_topology_mask_from_active(
        active_by_plane,
        plane_combinations=plane_combinations,
        strip_topologies=strip_topologies,
        target_plane=target_plane,
        target_strip=target_strip,
    )


def build_task2_fit_mask(
    df: pd.DataFrame,
    fit_config: dict[str, object],
    *,
    component_source: str,
    target_plane: int | None = None,
    target_strip: int | None = None,
) -> np.ndarray:
    return build_task2_exact_topology_mask(
        df,
        plane_combinations=_parse_task2_calibration_plane_topologies(fit_config["plane_combination"]),
        strip_topologies=_task2_validate_strip_topologies(fit_config["strip_topology"]),
        component_source=component_source,
        target_plane=target_plane,
        target_strip=target_strip,
    )


def build_task2_topology_charge_mask_from_raw(
    df: pd.DataFrame,
    *,
    required_planes: Iterable[int],
    missing_planes: Iterable[int],
    detector_charge_threshold: float | None,
    plane_charge_threshold: float,
    strip_charge_threshold: float,
    strip_charge_threshold_scope: str = "all_active_strips",
    allowed_cluster_sizes_present_planes: tuple[int, ...] = (1,),
    allowed_active_strip_topologies: tuple[str, ...] | None = None,
    require_zero_cluster_size_missing_planes: bool = True,
) -> np.ndarray:
    """Return per-event mask for topology-aware charge gates from raw front/back columns."""
    n_rows = len(df)
    if n_rows == 0:
        return np.zeros(0, dtype=bool)
    if allowed_active_strip_topologies is None:
        allowed_active_strip_topologies = (
            "1000", "0100", "0010", "0001", "1100",
            "0110", "0011", "1110", "0111", "1111",
        )

    active_by_plane = _task2_active_strip_matrix_from_raw(df)
    required_set = set(int(plane) for plane in required_planes)
    missing_set = set(int(plane) for plane in missing_planes)
    keep_mask = np.ones(n_rows, dtype=bool)
    detector_total_charge = np.zeros(n_rows, dtype=float)

    for plane in range(1, 5):
        plane_qsum_matrix = _task2_plane_strip_qsum_from_raw(df, plane)
        plane_total_charge = np.sum(plane_qsum_matrix, axis=1)
        detector_total_charge += plane_total_charge

        plane_active_matrix = active_by_plane.get(plane)
        if plane_active_matrix is None or plane_active_matrix.size == 0:
            plane_active_matrix = np.zeros((n_rows, 4), dtype=bool)

        active_strip_count = np.count_nonzero(plane_active_matrix, axis=1)
        active_strip_topology = np.asarray(
            ["".join("1" if flag else "0" for flag in row) for row in plane_active_matrix],
            dtype=object,
        )
        if strip_charge_threshold_scope == "highest_active_strip":
            strip_charge_gate_value = np.max(
                np.where(plane_active_matrix, plane_qsum_matrix, -np.inf),
                axis=1,
            )
        elif strip_charge_threshold_scope == "all_active_strips":
            strip_charge_gate_value = np.min(
                np.where(plane_active_matrix, plane_qsum_matrix, np.inf),
                axis=1,
            )
        else:
            raise ValueError(
                "Invalid minimum_strip_charge_scope="
                f"{strip_charge_threshold_scope!r}; expected highest_active_strip "
                "or all_active_strips."
            )

        if plane in required_set:
            plane_mask = (
                np.isin(active_strip_count, allowed_cluster_sizes_present_planes)
                & np.isin(active_strip_topology, allowed_active_strip_topologies)
                & (plane_total_charge > float(plane_charge_threshold))
                & (strip_charge_gate_value > float(strip_charge_threshold))
            )
        elif plane in missing_set:
            plane_mask = (
                active_strip_count == 0
                if require_zero_cluster_size_missing_planes
                else np.ones(n_rows, dtype=bool)
            )
        else:
            plane_mask = np.ones(n_rows, dtype=bool)

        keep_mask &= plane_mask

    if detector_charge_threshold is not None:
        keep_mask &= detector_total_charge > float(detector_charge_threshold)

    return keep_mask


def build_task2_strict_calibration_mask_from_raw(
    df: pd.DataFrame,
    *,
    detector_charge_threshold: float,
    plane_charge_threshold: float,
    strip_charge_threshold: float,
    strip_charge_threshold_scope: str = "all_active_strips",
    allowed_topologies: tuple[tuple[int, ...], ...],
    allowed_cluster_sizes_present_planes: tuple[int, ...] = (1,),
    allowed_active_strip_topologies: tuple[str, ...] | None = None,
    require_zero_cluster_size_missing_planes: bool = True,
) -> np.ndarray:
    """Return strict calibration rows using allowed raw-charge topologies only."""
    if len(df) == 0:
        return np.zeros(0, dtype=bool)

    strict_mask = np.zeros(len(df), dtype=bool)
    full_plane_set = {1, 2, 3, 4}

    for required_planes in allowed_topologies:
        required_set = set(required_planes)
        strict_mask |= build_task2_topology_charge_mask_from_raw(
            df,
            required_planes=required_set,
            missing_planes=full_plane_set.difference(required_set),
            detector_charge_threshold=detector_charge_threshold,
            plane_charge_threshold=plane_charge_threshold,
            strip_charge_threshold=strip_charge_threshold,
            strip_charge_threshold_scope=strip_charge_threshold_scope,
            allowed_cluster_sizes_present_planes=allowed_cluster_sizes_present_planes,
            allowed_active_strip_topologies=allowed_active_strip_topologies,
            require_zero_cluster_size_missing_planes=require_zero_cluster_size_missing_planes,
        )

    return strict_mask


def _parse_task2_calibration_plane_topologies(
    configured_topologies,
) -> tuple[tuple[int, ...], ...]:
    """Parse allowed calibration plane topologies from YAML labels like 1234."""
    default_topologies = ("1234", "123", "124", "134", "234")
    if configured_topologies is None:
        configured_topologies = default_topologies
    if isinstance(configured_topologies, (str, int)):
        configured_topologies = [configured_topologies]

    parsed_topologies: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()
    for raw_topology in configured_topologies:
        topology_label = str(raw_topology).strip()
        if not topology_label:
            continue
        try:
            topology = tuple(int(char) for char in topology_label)
        except ValueError as exc:
            raise ValueError(
                "Invalid task2_calibration_plane_topologies entry "
                f"{raw_topology!r}; use labels such as 1234 or 134."
            ) from exc
        if any(plane < 1 or plane > 4 for plane in topology):
            raise ValueError(
                "Invalid task2_calibration_plane_topologies entry "
                f"{raw_topology!r}; plane numbers must be in 1..4."
            )
        if len(set(topology)) != len(topology):
            raise ValueError(
                "Invalid task2_calibration_plane_topologies entry "
                f"{raw_topology!r}; duplicate planes are not allowed."
            )
        topology = tuple(sorted(topology))
        if not topology:
            continue
        if topology in seen:
            continue
        seen.add(topology)
        parsed_topologies.append(topology)

    if not parsed_topologies:
        raise ValueError(
            "task2_calibration_plane_topologies resolved to an empty list."
        )
    return tuple(parsed_topologies)


def _task2_strip_component_columns_map(
    df: pd.DataFrame, *, accepted_only: bool = False, calibrated_only: bool = False
) -> dict[tuple[int, int], dict[str, str]]:
    strip_map: dict[tuple[int, int], dict[str, str]] = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            def _prefer_cal(column_name: str) -> str:
                if calibrated_only:
                    return f"{column_name}_cal"
                if accepted_only:
                    return f"{column_name}_task2"
                cal_column_name = f"{column_name}_cal"
                return cal_column_name if cal_column_name in df.columns else column_name

            cols = {
                "Q_sum": _prefer_cal(f"p{plane}_s{strip}_qsum"),
                "Q_dif": _prefer_cal(f"p{plane}_s{strip}_qdif"),
                "T_sum": _prefer_cal(f"p{plane}_s{strip}_tsum"),
                "T_dif": _prefer_cal(f"p{plane}_s{strip}_tdif"),
            }
            if all(col in df.columns for col in cols.values()):
                strip_map[(plane, strip)] = cols
            elif accepted_only or calibrated_only:
                raise KeyError(f"Missing required Task 2 strip components: {cols}")
    return strip_map

