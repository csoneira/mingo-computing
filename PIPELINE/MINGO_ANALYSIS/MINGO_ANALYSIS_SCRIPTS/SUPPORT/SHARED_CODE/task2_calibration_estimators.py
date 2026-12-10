"""Numerical Task 2 calibration estimators.

The estimators consume explicit input samples and parameters. They do not
read production configuration, publish files or modify event populations.
"""

import math
import warnings
from typing import Dict, Optional

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import OptimizeWarning, curve_fit
from scipy.signal import find_peaks
from scipy.special import gammainc


def fit_tdif_top_hat_cdf(values):
    """Fit a piecewise-linear top-hat CDF to unbinned observations."""
    sample = np.asarray(values, dtype=float)
    sample = np.sort(sample[np.isfinite(sample)])
    empirical_cdf = (np.arange(sample.size, dtype=float) + 0.5) / sample.size
    if sample.size < 5:
        return {
            "status": "insufficient_sample", "values": sample,
            "empirical_cdf": empirical_cdf, "n": int(sample.size),
        }

    x_min, x_max = float(sample[0]), float(sample[-1])
    value_range = x_max - x_min
    if not np.isfinite(value_range) or value_range <= np.finfo(float).eps:
        return {
            "status": "degenerate_sample", "values": sample,
            "empirical_cdf": empirical_cdf, "n": int(sample.size),
        }

    # Midpoint empirical ranks use every observation without choosing bins.

    def interval(parameters):
        # This parameterization guarantees x_min <= a < b <= x_max.
        a = x_min + float(parameters[0]) * value_range
        b = a + float(parameters[1]) * (x_max - a)
        return a, b

    def residual(parameters):
        a, b = interval(parameters)
        width = max(b - a, np.finfo(float).eps * value_range)
        return np.clip((sample - a) / width, 0.0, 1.0) - empirical_cdf

    q05, q95 = np.quantile(sample, [0.05, 0.95])
    initial_a = float(np.clip((q05 - x_min) / value_range, 1e-4, 0.999))
    remaining = max(x_max - (x_min + initial_a * value_range), np.finfo(float).eps)
    initial_span = float(np.clip((q95 - q05) / remaining, 1e-4, 0.999))
    from scipy.optimize import least_squares

    fit = least_squares(
        residual,
        x0=np.array([initial_a, initial_span]),
        bounds=(np.zeros(2), np.ones(2)),
        max_nfev=500,
    )
    a, b = interval(fit.x)
    fitted_cdf = np.clip((sample - a) / max(b - a, np.finfo(float).eps), 0.0, 1.0)
    residuals = fitted_cdf - empirical_cdf
    return {
        "status": "fit_succeeded" if fit.success else "fit_failed",
        "values": sample,
        "empirical_cdf": empirical_cdf,
        "fitted_cdf": fitted_cdf,
        "a": float(a),
        "b": float(b),
        "center": float((a + b) / 2.0),
        "width": float(b - a),
        "rmse": float(np.sqrt(np.mean(residuals**2))),
        "max_abs_residual": float(np.max(np.abs(residuals))),
        "n": int(sample.size),
    }


