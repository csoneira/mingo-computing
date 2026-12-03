"""Noiseless regression tests for forensic findings R38–R40 and R44."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from step_1_build_lut import _aggregate_flux_cells, _build_reference_curve, _build_lut_table, _fit_reference_polynomial
from simple_common import build_rate_to_flux_lines
from step_0_load_inputs import _aggregate_latest_per_key

def test_response_correction_uses_actual_flux():
    frame = pd.DataFrame({"sim_flux_cm2_min": [.9, 1.1], "rate_hz": [9., 11.],
        **{f"eff_lut_{i}": [.8, 1.] for i in range(1, 5)},
        **{f"eff_empirical_{i}": [.8, 1.] for i in range(1, 5)}})
    cells, _ = _aggregate_flux_cells(frame, 1)
    _, reference = _build_reference_curve(cells, reference_curve_mode="median_top_k_closest",
        top_k_closest_bins=1, asymptote_polynomial_degree=1)
    _, lut = _build_lut_table(cells, reference, min_flux_bins_per_lut_entry=1, efficiency_bin_width=.025)
    np.testing.assert_allclose(lut.scale_factor, 1.)

def test_rate_to_flux_uses_paired_flux_not_bin_midpoint():
    reference = pd.DataFrame({"flux_bin_index": [0,1], "reference_rate_median": [10.,70.],
        "flux_bin_center": [1.75,6.25], "reference_flux": [1.,7.]})
    line = build_rate_to_flux_lines(reference).iloc[0]
    assert line.slope == pytest.approx(.1)
    assert line.intercept == pytest.approx(0.)

@pytest.mark.parametrize("degree", [1,2])
def test_rank_deficient_extrapolation_rejected(degree):
    with pytest.raises(ValueError, match="rank deficient"):
        _fit_reference_polynomial(np.array([.2,.2]), np.array([10.,14.]), requested_degree=degree)

def test_invalid_timestamp_cannot_win():
    frame = pd.DataFrame({"file": ["a","a"], "execution": ["2026-12-03_08.00.00","invalid"], "rate": [20,2]})
    assert _aggregate_latest_per_key(frame, "file", "execution").rate.tolist() == [20]
