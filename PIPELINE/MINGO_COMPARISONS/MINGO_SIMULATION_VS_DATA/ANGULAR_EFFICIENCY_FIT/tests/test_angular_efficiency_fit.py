"""Focused numerical and selection regressions for the exploratory fit."""
import numpy as np
import pytest

from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.fit_angular_efficiency import (
    bin_results, fit_efficiency, probability, probe_sample, trigger_sets,
)


def test_normal_incidence_and_angle_law():
    theta = np.radians([0., 30., 60., 90.])
    p = probability(theta, .8)
    assert p[0] == pytest.approx(.8)
    assert p[2] == pytest.approx(.96)
    assert np.all(np.diff(p) >= 0)
    np.testing.assert_array_equal(probability(theta, 0.), 0.)
    np.testing.assert_array_equal(probability(theta, 1.), 1.)
    with pytest.raises(ValueError):
        probability([60.], .8)


def test_unbinned_fit_recovers_independent_synthetic_model():
    rng = np.random.default_rng(12345)
    theta = rng.uniform(0., np.pi/3, 50000)
    # Independent generative expression, not a call to the fitted probability.
    hit = rng.random(len(theta)) < 1-.2**(1/np.cos(theta))
    result = fit_efficiency(theta, hit)
    assert result["status"] == "fit"
    assert abs(result["epsilon0"]-.8) < .01
    assert result["ci95_low"] < result["epsilon0"] < result["ci95_high"]
    assert result["delta_aic"] > 0
    assert result["n"] == len(theta)


@pytest.mark.parametrize("detected, expected", [(False, 0.), (True, 1.)])
def test_boundary_no_fake_finite_interval(detected, expected):
    result = fit_efficiency(np.zeros(100), np.full(100, detected, dtype=bool))
    assert result["status"] == "boundary" and result["epsilon0"] == expected
    assert result["ci95_low"] is None and result["ci95_high"] is None


def test_empty_and_sparse_are_not_fitted():
    assert fit_efficiency(np.array([]), np.array([], dtype=bool))["status"] == "insufficient_tracks"
    assert fit_efficiency(np.zeros(9), np.ones(9, dtype=bool))["epsilon0"] is None


def test_target_does_not_select_its_own_angle_or_denominator():
    z = np.array([0., 65., 130., 195.])
    x = np.tile(.2*z, (4, 1))
    y = np.tile(.1*z, (4, 1))
    active = np.ones((4, 4), dtype=bool)
    active[1, 1] = False
    x[1, 1] = y[1, 1] = np.nan  # target missing; still an eligible trial
    x[2, 1] = y[2, 1] = 10000.  # target outlier; must not change its track
    active[3, 0] = False  # missing reference; exclude
    theta, hit = probe_sample(x, y, active, z, 1, trigger_sets(["13"]))
    np.testing.assert_allclose(theta, np.arctan(np.hypot(.2, .1)))
    np.testing.assert_array_equal(hit, [True, False, True])
    assert probe_sample(x, y, active, z, 1, trigger_sets(["12", "23"])) is None


def test_fiducial_and_reference_residual_are_target_blind():
    z = np.arange(4)*100.
    x = np.zeros((2, 4)); y = x.copy()
    x[1, [0, 2, 3]] = 200.
    active = np.ones((2, 4), dtype=bool)
    theta, hit = probe_sample(x, y, active, z, 1, trigger_sets(["13"]))
    assert len(theta) == 1 and hit[0]
    x[0, 2] = 50.
    theta, _ = probe_sample(x, y, active, z, 1, trigger_sets(["13"]),
                            max_reference_residual_mm=1.)
    assert len(theta) == 0


def test_bin_expectation_uses_actual_angles_and_retains_empty_bins():
    theta = np.radians([1., 29.])
    hit = np.array([True, False])
    rows = bin_results(theta, hit, {"epsilon0": .8}, [0., 30., 60.])
    assert rows[0]["n"] == 2 and rows[0]["k"] == 1
    assert rows[0]["predicted"] == pytest.approx(probability(theta, .8).mean())
    assert rows[1]["n"] == 0 and rows[1]["observed"] is None
