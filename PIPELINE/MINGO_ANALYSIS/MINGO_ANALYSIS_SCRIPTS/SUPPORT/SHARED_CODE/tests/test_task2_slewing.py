"""Numerical regression of per-strip slewing estimation and application."""

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_slewing import (
    charge_coordinate, inverse_charge_coordinate,
    fit_per_channel_polynomial_slewing_model,
    _evaluate_per_channel_polynomial_slewing as evaluate,
    apply_per_channel_polynomial_slewing_to_dataframe,
)


@pytest.mark.parametrize("use_log", [False, True])
@pytest.mark.parametrize("degree", [1, 2])
def test_centered_pair_model_recovers_known_coefficients(use_log, degree):
    # Independent charge coordinates, including finite negative charges.
    q1 = np.repeat([-9., -2., 1., 5., 20.], 5)
    q2 = np.tile([-8., -1., 3., 9., 30.], 5)
    x1 = charge_coordinate(q1, use_log_qsum=use_log)
    x2 = charge_coordinate(q2, use_log_qsum=use_log)
    coeff1 = [0.2, -0.01][:degree]
    coeff2 = [-0.4, 0.02][:degree]
    s1 = sum(c * (x1 ** k - np.mean(x1 ** k)) for k, c in enumerate(coeff1, 1))
    s2 = sum(c * (x2 ** k - np.mean(x2 ** k)) for k, c in enumerate(coeff2, 1))
    frame = pd.DataFrame({
        "label1": "P1s1", "label2": "P2s1",
        "Q_sum_1": q1, "Q_sum_2": q2,
        "Q_sum_1_log": x1, "Q_sum_2_log": x2,
        "delta_t_after_tsum_cal": s2 - s1,
    })
    original = frame.copy(deep=True)
    model, diag = fit_per_channel_polynomial_slewing_model(
        frame, context_label="synthetic", degree=degree, use_log_qsum=use_log,
        residual_column="delta_t_after_tsum_cal", max_partial_points_per_channel=1000,
    )
    assert diag["rank"] == diag["unknowns"] == 2 * degree
    np.testing.assert_allclose(model["coefficients"]["P1s1"], coeff1, atol=1e-12)
    np.testing.assert_allclose(model["coefficients"]["P2s1"], coeff2, atol=1e-12)
    for label, q, expected in (("P1s1", q1, s1), ("P2s1", q2, s2)):
        values = [evaluate(model, label, value, outside_domain_mode="skip") for value in q]
        assert all(status == "ok" for _, status in values)
        np.testing.assert_allclose([value for value, _ in values], expected, atol=1e-12)
        assert abs(np.mean([value for value, _ in values])) < 1e-12
    np.testing.assert_allclose(inverse_charge_coordinate(x1, use_log_qsum=use_log), q1)
    pd.testing.assert_frame_equal(frame, original)


def test_model_coordinate_and_domain_policy_are_self_contained():
    model = {
        "degree": 1, "charge_coordinate": "signed_log1p(Q_sum)",
        "coefficients": {"P1s1": [2.]},
        "basis_means": {"P1s1": {1: 1.}},
        "domains": {"P1s1": {"min": -2., "max": 2.}},
    }
    value, status = evaluate(model, "P1s1", np.expm1(1.5), outside_domain_mode="clip")
    assert status == "ok" and value == pytest.approx(1.)
    assert evaluate(model, "P1s1", 100., outside_domain_mode="clip") == (2., "outside_domain_clipped")
    assert evaluate(model, "P1s1", 100., outside_domain_mode="skip") == (None, "outside_domain_skipped")
    assert evaluate(model, "P1s1", 0., outside_domain_mode="skip") == (None, "invalid_charge")
    assert evaluate(model, "P1s2", 1., outside_domain_mode="skip") == (None, "missing_curve")
    assert evaluate({**model, "charge_coordinate": "unknown"}, "P1s1", 1., outside_domain_mode="skip") == (None, "missing_curve")


def test_masked_application_uses_calibrated_columns_preserves_dtype_index_and_sign():
    model = {
        "degree": 1, "charge_coordinate": "Q_sum",
        "coefficients": {"P1s1": [2.]},
        "basis_means": {"P1s1": {1: 2.}},
        "domains": {"P1s1": {"min": 1., "max": 3.}},
    }
    frame = pd.DataFrame({
        "p1_s1_qsum": [99., 99., 99., 99., 99.],
        "p1_s1_tsum": [99., 99., 99., 99., 99.],
        "p1_s1_qsum_cal": [3., 1., 0., 4., 3.],
        "p1_s1_tsum_cal": np.array([10., 10., 10., 10., 0.], dtype=np.float32),
    }, index=[17, 9, 21, 2, 3])
    original = frame.copy(deep=True)
    snapshots = []

    def snapshot(target, column, mask):
        snapshots.append((column, target.index[mask].tolist()))

    diagnostics = apply_per_channel_polynomial_slewing_to_dataframe(
        frame, model, {"active_strip": True}, context_label="application",
        outside_domain_mode="clip", snapshot_changes=snapshot,
    )
    assert frame.index.equals(original.index)
    assert frame["p1_s1_tsum_cal"].dtype == np.float32
    np.testing.assert_array_equal(frame["p1_s1_tsum_cal"], [8., 12., 10., 8., 0.])
    pd.testing.assert_frame_equal(frame.drop(columns="p1_s1_tsum_cal"),
                                  original.drop(columns="p1_s1_tsum_cal"))
    assert snapshots == [("p1_s1_tsum_cal", [17, 9, 2])]
    assert diagnostics["working_df_hits_corrected"] == 3
    assert diagnostics["outside_domain_clipped_hits"] == 1


