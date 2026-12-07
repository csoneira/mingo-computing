"""Task 2 timing and charge calibration application.

Calibration-sample application updates component columns in place; deferred
working-population materialization returns independent calibrated columns.
Both use the existing broad application mask, not a new acceptance decision.
Timing and charge correction signs follow the back-minus-front convention.
"""

import numpy as np
import pandas as pd

from .task2_pedestal_application import build_task2_application_mask


def _timing_family(family):
    if family not in ("tdif", "tsum"):
        raise ValueError(f"Unknown timing component {family!r}")


def apply_timing_offsets_to_components(df, offsets, application_config, *, family):
    """Apply the existing masked pandas operation to the calibration sample."""
    _timing_family(family)
    for plane in range(1, 5):
        for strip in range(1, 5):
            column = f"p{plane}_s{strip}_{family}"
            if column not in df.columns:
                continue
            mask = build_task2_application_mask(df, application_config, plane, strip)
            offset = offsets[plane - 1][strip - 1]
            if family == "tdif":
                df.loc[mask, column] -= offset
            else:
                df.loc[mask, column] += offset


def apply_task2_tdiff_offsets_to_components(df, tdiff_calibration, application_config):
    apply_timing_offsets_to_components(df, tdiff_calibration, application_config, family="tdif")


def apply_task2_tsum_offsets_to_components(df, tsum_calibration, application_config):
    apply_timing_offsets_to_components(df, tsum_calibration, application_config, family="tsum")


def _calibrated_array(source, mask, offset, *, subtract):
    """Retain the existing deferred float64 calculation and float dtype policy."""
    values = pd.to_numeric(source, errors="coerce").fillna(0).to_numpy(dtype=float)
    corrected = values.copy()
    if subtract:
        corrected[mask] = values[mask] - offset
    else:
        corrected[mask] = values[mask] + offset
    if pd.api.types.is_float_dtype(source.dtype):
        corrected = np.asarray(corrected, dtype=source.dtype)
    return corrected


def materialize_timing_columns(df, *, family, offsets=None, application_config=None):
    """Return one family of calibrated columns without changing the source.

    An explicitly skipped mode supplies no offsets and copies the measurement.
    """
    _timing_family(family)
    columns = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            name = f"p{plane}_s{strip}_{family}"
            source = df[name]
            if offsets is None:
                columns[name + "_cal"] = source.copy()
                continue
            mask = build_task2_application_mask(df, application_config, plane, strip)
            columns[name + "_cal"] = _calibrated_array(
                source, mask, offsets[plane - 1][strip - 1], subtract=family == "tdif",
            )
    return columns


def materialize_charge_columns(df, qf_pedestal, qb_pedestal, application_config):
    """Return pedestal-corrected charge columns using the original Qsum mask."""
    columns = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            prefix = f"p{plane}_s{strip}"
            qsum, qdif = prefix + "_qsum", prefix + "_qdif"
            mask = build_task2_application_mask(
                df, application_config, plane, strip, qsum_column=qsum,
            )
            front, back = qf_pedestal[plane - 1][strip - 1], qb_pedestal[plane - 1][strip - 1]
            columns[qdif + "_cal"] = _calibrated_array(
                df[qdif], mask, (back - front) / 2, subtract=True,
            )
            columns[qsum + "_cal"] = _calibrated_array(
                df[qsum], mask, (front + back) / 2, subtract=True,
            )
    return columns