def fit_tdif_softplus_cdf(values):
    """Fit an unbinned softplus top-hat CDF; diagnostic only."""
    from scipy.optimize import least_squares

    sample = np.sort(np.asarray(values, dtype=float))
    sample = sample[np.isfinite(sample)]
    n = int(sample.size)
    result = {"status": "insufficient_sample", "values": sample, "n": n}
    if n < 30:
        return result
    x_min, x_max = float(sample[0]), float(sample[-1])
    span = x_max - x_min
    if not np.isfinite(span) or span <= np.finfo(float).eps:
        result["status"] = "degenerate_sample"
        return result

    # Evenly spaced empirical ranks give the fit the full distribution shape
    # without allowing dense regions to dominate solely through point count.
    indices = np.unique(np.linspace(0, n - 1, min(n, 12000), dtype=np.int64))
    fit_x = sample[indices]
    empirical = (indices + 0.5) / n
    q10, q50, q90 = np.quantile(sample, [0.10, 0.50, 0.90])
    width0 = max(float(q90 - q10), span * 0.02)
    center0 = float((q10 + q90) / 2)
    lower = np.array([x_min - span, math.log(span * 1e-4), math.log(1e-4 / span)])
    upper = np.array([x_max + span, math.log(span * 10), math.log(1e4 / span)])
    initial = np.array([
        np.clip(center0, lower[0] + 1e-9 * span, upper[0] - 1e-9 * span),
        np.clip(math.log(width0), lower[1] + 1e-8, upper[1] - 1e-8),
        np.clip(math.log(max(4 / width0, 1 / span)), lower[2] + 1e-8, upper[2] - 1e-8),
    ])

    def decode(parameters):
        center = float(parameters[0])
        width = float(np.exp(parameters[1]))
        sharpness = float(np.exp(parameters[2]))
        return center - width / 2, center + width / 2, sharpness

    def model_cdf(x, a, b, sharpness):
        numerator = np.logaddexp(0.0, sharpness * (x - a)) - np.logaddexp(
            0.0, sharpness * (x - b)
        )
        return np.clip(numerator / (sharpness * (b - a)), 0.0, 1.0)

    def residual(parameters):
        return model_cdf(fit_x, *decode(parameters)) - empirical

    try:
        fit = least_squares(
            residual, initial, bounds=(lower, upper), method="trf",
            max_nfev=3000, x_scale="jac",
        )
    except Exception as exc:
        result.update(status="optimizer_error", optimizer_message=str(exc))
        return result

    a, b, sharpness = decode(fit.x)
    empirical_full = (np.arange(n, dtype=float) + 1.0) / n
    errors = model_cdf(sample, a, b, sharpness) - empirical_full
    try:
        singular = np.linalg.svd(fit.jac, compute_uv=False)
        condition = float(singular[0] / singular[-1]) if singular[-1] > 0 else float("inf")
        covariance = np.linalg.pinv(fit.jac.T @ fit.jac)
        residual_variance = float(np.sum(fit.fun**2) / max(fit.fun.size - 3, 1))
        log_k_se = float(np.sqrt(max(covariance[2, 2] * residual_variance, 0.0)))
    except Exception:
        condition, log_k_se = float("inf"), float("nan")
    status = "fit_succeeded" if fit.success else "optimizer_failed"
    if not np.isfinite(condition) or condition > 1e8:
        status += ";poorly_conditioned"
    if not np.isfinite(log_k_se) or log_k_se > 1.0:
        status += ";k_weakly_constrained"
    result.update(
        status=status,
        optimizer_success=bool(fit.success),
        optimizer_message=str(fit.message),
        a_ns=float(a),
        b_ns=float(b),
        offset_ns=float((a + b) / 2.0),
        width_ns=float(b - a),
        k_per_ns=float(sharpness),
        ks_statistic=float(np.max(np.abs(errors))),
        cdf_rmse=float(np.sqrt(np.mean(errors**2))),
        jacobian_condition=condition,
        log_k_se_approx=log_k_se,
    )
    return result


