"""Task 2 charge-difference polynomial estimation and application.

Coefficients are in ascending powers. The correction subtracts the fitted
Qdif response from the measured back-minus-front semidifference.
"""

import json

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from .task2_pedestal_application import build_task2_application_mask


def polynomial(x, *coeffs):
    return sum(c * x**i for i, c in enumerate(coeffs))


def _has_polynomial_support(x, degree):
    """Check identifiability in a scaled basis without changing the fitted basis."""
    x = np.asarray(x, dtype=float)
    if x.size < degree + 2 or not np.isfinite(x).all():
        return False
    if degree == 0:
        return True
    if np.unique(x).size < degree + 1:
        return False
    lo, hi = x.min(), x.max()
    scaled = 2.0 * ((x - lo) / (hi - lo)) - 1.0
    return np.linalg.matrix_rank(np.vander(scaled, degree + 1, increasing=True)) == degree + 1


def fit_charge_polynomial(x, y, *, degree, x_left, x_right, y_low, y_high,
                          residual_abs_max):
    """Fit the historical two-pass polynomial to a selected calibration sample."""
    mask = (x < x_right) & (x > x_left) & (y < y_high) & (y > y_low)
    x_pre, y_pre = x[mask], y[mask]
    if not _has_polynomial_support(x_pre, degree):
        return None
    initial_guess = [1] * (degree + 1)
    try:
        coeffs, _ = curve_fit(polynomial, x_pre, y_pre, p0=initial_guess)
        residuals = np.abs(y_pre - polynomial(x_pre, *coeffs))
        keep = residuals < residual_abs_max
        x_fit, y_fit = x_pre[keep], y_pre[keep]
        if not _has_polynomial_support(x_fit, degree):
            return None
        coeffs, _ = curve_fit(polynomial, x_fit, y_fit, p0=initial_guess)
        return coeffs if np.isfinite(coeffs).all() else None
    except (RuntimeError, ValueError):
        return None


def validate_polynomial_coefficients(values, *, label):
    """A supplied polynomial must be a nonempty finite vector."""
    try:
        coeffs = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label}: invalid polynomial coefficient vector") from exc
    if coeffs.ndim != 1 or coeffs.size == 0 or not np.isfinite(coeffs).all():
        raise ValueError(f"{label}: expected nonempty finite polynomial coefficient vector")
    return coeffs


def read_charge_polynomial(row, key, *, sign):
    """Read an explicit vector or contiguous indexed powers from one QA row.

    Do not compress a missing coefficient index or choose between conflicting
    representations. The caller retains responsibility for row applicability.
    """
    if sign not in (-1.0, 1.0):
        raise ValueError(f"{key}: invalid coefficient sign")
    prefix = key + "__"
    indexed = {}
    for name in row.index:
        if not isinstance(name, str) or not name.startswith(prefix):
            continue
        suffix = name[len(prefix):]
        if not suffix.isdigit() or int(suffix) in indexed:
            raise ValueError(f"{key}: invalid or duplicate polynomial coefficient index")
        indexed[int(suffix)] = row[name]
    if indexed:
        if sorted(indexed) != list(range(len(indexed))):
            raise ValueError(f"{key}: noncontiguous polynomial coefficient indices")
        coeffs = validate_polynomial_coefficients(
            [indexed[i] for i in range(len(indexed))], label=key,
        )
        if key in row.index:
            raw = row[key]
            if not (pd.api.types.is_scalar(raw) and pd.isna(raw)):
                raise ValueError(f"{key}: ambiguous vector and indexed coefficient representations")
    else:
        raw = row.get(key)
        try:
            values = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{key}: invalid serialized polynomial") from exc
        coeffs = validate_polynomial_coefficients(values, label=key)
    return sign * coeffs


def apply_charge_polynomial(df, coefficients, application_config, *,
                            predictor, calibrated_columns):
    """Subtract a fitted response in float64 using the original Qsum mask."""
    if predictor not in ("qsum", "tdif"):
        raise ValueError(f"Unknown charge polynomial predictor {predictor!r}")
    # Validate the supplied map before mutating any column. Missing fits
    # retain the established skip policy; no coefficients are fabricated.
    coefficients = {
        key: validate_polynomial_coefficients(value, label=f"{predictor} P{key[0]}s{key[1]}")
        for key, value in coefficients.items() if value is not None
    }
    suffix = "_cal" if calibrated_columns else ""
    for plane in range(1, 5):
        for strip in range(1, 5):
            coeffs = coefficients.get((plane, strip))
            if coeffs is None:
                continue
            prefix = f"p{plane}_s{strip}_"
            qsum_col = prefix + "qsum" + suffix
            qdif_col = prefix + "qdif" + suffix
            x_col = prefix + predictor + suffix
            if any(column not in df.columns for column in (qsum_col, qdif_col, x_col)):
                continue
            mask = build_task2_application_mask(
                df, application_config, plane, strip, qsum_column=qsum_col,
            )
            x = pd.to_numeric(df[x_col], errors="coerce").to_numpy(dtype=float)
            qdif = pd.to_numeric(df[qdif_col], errors="coerce").to_numpy(dtype=float)
            corrected = qdif.copy()
            corrected[mask] -= polynomial(x[mask], *np.asarray(coeffs, dtype=float))
            df[qdif_col] = corrected


def apply_task2_qfb_correction(df, coefficients, application_config, *, calibrated_columns):
    apply_charge_polynomial(df, coefficients, application_config, predictor="qsum",
                            calibrated_columns=calibrated_columns)


def apply_task2_qtdif_correction(df, coefficients, application_config, *, calibrated_columns):
    apply_charge_polynomial(df, coefficients, application_config, predictor="tdif",
                            calibrated_columns=calibrated_columns)