@pytest.mark.parametrize("stale_columns", [False, True])
def test_fit_derives_recorded_coordinate_from_measured_charge(stale_columns):
    q1 = np.repeat([1., 3., 9.], 3)
    q2 = np.tile([2., 4., 16.], 3)
    x1, x2 = np.log1p(q1), np.log1p(q2)
    residual = -0.5 * (x2 - x2.mean()) - 0.25 * (x1 - x1.mean())
    frame = pd.DataFrame({
        "label1": "P1s1", "label2": "P2s1",
        "Q_sum_1": q1, "Q_sum_2": q2, "residual": residual,
    })
    if stale_columns:
        frame["Q_sum_1_log"] = q1
        frame["Q_sum_2_log"] = q2
    original = frame.copy(deep=True)
    model, diag = fit_per_channel_polynomial_slewing_model(
        frame, context_label="coordinate ownership", degree=1, use_log_qsum=True,
        residual_column="residual", max_partial_points_per_channel=1000,
    )
    assert diag["rank"] == 2
    assert model["charge_coordinate"] == "signed_log1p(Q_sum)"
    np.testing.assert_allclose(model["coefficients"]["P1s1"], [0.25], atol=1e-12)
    np.testing.assert_allclose(model["coefficients"]["P2s1"], [-0.5], atol=1e-12)
    pd.testing.assert_frame_equal(frame, original)


def test_retired_application_mode_is_rejected():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_slewing import validate_slewing_application_mode
    validate_slewing_application_mode("per_channel_polynomial")
    for mode in ("pair_event_solution", "unknown", None):
        with pytest.raises(ValueError, match="Unsupported slewing_application_mode"):
            validate_slewing_application_mode(mode)


def test_all_sixteen_isolated_strips_receive_their_own_slewing_correction():
    # One active strip per event, including charges outside the fit domain.
    # No topology, event pair, Tdif, or track is available or necessary.
    labels = [f"P{p}s{s}" for p in range(1, 5) for s in range(1, 5)]
    model = {
        "degree": 1, "charge_coordinate": "Q_sum",
        "coefficients": {label: [float(i + 1)] for i, label in enumerate(labels)},
        "basis_means": {label: {1: 2.} for label in labels},
        "domains": {label: {"min": 1., "max": 3.} for label in labels},
    }
    data = {}
    for i, label in enumerate(labels):
        prefix = label.lower().replace("s", "_s")
        charge = np.zeros(16, dtype=np.float32)
        timing = np.zeros(16, dtype=np.float32)
        charge[i], timing[i] = (4. if i % 2 == 0 else 1.), 100.
        data[prefix + "_qsum_cal"] = charge
        data[prefix + "_tsum_cal"] = timing
    frame = pd.DataFrame(data, index=np.arange(100, 116))
    original = frame.copy(deep=True)
    diagnostics = apply_per_channel_polynomial_slewing_to_dataframe(
        frame, model, {"active_strip": True}, context_label="isolated strips",
        outside_domain_mode="clip", snapshot_changes=lambda *args: None,
    )
    assert diagnostics["working_df_hits_corrected"] == 16
    assert diagnostics["eligible_strip_hits"] == 16
    assert diagnostics["per_strip_eligible_counts"] == dict.fromkeys(labels, 1)
    assert diagnostics["coverage_complete"] is True
    assert diagnostics["outside_domain_clipped_hits"] == 8
    assert diagnostics["per_channel_counts"] == dict.fromkeys(labels, 1)
    for i, label in enumerate(labels):
        prefix = label.lower().replace("s", "_s")
        expected = np.zeros(16, dtype=np.float32)
        expected[i] = 100. - (i + 1) * (1. if i % 2 == 0 else -1.)
        np.testing.assert_array_equal(frame[prefix + "_tsum_cal"], expected)
        assert frame[prefix + "_tsum_cal"].dtype == np.float32
        pd.testing.assert_series_equal(frame[prefix + "_qsum_cal"],
                                       original[prefix + "_qsum_cal"])
    pd.testing.assert_index_equal(frame.index, original.index)