def compute_derivative_pedestal_metrics(
    Q_values: np.ndarray,
    smoothing_width: float = 3.0,
    derivative_threshold: float = 1e-4,
) -> Optional[Dict[str, object]]:
    """Pre-compute histograms, smoothed CDF, and derivative-based offset."""

    if Q_values.size == 0:
        return None

    hist_vals, bin_edges = np.histogram(Q_values, bins=500, density=False)
    bin_centers_all = (bin_edges[:-1] + bin_edges[1:]) / 2
    max_hist = np.max(hist_vals)
    if max_hist > 0:
        hist_vals_normalized = hist_vals / max_hist
    else:
        hist_vals_normalized = np.zeros_like(hist_vals, dtype=float)

    # The calibration sample is defined upstream. Do not trim it again here.
    hist_cum_filtered = np.cumsum(hist_vals.astype(float))
    if hist_cum_filtered.size and hist_cum_filtered[-1] != 0:
        hist_cum_filtered = hist_cum_filtered / hist_cum_filtered[-1]
    bin_centers_fit = (bin_edges[:-1] + bin_edges[1:]) / 2
    x_fit = bin_centers_fit
    y_fit = hist_cum_filtered

    metrics: Dict[str, object] = {
        "hist_vals": hist_vals,
        "bin_edges": bin_edges,
        "hist_vals_normalized": hist_vals_normalized,
        "bin_centers_all": bin_centers_all,
        "hist_cum_filtered": hist_cum_filtered,
        "bin_centers_fit": bin_centers_fit,
        "x_smooth_axis": None,
        "padded_cdf": None,
        "histogram_x_min": float(bin_centers_fit[0]),
        "histogram_x_max": float(bin_centers_fit[-1]),
        "padding_bins": None,
        "smoothing_width": float(smoothing_width),
        "smoothed_cdf": None,
        "derivative_density": None,
        "offset": float("nan"),
        "exp_fit_x": None,
        "exp_fit_y": None,
        "first_positive_index": None,
        "first_positive_x": None,
        "qualified_peak_indices": np.array([], dtype=int),
        "detected_peak_index": None,
        "fit_segment_x": None,
        "fit_segment_y": None,
        "fit_parameters": None,
        "fit_status": "not_attempted",
        "target_fraction": 0.05,
        "target_y": None,
    }

    if x_fit.size < 2:
        metrics["fit_status"] = "insufficient_histogram_bins"
        return metrics

    if len(x_fit) > 1:
        bin_spacing = float(np.median(np.diff(x_fit)))
    else:
        bin_spacing = 1.0
    pad_bins = max(10, int(np.ceil(5 * smoothing_width)))
    left_pad_x = x_fit[0] - bin_spacing * np.arange(pad_bins, 0, -1)
    right_pad_x = x_fit[-1] + bin_spacing * np.arange(1, pad_bins + 1)
    left_pad_y = np.zeros_like(left_pad_x)
    right_pad_y = np.full_like(right_pad_x, y_fit[-1] if y_fit.size else 0.0)
    x_smooth_axis = np.concatenate([left_pad_x, x_fit, right_pad_x])
    y_smooth_values = np.concatenate([left_pad_y, y_fit, right_pad_y])
    metrics["padded_cdf"] = y_smooth_values
    metrics["padding_bins"] = int(pad_bins)

    smoothed_cdf = gaussian_filter1d(
        y_smooth_values, sigma=smoothing_width, mode="nearest"
    )
    derivative_density = np.gradient(smoothed_cdf, x_smooth_axis)
    derivative_density = np.clip(derivative_density, 0, None)
    if np.max(derivative_density) > 0:
        derivative_density /= np.max(derivative_density)

    positive_mask = derivative_density > derivative_threshold
    derivative_offset = float("nan")
    exp_fit_x = None
    exp_fit_y = None
    fit_parameters = None
    fit_segment_x = None
    fit_segment_y = None
    target_y = None
    fit_status = "no_derivative_above_threshold"
    min_peak_height = 0.01
    if not np.any(positive_mask):
        metrics.update(
            x_smooth_axis=x_smooth_axis,
            smoothed_cdf=smoothed_cdf,
            derivative_density=derivative_density,
            fit_status=fit_status,
        )
        return metrics
    if np.any(positive_mask):
        positive_indices = np.where(positive_mask)[0]
        first_positive = int(positive_indices[0])
        fit_status = "no_qualifying_peak"
        peak_selection_method = "none"

        peaks, _ = find_peaks(derivative_density)
        if peaks.size:
            peaks = peaks[peaks >= first_positive]
            peaks = peaks[derivative_density[peaks] >= min_peak_height]
        qualified_peak_indices = peaks.copy()
        if peaks.size:
            peak_index = int(peaks[0])
            peak_selection_method = "first_qualifying_local_peak"
        else:
            peak_index = int(np.argmax(derivative_density))
            if derivative_density[peak_index] < min_peak_height:
                peak_index = -1
            else:
                peak_selection_method = "global_derivative_max_fallback"
        if peak_index == -1:
            derivative_offset = x_smooth_axis[first_positive]
            metrics.update(
                {
                    "x_smooth_axis": x_smooth_axis,
                    "padded_cdf": y_smooth_values,
                    "padding_bins": int(pad_bins),
                    "smoothed_cdf": smoothed_cdf,
                    "derivative_density": derivative_density,
                    "offset": derivative_offset,
                    "exp_fit_x": None,
                    "exp_fit_y": None,
                    "first_positive_index": first_positive,
                    "first_positive_x": float(x_smooth_axis[first_positive]),
                    "qualified_peak_indices": qualified_peak_indices,
                    "detected_peak_index": None,
                    "peak_selection_method": "no_peak_reached_minimum_height",
                    "fit_status": "no_usable_peak_fallback_to_first_crossing",
                    "q5": None,
                    "q99": None,
                }
            )
            return metrics
        selected_peak_index = int(peak_index)
        if peak_index <= first_positive:
            peak_index = min(first_positive + 10, derivative_density.size - 1)

        segment_end = min(peak_index, derivative_density.size - 1)
        if segment_end <= first_positive:
            segment_end = min(first_positive + 10, derivative_density.size - 1)

        segment_slice = slice(first_positive, segment_end + 1)
        x_segment = x_smooth_axis[segment_slice]
        y_segment = derivative_density[segment_slice]
        fit_segment_x = x_segment.copy()
        fit_segment_y = y_segment.copy()
        fit_status = "insufficient_fit_segment_fallback_to_first_crossing"

        if x_segment.size >= 3 and np.max(y_segment) >= min_peak_height:
            fit_status = "fit_failed_fallback_to_first_crossing"
            def rising_exponential(x, amp, tau, x0):
                x = np.asarray(x)
                t = np.clip(x - x0, 0, None)
                tau = np.clip(tau, 1e-6, None)
                return amp * (1 - np.exp(-t / tau))

            amp0 = float(np.max(y_segment))
            tau0 = max(x_segment[-1] - x_segment[0], 1e-3)
            x0_0 = float(x_segment[0])
            p0 = [amp0, tau0, x0_0]
            bounds = (
                [0, 1e-6, x_segment[0] - 5 * abs(tau0)],
                [10 * max(amp0, 1.0), np.inf, x_segment[-1]],
            )

            try:
                with warnings.catch_warnings(record=True) as fit_warnings:
                    warnings.simplefilter("always", OptimizeWarning)
                    popt, _ = curve_fit(
                        rising_exponential,
                        x_segment,
                        y_segment,
                        p0=p0,
                        bounds=bounds,
                        maxfev=20000,
                    )
                if any(issubclass(item.category, OptimizeWarning) for item in fit_warnings):
                    raise RuntimeError("exponential fit covariance is indeterminate")
                fit_parameters = np.asarray(popt, dtype=float)
                exp_fit_x = np.linspace(x_segment[0], x_segment[-1], 300)
                exp_fit_y = rising_exponential(exp_fit_x, *popt)
                y_min = float(np.min(exp_fit_y))
                y_max = float(np.max(exp_fit_y))
                if y_max - y_min > 1e-9:
                    target_fraction = 0.05
                    target_y = y_min + target_fraction * (y_max - y_min)
                    # exp_fit_y is monotonic, so interpolation yields x at 5% height.
                    derivative_offset = float(np.interp(target_y, exp_fit_y, exp_fit_x))
                    fit_status = "fit_succeeded"
                else:
                    derivative_offset = x_smooth_axis[first_positive]
                    fit_status = "flat_fit_fallback_to_first_crossing"
            except RuntimeError:
                derivative_offset = x_smooth_axis[first_positive]
        else:
            derivative_offset = x_smooth_axis[first_positive]

    metrics.update(
        {
            "x_smooth_axis": x_smooth_axis,
            "padded_cdf": y_smooth_values,
            "padding_bins": int(pad_bins),
            "smoothed_cdf": smoothed_cdf,
            "derivative_density": derivative_density,
            "offset": derivative_offset,
            "exp_fit_x": exp_fit_x,
            "exp_fit_y": exp_fit_y,
            "first_positive_index": first_positive,
            "first_positive_x": float(x_smooth_axis[first_positive]),
            "qualified_peak_indices": qualified_peak_indices,
            "detected_peak_index": (
                selected_peak_index if peak_selection_method != "none" else None
            ),
            "peak_selection_method": peak_selection_method,
            "fit_segment_x": fit_segment_x,
            "fit_segment_y": fit_segment_y,
            "fit_parameters": fit_parameters,
            "fit_status": fit_status,
            "target_fraction": 0.05,
            "target_y": target_y,
            "q5": None,
            "q99": None,
        }
    )
    return metrics


