"""Production-helper tests of Tdif measurement and validity semantics."""

import numpy as np
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_tdif import (
    estimate_tdif_offset,
    measure_tdif_fwhm,
    validate_tdif_offset_matrix,
)


def test_tdif_estimator_preserves_back_minus_front_half_difference_and_real_zero():
    front = np.array([10., 10., 10., 0., np.nan, 10.])
    back = np.array([6., 10., 14., 10., 10., np.inf])
    original_front, original_back = front.copy(), back.copy()
    offset, details = estimate_tdif_offset(
        front, back, relative_threshold=.5, absolute_threshold=10,
    )
    assert offset == 0.
    assert details["status"] == "median_fallback_unstable_plateau"
    np.testing.assert_array_equal(details["values"], [-2., 0., 2.])
    np.testing.assert_array_equal(front, original_front)
    np.testing.assert_array_equal(back, original_back)
    assert validate_tdif_offset_matrix(np.full((4, 4), offset), mode="make")[0, 0] == 0.


def test_empty_tdif_estimator_cannot_be_published_as_zero():
    offset, details = estimate_tdif_offset(
        [0., np.nan, 10.], [10., 10., np.inf],
        relative_threshold=.5, absolute_threshold=10,
    )
    assert np.isnan(offset)
    assert details["status"] == "empty" and details["values"].size == 0
    matrix = np.zeros((4, 4))
    matrix[2, 1] = offset
    with pytest.raises(ValueError, match=r"mode=make.*P3s2"):
        validate_tdif_offset_matrix(matrix, mode="make")


@pytest.mark.parametrize("mode", ["make", "file"])
@pytest.mark.parametrize("invalid", [np.nan, np.inf, -np.inf])
def test_enabled_tdif_rejects_nonfinite_offsets_without_mutation(mode, invalid):
    matrix = np.arange(16., dtype=float).reshape(4, 4) / 10
    matrix[0, 1] = invalid
    matrix[3, 2] = invalid
    original = matrix.copy()
    with pytest.raises(ValueError, match=rf"mode={mode}.*P1s2, P4s3"):
        validate_tdif_offset_matrix(matrix, mode=mode)
    np.testing.assert_array_equal(matrix, original)


@pytest.mark.parametrize("mode", ["make", "file"])
def test_enabled_tdif_accepts_finite_signed_and_zero_constants(mode):
    matrix = np.arange(-8., 8.).reshape(4, 4) / 10
    np.testing.assert_array_equal(validate_tdif_offset_matrix(matrix, mode=mode), matrix)


@pytest.mark.parametrize("matrix", [np.zeros((4, 3)), np.zeros(16), [["bad"] * 4] * 4])
def test_tdif_rejects_invalid_matrix_shape_or_type(matrix):
    with pytest.raises(ValueError, match="finite 4x4"):
        validate_tdif_offset_matrix(matrix, mode="file")


def test_tdif_skip_is_not_an_enabled_calibration():
    with pytest.raises(ValueError, match="enabled make/file"):
        validate_tdif_offset_matrix(np.zeros((4, 4)), mode=None)


def test_tdif_fwhm_retains_unavailable_width_semantics():
    width, count, status = measure_tdif_fwhm([0., np.nan, .1])
    assert np.isnan(width) and count == 2 and status == "insufficient_sample"
    width, count, status = measure_tdif_fwhm(np.full(30, .1))
    assert np.isnan(width) and count == 30 and status == "degenerate_distribution"
