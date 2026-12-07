"""Task 2 charge-difference polynomial estimation and application.

Coefficients are in ascending powers. The correction subtracts the fitted
Qdif response from the measured back-minus-front semidifference.
"""

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from .task2_pedestal_application import build_task2_application_mask


def polynomial(x, *coeffs):
    return sum(c * x**i for i, c in enumerate(coeffs))


def fit_charge_polynomial(x, y, *, degree, x_left, x_right, y_low, y_high,
                          residual_abs_max):
    """Fit the historical two-pass polynomial to a selected calibration sample."""
    mask = (x < x_right) & (x > x_left) & (y < y_high) & (y > y_low)
    x_pre, y_pre = x[mask], y[mask]
    if len(x_pre) < degree + 2:
        return None
    initial_guess = [1] * (degree + 1)
    try:
        coeffs, _ = curve_fit(polynomial, x_pre, y_pre, p0=initial_guess)
        residuals = np.abs(y_pre - polynomial(x_pre, *coeffs))
        keep = residuals < residual_abs_max
        x_fit, y_fit = x_pre[keep], y_pre[keep]
        if len(x_fit) < degree + 2:
            return None
        coeffs, _ = curve_fit(polynomial, x_fit, y_fit, p0=initial_guess)
        return coeffs
    except (RuntimeError, ValueError):
        return None


def apply_charge_polynomial(df, coefficients, application_config, *,
                            predictor, calibrated_columns):
    """Subtract a fitted response in float64 using the original Qsum mask."""
    if predictor not in ("qsum", "tdif"):
        raise ValueError(f"Unknown charge polynomial predictor {predictor!r}")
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
