"""Batch-level regressions for Task 4 orchestration, not just fit kernels."""
import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_batches import (
    run_detached_batch, run_timtrack_batch, combine_task4_fits,
)


def test_batches_use_measured_plane_activity_and_keep_event_order():
    z = np.array([0., 90., 190., 420.])
    sc, ss, length = 1. / 299.792458, 1. / 180., 300.
    x = np.tile(12. + .25 * z, (3, 1))
    y = np.tile(-25. - .15 * z, (3, 1))
    tsum = np.tile(2. + .5 * length * ss + sc * np.sqrt(1 + .25**2 + .15**2) * z, (3, 1))
    measured = np.array([[True, True, True, True], [False, True, False, False], [False]*4])
    q = np.ones_like(x)
    frame = pd.DataFrame({"event_id": [7, 9, 8], "tt_task3_list": [1234, 2, 0]}, index=[4, 2, 6])
    det, attempted = run_detached_batch(
        frame, measured, x, y, tsum, z_positions=z, tdiff_to_x=1./ss,
        anc_sx=5., anc_sy=10., anc_sz=1., anc_sts=.2,
        lenx=length, ss=ss, run_detached_fit=True, number_of_det_executions=1,
    )
    assert attempted.tolist() == [True, False, False]
    assert det.index.tolist() == [4, 2, 6]
    out, iterations, profile = run_timtrack_batch(
        det, measured, q, x, y, tsum, z_positions=z,
        anc_sx=5., anc_sy=10., anc_sts=.2, fixed_speed=True,
        sc=sc, ss=ss, lenx=length, d0=100., cocut=1e-8, iter_max=30,
        run_timtrack_fit=True, number_of_tt_executions=1, crontab_execution=True,
        detached_attempted=attempted, seed_columns=None, seed_slope_abs_max=5.,
        res_ana_removing_planes=True, tt_loo_every_n=1, tt_loo_iter_max=30,
        tt_loo_cocut=1e-8, tt_loo_mode="iterative",
    )
    assert out.event_id.tolist() == [7, 9, 8]
    assert out.index.tolist() == [4, 2, 6]
    assert (iterations > 0).tolist() == [True, False, False]
    assert profile["tt_events_with_2plus_planes_n"] == 1
    assert profile["tt_loo_refits_total_n"] == 4
    np.testing.assert_allclose(out.loc[4, ["tim_x", "tim_y", "tim_t0"]].to_numpy(dtype=float), [12., -25., 2.], atol=1e-8)
    assert out["tim_event_charge"].tolist() == [4., 1., 0.]


def test_combination_ignores_finite_stale_fit_and_preserves_legitimate_zero():
    data = {}
    for prefix in ("det", "tim"):
        for name, value in zip(("x", "y", "theta", "phi", "s", "t0"), (0., 0., 0., 0., .004, 1.)):
            data[f"{prefix}_{name}"] = [value, value]
    data["timtrack_converged"] = [1., 1.]
    frame = pd.DataFrame(data, index=[10, 4])
    out = combine_task4_fits(frame, np.array([True, False]), np.zeros(2, dtype=int))
    assert out.index.tolist() == [10, 4]
    assert out.loc[10, "x"] == 0.
    assert out.loc[10, "s"] == .004
    assert np.isnan(out.loc[4, "x"])
