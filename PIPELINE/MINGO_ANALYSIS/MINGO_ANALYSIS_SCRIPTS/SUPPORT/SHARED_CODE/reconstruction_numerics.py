"""Numerical contracts shared by reconstruction and its diagnostics."""

import hashlib

import numpy as np
import pandas as pd
from scipy.special import ndtri


def timing_graph_offsets(labels, pair_offsets, pair_uncertainties=None):
    """Solve c_left - c_right = t_right - t_left in each connected component."""
    labels = list(labels)
    edges = [(i, j, pair_offsets.get((left, right), np.nan))
             for i, left in enumerate(labels) for j, right in enumerate(labels)
             if i < j and np.isfinite(pair_offsets.get((left, right), np.nan))]
    if pair_uncertainties is not None:
        edges = [(i, j, v) for i, j, v in edges
                 if np.isfinite(pair_uncertainties.get((labels[i], labels[j]), np.nan))
                 and pair_uncertainties[(labels[i], labels[j])] > 0]
    components = [{i} for i in range(len(labels))]
    for i, j, _ in edges:
        left = next(group for group in components if i in group)
        right = next(group for group in components if j in group)
        if left is not right:
            left.update(right)
            components.remove(right)
    offsets = np.zeros(len(labels))
    for component in components:
        indices = sorted(component)
        if len(indices) == 1:
            continue
        equations = [(i, j, value) for i, j, value in edges if i in component]
        matrix = np.zeros((len(equations), len(indices)))
        for row, (i, j, _) in enumerate(equations):
            matrix[row, indices.index(i)] = 1
            matrix[row, indices.index(j)] = -1
        rhs = np.asarray([value for _, _, value in equations], dtype=float)
        if pair_uncertainties is not None:
            sigma = np.asarray([pair_uncertainties[(labels[i], labels[j])] for i, j, _ in equations])
            weights = sigma.min() / sigma
            matrix *= weights[:, None]
            rhs *= weights
        solution, _, rank, _ = np.linalg.lstsq(matrix[:, 1:], rhs, rcond=None)
        if rank != len(indices) - 1 or not np.isfinite(solution).all():
            raise ValueError(
                "T_sum calibration is numerically rank-deficient or non-finite "
                f"(rank {rank}, expected {len(indices) - 1}); refusing to publish offsets."
            )
        offsets[indices[1:]] = solution
    return offsets, len(components)


