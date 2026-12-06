"""Read-only projection diagnostics for Task 4 track populations."""

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter

from .step1_shared import normalize_tt_label


def _extract_projection_arrays(df_input: pd.DataFrame) -> tuple[np.ndarray | None, np.ndarray | None, str]:
    if {"tim_xp", "tim_yp"}.issubset(df_input.columns):
        return (
            pd.to_numeric(df_input["tim_xp"], errors="coerce").to_numpy(dtype=float),
            pd.to_numeric(df_input["tim_yp"], errors="coerce").to_numpy(dtype=float),
            "tim_xp_tim_yp",
        )

    if {"xp", "yp"}.issubset(df_input.columns):
        return (
            pd.to_numeric(df_input["xp"], errors="coerce").to_numpy(dtype=float),
            pd.to_numeric(df_input["yp"], errors="coerce").to_numpy(dtype=float),
            "xp_yp",
        )

    if {"theta", "phi"}.issubset(df_input.columns):
        theta_vals = pd.to_numeric(df_input["theta"], errors="coerce").to_numpy(dtype=float)
        phi_vals = pd.to_numeric(df_input["phi"], errors="coerce").to_numpy(dtype=float)
        tan_theta_vals = np.tan(theta_vals)
        return (
            tan_theta_vals * np.cos(phi_vals),
            tan_theta_vals * np.sin(phi_vals),
            "theta_phi_backcalc",
        )

    return None, None, "missing"

def _ellipse_scale_for_peak_fraction(peak_fraction: float) -> float:
    try:
        value = float(peak_fraction)
    except (TypeError, ValueError):
        return float("nan")
    if not np.isfinite(value) or not (0.0 < value < 1.0):
        return float("nan")
    return float(np.sqrt(max(0.0, -2.0 * np.log(value))))

def _fit_elliptical_gaussian_to_density(
    density: np.ndarray,
    x_centers: np.ndarray,
    y_centers: np.ndarray,
) -> dict[str, object] | None:
    density = np.asarray(density, dtype=float)
    if density.ndim != 2 or density.size == 0:
        return None

    weights = np.where(np.isfinite(density) & (density > 0.0), density, 0.0)
    total_weight = float(weights.sum())
    if total_weight <= 0.0:
        return None

    xx, yy = np.meshgrid(np.asarray(x_centers, dtype=float), np.asarray(y_centers, dtype=float), indexing="ij")
    x_flat = xx.ravel()
    y_flat = yy.ravel()
    w_flat = weights.ravel()
    positive = w_flat > 0.0
    if int(np.count_nonzero(positive)) < 6:
        return None

    x_vals = x_flat[positive]
    y_vals = y_flat[positive]
    w_vals = w_flat[positive]

    center_x = float(np.average(x_vals, weights=w_vals))
    center_y = float(np.average(y_vals, weights=w_vals))
    dx = x_vals - center_x
    dy = y_vals - center_y
    cov_xx = float(np.average(dx * dx, weights=w_vals))
    cov_xy = float(np.average(dx * dy, weights=w_vals))
    cov_yy = float(np.average(dy * dy, weights=w_vals))
    cov = np.array([[cov_xx, cov_xy], [cov_xy, cov_yy]], dtype=float)
    if not np.all(np.isfinite(cov)):
        return None

    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvals = np.asarray(eigvals[order], dtype=float)
    eigvecs = np.asarray(eigvecs[:, order], dtype=float)
    eigvals = np.clip(eigvals, 0.0, None)
    if eigvals.size < 2 or eigvals[1] <= 0.0:
        return None

    sigma_major = float(np.sqrt(eigvals[0]))
    sigma_minor = float(np.sqrt(eigvals[1]))
    if not (np.isfinite(sigma_major) and np.isfinite(sigma_minor) and sigma_minor > 0.0):
        return None

    major_vector = eigvecs[:, 0]
    minor_vector = eigvecs[:, 1]
    rotation_deg = float(np.degrees(np.arctan2(major_vector[1], major_vector[0])))
    while rotation_deg > 90.0:
        rotation_deg -= 180.0
    while rotation_deg <= -90.0:
        rotation_deg += 180.0

    return {
        "center_x": center_x,
        "center_y": center_y,
        "cov_xx": cov_xx,
        "cov_yy": cov_yy,
        "sigma_x": float(np.sqrt(max(cov_xx, 0.0))),
        "sigma_y": float(np.sqrt(max(cov_yy, 0.0))),
        "sigma_major": sigma_major,
        "sigma_minor": sigma_minor,
        "major_vector": major_vector.astype(float),
        "minor_vector": minor_vector.astype(float),
        "rotation_deg": rotation_deg,
        "covariance": cov,
    }