def histogram_plateau_start(counts: np.ndarray, *, rel_th: float, abs_th: float) -> int | None:
    """Find the start of the longest qualifying run on the original bin axis.

    Exclude maximum-count bins without compressing the array: compressing the
    axis both invents adjacency across the peak and shifts the charge coordinate.
    """
    counts = np.asarray(counts)
    if counts.size == 0 or not np.any(counts > 0):
        return None
    maximum = np.max(counts)
    below_peak = counts < maximum
    if not np.any(below_peak):
        return None
    threshold = max(rel_th * np.max(counts[below_peak]), abs_th)
    qualifying = below_peak & (counts >= threshold)
    best_start = None
    best_length = current_length = 0
    for i, present in enumerate(qualifying):
        if not present:
            current_length = 0
            continue
        current_length += 1
        if current_length > best_length:
            best_length = current_length
            best_start = i - current_length + 1
    return best_start


def compute_histogram_pedestal_offset(Q_values: np.ndarray, *, rel_th: float, abs_th: float) -> float:
    """Fallback pedestal estimator used when the derivative method is not finite."""

    if Q_values.size == 0:
        return float("nan")

    offsets: list[float] = []
    bin_vector = np.linspace(50, 1500, 200)
    bin_vector = np.unique(bin_vector.astype(int))

    for number_of_bins in bin_vector:
        counts, bin_edges = np.histogram(Q_values, bins=int(number_of_bins))
        if counts.size == 0 or not np.any(counts > 0):
            continue

        start_index = histogram_plateau_start(counts, rel_th=rel_th, abs_th=abs_th)
        if start_index is None:
            continue
        offsets.append(float(bin_edges[start_index]))

    if offsets:
        return float(np.median(np.asarray(offsets, dtype=float)))

    finite_values = Q_values[np.isfinite(Q_values)]
    if finite_values.size == 0:
        return float("nan")
    counts, bin_edges = np.histogram(finite_values, bins="auto")
    positive_bins = np.where(counts > 0)[0]
    if positive_bins.size:
        return float(bin_edges[int(positive_bins[0])])
    return float(np.min(finite_values))