def gaussian_timing_fit(values, tail_probability):
    """Estimate Gaussian spread from quantiles of the original distribution."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        return np.nan, np.nan
    if not 0 <= tail_probability < .5:
        raise ValueError("Gaussian tail probability must be in [0, 0.5)")
    if tail_probability == 0:
        return values.mean(), values.std()
    low, high = np.quantile(values, [tail_probability, 1 - tail_probability])
    return np.median(values), (high - low) / (2 * ndtri(1 - tail_probability))


def summarize_equivalent_crt_ps(values_ns):
    """Retain the existing pair-selection rule; return missing if none survive.

    Inputs are equivalent single-strip widths (pair sigma / sqrt(2)), in ns.
    The returned standard deviation is the population spread across accepted
    pairs, not the uncertainty of their mean.
    """
    values = np.asarray(values_ns, dtype=float)
    values = values[np.isfinite(values) & (values >= 0)]
    if not values.size:
        return np.nan, np.nan, 0
    q1, q3 = np.percentile(values, [25, 75])
    iqr = q3 - q1
    selected = values[(values <= 1) & (values >= q1 - 1.5 * iqr)
                      & (values <= q3 + 1.5 * iqr)]
    if not selected.size:
        return np.nan, np.nan, 0
    return float(selected.mean() * 1000), float(selected.std() * 1000), int(selected.size)


def validate_tsum_offset_matrix(offsets):
    """Reject missing/non-finite strip offsets before applying calibration."""
    matrix = np.asarray(offsets, dtype=float)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError("T_sum calibration requires a finite 4x4 strip-offset matrix.")
    return matrix


def active_timing_strips(charge, thresholds):
    return np.isfinite(charge) & np.isfinite(thresholds) & (charge > thresholds) & (charge > 0)


def aggregate_strip_times(times, charge, active, *, weighted):
    active = np.asarray(active, dtype=bool)
    valid = active & np.isfinite(times) & np.isfinite(charge) & (charge > 0)
    safe_times = np.where(valid, times, 0.0)
    count = valid.sum(axis=1)
    mean = np.divide(safe_times.sum(axis=1), count, out=np.zeros(len(count)), where=count > 0)
    mean[active.any(axis=1) & (count == 0)] = np.nan
    if not weighted:
        return mean
    weights = np.where(valid, charge, 0.0)
    total = weights.sum(axis=1)
    return np.divide((safe_times * weights).sum(axis=1), total, out=mean, where=total > 0)


def acquisition_event_uniform(file_name, event_ids):
    """Stable uniform variates keyed by acquisition and event, one per plane."""
    ids = np.asarray(event_ids, dtype=np.int64).view(np.uint64)
    seed = int.from_bytes(hashlib.sha256(str(file_name).encode()).digest()[:8], "little")
    key = ids[:, None] ^ np.uint64(seed) ^ (np.arange(1, 5, dtype=np.uint64) << np.uint64(60))
    key = (key ^ (key >> 30)) * np.uint64(0xbf58476d1ce4e5b9)
    key = (key ^ (key >> 27)) * np.uint64(0x94d049bb133111eb)
    return ((key ^ (key >> 31)) >> 11).astype(float) / 2**53


def wilson_binomial_bounds(successes, trials):
    """Two-sided Wilson score bounds at nominal 68.27% confidence (z=1).

    Empty or invalid counts yield NaN; supports scalar or array counts.
    """
    k, n = np.broadcast_arrays(np.asarray(successes, dtype=float), np.asarray(trials, dtype=float))
    valid = np.isfinite(k) & np.isfinite(n) & (n > 0) & (k >= 0) & (k <= n)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        center = (p + 0.5 / n) / (1 + 1 / n)
        half = np.sqrt(p * (1 - p) / n + 0.25 / n**2) / (1 + 1 / n)
    return np.where(valid, np.clip(center - half, 0, 1), np.nan), np.where(
        valid, np.clip(center + half, 0, 1), np.nan
    )


def resolve_complete_event_charge(frame, *, total_columns, component_groups):
    """Select the most complete local total-charge representation.

    All required components must exist and be finite per row; zero is a
    measurement, not a substitute for missing charge. Prefer a single source
    with maximal finite coverage, then one with positive measurements over
    an equally complete all-zero legacy placeholder, then declared order.
    Never combine incompatible charge definitions row by row.
    """
    best, source, best_score = None, None, (0, False)

    def consider(candidate, label):
        nonlocal best, source, best_score
        values = pd.to_numeric(candidate, errors="coerce").astype(float)
        values = values.where(np.isfinite(values))
        score = (int(values.notna().sum()), bool((values > 0).any()))
        if score > best_score:
            best, source, best_score = values, label, score

    for column in total_columns:
        if column in frame.columns:
            consider(frame[column], column)
    for columns in component_groups:
        columns = list(columns)
        if not columns or not all(column in frame.columns for column in columns):
            continue
        values = frame.loc[:, columns].apply(pd.to_numeric, errors="coerce").astype(float)
        values = values.where(np.isfinite(values))
        consider(values.sum(axis=1, min_count=len(columns)), "+".join(columns))
    return best, source


def reference_plane_charge(frame, excluded_plane):
    columns = [f"p{i}_qsum" for i in range(1, 5) if i != excluded_plane]
    if not all(c in frame for c in columns):
        return np.full(len(frame), np.nan)
    charges = frame[columns].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    return np.where(np.isfinite(charges) & (charges >= 0), charges, np.nan).sum(axis=1)


def slopes_from_angles(theta, phi):
    return np.tan(theta) * np.cos(phi), np.tan(theta) * np.sin(phi)


def timing_truth_residuals(times, z, true_gradient):
    """Remove only event-common time origin and retain the longitudinal mode."""
    residual = np.asarray(times) - np.asarray(true_gradient)[:, None] * np.asarray(z)
    return residual - residual.mean(axis=1, keepdims=True)