def projection_ellipse_diagnostic(
    df_input: pd.DataFrame,
    cfg: dict[str, object],
    *,
    tt_col: str | None,
) -> dict[str, object]:
    """Summarize projected track slopes by accepted topology."""
    if tt_col is None:
        return {
            "available": False,
            "reason": "missing_tt_task4_fit",
            "config": cfg,
            "projection_source": "missing",
            "tt_results": {},
        }

    xproj_all, yproj_all, projection_source = _extract_projection_arrays(df_input)
    if xproj_all is None or yproj_all is None:
        return {
            "available": False,
            "reason": "missing_projection_columns",
            "config": cfg,
            "projection_source": projection_source,
            "tt_results": {},
        }

    tt_all = pd.to_numeric(df_input[tt_col], errors="coerce").fillna(0).to_numpy(dtype=np.int32)
    x_min = float(cfg["x_min"])
    x_max = float(cfg["x_max"])
    y_min = float(cfg["y_min"])
    y_max = float(cfg["y_max"])
    axis_quantile_min = float(cfg["axis_quantile_min"])
    axis_quantile_max = float(cfg["axis_quantile_max"])
    if axis_quantile_max <= axis_quantile_min:
        axis_quantile_min = 0.01
        axis_quantile_max = 0.99
    bin_count = int(cfg["bin_count"])
    fwhm_scale = _ellipse_scale_for_peak_fraction(0.5)

    tt_results: dict[str, dict[str, object]] = {}
    available_any = False
    for tt_label in tuple(cfg.get("focus_definitive_tt", ())):
        tt_int = int(normalize_tt_label(tt_label, default="0") or 0)
        tt_mask = tt_all == tt_int
        x_tt = np.asarray(xproj_all[tt_mask], dtype=float)
        y_tt = np.asarray(yproj_all[tt_mask], dtype=float)
        valid = (
            np.isfinite(x_tt)
            & np.isfinite(y_tt)
            & (x_tt >= x_min)
            & (x_tt <= x_max)
            & (y_tt >= y_min)
            & (y_tt <= y_max)
        )
        x_sel = x_tt[valid]
        y_sel = y_tt[valid]

        result: dict[str, object] = {
            "available": False,
            "reason": "insufficient_points",
            "tt_label": tt_label,
            "n_points": int(x_sel.size),
            "projection_source": projection_source,
        }
        if x_sel.size < int(cfg["min_points"]):
            tt_results[str(tt_label)] = result
            continue

        x_q_lo, x_q_hi = np.quantile(x_sel, [axis_quantile_min, axis_quantile_max])
        y_q_lo, y_q_hi = np.quantile(y_sel, [axis_quantile_min, axis_quantile_max])
        x_mid = 0.5 * float(x_q_lo + x_q_hi)
        y_mid = 0.5 * float(y_q_lo + y_q_hi)
        half_span = 0.5 * max(float(x_q_hi - x_q_lo), float(y_q_hi - y_q_lo))
        min_half_span = 0.025 * max(float(x_max - x_min), float(y_max - y_min))
        half_span = max(half_span, min_half_span)
        plot_x_min = max(float(x_min), x_mid - half_span)
        plot_x_max = min(float(x_max), x_mid + half_span)
        plot_y_min = max(float(y_min), y_mid - half_span)
        plot_y_max = min(float(y_max), y_mid + half_span)
        x_edges = np.linspace(plot_x_min, plot_x_max, bin_count + 1)
        y_edges = np.linspace(plot_y_min, plot_y_max, bin_count + 1)
        x_centers = 0.5 * (x_edges[:-1] + x_edges[1:])
        y_centers = 0.5 * (y_edges[:-1] + y_edges[1:])

        hist, _, _ = np.histogram2d(x_sel, y_sel, bins=[x_edges, y_edges])
        density = np.asarray(hist, dtype=float)
        sigma_bins = float(cfg["smoothing_sigma_bins"])
        if sigma_bins > 0.0:
            density = gaussian_filter(density, sigma=sigma_bins, mode="nearest")

        peak_density = float(np.nanmax(density)) if density.size > 0 else 0.0
        if not np.isfinite(peak_density) or peak_density <= 0.0:
            result["reason"] = "zero_density"
            tt_results[str(tt_label)] = result
            continue

        ellipse_model = _fit_elliptical_gaussian_to_density(density, x_centers, y_centers)
        if ellipse_model is None:
            result["reason"] = "ellipse_fit_failed"
            tt_results[str(tt_label)] = result
            continue

        sigma_major = float(ellipse_model["sigma_major"])
        sigma_minor = float(ellipse_model["sigma_minor"])
        major_vector = np.asarray(ellipse_model["major_vector"], dtype=float)
        minor_vector = np.asarray(ellipse_model["minor_vector"], dtype=float)
        fwhm_semiaxis_major = sigma_major * fwhm_scale
        fwhm_semiaxis_minor = sigma_minor * fwhm_scale
        fwhm_halfwidth_x = float(
            np.sqrt(
                (fwhm_semiaxis_major * major_vector[0]) ** 2
                + (fwhm_semiaxis_minor * minor_vector[0]) ** 2
            )
        )
        fwhm_halfwidth_y = float(
            np.sqrt(
                (fwhm_semiaxis_major * major_vector[1]) ** 2
                + (fwhm_semiaxis_minor * minor_vector[1]) ** 2
            )
        )
        fwhm_axis_ratio = (
            float(fwhm_semiaxis_major / fwhm_semiaxis_minor)
            if fwhm_semiaxis_minor > 0.0
            else float("nan")
        )
        fwhm_halfwidth_x_over_y = (
            float(fwhm_halfwidth_x / fwhm_halfwidth_y)
            if fwhm_halfwidth_y > 0.0
            else float("nan")
        )

        result.update(
            {
                "available": True,
                "reason": "ok",
                "peak_density": peak_density,
                "density": density,
                "normalized_density": density / peak_density,
                "x_edges": x_edges,
                "y_edges": y_edges,
                "x_centers": x_centers,
                "y_centers": y_centers,
                "contour_fractions": np.asarray(cfg["contour_fractions"], dtype=float),
                "ellipse_model": ellipse_model,
                "plot_x_min": plot_x_min,
                "plot_x_max": plot_x_max,
                "plot_y_min": plot_y_min,
                "plot_y_max": plot_y_max,
                "fwhm_semiaxis_major": float(fwhm_semiaxis_major),
                "fwhm_semiaxis_minor": float(fwhm_semiaxis_minor),
                "fwhm_axis_ratio_major_over_minor": fwhm_axis_ratio,
                "fwhm_halfwidth_xproj": fwhm_halfwidth_x,
                "fwhm_halfwidth_yproj": fwhm_halfwidth_y,
                "fwhm_halfwidth_x_over_y": fwhm_halfwidth_x_over_y,
            }
        )
        tt_results[str(tt_label)] = result
        available_any = True

    return {
        "available": available_any,
        "reason": "ok" if available_any else "no_valid_tt_payloads",
        "config": cfg,
        "projection_source": projection_source,
        "tt_results": tt_results,
    }