def fit_shifted_gamma_to_empirical_cdf(Q_values: np.ndarray, *, fit_limit: float) -> Optional[Dict[str, object]]:
    """Fit a shifted-gamma CDF through the supplied charge limit.

    This is a diagnostic alternative to the histogram/derivative estimator.
    Values above the fit limit are treated as a truncated high-charge tail. The
    model CDF is conditioned on charge <= the limit so it matches the selected
    sample rather than pretending the omitted tail was observed by the fit.
    """
    all_finite_values = np.asarray(Q_values, dtype=float)
    all_finite_values = all_finite_values[np.isfinite(all_finite_values)]
    values = np.sort(all_finite_values[all_finite_values <= fit_limit])
    if values.size < 10 or not np.isfinite(np.ptp(values)) or np.ptp(values) <= 0:
        return {
            "status": "insufficient_or_constant_sample",
            "x": values,
            "empirical_cdf": (np.arange(values.size, dtype=float) + 0.5) / values.size
            if values.size else np.asarray([], dtype=float),
            "sample_count": int(values.size),
            "excluded_above_limit": int(np.count_nonzero(all_finite_values > fit_limit)),
            "fit_limit": fit_limit,
        }

    n = values.size
    empirical_cdf = (np.arange(n, dtype=float) + 0.5) / n
    x_min = float(values[0])
    span = float(values[-1] - values[0])
    sample_std = float(np.std(values))
    fit_sample_mean = float(np.mean(values))
    fit_sample_variance = float(np.var(values, ddof=0))
    empirical_hist, empirical_edges = np.histogram(values, bins="fd")
    empirical_mode_bin = int(np.argmax(empirical_hist))
    fit_sample_mode = float(
        (empirical_edges[empirical_mode_bin] + empirical_edges[empirical_mode_bin + 1]) / 2.0
    )
    full_hist, full_edges = np.histogram(all_finite_values, bins="fd")
    full_mode_bin = int(np.argmax(full_hist))
    full_sample_mode = float(
        (full_edges[full_mode_bin] + full_edges[full_mode_bin + 1]) / 2.0
    )
    full_sample_mean = float(np.mean(all_finite_values))
    full_sample_variance = float(np.var(all_finite_values, ddof=0))

    # Optimize the natural parameters x0, log(shape), and log(scale). The log
    # transform enforces positive gamma parameters without shape/scale tuning
    # bounds; x0 = min(data) - exp(log_gap) enforces the support condition.
    def model(parameters: np.ndarray) -> np.ndarray:
        x0 = x_min - np.exp(parameters[0])
        shape = np.exp(parameters[1])
        scale = np.exp(parameters[2])
        fit_window_probability = gammainc(shape, max((fit_limit - x0) / scale, 0.0))
        fit_window_probability = max(float(fit_window_probability), np.finfo(float).tiny)
        return (
            gammainc(shape, np.maximum((values - x0) / scale, 0.0))
            / fit_window_probability
        )

    initial_gap = max(sample_std * 0.05, span * 1e-4, np.finfo(float).eps)
    initial_scale = max(sample_std / np.sqrt(2.0), span * 1e-3)
    starts = [("standard", np.log([initial_gap, 2.0, initial_scale]))]

    # For a shifted gamma with alpha > 1, mean - mode = theta. Combine that
    # estimate with variance = alpha*theta^2 and mean = x0 + alpha*theta to
    # obtain a second, data-derived starting point. If its x0 violates the
    # support constraint, place that start just below the sample minimum.
    moment_theta = fit_sample_mean - fit_sample_mode
    if np.isfinite(moment_theta) and moment_theta > 0:
        moment_alpha = fit_sample_variance / moment_theta**2
        moment_x0 = fit_sample_mean - moment_alpha * moment_theta
        support_gap = max(span * 1e-4, np.finfo(float).eps)
        moment_gap = max(x_min - moment_x0, support_gap)
        if (
            np.isfinite(moment_alpha)
            and moment_alpha > 1.0
            and np.isfinite(moment_gap)
        ):
            starts.append(
                (
                    "empirical_moments"
                    if moment_x0 < x_min else "empirical_moments_support_adjusted",
                    np.log([moment_gap, moment_alpha, moment_theta]),
                )
            )

    try:
        from scipy.optimize import least_squares

        # There is one residual per observed sample, not one per x-bin. Thus
        # high-density charge regions contribute proportionally more residuals
        # and already carry more influence; multiplying by density again would
        # double-weight those regions.
        successful_fits = []
        failure_messages = []
        for start_label, start_parameters in starts:
            try:
                with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
                    candidate = least_squares(
                        lambda parameters: model(parameters) - empirical_cdf,
                        start_parameters,
                        max_nfev=5000,
                    )
                    candidate_cdf = model(candidate.x)
                if (
                    candidate.success
                    and np.all(np.isfinite(candidate.x))
                    and np.all(np.isfinite(candidate_cdf))
                ):
                    candidate_residual = empirical_cdf - candidate_cdf
                    candidate_rmse = float(np.sqrt(np.mean(candidate_residual**2)))
                    successful_fits.append(
                        (candidate_rmse, start_label, candidate, candidate_cdf)
                    )
                else:
                    failure_messages.append(f"{start_label}: {candidate.message}")
            except (FloatingPointError, ValueError, RuntimeError, OverflowError) as exc:
                failure_messages.append(f"{start_label}: {exc}")
        if not successful_fits:
            return {
                "status": "fit_failed: " + "; ".join(failure_messages),
                "x": values,
                "empirical_cdf": empirical_cdf,
                "sample_count": int(values.size),
                "excluded_above_limit": int(np.count_nonzero(all_finite_values > fit_limit)),
                "fit_limit": fit_limit,
            }

        _, chosen_start, fit, fitted_cdf = min(successful_fits, key=lambda item: item[0])
        x0 = x_min - float(np.exp(fit.x[0]))
        shape = float(np.exp(fit.x[1]))
        scale = float(np.exp(fit.x[2]))
        fit_window_probability = float(
            gammainc(shape, max((fit_limit - x0) / scale, 0.0))
        )
        residual = empirical_cdf - fitted_cdf
        theoretical_mode = x0 + max(shape - 1.0, 0.0) * scale
        theoretical_mean = x0 + shape * scale
        theoretical_variance = shape * scale**2
        return {
            "status": "fit_succeeded",
            "x0": x0,
            "shape": shape,
            "scale": scale,
            "mode": theoretical_mode,
            "mean": theoretical_mean,
            "variance": theoretical_variance,
            # Keep full-sample empirical moments for comparison with the
            # untruncated theoretical gamma moments. The optimizer starts use
            # the fit-window moments above, excluding the high-charge tail.
            "empirical_mode": full_sample_mode,
            "empirical_mean": full_sample_mean,
            "empirical_variance": full_sample_variance,
            "fit_window_empirical_mode": fit_sample_mode,
            "fit_window_empirical_mean": fit_sample_mean,
            "fit_window_empirical_variance": fit_sample_variance,
            "x": values,
            "sample_count": int(values.size),
            "excluded_above_limit": int(np.count_nonzero(all_finite_values > fit_limit)),
            "fit_limit": fit_limit,
            "fit_window_probability": fit_window_probability,
            "empirical_cdf": empirical_cdf,
            "fitted_cdf": fitted_cdf,
            "residual": residual,
            "cdf_rmse": float(np.sqrt(np.mean(residual**2))),
            "initialization": chosen_start,
            "successful_starts": len(successful_fits),
            "candidate_rmse": {
                start_label: candidate_rmse
                for candidate_rmse, start_label, _, _ in successful_fits
            },
        }
    except (FloatingPointError, ValueError, RuntimeError, OverflowError) as exc:
        return {
            "status": f"fit_failed: {exc}",
            "x": values,
            "empirical_cdf": empirical_cdf,
            "sample_count": int(values.size),
            "excluded_above_limit": int(np.count_nonzero(all_finite_values > fit_limit)),
            "fit_limit": fit_limit,
        }


