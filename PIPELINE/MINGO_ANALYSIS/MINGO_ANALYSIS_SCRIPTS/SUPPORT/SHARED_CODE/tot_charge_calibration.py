"""Convert time-over-threshold measurements to calibrated charge."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator, PPoly


def default_tot_charge_calibration_path(repo_root: str | Path) -> Path:
    root = Path(repo_root)
    return (
        root
        / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_SCRIPTS"
        / "ANCILLARY"
        / "CALIBRATIONS_AND_LUTS"
        / "TOT_TO_CHARGE_CAL"
        / "tot_to_charge_calibration.csv"
    )


@dataclass(frozen=True)
class TotChargeCalibration:
    path: Path
    sha256: str
    widths_ns: np.ndarray
    charges_fc: np.ndarray
    _width_to_charge: PPoly
    _upper_slope_fc_per_ns: float

    @classmethod
    def from_csv(cls, calibration_path: str | Path) -> "TotChargeCalibration":
        path = Path(calibration_path)
        contents = path.read_bytes()
        table = pd.read_csv(BytesIO(contents))
        widths_ns = pd.to_numeric(table["Width"], errors="coerce").to_numpy(dtype=float)
        charges_fc = pd.to_numeric(table["Fast_Charge"], errors="coerce").to_numpy(dtype=float)

        if (
            widths_ns.size < 2
            or not np.isfinite(widths_ns).all()
            or not np.isfinite(charges_fc).all()
            or (widths_ns <= 0).any()
            or (charges_fc <= 0).any()
            or (np.diff(widths_ns) <= 0).any()
            or (np.diff(charges_fc) <= 0).any()
        ):
            raise ValueError(f"TOT calibration requires strictly increasing positive finite knots: {path}")

        measured = PchipInterpolator(widths_ns, charges_fc, extrapolate=False)
        # Join the physical origin smoothly while keeping the unmeasured bridge monotonic.
        first_slope = min(float(measured(widths_ns[0], 1)), 3 * charges_fc[0] / widths_ns[0])
        bridge = CubicHermiteSpline([0.0, widths_ns[0]], [0.0, charges_fc[0]], [0.0, first_slope])
        curve = PPoly(np.column_stack((bridge.c, measured.c)), np.r_[0.0, widths_ns], extrapolate=False)
        # Extend with the final measured secant in both directions of conversion.
        upper_slope = float((charges_fc[-1] - charges_fc[-2]) / (widths_ns[-1] - widths_ns[-2]))
        return cls(path, hashlib.sha256(contents).hexdigest(), widths_ns, charges_fc, curve, upper_slope)

    def width_ns_to_charge_fc(self, width_ns: np.ndarray | float) -> np.ndarray:
        values = np.asarray(width_ns, dtype=float)
        result = np.full_like(values, np.nan, dtype=float)
        finite = np.isfinite(values)
        result[finite] = 0.0
        measured = finite & (values > 0) & (values <= self.widths_ns[-1])
        result[measured] = self._width_to_charge(values[measured])
        above = finite & (values > self.widths_ns[-1])
        result[above] = self.charges_fc[-1] + (values[above] - self.widths_ns[-1]) * self._upper_slope_fc_per_ns
        return result

    def charge_fc_to_width_ns(self, charge_fc: np.ndarray | float) -> np.ndarray:
        values = np.asarray(charge_fc, dtype=float)
        result = np.full_like(values, np.nan, dtype=float)
        finite = np.isfinite(values)
        result[finite] = 0.0
        in_curve = finite & (values > 0) & (values <= self.charges_fc[-1])
        targets = values[in_curve]
        if targets.size:
            # Locate each target's polynomial, then invert that very polynomial
            # with a bracketed solve. No independent inverse fit is involved.
            interval = np.searchsorted(self.charges_fc, targets)
            knots = self._width_to_charge.x
            c3, c2, c1, c0 = self._width_to_charge.c[:, interval]
            lower = np.zeros_like(targets)
            upper = knots[interval + 1] - knots[interval]
            for _ in range(48):
                mid = (lower + upper) * 0.5
                below = ((c3 * mid + c2) * mid + c1) * mid + c0 < targets
                lower = np.where(below, mid, lower)
                upper = np.where(below, upper, mid)
            widths = knots[interval] + (lower + upper) * 0.5
            result[in_curve] = np.where(targets == self.charges_fc[interval], knots[interval + 1], widths)

        above = finite & (values > self.charges_fc[-1])
        result[above] = self.widths_ns[-1] + (values[above] - self.charges_fc[-1]) / self._upper_slope_fc_per_ns
        return result
