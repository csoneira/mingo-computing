"""Focused polynomial calibration contract tests."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_charge_polynomial import (
    apply_charge_polynomial, fit_charge_polynomial, polynomial, read_charge_polynomial,
)


def fit(x, y, degree):
    return fit_charge_polynomial(
        x, y, degree=degree, x_left=-10., x_right=10.,
        y_low=-20., y_high=20., residual_abs_max=1.,
    )


@pytest.mark.parametrize("degree", [1, 4])
def test_two_pass_fit_recovers_known_coefficients(degree):
    x = np.linspace(-2., 2., 100)
    expected = np.arange(1, degree + 2) / 10.
    y = polynomial(x, *expected)
    np.testing.assert_allclose(fit(x, y, degree), expected, atol=1e-8)


@pytest.mark.parametrize("degree", [1, 4])
def test_repeated_observations_do_not_identify_polynomial(degree):
    x = np.tile(np.arange(degree, dtype=float), 20)
    assert fit(x, np.ones_like(x), degree) is None


def test_import_preserves_index_order_and_declared_sign():
    key = "P1_s1_Q_FB_coeffs"
    row = pd.Series({key + "__2": 3., key + "__0": 1., key + "__1": 2.})
    np.testing.assert_array_equal(read_charge_polynomial(row, key, sign=-1.), [-1., -2., -3.])
    np.testing.assert_array_equal(read_charge_polynomial(pd.Series({key: "[1,2,3]"}), key, sign=1.), [1., 2., 3.])


@pytest.mark.parametrize("fields", [
    {"K__0": 1., "K__2": 3.},
    {"K__0": 1., "K__1": np.nan},
    {"K": "[]"},
    {"K": "[[1,2]]"},
    {"K": "[1, Infinity]"},
    {"K": "[1]", "K__0": 1.},
])
def test_import_rejects_unavailable_or_ambiguous_polynomial(fields):
    with pytest.raises(ValueError, match="K:"):
        read_charge_polynomial(pd.Series(fields), "K", sign=1.)


@pytest.mark.parametrize("predictor", ["qsum", "tdif"])
@pytest.mark.parametrize("calibrated", [False, True])
def test_shared_application_retains_mask_sign_and_float64(predictor, calibrated):
    suffix = "_cal" if calibrated else ""
    frame = pd.DataFrame({
        "p1_s1_qsum" + suffix: np.array([4., 0., 4.], dtype=np.float32),
        "p1_s1_tdif" + suffix: np.array([2., 2., np.nan], dtype=np.float32),
        "p1_s1_qdif" + suffix: np.array([8., 8., np.nan], dtype=np.float32),
    }, index=[4, 1, 9])
    original = frame.copy(deep=True)
    apply_charge_polynomial(frame, {(1, 1): [1., 2.]}, {"active_strip": True},
                            predictor=predictor, calibrated_columns=calibrated)
    name = "p1_s1_qdif" + suffix
    np.testing.assert_array_equal(frame[name], [8. - (9. if predictor == "qsum" else 5.), 8., np.nan])
    assert frame[name].dtype == np.float64
    pd.testing.assert_frame_equal(frame.drop(columns=name), original.drop(columns=name))


def test_invalid_supplied_map_fails_before_any_application():
    frame = pd.DataFrame({"p1_s1_qsum": [3.], "p1_s1_qdif": [2.]})
    original = frame.copy(deep=True)
    with pytest.raises(ValueError, match="P4s4"):
        apply_charge_polynomial(frame, {(1, 1): [1.], (4, 4): []}, {"active_strip": True},
                                predictor="qsum", calibrated_columns=False)
    pd.testing.assert_frame_equal(frame, original)


def test_calibration_support_is_extracted_before_event_rate_normalization():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_metadata import (
        extract_calibration_metadata,
    )
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
        add_normalized_count_metadata, prune_redundant_count_metadata,
    )
    key = "P1_s1_T_dif_FWHM_sample_count"
    metadata = {key: 37, "P1_s1_T_dif_FWHM_ns": .95, "detector_count": 120}
    calibration = extract_calibration_metadata(metadata)
    add_normalized_count_metadata(metadata, 10)
    prune_redundant_count_metadata(metadata)
    assert calibration[key] == 37
    assert calibration["P1_s1_T_dif_FWHM_ns"] == .95
    assert key not in metadata and "P1_s1_T_dif_FWHM_sample_rate_hz" not in metadata
    assert metadata["detector_rate_hz"] == 12.
    assert "detector_count" not in metadata