def fit_logistic_cdf_to_crosstalk_sample(Q_values: np.ndarray) -> dict[str, object]:
    """Fit a sample-weighted logistic CDF; its location is the center candidate.

    The fit is performed at unique ADC values. Each empirical-CDF residual is
    weighted by the square root of the number of samples at that ADC value,
    which is equivalent to repeating that point once per observation without
    constructing an unnecessarily large residual vector.
    """
    values = np.asarray(Q_values, dtype=float)
    values = values[np.isfinite(values) & (values != 0)]
    if values.size < 20 or np.ptp(values) <= 0:
        return {
            "status": "insufficient_or_constant_sample",
            "sample_count": int(values.size),
        }

    unique_x, counts = np.unique(values, return_counts=True)
    n = int(counts.sum())
    empirical_cdf = (np.cumsum(counts, dtype=float) - 0.5 * counts) / n
    weights = np.sqrt(counts / n)
    x_min = float(unique_x[0])
    x_max = float(unique_x[-1])
    span = x_max - x_min
    q25, median, q75 = np.quantile(values, [0.25, 0.5, 0.75])
    initial_scale = max(float((q75 - q25) / (2.0 * np.log(3.0))), span * 1e-3)
    scale_min = max(span * 1e-5, np.finfo(float).eps)
    scale_max = max(span * 10.0, initial_scale * 10.0)

    def cdf(location: float, scale: float) -> np.ndarray:
        z = np.clip((unique_x - location) / scale, -700.0, 700.0)
        return 1.0 / (1.0 + np.exp(-z))

    try:
        from scipy.optimize import least_squares

        fitted = least_squares(
            lambda parameters: (
                cdf(float(parameters[0]), float(np.exp(parameters[1])))
                - empirical_cdf
            ) * weights,
            x0=np.asarray([median, np.log(initial_scale)], dtype=float),
            bounds=(
                np.asarray([x_min, np.log(scale_min)]),
                np.asarray([x_max, np.log(scale_max)]),
            ),
            max_nfev=3000,
        )
        location = float(fitted.x[0])
        scale = float(np.exp(fitted.x[1]))
        fitted_cdf = cdf(location, scale)
        residual = empirical_cdf - fitted_cdf
        return {
            "status": "fit_succeeded" if fitted.success else "fit_failed",
            "center": location,
            "logistic_scale": scale,
            "width_10_90": float(2.0 * np.log(9.0) * scale),
            "gaussian_sigma_equivalent": float(np.pi / np.sqrt(3.0) * scale),
            "sample_count": n,
            "cdf_weighted_rmse": float(np.sqrt(np.sum(weights**2 * residual**2))),
            "unique_charge": unique_x,
            "empirical_cdf": empirical_cdf,
            "fitted_cdf": fitted_cdf,
            "residual": residual,
            "optimizer_message": str(fitted.message),
        }
    except (FloatingPointError, ValueError, RuntimeError, OverflowError) as exc:
        return {"status": f"fit_failed: {exc}", "sample_count": n}
