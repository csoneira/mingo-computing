"""Telescope efficiency and robust-efficiency diagnostics.

Extracted from Task 4 without changing their definitions. These are read-only
secondary analyses of accepted plane observations, not track fit acceptance.
"""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

from .reconstruction_numerics import reference_plane_charge, wilson_binomial_bounds

_EFFICIENCY_VECTOR_AXIS_ORDER = ("x", "y", "theta", "phi")
_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE = 0.05

def _task4_parse_optional_float(raw_value: object) -> float | None:
    if raw_value is None:
        return None
    if isinstance(raw_value, str) and raw_value.strip().lower() in {"", "none", "null"}:
        return None
    try:
        parsed = float(raw_value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(parsed):
        return None
    return float(parsed)

def _task4_get_optional_config_float(config_obj: Mapping[str, object], *keys: str) -> float | None:
    for key in keys:
        if not key:
            continue
        if key in config_obj:
            return _task4_parse_optional_float(config_obj.get(key))
    return None

def _safe_cfg_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)

def _safe_cfg_float(value, default):
    try:
        out = float(value)
    except (TypeError, ValueError):
        return float(default)
    return float(out) if np.isfinite(out) else float(default)

def _safe_cfg_optional_float(value):
    if value in (None, "", "null", "None"):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return float(out) if np.isfinite(out) else None

def _resolve_task4_track_efficiency_fiducial_cfg(config_obj: Mapping[str, object]) -> dict[str, object]:
    return {
        "event_charge_left": _task4_get_optional_config_float(config_obj, "fiducial_event_charge_left"),
        "event_charge_right": _task4_get_optional_config_float(config_obj, "fiducial_event_charge_right"),
        # "x_left": _task4_get_optional_config_float(
        #     config_obj,
        #     "fiducial_x_left",
        #     "fiducial_x_plane_1_left",
        # ),
        # "x_right": _task4_get_optional_config_float(
        #     config_obj,
        #     "fiducial_x_right",
        #     "fiducial_x_plane_1_right",
        # ),
        "theta_left_deg": _task4_get_optional_config_float(config_obj, "fiducial_theta_left"),
        "theta_right_deg": _task4_get_optional_config_float(config_obj, "fiducial_theta_right"),
        "x_by_plane": {
            plane: {
                "left": _task4_get_optional_config_float(config_obj, f"fiducial_x_plane_{plane}_left"),
                "right": _task4_get_optional_config_float(config_obj, f"fiducial_x_plane_{plane}_right"),
            }
            for plane in range(1, 5)
        },
        "y_by_plane": {
            plane: {
                "left": _task4_get_optional_config_float(config_obj, f"fiducial_y_plane_{plane}_left"),
                "right": _task4_get_optional_config_float(config_obj, f"fiducial_y_plane_{plane}_right"),
            }
            for plane in range(1, 5)
        },
    }

def _task4_resolve_region_bounds(
    left_limit: float | None,
    right_limit: float | None,
    physical_left: float,
    physical_right: float,
) -> tuple[float, float]:
    left = float(left_limit) if left_limit is not None else float(physical_left)
    right = float(right_limit) if right_limit is not None else float(physical_right)
    left = max(float(physical_left), min(left, float(physical_right)))
    right = max(float(physical_left), min(right, float(physical_right)))
    if right <= left:
        return float(physical_left), float(physical_right)
    return left, right

