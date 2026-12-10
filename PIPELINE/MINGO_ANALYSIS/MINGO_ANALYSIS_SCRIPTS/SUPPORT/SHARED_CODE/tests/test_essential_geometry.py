"""Regression tests for the physical strip layout and its timing dependency."""
import numpy as np
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import (
    DIGITAL_TWIN_INTERSTRIP_GAP_MM, transverse_strip_geometry,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_timing import timing_pairs


@pytest.mark.parametrize("gap,span,odd", [
    (0., 287., [-112., -49., 14., 94.5]),
    (DIGITAL_TWIN_INTERSTRIP_GAP_MM, 290., [-113.5, -49.5, 14.5, 96.]),
])
def test_transverse_strip_layout(gap, span, odd):
    centers, widths = transverse_strip_geometry(narrow_mm=63., wide_mm=98., gap_mm=gap)
    np.testing.assert_array_equal(widths[0], [63., 63., 63., 98.])
    np.testing.assert_array_equal(widths[1], widths[0, ::-1])
    np.testing.assert_array_equal(centers[0], odd)
    np.testing.assert_array_equal(centers[1], -centers[0, ::-1])
    np.testing.assert_array_equal(centers[2:], centers[:2])
    np.testing.assert_array_equal(widths[2:], widths[:2])
    lo, hi = centers - widths / 2, centers + widths / 2
    np.testing.assert_array_equal(lo[:, 0], np.full(4, -span / 2))
    np.testing.assert_array_equal(hi[:, -1], np.full(4, span / 2))
    np.testing.assert_array_equal(lo[:, 1:] - hi[:, :-1], np.full((4, 3), gap))


@pytest.mark.parametrize("narrow,wide,gap", [
    (0., 98., 1.), (98., 63., 1.), (63., 63., 1.),
    (63., 98., -1.), (63., np.nan, 1.), (63., 98., np.inf),
])
def test_invalid_geometry(narrow, wide, gap):
    with pytest.raises(ValueError, match="Invalid transverse"):
        transverse_strip_geometry(narrow_mm=narrow, wide_mm=wide, gap_mm=gap)


def test_transverse_geometry_changes_active_timing_residual():
    centers, _ = transverse_strip_geometry(narrow_mm=63., wide_mm=98., gap_mm=1.)
    # Historical Task 2 geometry (zero gaps, three wide strips).
    old_widths = np.array([[98., 98., 98., 63.], [63., 98., 98., 98.]] * 2)
    old = np.cumsum(old_widths, axis=1) - (old_widths.sum(axis=1, keepdims=True) + old_widths) / 2
    values = np.full((1, 16, 4), np.nan)
    values[0, 0] = [20., 0., -110., 0.]
    values[0, 5] = [30., 0., -109., 0.]
    support = np.array([0x21], dtype=np.uint16)
    cfg = dict(fit_topology={"plane_combination": ["1100"], "strip_topology": ["1000", "0100"]},
               z_mm=[0., 150., 300., 450.], tdiff_to_x=100., c_mm_ns=300.)
    new_pairs = timing_pairs(values, support, y_mm=centers, **cfg)
    old_pairs = timing_pairs(values, support, y_mm=old, **cfg)
    assert len(new_pairs) == len(old_pairs) == 1
    assert new_pairs.iloc[0]["label1"] == "P1s1"
    assert new_pairs.iloc[0]["label2"] == "P2s2"
    assert new_pairs.iloc[0]["delta_t_corrected"] == pytest.approx(1. - np.hypot(99., 150.) / 300.)
    old_dy = old[0, 0] - old[1, 1]
    expected_delta = (np.hypot(old_dy, 150.) - np.hypot(99., 150.)) / 300.
    assert new_pairs.iloc[0]["delta_t_corrected"] - old_pairs.iloc[0]["delta_t_corrected"] == pytest.approx(expected_delta)
    assert abs(expected_delta) > 0.01
