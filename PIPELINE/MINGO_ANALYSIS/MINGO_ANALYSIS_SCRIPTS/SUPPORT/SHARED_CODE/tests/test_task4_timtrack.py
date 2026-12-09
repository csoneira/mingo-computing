"""Analytical and lifecycle tests for the actual Task 4 TimTrack fitter."""

import numpy as np
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_timtrack import (
    TimTrackFitter, initial_timtrack_parameters,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_state import (
    valid_fit_methods, track_fit_state,
)


def track_fixture(fixed):
    z = np.array([0., 90., 190., 420.])
    sc = 1. / 299.792458
    ss = 1. / 180.
    lenx = 300.
    truth = np.array([12., .25, -25., -.15, 2., sc if fixed else .004])
    x0, xp, y0, yp, t0, s0 = truth
    x = x0 + xp * z
    y = y0 + yp * z
    tsum = t0 + .5 * lenx * ss + s0 * np.sqrt(1 + xp*xp + yp*yp) * z
    fitter = TimTrackFitter(z, [1./100., 1./.04, 1./25.],
                            fixed_speed=fixed, sc=sc, ss=ss, lenx=lenx)
    return fitter, truth[:5] if fixed else truth, x, y, tsum


@pytest.mark.parametrize("fixed", [True, False])
def test_timtrack_recovers_analytical_track_and_residuals(fixed):
    fitter, truth, x, y, tsum = track_fixture(fixed)
    planes = np.array([0, 1, 3])
    initial = initial_timtrack_parameters(fixed, fitter.sc)
    result = fitter.fit(planes, x, y, tsum, initial, d0=100., cut=1e-8, iter_max=30)
    assert result.converged and result.iterations > 0
    np.testing.assert_allclose(result.parameters, truth, atol=1e-9, rtol=0)
    yr, tr, dr, chi2, ndf = fitter.residuals(
        planes, x, y, tsum, result.parameters, sigma_x=5., sigma_y=10., sigma_t=.2,
    )
    for residual in (yr, tr, dr):
        np.testing.assert_allclose(residual[planes], 0., atol=1e-9, rtol=0)
        assert np.isnan(residual[2])
    assert chi2 < 1e-15
    assert ndf == 9 - len(truth)


@pytest.mark.parametrize("fixed", [True, False])
@pytest.mark.parametrize("mode", ["single_step", "iterative"])
def test_hidden_plane_prediction_uses_shifted_origin_and_no_hidden_measurement(fixed, mode):
    fitter, truth, x, y, tsum = track_fixture(fixed)
    planes = np.arange(4)
    hidden = 2
    # Deliberately perturb the held-out measurements. These must not enter
    # the normal equations for the refit.
    x[hidden] += 18.
    y[hidden] -= 9.
    tsum[hidden] += .4
    result = fitter.leave_one_out(planes, hidden, x, y, tsum, truth,
                                  mode=mode, d0=100., cut=1e-8, iter_max=30)
    assert result.usable
    if mode == "single_step":
        assert result.converged is None
    else:
        assert result.converged
    assert result.iterations >= 1
    np.testing.assert_allclose(
        fitter.cartesian_hidden_residuals(hidden, x, y, tsum, result.parameters),
        [18., -9., .4], atol=1e-9, rtol=0,
    )
    np.testing.assert_allclose(
        fitter.hidden_residuals(hidden, x, y, tsum, result.parameters),
        [-9., .4, 18. * fitter.ss], atol=1e-9, rtol=0,
    )


def test_timtrack_does_not_converge_without_solver_attempt_or_at_rank_deficiency():
    fitter, truth, x, y, tsum = track_fixture(False)
    result = fitter.fit(np.arange(4), x, y, tsum, truth, d0=0., cut=1., iter_max=30)
    assert result.iterations == 0 and not result.converged
    result = fitter.fit(np.array([1]), x, y, tsum, truth, d0=100., cut=1e-8, iter_max=30)
    assert result.iterations == 1 and not result.converged
    assert not np.isfinite(result.parameters).any()


def test_detached_seed_guards_and_fixed_speed():
    seed = (4., -3., np.arctan(.5), 0., 2., .004)
    np.testing.assert_allclose(initial_timtrack_parameters(False, .003, seed),
                               [4., .5, -3., 0., 2., .004], atol=1e-14)
    np.testing.assert_allclose(initial_timtrack_parameters(True, .003, seed),
                               [4., .5, -3., 0., 2.], atol=1e-14)
    np.testing.assert_array_equal(initial_timtrack_parameters(False, .003, seed, slope_abs_max=.1),
                                  [0., 0., 0., 0., 0., .003])
    np.testing.assert_allclose(initial_timtrack_parameters(False, .003, (*seed[:5], -1.)),
                               [4., .5, -3., 0., 2., .003], atol=1e-14)


def test_current_attempt_required_even_for_finite_inherited_values():
    det = np.ones((5, 6))
    tim = np.ones((5, 6))
    det[4, 0] = np.nan
    tim[4, 0] = np.nan
    det_attempted = np.array([False, True, False, True, True])
    iterations = np.array([0, 0, 2, 1, 2])
    converged = np.array([1., 1., 1., 0., 1.])
    dv, tv = valid_fit_methods(det, tim, det_attempted, iterations, converged)
    np.testing.assert_array_equal(dv, [False, True, False, True, False])
    np.testing.assert_array_equal(tv, [False, False, True, False, False])
    selected = np.where(dv[:, None], det, np.where(tv[:, None], tim, np.nan))
    attempted, success = track_fit_state(np.ones(5, dtype=bool), det_attempted, iterations, selected)
    np.testing.assert_array_equal(attempted, [False, True, True, True, True])
    np.testing.assert_array_equal(success, [False, True, True, True, False])


@pytest.mark.parametrize("fixed", [True, False])
def test_cartesian_residuals_have_direct_spatial_units(fixed):
    fitter, truth, x, y, tsum = track_fixture(fixed)
    planes = np.array([0, 1, 3])
    dx = np.array([5., -10., 99., 15.])
    dy = np.array([-3., 6., 99., -9.])
    dt = np.array([.1, -.2, 99., .3])
    rx, ry, rt, chi2, ndf = fitter.cartesian_residuals(
        planes, x + dx, y + dy, tsum + dt, truth,
        sigma_x=5., sigma_y=10., sigma_t=.2,
    )
    for residual, expected in ((rx, dx), (ry, dy), (rt, dt)):
        np.testing.assert_allclose(residual[planes], expected[planes], atol=1e-12, rtol=0)
        assert np.isnan(residual[2])
    expected_chi2 = np.sum((dx[planes]/5.)**2 + (dy[planes]/10.)**2 + (dt[planes]/.2)**2)
    assert chi2 == pytest.approx(expected_chi2, abs=1e-12)
    assert ndf == 3*len(planes) - len(truth)
    old_y, old_t, old_td, old_chi2, old_ndf = fitter.residuals(
        planes, x + dx, y + dy, tsum + dt, truth,
        sigma_x=5., sigma_y=10., sigma_t=.2,
    )
    np.testing.assert_array_equal(old_y, ry)
    np.testing.assert_array_equal(old_t, rt)
    np.testing.assert_array_equal(old_td, rx * fitter.ss)
    assert (old_chi2, old_ndf) == (chi2, ndf)