def _resolve_task4_efficiency_metadata_cfg(config_dict):
    raw = config_dict.get("efficiency_metadata", {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "x_bin_count": max(1, _safe_cfg_int(raw.get("x_bin_count", 15), 15)),
        "y_bin_count": max(1, _safe_cfg_int(raw.get("y_bin_count", 20), 20)),
        "theta_bin_count": max(1, _safe_cfg_int(raw.get("theta_bin_count", 20), 20)),
        "phi_bin_count": max(1, _safe_cfg_int(raw.get("phi_bin_count", 24), 24)),
        "x_min_mm": raw.get("x_min_mm", None),
        "x_max_mm": raw.get("x_max_mm", None),
        "y_min_mm": raw.get("y_min_mm", None),
        "y_max_mm": raw.get("y_max_mm", None),
        "theta_min_deg": raw.get("theta_min_deg", None),
        "theta_max_deg": raw.get("theta_max_deg", None),
        "phi_min_deg": raw.get("phi_min_deg", None),
        "phi_max_deg": raw.get("phi_max_deg", None),
        "min_pool_events": max(1, _safe_cfg_int(raw.get("min_pool_events", 20), 20)),
        "min_accepted_events": max(1, _safe_cfg_int(raw.get("min_accepted_events", 10), 10)),
        "summary_fiducial_x_abs_max_mm": _safe_cfg_optional_float(
            raw.get("summary_fiducial_x_abs_max_mm", None)
        ),
        "summary_fiducial_y_abs_max_mm": _safe_cfg_optional_float(
            raw.get("summary_fiducial_y_abs_max_mm", None)
        ),
        "summary_fiducial_theta_max_deg": _safe_cfg_optional_float(
            raw.get("summary_fiducial_theta_max_deg", None)
        ),
        "summary_fiducial_phi_abs_max_deg": _safe_cfg_optional_float(
            raw.get("summary_fiducial_phi_abs_max_deg", None)
        ),
    }

def _efficiency_center_field(axis_name):
    return "center_deg" if axis_name in {"theta", "phi"} else "center_mm"


def _make_efficiency_curve(values, fired, bins):
    vals = np.asarray(values, dtype=float)
    fire = np.asarray(fired, dtype=float)
    centers = 0.5 * (bins[:-1] + bins[1:])
    valid = np.isfinite(vals) & ((fire == 0) | (fire == 1))
    num, _ = np.histogram(vals[valid & (fire == 1)], bins=bins)
    den, _ = np.histogram(vals[valid], bins=bins)
    with np.errstate(invalid="ignore", divide="ignore"):
        eff = np.where(den > 0, num / den, np.nan)
    lower, upper = wilson_binomial_bounds(num, den)
    return {
        "centers": centers.astype(float),
        "eff": np.asarray(eff, dtype=float),
        "unc": (upper - lower) / 2,
        "ci_low": lower,
        "ci_high": upper,
        "den": np.asarray(den, dtype=float),
    }

def _histogram_bin_indices(values, bins):
    vals = np.asarray(values, dtype=float)
    out = np.full(vals.shape, -1, dtype=np.int32)
    if vals.size == 0 or len(bins) < 2:
        return out

    valid = np.isfinite(vals) & (vals >= float(bins[0])) & (vals <= float(bins[-1]))
    if not np.any(valid):
        return out

    out[valid] = np.digitize(vals[valid], bins[1:-1], right=False).astype(np.int32)
    return out

def _compute_efficiency_summary_bin_mask(centers, eff_vals, den_vals, axis_name, cfg_eff):
    valid = np.isfinite(centers) & np.isfinite(eff_vals) & np.isfinite(den_vals) & (den_vals > 0)
    if axis_name == "x":
        limit = cfg_eff.get("summary_fiducial_x_abs_max_mm", None)
        if limit is not None:
            valid &= np.abs(centers) <= float(limit)
    elif axis_name == "y":
        limit = cfg_eff.get("summary_fiducial_y_abs_max_mm", None)
        if limit is not None:
            valid &= np.abs(centers) <= float(limit)
    elif axis_name == "theta":
        limit = cfg_eff.get("summary_fiducial_theta_max_deg", None)
        if limit is not None:
            valid &= centers <= float(limit)
    elif axis_name == "phi":
        limit = cfg_eff.get("summary_fiducial_phi_abs_max_deg", None)
        if limit is not None:
            valid &= np.abs(centers) <= float(limit)
    return valid

def _extract_efficiency_summary_arrays(axis_payload, axis_name, cfg_eff):
    centers = np.asarray(axis_payload.get("centers", []), dtype=float)
    eff_vals = np.asarray(axis_payload.get("eff", []), dtype=float)
    unc_vals = np.asarray(axis_payload.get("unc", []), dtype=float)
    den_vals = np.asarray(axis_payload.get("den", []), dtype=float)
    valid = _compute_efficiency_summary_bin_mask(
        centers,
        eff_vals,
        den_vals,
        axis_name,
        cfg_eff,
    )
    return centers, eff_vals, unc_vals, den_vals, valid

def _compute_robust_x_center_eff(axis_payload, cfg_eff):
    summary = _compute_efficiency_scalar_summary(axis_payload, "x", cfg_eff)
    eff = summary.get("eff", np.nan)
    return float(eff) if np.isfinite(eff) else np.nan

def _intersect_required_indices(*indices):
    if not indices or any(index is None for index in indices):
        return None
    intersection = pd.Index(indices[0])
    for index in indices[1:]:
        intersection = intersection.intersection(pd.Index(index), sort=False)
    return intersection

def _required_track_efficiency_hit_columns():
    return tuple(
        f"p{plane}_{suffix}"
        for plane in range(1, 5)
        for suffix in ("tdif", "ypos")
    )

def _extract_track_efficiency_hit_arrays(df_plot, tdiff_to_x):
    x_hits = np.column_stack(
        [
            pd.to_numeric(df_plot[f"p{plane}_tdif"], errors="coerce").to_numpy(dtype=float)
            * float(tdiff_to_x)
            for plane in range(1, 5)
        ]
    )
    y_hits = np.column_stack(
        [
            pd.to_numeric(df_plot[f"p{plane}_ypos"], errors="coerce").to_numpy(dtype=float)
            for plane in range(1, 5)
        ]
    )
    return x_hits, y_hits

def _fit_three_plane_telescope_projection(x_hits, y_hits, z_arr, test_plane_zero_idx):
    other_idx = [idx for idx in range(4) if idx != int(test_plane_zero_idx)]
    z_known = np.asarray(z_arr[other_idx], dtype=float)
    z_test = float(z_arr[int(test_plane_zero_idx)])
    z_mean = float(np.mean(z_known))
    z_delta = z_known - z_mean
    z_denom = float(np.sum(z_delta * z_delta))

    n_rows = int(x_hits.shape[0])
    out = {
        "x_pred": np.full(n_rows, np.nan, dtype=float),
        "y_pred": np.full(n_rows, np.nan, dtype=float),
        "theta_pred_deg": np.full(n_rows, np.nan, dtype=float),
        "phi_pred_deg": np.full(n_rows, np.nan, dtype=float),
        "valid": np.zeros(n_rows, dtype=bool),
    }
    if n_rows == 0 or not np.isfinite(z_denom) or z_denom <= 0.0:
        return out

    x_known = np.asarray(x_hits[:, other_idx], dtype=float)
    y_known = np.asarray(y_hits[:, other_idx], dtype=float)
    valid = np.isfinite(x_known).all(axis=1) & np.isfinite(y_known).all(axis=1)
    if not np.any(valid):
        return out

    x_fit = x_known[valid]
    y_fit = y_known[valid]
    x_mean = np.mean(x_fit, axis=1)
    y_mean = np.mean(y_fit, axis=1)
    slope_x = np.sum((x_fit - x_mean[:, None]) * z_delta[None, :], axis=1) / z_denom
    slope_y = np.sum((y_fit - y_mean[:, None]) * z_delta[None, :], axis=1) / z_denom
    intercept_x = x_mean - slope_x * z_mean
    intercept_y = y_mean - slope_y * z_mean

    out["x_pred"][valid] = intercept_x + slope_x * z_test
    out["y_pred"][valid] = intercept_y + slope_y * z_test
    out["theta_pred_deg"][valid] = np.degrees(np.arctan(np.hypot(slope_x, slope_y)))
    out["phi_pred_deg"][valid] = np.degrees(np.arctan2(slope_y, slope_x))
    out["valid"] = valid
    return out

def _select_robust_plateau_event_indices(
    axis_payload,
    *,
    cfg_eff,
    axis_values,
    bins,
    accepted_indices,
    axis_name="x",
    tolerance,
    center_eff=np.nan,
    fired=None,
    fired_only=False,
):
    centers = np.asarray(axis_payload.get("centers", []), dtype=float)
    eff_vals = np.asarray(axis_payload.get("eff", []), dtype=float)
    den_vals = np.asarray(axis_payload.get("den", []), dtype=float)
    valid_bins = _compute_efficiency_summary_bin_mask(
        centers,
        eff_vals,
        den_vals,
        axis_name,
        cfg_eff,
    )
    if not np.any(valid_bins):
        return None

    if eff_vals.shape[0] != len(bins) - 1:
        return None

    if not np.isfinite(center_eff):
        center_eff = _compute_efficiency_scalar_summary(axis_payload, axis_name, cfg_eff).get("eff", np.nan)
    if not np.isfinite(center_eff):
        return None

    plateau_bins = valid_bins & (np.abs(eff_vals - center_eff) <= float(tolerance))

    accepted_index = pd.Index(accepted_indices)
    bin_indices = _histogram_bin_indices(axis_values, bins)
    if len(accepted_index) != len(bin_indices):
        return None

    selected = bin_indices >= 0
    if fired_only:
        if fired is None:
            return None
        fired_arr = np.asarray(fired, dtype=float)
        if len(fired_arr) != len(bin_indices):
            return None
        selected &= fired_arr > 0.5
    if np.any(selected):
        in_plateau = np.zeros(selected.shape, dtype=bool)
        in_plateau[selected] = plateau_bins[bin_indices[selected]]
        selected &= in_plateau

    return accepted_index[selected]

def _select_efficiency_summary_event_indices(
    axis_payload,
    *,
    cfg_eff,
    axis_values,
    bins,
    accepted_indices,
    axis_name="x",
    fired=None,
    fired_only=False,
):
    centers = np.asarray(axis_payload.get("centers", []), dtype=float)
    eff_vals = np.asarray(axis_payload.get("eff", []), dtype=float)
    den_vals = np.asarray(axis_payload.get("den", []), dtype=float)
    valid_bins = _compute_efficiency_summary_bin_mask(
        centers,
        eff_vals,
        den_vals,
        axis_name,
        cfg_eff,
    )
    if not np.any(valid_bins):
        return None

    if eff_vals.shape[0] != len(bins) - 1:
        return None

    accepted_index = pd.Index(accepted_indices)
    bin_indices = _histogram_bin_indices(axis_values, bins)
    if len(accepted_index) != len(bin_indices):
        return None

    selected = bin_indices >= 0
    if fired_only:
        if fired is None:
            return None
        fired_arr = np.asarray(fired, dtype=float)
        if len(fired_arr) != len(bin_indices):
            return None
        selected &= fired_arr > 0.5
    if np.any(selected):
        in_summary = np.zeros(selected.shape, dtype=bool)
        in_summary[selected] = valid_bins[bin_indices[selected]]
        selected &= in_summary

    return accepted_index[selected]

def _compute_efficiency_scalar_summary(axis_payload, axis_name, cfg_eff):
    centers, eff_vals, unc_vals, den_vals, valid = _extract_efficiency_summary_arrays(
        axis_payload,
        axis_name,
        cfg_eff,
    )

    out = {
        "eff": np.nan,
        "unc": np.nan,
        "ci_low": np.nan,
        "ci_high": np.nan,
        "n_denom": 0,
        "n_bins_used": int(np.sum(valid)),
        "selected_center": np.nan,
    }
    if not np.any(valid):
        return out

    if axis_name == "theta":
        valid_idx = np.flatnonzero(valid)
        # The theta scalar summary is defined by the bin closest to normal incidence,
        # not by the maximum efficiency inside the fiducial theta band.
        best_local = valid_idx[np.nanargmin(np.abs(centers[valid_idx]))]
        out["eff"] = float(eff_vals[best_local])
        out["n_denom"] = int(den_vals[best_local]) if best_local < len(den_vals) else 0
        lower, upper = wilson_binomial_bounds(out["eff"] * out["n_denom"], out["n_denom"])
        out["ci_low"], out["ci_high"] = float(lower), float(upper)
        out["unc"] = float((upper - lower) / 2)
        out["selected_center"] = float(centers[best_local])
        return out

    den_region = den_vals[valid]
    eff_region = eff_vals[valid]
    denom = float(np.sum(den_region))
    if not np.isfinite(denom) or denom <= 0.0:
        return out
    num = float(np.sum(den_region * eff_region))
    eff_mean = num / denom
    out["eff"] = float(eff_mean)
    lower, upper = wilson_binomial_bounds(num, denom)
    out["ci_low"], out["ci_high"] = float(lower), float(upper)
    out["unc"] = float((upper - lower) / 2)
    out["n_denom"] = int(round(denom))
    return out

def _resolve_efficiency_edges(
    *,
    cfg_eff,
    strip_half,
    width_half,
    theta_left_filter,
    theta_right_filter,
    phi_left_filter,
    phi_right_filter,
):
    x_min = _safe_cfg_float(cfg_eff.get("x_min_mm", None), -float(strip_half))
    x_max = _safe_cfg_float(cfg_eff.get("x_max_mm", None), float(strip_half))
    y_min = _safe_cfg_float(cfg_eff.get("y_min_mm", None), -float(width_half))
    y_max = _safe_cfg_float(cfg_eff.get("y_max_mm", None), float(width_half))
    theta_min_deg = _safe_cfg_float(
        cfg_eff.get("theta_min_deg", None),
        float(np.degrees(theta_left_filter)),
    )
    theta_max_deg = _safe_cfg_float(
        cfg_eff.get("theta_max_deg", None),
        float(np.degrees(theta_right_filter)),
    )
    phi_min_deg = _safe_cfg_float(
        cfg_eff.get("phi_min_deg", None),
        float(np.degrees(phi_left_filter)),
    )
    phi_max_deg = _safe_cfg_float(
        cfg_eff.get("phi_max_deg", None),
        float(np.degrees(phi_right_filter)),
    )

    x_min = max(-float(strip_half), min(x_min, float(strip_half)))
    x_max = max(-float(strip_half), min(x_max, float(strip_half)))
    y_min = max(-float(width_half), min(y_min, float(width_half)))
    y_max = max(-float(width_half), min(y_max, float(width_half)))
    theta_min_deg = max(0.0, theta_min_deg)
    theta_max_deg = max(theta_min_deg + 1e-6, min(theta_max_deg, 90.0))
    phi_min_deg = max(-180.0, min(phi_min_deg, 180.0))
    phi_max_deg = max(-180.0, min(phi_max_deg, 180.0))

    if x_max <= x_min:
        x_min, x_max = -float(strip_half), float(strip_half)
    if y_max <= y_min:
        y_min, y_max = -float(width_half), float(width_half)
    if phi_max_deg <= phi_min_deg:
        phi_min_deg = float(np.degrees(phi_left_filter))
        phi_max_deg = float(np.degrees(phi_right_filter))
        if phi_max_deg <= phi_min_deg:
            phi_min_deg, phi_max_deg = -180.0, 180.0

    return {
        "x": np.linspace(x_min, x_max, int(cfg_eff["x_bin_count"]) + 1),
        "y": np.linspace(y_min, y_max, int(cfg_eff["y_bin_count"]) + 1),
        "theta": np.linspace(theta_min_deg, theta_max_deg, int(cfg_eff["theta_bin_count"]) + 1),
        "phi": np.linspace(phi_min_deg, phi_max_deg, int(cfg_eff["phi_bin_count"]) + 1),
    }

def _resolve_track_efficiency_plane_bounds(cfg_fiducial, plane, strip_half, width_half):
    """Clip each axis to its own physical detector extent."""
    plane_x_cfg = cfg_fiducial.get("x_by_plane", {}).get(plane, {})
    x_left, x_right = _task4_resolve_region_bounds(
        plane_x_cfg.get("left", None), plane_x_cfg.get("right", None),
        -float(strip_half), float(strip_half),
    )
    plane_y_cfg = cfg_fiducial.get("y_by_plane", {}).get(plane, {})
    y_left, y_right = _task4_resolve_region_bounds(
        plane_y_cfg.get("left", None), plane_y_cfg.get("right", None),
        -float(width_half), float(width_half),
    )
    return x_left, x_right, y_left, y_right


def _compute_track_based_efficiency_payload(
    df_plot,
    *,
    cfg_eff,
    cfg_fiducial,
    z_positions,
    tdiff_to_x,
    strip_half,
    width_half,
    theta_left_filter,
    theta_right_filter,
    phi_left_filter,
    phi_right_filter,
    y_pos_p13,
    y_pos_p24,
):
    edges = _resolve_efficiency_edges(
        cfg_eff=cfg_eff,
        strip_half=strip_half,
        width_half=width_half,
        theta_left_filter=theta_left_filter,
        theta_right_filter=theta_right_filter,
        phi_left_filter=phi_left_filter,
        phi_right_filter=phi_right_filter,
    )
    plane_pool_tt = {
        1: [234, 1234],
        2: [134, 1234],
        3: [124, 1234],
        4: [123, 1234],
    }
    payload = {
        "available": False,
        "reason": "",
        "config": dict(cfg_eff),
        "edges": edges,
        "plane_results": {},
        "trigger_source": "",
        "pool_source": "",
    }

    trigger_source = "tt_task4_fit"
    payload["trigger_source"] = trigger_source
    pool_source = trigger_source
    payload["pool_source"] = pool_source

    required = tuple(_required_track_efficiency_hit_columns()) + (trigger_source, pool_source)
    missing = [col for col in required if col not in df_plot.columns]
    if missing:
        if trigger_source in missing:
            payload["reason"] = "missing_tt_task4_fit"
        else:
            payload["reason"] = f"missing_required_columns:{','.join(missing)}"
        return payload

    z_arr = np.asarray(z_positions, dtype=float)
    x_hits_all, y_hits_all = _extract_track_efficiency_hit_arrays(df_plot, tdiff_to_x)
    dtt_all = (
        pd.to_numeric(df_plot[trigger_source], errors="coerce")
        .fillna(0)
        .to_numpy(dtype=np.int32)
    )
    pool_tt_all = (
        pd.to_numeric(df_plot[pool_source], errors="coerce")
        .fillna(0)
        .to_numpy(dtype=np.int32)
    )
    any_plane_available = False
    for plane in range(1, 5):
        x_scalar_summary = _compute_efficiency_scalar_summary({}, "x", cfg_eff)
        y_reference = y_pos_p13 if (plane - 1) % 2 == 0 else y_pos_p24
        plane_result = {
            "plane": int(plane),
            "overall_eff": np.nan,
            "n_denom": 0,
            "y_reference": np.asarray(y_reference, dtype=float),
            "eff_2d": np.full(
                (len(edges["x"]) - 1, len(edges["y"]) - 1),
                np.nan,
                dtype=float,
            ),
            "x": _make_efficiency_curve(np.asarray([], dtype=float), np.asarray([], dtype=float), edges["x"]),
            "y": _make_efficiency_curve(np.asarray([], dtype=float), np.asarray([], dtype=float), edges["y"]),
            "theta": _make_efficiency_curve(
                np.asarray([], dtype=float),
                np.asarray([], dtype=float),
                edges["theta"],
            ),
            "phi": _make_efficiency_curve(
                np.asarray([], dtype=float),
                np.asarray([], dtype=float),
                edges["phi"],
            ),
            "eff_theta_phi": np.full(
                (len(edges["theta"]) - 1, len(edges["phi"]) - 1),
                np.nan,
                dtype=float,
            ),
            "scalar_summary": {
                "x": {
                    "eff": np.nan,
                    "unc": np.nan,
                    "n_denom": 0,
                    "n_bins_used": 0,
                    "selected_center": np.nan,
                },
                "y": {
                    "eff": np.nan,
                    "unc": np.nan,
                    "n_denom": 0,
                    "n_bins_used": 0,
                    "selected_center": np.nan,
                },
                "theta": {
                    "eff": np.nan,
                    "unc": np.nan,
                    "n_denom": 0,
                    "n_bins_used": 0,
                    "selected_center": np.nan,
                },
                "phi": {
                    "eff": np.nan,
                    "unc": np.nan,
                    "n_denom": 0,
                    "n_bins_used": 0,
                    "selected_center": np.nan,
                },
            },
            "accepted_indices": None,
            "robust_x_summary_accepted_indices": None,
            "robust_x_summary_fired_indices": None,
            "robust_x_plateau_accepted_indices": None,
            "robust_x_plateau_fired_indices": None,
            "robust_y_plateau_accepted_indices": None,
            "robust_y_plateau_fired_indices": None,
            "robust_phi_plateau_accepted_indices": None,
            "robust_phi_plateau_fired_indices": None,
            "robust_x_center_eff": np.nan,
            "robust_xyphi_accepted_indices": None,
            "robust_xyphi_fired_indices": None,
            "robust_xyphi_eff": np.nan,
        }

        projection = _fit_three_plane_telescope_projection(
            x_hits_all,
            y_hits_all,
            z_arr,
            plane - 1,
        )
        # Denominator/numerator are both defined from tt_task4_fit combinations:
        # pool in {3-plane,1234}, fired in {1234}.
        pool_mask = np.isin(pool_tt_all, plane_pool_tt[plane]) & projection["valid"]
        if int(np.sum(pool_mask)) < int(cfg_eff["min_pool_events"]):
            payload["plane_results"][plane] = plane_result
            continue

        x_pred = projection["x_pred"][pool_mask]
        y_pred = projection["y_pred"][pool_mask]
        theta_pred_deg = projection["theta_pred_deg"][pool_mask]
        phi_pred_deg = projection["phi_pred_deg"][pool_mask]
        charge_pred = reference_plane_charge(df_plot, plane)[pool_mask]
        fired = (dtt_all[pool_mask] == 1234).astype(float)

        x_left, x_right, y_left, y_right = _resolve_track_efficiency_plane_bounds(
            cfg_fiducial, plane, strip_half, width_half,
        )

        accepted_region = (
            np.isfinite(x_pred)
            & np.isfinite(y_pred)
            & (x_pred >= x_left)
            & (x_pred <= x_right)
            & (y_pred >= y_left)
            & (y_pred <= y_right)
        )
        charge_left = cfg_fiducial.get("event_charge_left", None)
        charge_right = cfg_fiducial.get("event_charge_right", None)
        if charge_left is not None or charge_right is not None:
            charge_pass = np.isfinite(charge_pred)
            if charge_left is not None:
                charge_pass &= charge_pred >= float(charge_left)
            if charge_right is not None:
                charge_pass &= charge_pred <= float(charge_right)
            accepted_region &= charge_pass

        theta_left_deg = cfg_fiducial.get("theta_left_deg", None)
        theta_right_deg = cfg_fiducial.get("theta_right_deg", None)
        if theta_left_deg is not None or theta_right_deg is not None:
            theta_pass = np.isfinite(theta_pred_deg)
            if theta_left_deg is not None:
                theta_pass &= theta_pred_deg >= float(theta_left_deg)
            if theta_right_deg is not None:
                theta_pass &= theta_pred_deg <= float(theta_right_deg)
            accepted_region &= theta_pass

        accepted_theta = accepted_region & np.isfinite(theta_pred_deg)
        accepted_phi = accepted_region & np.isfinite(phi_pred_deg)
        accepted_theta_phi = accepted_theta & np.isfinite(phi_pred_deg)

        x_acc = x_pred[accepted_region]
        y_acc = y_pred[accepted_region]
        fired_acc = fired[accepted_region]
        accepted_index = df_plot.index[pool_mask][accepted_region]
        theta_acc = theta_pred_deg[accepted_theta]
        fired_theta = fired[accepted_theta]
        phi_acc = phi_pred_deg[accepted_phi]
        fired_phi = fired[accepted_phi]
        theta_map_acc = theta_pred_deg[accepted_theta_phi]
        phi_map_acc = phi_pred_deg[accepted_theta_phi]
        fired_theta_phi = fired[accepted_theta_phi]

        plane_result["n_denom"] = int(len(fired_acc))
        plane_result["accepted_indices"] = pd.Index(accepted_index)
        if len(fired_acc) > 0:
            plane_result["overall_eff"] = float(np.mean(fired_acc) * 100.0)

        if len(fired_acc) >= int(cfg_eff["min_accepted_events"]):
            num_2d, _, _ = np.histogram2d(
                x_acc[fired_acc > 0.5],
                y_acc[fired_acc > 0.5],
                bins=[edges["x"], edges["y"]],
            )
            den_2d, _, _ = np.histogram2d(
                x_acc,
                y_acc,
                bins=[edges["x"], edges["y"]],
            )
            with np.errstate(invalid="ignore", divide="ignore"):
                plane_result["eff_2d"] = np.where(den_2d > 0, num_2d / den_2d, np.nan)

            plane_result["x"] = _make_efficiency_curve(x_acc, fired_acc, edges["x"])
            plane_result["y"] = _make_efficiency_curve(y_acc, fired_acc, edges["y"])
            x_scalar_summary = _compute_efficiency_scalar_summary(
                plane_result["x"],
                "x",
                cfg_eff,
            )
            plane_result["robust_x_center_eff"] = float(x_scalar_summary.get("eff", np.nan))
            plane_result["robust_x_summary_accepted_indices"] = _select_efficiency_summary_event_indices(
                plane_result["x"],
                cfg_eff=cfg_eff,
                axis_values=x_acc,
                bins=edges["x"],
                accepted_indices=accepted_index,
                axis_name="x",
            )
            plane_result["robust_x_summary_fired_indices"] = _select_efficiency_summary_event_indices(
                plane_result["x"],
                cfg_eff=cfg_eff,
                axis_values=x_acc,
                bins=edges["x"],
                accepted_indices=accepted_index,
                axis_name="x",
                fired=fired_acc,
                fired_only=True,
            )
            plane_result["robust_x_plateau_accepted_indices"] = _select_robust_plateau_event_indices(
                plane_result["x"],
                cfg_eff=cfg_eff,
                axis_values=x_acc,
                bins=edges["x"],
                accepted_indices=accepted_index,
                axis_name="x",
                tolerance=_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE,
                center_eff=plane_result["robust_x_center_eff"],
            )
            plane_result["robust_x_plateau_fired_indices"] = _select_robust_plateau_event_indices(
                plane_result["x"],
                cfg_eff=cfg_eff,
                axis_values=x_acc,
                bins=edges["x"],
                accepted_indices=accepted_index,
                axis_name="x",
                tolerance=_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE,
                center_eff=plane_result["robust_x_center_eff"],
                fired=fired_acc,
                fired_only=True,
            )
            any_plane_available = True

        if len(fired_theta) >= int(cfg_eff["min_accepted_events"]):
            plane_result["theta"] = _make_efficiency_curve(
                theta_acc,
                fired_theta,
                edges["theta"],
            )
            any_plane_available = True

        if len(fired_phi) >= int(cfg_eff["min_accepted_events"]):
            plane_result["phi"] = _make_efficiency_curve(
                phi_acc,
                fired_phi,
                edges["phi"],
            )
            any_plane_available = True

        if len(fired_theta_phi) >= int(cfg_eff["min_accepted_events"]):
            num_theta_phi, _, _ = np.histogram2d(
                theta_map_acc[fired_theta_phi > 0.5],
                phi_map_acc[fired_theta_phi > 0.5],
                bins=[edges["theta"], edges["phi"]],
            )
            den_theta_phi, _, _ = np.histogram2d(
                theta_map_acc,
                phi_map_acc,
                bins=[edges["theta"], edges["phi"]],
            )
            with np.errstate(invalid="ignore", divide="ignore"):
                plane_result["eff_theta_phi"] = np.where(
                    den_theta_phi > 0,
                    num_theta_phi / den_theta_phi,
                    np.nan,
                )
            any_plane_available = True

        y_scalar_summary = _compute_efficiency_scalar_summary(
            plane_result.get("y", {}),
            "y",
            cfg_eff,
        )
        theta_scalar_summary = _compute_efficiency_scalar_summary(
            plane_result.get("theta", {}),
            "theta",
            cfg_eff,
        )
        phi_scalar_summary = _compute_efficiency_scalar_summary(
            plane_result.get("phi", {}),
            "phi",
            cfg_eff,
        )
        plane_result["scalar_summary"] = {
            "x": x_scalar_summary,
            "y": y_scalar_summary,
            "theta": theta_scalar_summary,
            "phi": phi_scalar_summary,
        }
        plane_result["robust_x_center_eff"] = float(
            plane_result["scalar_summary"]["x"].get("eff", np.nan)
        )
        plane_result["robust_y_plateau_accepted_indices"] = _select_robust_plateau_event_indices(
            plane_result.get("y", {}),
            cfg_eff=cfg_eff,
            axis_values=y_acc,
            bins=edges["y"],
            accepted_indices=accepted_index,
            axis_name="y",
            tolerance=_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE,
            center_eff=y_scalar_summary.get("eff", np.nan),
        )
        plane_result["robust_y_plateau_fired_indices"] = _select_robust_plateau_event_indices(
            plane_result.get("y", {}),
            cfg_eff=cfg_eff,
            axis_values=y_acc,
            bins=edges["y"],
            accepted_indices=accepted_index,
            axis_name="y",
            tolerance=_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE,
            center_eff=y_scalar_summary.get("eff", np.nan),
            fired=fired_acc,
            fired_only=True,
        )
        plane_result["robust_phi_plateau_accepted_indices"] = _select_robust_plateau_event_indices(
            plane_result.get("phi", {}),
            cfg_eff=cfg_eff,
            axis_values=phi_acc,
            bins=edges["phi"],
            accepted_indices=pd.Index(df_plot.index[pool_mask][accepted_phi]),
            axis_name="phi",
            tolerance=_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE,
            center_eff=phi_scalar_summary.get("eff", np.nan),
        )
        plane_result["robust_phi_plateau_fired_indices"] = _select_robust_plateau_event_indices(
            plane_result.get("phi", {}),
            cfg_eff=cfg_eff,
            axis_values=phi_acc,
            bins=edges["phi"],
            accepted_indices=pd.Index(df_plot.index[pool_mask][accepted_phi]),
            axis_name="phi",
            tolerance=_ROBUST_EFFICIENCY_PLATEAU_TOLERANCE,
            center_eff=phi_scalar_summary.get("eff", np.nan),
            fired=fired_phi,
            fired_only=True,
        )
        plane_result["robust_xyphi_accepted_indices"] = _intersect_required_indices(
            plane_result.get("robust_x_plateau_accepted_indices", None),
            plane_result.get("robust_y_plateau_accepted_indices", None),
            plane_result.get("robust_phi_plateau_accepted_indices", None),
        )
        plane_result["robust_xyphi_fired_indices"] = _intersect_required_indices(
            plane_result.get("robust_x_plateau_fired_indices", None),
            plane_result.get("robust_y_plateau_fired_indices", None),
            plane_result.get("robust_phi_plateau_fired_indices", None),
        )
        if plane_result["robust_xyphi_accepted_indices"] is not None:
            robust_xyphi_n_denom = int(len(plane_result["robust_xyphi_accepted_indices"]))
            robust_xyphi_fired_index = plane_result.get("robust_xyphi_fired_indices", None)
            robust_xyphi_n_num = int(len(robust_xyphi_fired_index)) if robust_xyphi_fired_index is not None else 0
            if robust_xyphi_n_denom > 0:
                plane_result["robust_xyphi_eff"] = float(robust_xyphi_n_num / robust_xyphi_n_denom)

        payload["plane_results"][plane] = plane_result

    payload["available"] = bool(any_plane_available)
    if not payload["available"] and not payload["reason"]:
        payload["reason"] = "no_planes_with_minimum_statistics"
    return payload

def _flatten_track_based_efficiency_metadata(
    payload,
    *,
    filename_base,
    execution_timestamp,
    param_hash,
):
    row = {
        "filename_base": filename_base,
        "execution_timestamp": execution_timestamp,
        "param_hash": param_hash,
        "efficiency_metadata_available": bool(isinstance(payload, dict) and payload.get("available", False)),
        "efficiency_metadata_interval_method": "Wilson score",
        "efficiency_metadata_interval_confidence": 0.6826894921370859,
        "efficiency_metadata_unc_definition": "Wilson interval half-width",
        "efficiency_metadata_reason": (
            str(payload.get("reason", "")) if isinstance(payload, dict) else "payload_missing"
        ),
    }
    if not isinstance(payload, dict):
        return row

    cfg_eff = payload.get("config", {})
    if isinstance(cfg_eff, dict):
        for key in (
            "x_bin_count",
            "y_bin_count",
            "theta_bin_count",
            "phi_bin_count",
            "min_pool_events",
            "min_accepted_events",
            "summary_fiducial_x_abs_max_mm",
            "summary_fiducial_y_abs_max_mm",
            "summary_fiducial_theta_max_deg",
            "summary_fiducial_phi_abs_max_deg",
            "phi_min_deg",
            "phi_max_deg",
        ):
            row[f"efficiency_metadata_{key}"] = cfg_eff.get(key, "")

    for plane in range(1, 5):
        plane_result = payload.get("plane_results", {}).get(plane, {})
        row[f"efficiency_vector_p{plane}_overall_eff_percent"] = plane_result.get("overall_eff", "")
        row[f"efficiency_vector_p{plane}_n_denom"] = plane_result.get("n_denom", "")
        scalar_summary = plane_result.get("scalar_summary", {})
        for axis_name in _EFFICIENCY_VECTOR_AXIS_ORDER:
            summary = scalar_summary.get(axis_name, {})
            row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_eff"] = summary.get("eff", "")
            row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_unc"] = summary.get("unc", "")
            row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_ci_low"] = summary.get("ci_low", "")
            row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_ci_high"] = summary.get("ci_high", "")
            row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_n_denom"] = summary.get("n_denom", "")
            row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_n_bins_used"] = summary.get("n_bins_used", "")
            if axis_name == "theta":
                row[f"efficiency_scalar_p{plane}_{axis_name}_fiducial_selected_center_deg"] = summary.get(
                    "selected_center", ""
                )

        for axis_name in _EFFICIENCY_VECTOR_AXIS_ORDER:
            axis_payload = plane_result.get(axis_name, {})
            centers = np.asarray(axis_payload.get("centers", []), dtype=float)
            eff_vals = np.asarray(axis_payload.get("eff", []), dtype=float)
            unc_vals = np.asarray(axis_payload.get("unc", []), dtype=float)
            center_field = _efficiency_center_field(axis_name)
            ci_low = np.asarray(axis_payload.get("ci_low", []), dtype=float)
            ci_high = np.asarray(axis_payload.get("ci_high", []), dtype=float)
            den_vals = np.asarray(axis_payload.get("den", []), dtype=float)
            n_bins = max(len(centers), len(eff_vals), len(unc_vals))
            for idx in range(n_bins):
                prefix = f"efficiency_vector_p{plane}_{axis_name}_bin_{idx:03d}"
                center_val = centers[idx] if idx < len(centers) else np.nan
                eff_val = eff_vals[idx] if idx < len(eff_vals) else np.nan
                unc_val = unc_vals[idx] if idx < len(unc_vals) else np.nan
                row[f"{prefix}_{center_field}"] = center_val
                row[f"{prefix}_eff"] = eff_val
                row[f"{prefix}_unc"] = unc_val
                row[f"{prefix}_ci_low"] = ci_low[idx] if idx < len(ci_low) else np.nan
                row[f"{prefix}_ci_high"] = ci_high[idx] if idx < len(ci_high) else np.nan
                row[f"{prefix}_n_denom"] = den_vals[idx] if idx < len(den_vals) else np.nan
    return row

def _resolve_track_efficiency_representative(plane_result):
    if not isinstance(plane_result, dict):
        return (np.nan, "fid representative", "missing", None, None)

    xyphi_eff = plane_result.get("robust_xyphi_eff", np.nan)
    xyphi_accepted = plane_result.get("robust_xyphi_accepted_indices", None)
    xyphi_fired = plane_result.get("robust_xyphi_fired_indices", None)
    if np.isfinite(xyphi_eff):
        return (
            float(xyphi_eff),
            "fid representative x/y/phi plateau",
            "xyphi_plateau",
            pd.Index(xyphi_accepted) if xyphi_accepted is not None else None,
            pd.Index(xyphi_fired) if xyphi_fired is not None else None,
        )

    x_summary_eff = plane_result.get("robust_x_center_eff", np.nan)
    x_summary_accepted = plane_result.get("robust_x_summary_accepted_indices", None)
    x_summary_fired = plane_result.get("robust_x_summary_fired_indices", None)
    if np.isfinite(x_summary_eff):
        return (
            float(x_summary_eff),
            "fid representative x-summary",
            "x_summary",
            pd.Index(x_summary_accepted) if x_summary_accepted is not None else None,
            pd.Index(x_summary_fired) if x_summary_fired is not None else None,
        )

    overall_eff_percent = plane_result.get("overall_eff", np.nan)
    if np.isfinite(overall_eff_percent):
        return (
            float(overall_eff_percent) / 100.0,
            "fid overall",
            "overall",
            None,
            None,
        )

    return (np.nan, "fid representative", "missing", None, None)


def _format_robust_efficiency_trace_line(row) -> str:
    def _fmt(value):
        try:
            out = float(value)
        except (TypeError, ValueError):
            out = np.nan
        return f"{out:.4f}" if np.isfinite(out) else "nan"

    fragments: list[str] = []
    for plane in range(1, 5):
        robust_eff = row.get(f"eff{plane}_robust", np.nan)
        robust_xyphi_eff = row.get(f"eff{plane}_robust_xyphi", np.nan)
        center_eff = row.get(f"eff{plane}_median_x", np.nan)
        robust_n_denom = row.get(f"eff{plane}_robust_n_denom", np.nan)
        plateau_eff = row.get(f"eff{plane}_plateau", np.nan)
        overall_eff = row.get(f"eff{plane}_overall", np.nan)
        n_bins = row.get(f"eff{plane}_n_valid_bins", 0)
        n_plateau_bins = row.get(f"eff{plane}_n_plateau_bins", 0)
        fragments.append(
            f"P{plane}(robust={_fmt(robust_eff)}, "
            f"xyphi={_fmt(robust_xyphi_eff)}, "
            f"median_x={_fmt(center_eff)}, "
            f"robust_n_denom={int(robust_n_denom) if np.isfinite(robust_n_denom) else 'nan'}, "
            f"plateau={_fmt(plateau_eff)}, "
            f"overall={_fmt(overall_eff)}, "
            f"bins={int(n_bins or 0)}, plateau_bins={int(n_plateau_bins or 0)})"
        )
    return (
        f"[ROBUST_EFF_TRACE] filename_base={row.get('filename_base', '')} "
        + " ".join(fragments)
    )

def _build_robust_efficiency_row(
    payload,
    *,
    df_events: pd.DataFrame,
    denominator_seconds: float,
    filename_base: str,
    execution_timestamp: str,
    param_hash: str,
):
    row = {
        "filename_base": filename_base,
        "execution_timestamp": execution_timestamp,
        "param_hash": param_hash,
        "robust_efficiency_trigger_source": (
            str(payload.get("trigger_source", "")) if isinstance(payload, dict) else ""
        ),
    }

    plane_results = payload.get("plane_results", {}) if isinstance(payload, dict) else {}
    cfg_eff = payload.get("config", {}) if isinstance(payload, dict) else {}
    plane_fiducial_accepted_indices: dict[int, pd.Index] = {}
    plane_plateau_indices: dict[int, pd.Index] = {}
    plane_plateau_accepted_indices: dict[int, pd.Index] = {}
    for plane in range(1, 5):
        plane_result = plane_results.get(plane, {}) if isinstance(plane_results, dict) else {}
        axis_payload = plane_result.get("x", {}) if isinstance(plane_result, dict) else {}
        accepted_indices = (
            plane_result.get("accepted_indices", None)
            if isinstance(plane_result, dict)
            else None
        )
        if accepted_indices is not None:
            plane_fiducial_accepted_indices[plane] = pd.Index(accepted_indices)
        _, eff_vals, _, _, valid = _extract_efficiency_summary_arrays(
            axis_payload,
            "x",
            cfg_eff,
        )
        center_eff = plane_result.get("robust_x_center_eff", np.nan)
        center_eff = float(center_eff) if np.isfinite(center_eff) else _compute_robust_x_center_eff(
            axis_payload,
            cfg_eff,
        )
        (
            representative_eff,
            _representative_label,
            representative_method,
            representative_accepted_index,
            representative_fired_index,
        ) = _resolve_track_efficiency_representative(plane_result)
        overall_eff_percent = plane_result.get("overall_eff", np.nan) if isinstance(plane_result, dict) else np.nan
        overall_eff_fraction = (
            float(overall_eff_percent) / 100.0
            if np.isfinite(overall_eff_percent)
            else np.nan
        )
        row[f"eff{plane}_n_valid_bins"] = int(np.sum(valid))
        if np.any(valid) and np.isfinite(center_eff):
            plateau_bins = valid & (
                np.abs(eff_vals - center_eff) <= _ROBUST_EFFICIENCY_PLATEAU_TOLERANCE
            )
            row[f"eff{plane}_n_plateau_bins"] = int(np.sum(plateau_bins))
        else:
            row[f"eff{plane}_n_plateau_bins"] = 0
        row[f"eff{plane}_robust_method"] = representative_method
        row[f"eff{plane}_robust"] = representative_eff
        row[f"eff{plane}_robust_xyphi"] = plane_result.get("robust_xyphi_eff", np.nan)
        row[f"eff{plane}_median_x"] = center_eff
        row[f"eff{plane}_overall"] = overall_eff_fraction
        row[f"eff{plane}"] = representative_eff if np.isfinite(representative_eff) else overall_eff_fraction

        robust_xyphi_accepted = (
            plane_result.get("robust_xyphi_accepted_indices", None) if isinstance(plane_result, dict) else None
        )
        if robust_xyphi_accepted is not None:
            row[f"eff{plane}_robust_xyphi_n_denom"] = int(len(pd.Index(robust_xyphi_accepted)))
        else:
            row[f"eff{plane}_robust_xyphi_n_denom"] = np.nan

        robust_xyphi_fired = (
            plane_result.get("robust_xyphi_fired_indices", None) if isinstance(plane_result, dict) else None
        )
        if robust_xyphi_fired is not None:
            row[f"eff{plane}_robust_xyphi_n_num"] = int(len(pd.Index(robust_xyphi_fired)))
        else:
            row[f"eff{plane}_robust_xyphi_n_num"] = np.nan

        if representative_accepted_index is not None:
            row[f"eff{plane}_robust_n_denom"] = int(len(representative_accepted_index))
        else:
            robust_scalar_summary = plane_result.get("scalar_summary", {}).get("x", {})
            robust_n_denom = robust_scalar_summary.get("n_denom", np.nan)
            row[f"eff{plane}_robust_n_denom"] = (
                int(robust_n_denom) if np.isfinite(robust_n_denom) else np.nan
            )

        if representative_fired_index is not None:
            row[f"eff{plane}_robust_n_num"] = int(len(representative_fired_index))
        else:
            if np.isfinite(representative_eff) and np.isfinite(row[f"eff{plane}_robust_n_denom"]):
                row[f"eff{plane}_robust_n_num"] = int(
                    round(float(representative_eff) * float(row[f"eff{plane}_robust_n_denom"]))
                )
            else:
                row[f"eff{plane}_robust_n_num"] = np.nan

        plateau_accepted = (
            plane_result.get("robust_x_plateau_accepted_indices", None)
            if isinstance(plane_result, dict)
            else None
        )
        if plateau_accepted is not None:
            plateau_accepted_index = pd.Index(plateau_accepted)
            plane_plateau_accepted_indices[plane] = plateau_accepted_index
            row[f"eff{plane}_plateau_n_denom"] = int(len(plateau_accepted_index))
        else:
            row[f"eff{plane}_plateau_n_denom"] = np.nan

        plateau_fired = (
            plane_result.get("robust_x_plateau_fired_indices", None)
            if isinstance(plane_result, dict)
            else None
        )
        if plateau_fired is None:
            row[f"eff{plane}_plateau_n_num"] = np.nan
            row[f"eff{plane}_plateau"] = overall_eff_fraction
            row[f"eff{plane}"] = overall_eff_fraction
            continue
        plateau_fired_index = pd.Index(plateau_fired)
        plane_plateau_indices[plane] = plateau_fired_index
        row[f"eff{plane}_plateau_n_num"] = int(len(plateau_fired_index))

        plateau_eff = np.nan
        if plane in plane_plateau_accepted_indices and len(plane_plateau_accepted_indices[plane]) > 0:
            plateau_eff = float(len(plateau_fired_index) / len(plane_plateau_accepted_indices[plane]))
        row[f"eff{plane}_plateau"] = plateau_eff

    tt_task4_fit_1234_index = None
    if "tt_task4_fit" in df_events.columns:
        tt_values = pd.to_numeric(df_events["tt_task4_fit"], errors="coerce").to_numpy(dtype=float)
        tt_task4_fit_1234_index = pd.Index(df_events.index[tt_values == 1234.0])
        n_events_1234 = int(len(tt_task4_fit_1234_index))
    else:
        n_events_1234 = None

    total_events = int(len(df_events))
    denom = float(denominator_seconds) if np.isfinite(denominator_seconds) else 0.0
    row["count_rate_denominator_seconds"] = int(round(denom)) if denom > 0.0 else 0
    row["four_plane_count"] = int(n_events_1234) if n_events_1234 is not None else np.nan
    row["total_count"] = int(total_events)
    if n_events_1234 is not None and denom > 0.0:
        row["rate_1234_hz"] = float(n_events_1234 / denom)
    else:
        row["rate_1234_hz"] = np.nan

    robust_union_index = None
    robust_intersection_index = None
    if tt_task4_fit_1234_index is not None and plane_fiducial_accepted_indices:
        robust_indices = [
            accepted_index.intersection(tt_task4_fit_1234_index, sort=False)
            for accepted_index in plane_fiducial_accepted_indices.values()
        ]
        robust_union_index = robust_indices[0]
        robust_intersection_index = robust_indices[0]
        for robust_index in robust_indices[1:]:
            robust_union_index = robust_union_index.union(robust_index, sort=False)
            robust_intersection_index = robust_intersection_index.intersection(robust_index, sort=False)

    if robust_union_index is not None:
        row["four_plane_robust_count_union"] = int(len(robust_union_index))
        row["four_plane_robust_hz_union"] = float(len(robust_union_index) / denom) if denom > 0.0 else np.nan
    else:
        row["four_plane_robust_count_union"] = np.nan
        row["four_plane_robust_hz_union"] = np.nan

    if robust_intersection_index is not None:
        row["four_plane_robust_count_intersection"] = int(len(robust_intersection_index))
        row["four_plane_robust_hz_intersection"] = (
            float(len(robust_intersection_index) / denom)
            if denom > 0.0
            else np.nan
        )
    else:
        row["four_plane_robust_count_intersection"] = np.nan
        row["four_plane_robust_hz_intersection"] = np.nan

    if tt_task4_fit_1234_index is not None and len(plane_fiducial_accepted_indices) == 4 and robust_intersection_index is not None:
        n_events_four_plane_robust = int(len(robust_intersection_index))
        row["four_plane_robust_count"] = n_events_four_plane_robust
        row["four_plane_robust_hz"] = float(n_events_four_plane_robust / denom) if denom > 0.0 else np.nan
    else:
        row["four_plane_robust_count"] = np.nan
        row["four_plane_robust_hz"] = np.nan

    if denom > 0.0:
        row["rate_total_hz"] = float(total_events / denom)
    else:
        row["rate_total_hz"] = np.nan

    if n_events_1234 is not None and int(n_events_1234) > 0:
        union_count = row.get("four_plane_robust_count_union", np.nan)
        intersection_count = row.get("four_plane_robust_count_intersection", np.nan)
        default_count = row.get("four_plane_robust_count", np.nan)
        row["four_plane_robust_efficiency_union"] = (
            float(union_count) / float(n_events_1234)
            if np.isfinite(union_count)
            else np.nan
        )
        row["four_plane_robust_efficiency_intersection"] = (
            float(intersection_count) / float(n_events_1234)
            if np.isfinite(intersection_count)
            else np.nan
        )
        row["four_plane_robust_efficiency"] = (
            float(default_count) / float(n_events_1234)
            if np.isfinite(default_count)
            else np.nan
        )
    else:
        row["four_plane_robust_efficiency_union"] = np.nan
        row["four_plane_robust_efficiency_intersection"] = np.nan
        row["four_plane_robust_efficiency"] = np.nan
    return row


def efficiency_context(config, *, z_positions, tdiff_to_x, strip_half, width_half,
                       theta_left_filter, theta_right_filter, phi_left_filter,
                       phi_right_filter, y_pos_p13, y_pos_p24):
    """Persist actual resolved analysis inputs, never current station defaults."""
    return {
        "version": 1,
        "cfg_eff": _resolve_task4_efficiency_metadata_cfg(config),
        "cfg_fiducial": _resolve_task4_track_efficiency_fiducial_cfg(config),
        "z_positions": np.asarray(z_positions, dtype=float).tolist(),
        "tdiff_to_x": float(tdiff_to_x),
        "strip_half": float(strip_half),
        "width_half": float(width_half),
        "theta_left_filter": float(theta_left_filter),
        "theta_right_filter": float(theta_right_filter),
        "phi_left_filter": float(phi_left_filter),
        "phi_right_filter": float(phi_right_filter),
        "y_pos_p13": np.asarray(y_pos_p13, dtype=float).tolist(),
        "y_pos_p24": np.asarray(y_pos_p24, dtype=float).tolist(),
    }


def efficiency_payload(frame, context):
    """Reproduce the legacy telescope calculation from a serialized context."""
    if context.get("version") != 1:
        raise ValueError("Unsupported efficiency context version")
    kwargs = {key: value for key, value in context.items()
              if key not in {"version", "param_hash"}}
    # JSON serialization of acquisition attrs converts plane keys to strings.
    fiducial = dict(kwargs["cfg_fiducial"])
    for key in ("x_by_plane", "y_by_plane"):
        fiducial[key] = {int(plane): bounds for plane, bounds in fiducial[key].items()}
    kwargs["cfg_fiducial"] = fiducial
    z = np.asarray(kwargs["z_positions"], dtype=float)
    if z.shape != (4,) or not np.isfinite(z).all() or len(np.unique(z)) != 4:
        raise ValueError("Invalid acquisition geometry for efficiency")
    for key in ("tdiff_to_x", "strip_half", "width_half"):
        value = float(kwargs[key])
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid efficiency context: {key}")
    return _compute_track_based_efficiency_payload(frame, **kwargs)
