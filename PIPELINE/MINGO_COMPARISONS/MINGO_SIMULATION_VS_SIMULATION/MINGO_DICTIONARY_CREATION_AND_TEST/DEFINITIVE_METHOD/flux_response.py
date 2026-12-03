"""Flux-dependent response calibration. No flux proportionality assumption.

Interpolate paired rate/flux knots at fixed binned efficiency coordinates.
Infer flux by inverting the local response, then evaluate the reference at
that flux. Never extrapolate along the flux axis or invert an ambiguous curve.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

RESPONSE_MODEL_COLUMN = "response_model"
CALIBRATION_ID_COLUMN = "response_calibration_id"
MATCHED_FLUX = "matched_flux_v1"
LINEAR_RESPONSE = "validated_linear_response_v1"
EFF_COLS = [f"eff_lut_{i}" for i in range(1, 5)]


def resolve_response_model(config):
    lut = config.get("lut", {})
    mode = str(lut.get("flux_response_mode", "matched_flux")).strip().lower()
    if mode == "matched_flux":
        return MATCHED_FLUX
    if mode == "linear":
        if lut.get("linear_response_validated") is not True:
            raise ValueError("Linear flux response requires explicit linear_response_validated=true.")
        return LINEAR_RESPONSE
    raise ValueError(f"Unknown flux_response_mode: {mode}")


def require_response_model(frame, expected):
    if (frame.empty or RESPONSE_MODEL_COLUMN not in frame or
            not frame[RESPONSE_MODEL_COLUMN].eq(expected).all()):
        raise ValueError("Missing or incompatible flux response model; rebuild upstream calibration artifacts.")


def require_matching_calibration(*frames):
    identities = []
    for frame in frames:
        if CALIBRATION_ID_COLUMN not in frame or frame.empty:
            raise ValueError("Missing response calibration identity; rebuild calibration.")
        values = frame[CALIBRATION_ID_COLUMN]
        if values.isna().any() or values.nunique() != 1 or not str(values.iloc[0]).strip():
            raise ValueError("Invalid response calibration identity.")
        identities.append(str(values.iloc[0]))
    if len(set(identities)) != 1:
        raise ValueError("Incompatible response calibration identities; rebuild dependent steps.")
    return identities[0]


def _valid_curve(flux, rate):
    return (len(flux) >= 2 and np.isfinite(flux).all() and np.isfinite(rate).all()
            and (flux > 0).all() and (rate >= 0).all()
            and (np.diff(flux) > 0).all() and (np.diff(rate) > 0).all())


def paired_response_knots(training):
    """Keep actual generated flux coordinates; pool only repeated flux values."""
    work = training[[*EFF_COLS, "sim_flux_cm2_min", "rate_hz"]].copy()
    flux = pd.to_numeric(work["sim_flux_cm2_min"], errors="coerce")
    rate = pd.to_numeric(work["rate_hz"], errors="coerce")
    if not (np.isfinite(flux) & (flux > 0) & np.isfinite(rate) & (rate >= 0)).all():
        raise ValueError("Response knots require positive flux and nonnegative finite rates.")
    work["sim_flux_cm2_min"], work["rate_hz"] = flux, rate
    return (work.groupby([*EFF_COLS, "sim_flux_cm2_min"], dropna=False, as_index=False)
            .agg(rate_median=("rate_hz", "median"), support_rows=("rate_hz", "size"))
            .rename(columns={"sim_flux_cm2_min": "flux_median"}))


def _curve_records(cells, min_knots=2):
    curves = {}
    rejected = {"insufficient_flux_support": 0, "noninvertible_response": 0}
    for key, group in cells.groupby(EFF_COLS, sort=True, dropna=False):
        if not np.isfinite(key).all() or np.any(np.asarray(key) < 0) or np.any(np.asarray(key) > 1):
            raise ValueError("Invalid efficiency coordinates in response calibration.")
        knots = (group.groupby("flux_median", as_index=False)["rate_median"].median()
                 .sort_values("flux_median"))
        flux = knots.flux_median.to_numpy(float)
        rate = knots.rate_median.to_numpy(float)
        if len(flux) < max(2, min_knots):
            rejected["insufficient_flux_support"] += 1
        elif not _valid_curve(flux, rate):
            rejected["noninvertible_response"] += 1
        else:
            curves[tuple(key)] = (flux, rate)
    return curves, rejected


def _common_knots(curves):
    low = max(c[0][0] for c in curves)
    high = min(c[0][-1] for c in curves)
    if low >= high:
        return np.array([], dtype=float)
    return np.unique(np.concatenate(([low, high], *[
        f[(f >= low) & (f <= high)] for f, _ in curves
    ])))


def build_matched_flux_response(cells, *, reference_mode, top_k, degree, fit_reference,
                                min_knots=2):
    """Build fixed-cohort reference curve and usable efficiency-cell responses.

    The same reference efficiency cells are used at every flux knot. Cells
    without invertible responses are counted, not assigned fabricated slopes.
    """
    curves, rejected = _curve_records(cells, min_knots)
    if not curves:
        raise ValueError(f"No invertible efficiency-cell response curves: {rejected}")
    if top_k < 1:
        raise ValueError("Reference top_k must be positive.")
    if reference_mode not in {"median_top_k_closest", "distance_asymptote"}:
        raise ValueError("Unsupported reference curve mode.")
    ranked = sorted(curves, key=lambda e: (np.linalg.norm(1 - np.asarray(e)),
                                            max(e) - min(e), -np.mean(e), e))
    # A bin at unit efficiency is a direct reference within the chosen
    # quantization, not proof of exactly unit intrinsic efficiency.
    perfect = (1., 1., 1., 1.)
    keys = [perfect] if perfect in curves else ranked[:top_k]
    selected = [curves[key] for key in keys]
    flux = _common_knots(selected)
    if len(flux) < 2:
        raise ValueError("Reference efficiency cells have no common flux interval.")
    rates = np.stack([np.interp(flux, f, r) for f, r in selected])
    distances = np.linalg.norm(1 - np.asarray(keys), axis=1)
    if perfect in curves or reference_mode == "median_top_k_closest":
        ref_rate = np.median(rates, axis=0)
        definition = "unit_efficiency_bin" if perfect in curves else "median_closest"
    else:
        ref_rate = np.array([fit_reference(distances, rates[:, i], requested_degree=degree)[2]
                             for i in range(len(flux))])
        definition = "distance_asymptote"
    if not _valid_curve(flux, ref_rate):
        raise ValueError("Reference response is noninvertible on its common flux support.")
    reference = pd.DataFrame({"flux_bin_index": np.arange(len(flux)),
        "reference_flux": flux, "reference_rate_median": ref_rate,
        "reference_definition": definition, "reference_cell_count": len(keys),
        RESPONSE_MODEL_COLUMN: MATCHED_FLUX})
    rows = []
    for key, (f, r) in curves.items():
        for x, y in zip(f, r):
            rows.append({**dict(zip(EFF_COLS, key)), "flux_median": x, "rate_median": y,
                         RESPONSE_MODEL_COLUMN: MATCHED_FLUX})
    lut = pd.DataFrame(rows)
    identity = hashlib.sha256((lut.to_csv(index=False) + reference.to_csv(index=False)).encode("utf-8")).hexdigest()
    lut[CALIBRATION_ID_COLUMN] = reference[CALIBRATION_ID_COLUMN] = identity
    return lut, reference, {"response_calibration_id": identity, "usable_efficiency_cells": len(curves),
        "rejected_efficiency_cells": rejected, "reference_efficiency_cells": [list(k) for k in keys],
        "reference_flux_support": [float(flux[0]), float(flux[-1])],
        "reference_definition": definition}


def apply_matched_flux_response(frame, lut, reference, *, raw_columns, query_columns,
                                match_mode, k, power, max_distance):
    """Invert the local forward response, using only common flux support."""
    require_response_model(lut, MATCHED_FLUX)
    require_response_model(reference, MATCHED_FLUX)
    calibration_id = require_matching_calibration(lut, reference)
    if match_mode not in {"nearest", "interpolate"} or k < 1 or not np.isfinite(power) or power <= 0:
        raise ValueError("Invalid response interpolation settings.")
    if not np.isfinite(max_distance) or max_distance < 0:
        raise ValueError("Maximum efficiency distance must be finite and nonnegative.")
    curves, rejected = _curve_records(lut)
    if not curves or any(rejected.values()):
        raise ValueError("Response LUT contains unusable curves; rebuild calibration.")
    keys = list(curves)
    coords = np.asarray(keys)
    ref = reference.sort_values("reference_flux")
    rf, rr = ref.reference_flux.to_numpy(float), ref.reference_rate_median.to_numpy(float)
    if not _valid_curve(rf, rr):
        raise ValueError("Invalid reference response.")
    out = frame.copy()
    rows = []
    # Cache local interpolated curves for repeated exact/nearest matches.
    cache = {}
    for rate, raw, binned in zip(out.rate_hz.to_numpy(float),
                                 out[raw_columns].to_numpy(float),
                                 out[query_columns].to_numpy(float)):
        result = {"inferred_flux_cm2_min": np.nan, "corrected_rate_to_perfect_hz": np.nan,
                  "lut_scale_factor": np.nan, "lut_match_method": "invalid_query",
                  "lut_match_distance": np.nan, "lut_neighbor_count": 0,
                  "lut_neighbor_min_distance": np.nan, "lut_neighbor_max_distance": np.nan,
                  "response_flux_min": np.nan, "response_flux_max": np.nan,
                  **{f"lut_{col}": np.nan for col in raw_columns}}
        rows.append(result)
        if (not np.isfinite(raw).all() or (raw < 0).any() or (raw > 1).any()
                or not np.isfinite(rate) or rate < 0 or not np.isfinite(binned).all()):
            continue
        dist = np.linalg.norm(coords - raw, axis=1)
        exact = np.flatnonzero(np.all(np.isclose(coords, binned, rtol=0, atol=1e-10), axis=1))
        if exact.size:
            ids = exact[:1]
            method = "exact"
        else:
            ids = np.argsort(dist, kind="stable")
            ids = ids[dist[ids] <= max_distance][:1 if match_mode == "nearest" else k]
            method = "nearest" if len(ids) == 1 else "interpolated"
        if not len(ids) or dist[ids[0]] > max_distance:
            result["lut_match_method"] = "outside_efficiency_support"
            continue
        ds = dist[ids]
        w = np.ones(1) if len(ids) == 1 else (np.maximum(ds, 1e-12) / max(ds.min(), 1e-12)) ** (-power)
        w /= w.sum()
        result.update({"lut_match_distance": float(ds.min()), "lut_neighbor_count": len(ids),
                       "lut_neighbor_min_distance": float(ds.min()), "lut_neighbor_max_distance": float(ds.max()),
                       **dict(zip((f"lut_{col}" for col in raw_columns), w @ coords[ids]))})
        cache_key = int(ids[0]) if len(ids) == 1 else None
        if cache_key is not None and cache_key in cache:
            f, r = cache[cache_key]
        else:
            local_curves = [curves[keys[i]] for i in ids]
            f = _common_knots([*local_curves, (rf, rr)])
            r = (w @ np.stack([np.interp(f, x, y) for x, y in local_curves])
                 if f.size else np.array([]))
            if cache_key is not None:
                cache[cache_key] = f, r
        if len(f) < 2:
            result["lut_match_method"] = "no_common_flux_support"
            continue
        result.update(response_flux_min=float(f[0]), response_flux_max=float(f[-1]))
        if not _valid_curve(f, r):
            result["lut_match_method"] = "noninvertible_local_response"
            continue
        if rate < r[0] or rate > r[-1]:
            result["lut_match_method"] = "outside_rate_support"
            continue
        flux = float(np.interp(rate, r, f))
        corrected = float(np.interp(flux, rf, rr))
        result.update(inferred_flux_cm2_min=flux, corrected_rate_to_perfect_hz=corrected,
                      lut_scale_factor=corrected/rate if rate > 0 else np.nan,
                      lut_match_method=method)
    diagnostics = pd.DataFrame(rows, index=out.index)
    out = pd.concat([out, diagnostics], axis=1)
    out[RESPONSE_MODEL_COLUMN] = MATCHED_FLUX
    out[CALIBRATION_ID_COLUMN] = calibration_id
    return out


def invert_reference_response(rate_values, reference):
    require_response_model(reference, MATCHED_FLUX)
    ref = reference.sort_values("reference_flux")
    f, r = ref.reference_flux.to_numpy(float), ref.reference_rate_median.to_numpy(float)
    if not _valid_curve(f, r):
        raise ValueError("Invalid reference response.")
    rate = pd.to_numeric(rate_values, errors="coerce")
    # Allow roundoff at stored endpoints, not physical extrapolation.
    tolerance = 8 * np.finfo(float).eps * max(1., abs(r[0]), abs(r[-1]))
    valid = np.isfinite(rate) & rate.between(r[0] - tolerance, r[-1] + tolerance)
    mapped = pd.Series(np.nan, index=rate.index)
    mapped.loc[valid] = np.interp(rate.loc[valid], r, f)
    status = pd.Series("outside_reference_rate_support", index=rate.index)
    status.loc[~np.isfinite(rate)] = "missing_rate"
    status.loc[valid] = "matched_flux_interpolation"
    return mapped, status
