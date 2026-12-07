"""Task 2 pair timing geometry and additive Tsum calibration.

Measured positions are mm, times ns. Pair residual R = T2 - T1 - flight time;
the additive corrections solve c1 - c2 = R. Pair construction retains the
existing finite, nonzero calibration-sample selection and parallel collection ordering.
No task configuration, plotting, or file publication is imported.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
from scipy.stats import norm

from .reconstruction_numerics import (
    gaussian_timing_fit, timing_graph_offsets, summarize_equivalent_crt_ps,
    validate_tsum_offset_matrix,
)


def timing_centroid(vector):
    # The T_sum calibration sample is defined upstream. Do not trim it again
    # here with coincidence-window or quantile cuts.
    vector = np.asarray(vector, dtype=float)
    vector = vector[np.isfinite(vector)]
    if len(vector) == 0:
        return np.nan
    mu, std = norm.fit(vector)
    return mu

def calculate_tsum_calibration(
    pair_residuals_df: pd.DataFrame,
    *,
    use_high_common_charge_cut: bool,
    q_cut_quantiles,
    min_events_per_pair: int,
    min_events_per_q_cut: int,
    gaussian_tail_probability: float,
    pair_offset_lookup: dict[tuple[str, str], float],
    metadata: dict[str, object],
) -> list[list[float]]:
    """Estimate pair centroids, then solve the identifiable additive strip offsets.

    The caller owns the two output mappings; diagnostic support is available
    even when the graph is disconnected. No event table is modified.
    """
    print(
        "Using direct T_sum calibration from geometry-corrected pair residuals "
        "with pair centroid offsets."
    )
    strip_pair_patterns = [
        (1, 1), (2, 2), (3, 3), (4, 4),
        (1, 2), (2, 1), (2, 3), (3, 2), (3, 4), (4, 3),
        (1, 3), (3, 1), (2, 4), (4, 2), (1, 4),
    ]
    plane_pair_order = [(1, 3), (1, 4), (2, 4), (3, 4), (1, 2), (2, 3)]
    vector_names = [
        f"P{plane_a}s{strip_a}_P{plane_b}s{strip_b}"
        for plane_a, plane_b in plane_pair_order
        for strip_a, strip_b in strip_pair_patterns
    ]
    vectors = []
    rows = ['P{}s{}'.format(i, j) for i in range(1, 5) for j in range(1, 5)]
    columns = ['P{}s{}'.format(i, j) for i in range(1, 5) for j in range(1, 5)]
    df = pd.DataFrame(index=rows, columns=columns)
    pair_offset_lookup.clear()

    residual_work_df = pair_residuals_df.copy()
    residual_work_df["Q_sum_1"] = pd.to_numeric(residual_work_df["Q_sum_1"], errors="coerce")
    residual_work_df["Q_sum_2"] = pd.to_numeric(residual_work_df["Q_sum_2"], errors="coerce")
    residual_work_df["delta_t_corrected"] = pd.to_numeric(
        residual_work_df["delta_t_corrected"],
        errors="coerce",
    )
    valid_qcut_rows = (
        np.isfinite(residual_work_df["Q_sum_1"])
        & np.isfinite(residual_work_df["Q_sum_2"])
        & np.isfinite(residual_work_df["delta_t_corrected"])
        & (residual_work_df["Q_sum_1"] != 0)
        & (residual_work_df["Q_sum_2"] != 0)
    )
    residual_work_df = residual_work_df.loc[valid_qcut_rows].copy()
    q_cut_quantiles = np.asarray(q_cut_quantiles, dtype=float)
    q_cut_quantiles = q_cut_quantiles[
        np.isfinite(q_cut_quantiles)
        & (q_cut_quantiles >= 0.0)
        & (q_cut_quantiles < 1.0)
    ]
    if q_cut_quantiles.size == 0:
        q_cut_quantiles = np.asarray([0.0], dtype=float)
    if residual_work_df.empty or not use_high_common_charge_cut:
        q_cuts = np.asarray([], dtype=float)
    else:
        q_min = np.minimum(
            residual_work_df["Q_sum_1"].to_numpy(dtype=float),
            residual_work_df["Q_sum_2"].to_numpy(dtype=float),
        )
        q_cuts = np.unique(np.quantile(q_min, q_cut_quantiles))
    pair_uncertainties = {}
    # Conservative numerical floor on centroid standard errors (ns).
    centroid_error_floor_ns = 0.001

    for plane_a, plane_b in plane_pair_order:
        for strip_a, strip_b in strip_pair_patterns:
            label1 = f"P{plane_a}s{strip_a}"
            label2 = f"P{plane_b}s{strip_b}"
            # The uncut centroid, the charge-cut centroid and CRT must start
            # from the same valid-charge, finite-residual population.
            pair_mask = (
                (residual_work_df["label1"] == label1)
                & (residual_work_df["label2"] == label2)
            )
            pair_qcut_df = residual_work_df.loc[pair_mask]
            values = pair_qcut_df["delta_t_corrected"].to_numpy(dtype=float)
            vectors.append(values if values.size >= max(2, min_events_per_pair) else np.array([]))
            if values.size < max(2, min_events_per_pair):
                continue
            centroid_sample = values
            pair_offset = np.nan
            pair_offset_q_cut = np.nan
            if len(pair_qcut_df) >= min_events_per_pair:
                for q_cut in q_cuts:
                    cut_df = pair_qcut_df[
                        (pair_qcut_df["Q_sum_1"] > q_cut)
                        & (pair_qcut_df["Q_sum_2"] > q_cut)
                    ]
                    if len(cut_df) < min_events_per_q_cut:
                        continue
                    centroid_sample = cut_df["delta_t_corrected"].to_numpy(dtype=float)
                    pair_offset = timing_centroid(centroid_sample)
                    pair_offset_q_cut = float(q_cut)
            if not np.isfinite(pair_offset):
                centroid_sample = values
                pair_offset = timing_centroid(values)
            else:
                print(
                    f"T_sum pair offset {label1}-{label2}: "
                    f"centroid={pair_offset:.5g} from Q>{pair_offset_q_cut:.5g}"
                )
            _, width = gaussian_timing_fit(centroid_sample, gaussian_tail_probability)
            if not np.isfinite(pair_offset) or not np.isfinite(width) or len(centroid_sample) < 2:
                continue
            # Retain the historical Gaussian median-scale weighting heuristic.
            # The centroid here is a mean, so this is not its exact standard error.
            error = max(centroid_error_floor_ns, np.sqrt(np.pi / 2) * width / np.sqrt(len(centroid_sample)))
            pair_uncertainties[(label1, label2)] = pair_uncertainties[(label2, label1)] = error
            df.loc[label1, label2] = pair_offset
            df.loc[label2, label1] = -pair_offset
            pair_offset_lookup[(label1, label2)] = float(pair_offset)
            pair_offset_lookup[(label2, label1)] = float(-pair_offset)

    print("----------------------------------------------------------------------")
    print("--------------------- Time resolution calculation --------------------")
    print("----------------------------------------------------------------------")
    crt_values = {}
    for var_name, vector in zip(vector_names, vectors):
        _, sigma = gaussian_timing_fit(vector, gaussian_tail_probability)
        CRT = sigma / np.sqrt(2) if np.isfinite(sigma) else np.nan
        crt_values[f'CRT_{var_name}'] = CRT
    print("CRT values:", crt_values)
    crt_avg, crt_std, crt_count = summarize_equivalent_crt_ps(list(crt_values.values()))
    metadata["CRT_avg"] = crt_avg
    metadata["CRT_std"] = crt_std
    metadata["CRT_valid_pair_count"] = crt_count
    # Pair width / sqrt(2) is an equivalent single-strip resolution,
    # assuming independent strips with equal timing variance.
    print(f"Equivalent single-strip CRT: {crt_count} accepted pairs.")
    print("---------------------------")
    print(f"CRT Avg: {metadata['CRT_avg']:.4g} ps")
    print(f"CRT Std: {metadata['CRT_std']:.4g} ps")
    print("---------------------------")
    print("Antisymmetric matrix:")
    print(df.map(lambda x: f"{x:.2f}" if pd.notnull(x) else ""))

    offsets, components = timing_graph_offsets(rows, pair_offset_lookup, pair_uncertainties)
    metadata['tsum_calibration_connected_components'] = components
    metadata['tsum_calibration_supported_edges'] = len(pair_uncertainties) // 2
    if components != 1:
        raise ValueError(
            f"T_sum calibration has {components} disconnected strip groups; "
            "relative offsets between groups are unmeasured. "
            "Refusing to apply or publish a globally unidentifiable calibration."
        )
    calibration_times = validate_tsum_offset_matrix(offsets.reshape(4, 4))
    print("Calculated calibration times:\n", calibration_times)
    return calibration_times.tolist()


def _compute_slew_pair(
    pair,
    data_arrays,
    y_lookup,
    z_positions,
    tdiff_to_x,
    c_mm_ns,
):
    """Compute one entry of the slewing correction 'results' DataFrame.

    ``pair`` is a tuple (p1, s1, p2, s2). ``data_arrays`` is a dict mapping
    column names to NumPy arrays (pre-extracted from the DataFrame).  The
    function returns a DataFrame with the same columns that the sequential
    loop produced, or None if there are no valid entries after masking.

    This worker is safe to call from a ThreadPoolExecutor because it only
    operates on NumPy arrays and simple scalars.
    """
    p1, s1, p2, s2 = pair
    Q1 = data_arrays.get(f"p{p1}_s{s1}_qsum")
    Q2 = data_arrays.get(f"p{p2}_s{s2}_qsum")
    T1 = data_arrays.get(f"p{p1}_s{s1}_tsum")
    T2 = data_arrays.get(f"p{p2}_s{s2}_tsum")
    TD1 = data_arrays.get(f"p{p1}_s{s1}_tdif")
    TD2 = data_arrays.get(f"p{p2}_s{s2}_tdif")
    row_index_values = data_arrays.get("__row_index__")
    if Q1 is None or Q2 is None or T1 is None or T2 is None or TD1 is None or TD2 is None:
        return None

    # The upstream calibration population is already selected. NaN and
    # infinity are not hits, even though their comparison with zero is true.
    # Preserve the legacy nonzero requirement (including for Tdif).
    valid_mask = (
        np.isfinite(Q1) & np.isfinite(Q2) &
        np.isfinite(T1) & np.isfinite(T2) &
        np.isfinite(TD1) & np.isfinite(TD2) &
        (Q1 != 0) & (Q2 != 0) &
        (T1 != 0) & (T2 != 0) &
        (TD1 != 0) & (TD2 != 0)
    )
    if not np.any(valid_mask):
        return None

    row_index = (
        row_index_values[valid_mask]
        if row_index_values is not None
        else np.flatnonzero(valid_mask)
    )
    Q1 = Q1[valid_mask].astype(float, copy=False)
    Q2 = Q2[valid_mask].astype(float, copy=False)
    T1 = T1[valid_mask].astype(float, copy=False)
    T2 = T2[valid_mask].astype(float, copy=False)
    TD1 = TD1[valid_mask].astype(float, copy=False)
    TD2 = TD2[valid_mask].astype(float, copy=False)

    x1 = TD1 * tdiff_to_x  # mm
    x2 = TD2 * tdiff_to_x
    y1 = y_lookup[p1][s1 - 1]
    y2 = y_lookup[p2][s2 - 1]
    z1 = z_positions[p1 - 1]
    z2 = z_positions[p2 - 1]

    dx = x1 - x2
    dy = y1 - y2
    dz = z1 - z2

    travel_time = np.sqrt(dx**2 + dy**2 + dz**2) / c_mm_ns
    delta_t_sum_raw = T2 - T1
    delta_t_corrected = delta_t_sum_raw - travel_time
    label1 = f"P{p1}s{s1}"
    label2 = f"P{p2}s{s2}"

    return pd.DataFrame({
        'row_index': row_index,
        'plane1': p1, 'strip1': s1,
        'plane2': p2, 'strip2': s2,
        'label1': label1, 'label2': label2,
        'Q_sum_1': Q1,
        'Q_sum_2': Q2,
        'T_sum_1': T1,
        'T_sum_2': T2,
        'T_dif_1': TD1,
        'T_dif_2': TD2,
        'x_1': x1,
        'x_2': x2,
        'x_diff': dx,
        'travel_time': travel_time,
        'delta_t_sum_raw': delta_t_sum_raw,
        'delta_t_corrected': delta_t_corrected,
    })

def build_tsum_pair_residuals(
    df: pd.DataFrame,
    *,
    y_lookup: dict[int, list[float] | np.ndarray],
    z_positions: np.ndarray,
    tdiff_to_x: float,
    c_mm_ns: float,
    component_source: str = "components",
) -> pd.DataFrame:
    """Construct pairs from one explicitly selected component representation.

    Calibration samples hold calibrated values in-place; deferred working
    samples hold them in separate _cal columns. Never mix the two.
    """
    if component_source not in {"components", "calibrated"}:
        raise ValueError(f"Unknown pair component source: {component_source!r}")
    suffix = "_cal" if component_source == "calibrated" else ""
    # _compute_slew_pair consumes the canonical lowercase Task 2 component
    # names. Select that exact schema here; substring matching with uppercase
    # display names silently produced an empty residual table.
    component_columns = [
        f"p{plane}_s{strip}_{family}"
        for plane in range(1, 5)
        for strip in range(1, 5)
        for family in ("qsum", "tsum", "tdif")
    ]
    missing_columns = [column + suffix for column in component_columns
                       if column + suffix not in df.columns]
    if missing_columns:
        message = ("T_sum pair residual construction is missing selected "
                   f"Task 2 component columns: {', '.join(missing_columns)}")
        if component_source == "calibrated":
            raise ValueError(message)
        print(f"Warning: {message}")
    data_arrays: dict[str, np.ndarray] = {
        column: pd.to_numeric(df[column + suffix], errors="coerce").to_numpy(dtype=float)
        for column in component_columns
        if column + suffix in df.columns
    }
    data_arrays["__row_index__"] = df.index.to_numpy(copy=False)

    pairs = [
        (p1, s1, p2, s2)
        for p1 in range(1, 5)
        for s1 in range(1, 5)
        for p2 in range(p1 + 1, 5)
        for s2 in range(1, 5)
    ]
    results: list[pd.DataFrame] = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(
                _compute_slew_pair,
                pair,
                data_arrays,
                y_lookup,
                z_positions,
                tdiff_to_x,
                c_mm_ns,
            ): pair
            for pair in pairs
        }
        for fut in as_completed(futures):
            df_pair = fut.result()
            if df_pair is not None and not df_pair.empty:
                results.append(df_pair)

    if results:
        return pd.concat(results, ignore_index=True)
    return pd.DataFrame(columns=[
        "row_index", "plane1", "strip1", "plane2", "strip2", "label1", "label2",
        "Q_sum_1", "Q_sum_2", "T_sum_1", "T_sum_2", "T_dif_1", "T_dif_2",
        "x_1", "x_2", "x_diff", "travel_time",
        "delta_t_sum_raw", "delta_t_corrected",
    ])

def enrich_tsum_pair_residuals(
    pair_residuals_df: pd.DataFrame,
    Tsum_cal: list[list[float]] | np.ndarray,
    pair_offset_lookup: dict[tuple[str, str], float],
) -> pd.DataFrame:
    if pair_residuals_df.empty:
        return pair_residuals_df.copy()

    cal_matrix = np.asarray(Tsum_cal, dtype=float)
    enriched = pair_residuals_df.copy()
    enriched["T_sum_cal_1"] = [
        cal_matrix[int(plane) - 1, int(strip) - 1]
        for plane, strip in zip(enriched["plane1"], enriched["strip1"])
    ]
    enriched["T_sum_cal_2"] = [
        cal_matrix[int(plane) - 1, int(strip) - 1]
        for plane, strip in zip(enriched["plane2"], enriched["strip2"])
    ]
    enriched["pair_offset_used"] = [
        pair_offset_lookup.get((str(label1), str(label2)), np.nan)
        for label1, label2 in zip(enriched["label1"], enriched["label2"])
    ]
    enriched["delta_t_centered_by_pair_offset"] = (
        pd.to_numeric(enriched["delta_t_corrected"], errors="coerce")
        - pd.to_numeric(enriched["pair_offset_used"], errors="coerce")
    )
    enriched["delta_t_after_tsum_cal"] = (
        pd.to_numeric(enriched["T_sum_2"], errors="coerce")
        + pd.to_numeric(enriched["T_sum_cal_2"], errors="coerce")
        - pd.to_numeric(enriched["T_sum_1"], errors="coerce")
        - pd.to_numeric(enriched["T_sum_cal_1"], errors="coerce")
        - pd.to_numeric(enriched["travel_time"], errors="coerce")
    )
    return enriched

