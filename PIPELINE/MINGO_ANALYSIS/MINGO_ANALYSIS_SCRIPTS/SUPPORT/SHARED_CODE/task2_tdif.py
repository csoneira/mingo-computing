"""Numerical Task 2 Tdif offset and width estimators.

Endpoint convention: (T_back - T_front)/2 in ns. The applied offset is
subtracted from that measured value. No task configuration or plots.
"""

import numpy as np


def estimate_tdif_offset(T_F, T_B, *, relative_threshold: float, absolute_threshold: float):
    """Return the existing Tdif offset and the histogram details that define it."""
    t_front = np.asarray(T_F, dtype=float)
    t_back = np.asarray(T_B, dtype=float)

    valid_mask = np.isfinite(t_front) & np.isfinite(t_back) & (t_front != 0) & (t_back != 0)
    t_front = t_front[valid_mask]
    t_back = t_back[valid_mask]
    if t_front.size == 0 or t_back.size == 0:
        return np.nan, {"values": np.array([], dtype=float), "status": "empty"}

    values = (t_back - t_front) / 2.0
    if values.size == 0:
        return np.nan, {"values": values, "status": "empty"}

    robust_center = float(np.median(values))
    counts, bin_edges = np.histogram(values, bins="auto")
    max_counts = int(np.max(counts))
    threshold = max(relative_threshold * max_counts,
                    absolute_threshold)
    non_empty_bins = counts >= threshold

    max_length = current_length = 0
    start_index = end_index = 0
    temp_start = 0
    for i, is_non_empty in enumerate(non_empty_bins):
        if is_non_empty:
            if current_length == 0:
                temp_start = i
            current_length += 1
            if current_length > max_length:
                max_length = current_length
                start_index = temp_start
                end_index = i
        else:
            current_length = 0

    plateau = None
    if max_length >= 2 and start_index != 0 and end_index != len(non_empty_bins) - 1:
        plateau = (float(bin_edges[start_index]), float(bin_edges[end_index + 1]))
        offset = (plateau[0] + plateau[1]) / 2.0
        if not np.isfinite(offset):
            offset = robust_center
            status = "median_fallback_nonfinite"
        else:
            status = "plateau_midpoint"
    else:
        offset = robust_center
        status = "median_fallback_unstable_plateau"

    return float(offset), {
        "values": values,
        "counts": counts,
        "bin_edges": bin_edges,
        "threshold": float(threshold),
        "plateau": plateau,
        "offset": float(offset),
        "median": robust_center,
        "status": status,
    }


def measure_tdif_fwhm(values, bin_width_ns: float = 0.05) -> tuple[float, int, str]:
    """Measure the central peak FWHM of calibrated Tdif values in nanoseconds."""
    sample = np.asarray(values, dtype=float)
    sample = sample[np.isfinite(sample)]
    n = int(sample.size)
    if n < 20:
        return np.nan, n, "insufficient_sample"
    lo, hi = np.quantile(sample, [0.005, 0.995])
    if not np.isfinite(lo + hi) or hi <= lo:
        return np.nan, n, "degenerate_distribution"
    bin_count = max(20, int(np.ceil((hi - lo) / bin_width_ns)))
    edges = lo + np.arange(bin_count + 1, dtype=float) * bin_width_ns
    counts, edges = np.histogram(sample, bins=edges)
    peak = int(np.argmax(counts))
    half = counts[peak] / 2.0
    left = right = peak
    while left > 0 and counts[left - 1] >= half:
        left -= 1
    while right < len(counts) - 1 and counts[right + 1] >= half:
        right += 1
    if counts[peak] <= 0 or left == 0 or right == len(counts) - 1:
        return np.nan, n, "peak_unbounded"
    centers = (edges[:-1] + edges[1:]) / 2.0
    left_x = centers[left]
    if left > 0 and counts[left] != counts[left - 1]:
        left_x = centers[left - 1] + (half - counts[left - 1]) * (centers[left] - centers[left - 1]) / (counts[left] - counts[left - 1])
    right_x = centers[right]
    if right < len(counts) - 1 and counts[right] != counts[right + 1]:
        right_x = centers[right] + (counts[right] - half) * (centers[right + 1] - centers[right]) / (counts[right] - counts[right + 1])
    return float(max(0.0, right_x - left_x)), n, "ok"


def validate_tdif_offset_matrix(offsets, *, mode: str) -> np.ndarray:
    """Require the full finite strip matrix for an enabled calibration.

    A finite zero is a legitimate estimate or imported constant. Missing
    support is not zero. Skip/disabled and observation-free paths belong to
    the caller and must not invoke this enabled-calibration boundary.
    """
    if mode not in ("make", "file"):
        raise ValueError(f"T_dif offset validation requires enabled make/file mode, got {mode!r}.")
    try:
        matrix = np.asarray(offsets, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"T_dif calibration (mode={mode}) requires a finite 4x4 strip-offset matrix.") from exc
    if matrix.shape != (4, 4):
        raise ValueError(f"T_dif calibration (mode={mode}) requires a finite 4x4 strip-offset matrix; got {matrix.shape}.")
    invalid = ~np.isfinite(matrix)
    if np.any(invalid):
        labels = ", ".join(f"P{p+1}s{s+1}" for p, s in np.argwhere(invalid))
        raise ValueError(
            f"T_dif calibration (mode={mode}) has unavailable offsets for {labels}; "
            "refusing to apply or publish unmeasured zero offsets."
        )
    return matrix
