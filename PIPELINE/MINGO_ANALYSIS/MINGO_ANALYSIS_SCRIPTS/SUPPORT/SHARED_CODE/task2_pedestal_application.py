"""Task 2 strip construction, pedestal choice, and pedestal application."""

import numpy as np
import pandas as pd

from .task2_strip_filtering import _coerce_config_bool


def build_task2_active_strip_application_mask(
    df: pd.DataFrame,
    plane: int,
    strip: int,
    *,
    qsum_column: str | None = None,
) -> np.ndarray:
    """Broad application mask shared by calibration_df and working_df."""
    column_name = qsum_column or f"p{plane}_s{strip}_qsum"
    if column_name not in df.columns:
        return np.zeros(len(df), dtype=bool)
    values = pd.to_numeric(df[column_name], errors="coerce").to_numpy(dtype=float)
    return np.isfinite(values) & (values != 0)

def build_task2_application_mask(
    df: pd.DataFrame,
    application_config: dict[str, object],
    plane: int,
    strip: int,
    *,
    qsum_column: str | None = None,
) -> np.ndarray:
    if _coerce_config_bool(application_config.get("active_strip"), default=True):
        return build_task2_active_strip_application_mask(
            df, plane, strip, qsum_column=qsum_column
        )
    return np.ones(len(df), dtype=bool)

def apply_task2_charge_side_pedestals_to_components(
    df: pd.DataFrame,
    qf_pedestal: np.ndarray,
    qb_pedestal: np.ndarray,
    application_config: dict[str, object],
) -> None:
    """Apply charge-side pedestal offsets to Task 2 strip Q_sum/Q_dif columns."""
    for plane in range(1, 5):
        for strip in range(1, 5):
            q_dif_col = f'p{plane}_s{strip}_qdif'
            q_sum_col = f'p{plane}_s{strip}_qsum'
            if q_dif_col not in df.columns or q_sum_col not in df.columns:
                continue

            application_mask = build_task2_application_mask(
                df, application_config, plane, strip, qsum_column=q_sum_col
            )
            df.loc[application_mask, q_dif_col] -= (
                qb_pedestal[plane - 1][strip - 1] - qf_pedestal[plane - 1][strip - 1]
            ) / 2
            df.loc[application_mask, q_sum_col] -= (
                qf_pedestal[plane - 1][strip - 1] + qb_pedestal[plane - 1][strip - 1]
            ) / 2

def build_task2_strip_component_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Build T/Q semisums and back-minus-front semidifferences."""
    for plane in range(1, 5):
        t_f_cols = [f"p{plane}_s{strip}_ef_t" for strip in range(1, 5)]
        t_b_cols = [f"p{plane}_s{strip}_eb_t" for strip in range(1, 5)]
        q_f_cols = [f"p{plane}_s{strip}_ef_q" for strip in range(1, 5)]
        q_b_cols = [f"p{plane}_s{strip}_eb_q" for strip in range(1, 5)]
        if not all(col in df.columns for col in (*t_f_cols, *t_b_cols, *q_f_cols, *q_b_cols)):
            continue

        t_f = df.loc[:, t_f_cols].to_numpy(copy=False)
        t_b = df.loc[:, t_b_cols].to_numpy(copy=False)
        q_f = df.loc[:, q_f_cols].to_numpy(copy=False)
        q_b = df.loc[:, q_b_cols].to_numpy(copy=False)

        for strip_idx, strip in enumerate(range(1, 5)):
            df.loc[:, f"p{plane}_s{strip}_tsum"] = (t_b[:, strip_idx] + t_f[:, strip_idx]) / 2.0
            df.loc[:, f"p{plane}_s{strip}_tdif"] = (t_b[:, strip_idx] - t_f[:, strip_idx]) / 2.0
            df.loc[:, f"p{plane}_s{strip}_qsum"] = (q_f[:, strip_idx] + q_b[:, strip_idx]) / 2.0
            df.loc[:, f"p{plane}_s{strip}_qdif"] = (q_b[:, strip_idx] - q_f[:, strip_idx]) / 2.0
    return df

def _successful_crosstalk_center(fit):
    if not fit or fit.get("status") != "fit_succeeded":
        return None
    try:
        center = float(fit.get("center"))
    except (TypeError, ValueError):
        return None
    return center if np.isfinite(center) else None

def _resolve_crosstalk_median_fallback(plot_key, fits, historical_medians):
    """Use a frozen same-station/end median, or the current acquisition median.

    All 32 direct fits have already been calculated. Exclude pooled fits and
    fallback values, so the current median is independent of loop order.
    """
    if plot_key is not None:
        plane, strip, side = plot_key
        label = f"P{plane}_s{strip}_{side}"
        if label in historical_medians:
            value = float(historical_medians[label])
            if not np.isfinite(value):
                raise ValueError(f"Nonfinite historical crosstalk median for {label}")
            return value, "configured historical three-strip crosstalk median"
    centers = [
        center for key, result in fits.items()
        if key[2] in ("F", "B")
        for center in [_successful_crosstalk_center(result.get("three_strip"))]
        if center is not None
    ]
    if centers:
        return float(np.median(centers)), "current acquisition three-strip crosstalk median"
    raise RuntimeError(
        f"No successful three-strip crosstalk centers or configured historical median for {plot_key}; "
        "cannot calibrate the charge pedestal coherently."
    )

def _select_charge_pedestal_offset(
    legacy_offset: float,
    legacy_source: str,
    crosstalk_fit: dict[str, object] | None,
    production_method: str,
    *,
    plot_key=None,
    fits=None,
    historical_medians=None,
) -> tuple[float, str]:
    """Select the crosstalk center or a median of the same kind of offset."""
    if production_method == "three_strip_crosstalk_sigmoid":
        center = _successful_crosstalk_center(crosstalk_fit)
        if center is not None:
            return center, "three-strip minimum-charge crosstalk sigmoid"
        return _resolve_crosstalk_median_fallback(
            plot_key, fits or {}, historical_medians or {}
        )
    return float(legacy_offset), legacy_source
