"""Small counterexamples for the reconstruction audit."""

import ast
from collections import defaultdict
from pathlib import Path
import re

import numpy as np
import pandas as pd
import pytest
from scipy.special import ndtri

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import (
    acquisition_event_uniform, active_timing_strips, aggregate_strip_times,
    gaussian_timing_fit, reference_plane_charge, slopes_from_angles,
    timing_graph_offsets, timing_truth_residuals,
)


def load_function(task, name, **scope):
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    path, = scripts.glob(f"STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_{task}/script_{task}_*.py")
    function = next(x for x in ast.parse(path.read_text()).body
                    if isinstance(x, ast.FunctionDef) and x.name == name)
    namespace = {"np": np, "pd": pd, "re": re, "defaultdict": defaultdict, **scope}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
    return namespace[name]


def test_r17_r37_same_active_strips_with_effective_thresholds_and_weights():
    charge = np.array([[8., 2., 4., np.inf]])
    active = active_timing_strips(charge, np.array([[4., 3., 1., 0.]]))
    assert active.tolist() == [[True, False, True, False]]
    time = np.array([[1., 1000., 4., 10.]])
    assert aggregate_strip_times(time, charge, active, weighted=True)[0] == pytest.approx(2)
    assert aggregate_strip_times(time, charge, active, weighted=False)[0] == pytest.approx(2.5)


def test_r18_connected_graph_without_complete_predefined_itinerary():
    labels = ["A", "B", "C", "D"]
    offsets, components = timing_graph_offsets(labels, {
        ("A","C"): 2., ("B","C"): -3., ("B","D"): 1.,
    })
    assert components == 1
    assert offsets == pytest.approx([0., -5., -2., -6.])


def test_r19_quantile_selected_gaussian_scale_recovers_untruncated_sigma():
    true_sigma = .42
    values = .2 + true_sigma * ndtri((np.arange(20000)+.5)/20000)
    mu, sigma = gaussian_timing_fit(values, .15)
    assert mu == pytest.approx(.2, abs=1e-4)
    assert sigma == pytest.approx(true_sigma, abs=1e-4)
    selected = values[(values >= np.quantile(values,.15)) & (values <= np.quantile(values,.85))]
    assert selected.std() < .7 * sigma


def test_r20_tested_plane_charge_does_not_change_denominator():
    df = pd.DataFrame({"p1_qsum":[0.,1000.], "p2_qsum":[20.,20.],
                       "p3_qsum":[30.,30.], "p4_qsum":[40.,40.]})
    assert reference_plane_charge(df, 1).tolist() == [90.,90.]


def test_r21_combined_slopes_round_trip_combined_angles():
    angles = np.array([0., .4, .9])
    phi = np.array([0., 3.13, -2.4])
    xp, yp = slopes_from_angles(angles, phi)
    np.testing.assert_allclose(np.arctan(np.hypot(xp, yp)), angles)
    np.testing.assert_allclose(np.arctan2(yp, xp), phi)


def test_r23_uniform_position_is_stable_under_reordering_and_has_file_identity():
    original = acquisition_event_uniform("run_A", [1,2,3])
    assert np.array_equal(original[[2,0]], acquisition_event_uniform("run_A",[3,1]))
    assert not np.array_equal(original, acquisition_event_uniform("run_B",[1,2,3]))
    assert np.all((original >= 0) & (original < 1))


def test_r24_distinct_front_back_mismatch_rows_count_correctly():
    apply = load_function(1, "apply_task1_channel_qt_mismatch_filter")
    frame = pd.DataFrame({"p1_s1_ef_q": [2.,0.], "p1_s1_ef_t":[0.,0.],
                          "p1_s1_eb_q": [0.,1.], "p1_s1_eb_t":[0.,0.]})
    metrics = apply(frame, apply_changes=False)
    assert metrics["front_rows"] == metrics["back_rows"] == 1
    assert metrics["front_row_mask"].tolist() == [True, False]
    assert metrics["back_row_mask"].tolist() == [False, True]


def test_r25_reject_rank_deficient_slewing_fit_despite_charge_coverage():
    fit = load_function(2, "fit_per_channel_polynomial_slewing_model", config={},
                        _task2_slewing_per_channel_degree=lambda: 1,
                        _slewing_delta_t_column=lambda frame: "residual",
                        _slewing_qsum_column=lambda column: column,
                        _task2_parse_strip_label=lambda label: (int(label[1]), int(label[3])))
    q = np.arange(1., 21.)
    data = pd.DataFrame({"label1": "P1s1", "label2":"P2s1", "Q_sum_1":q,
                         "Q_sum_2":q, "residual":q-q.mean()})
    model, diagnostic = fit(data, context_label="rank-one synthetic sample")
    assert model == {}
    assert diagnostic["rank_deficient"] and diagnostic["rank"] == 1


def test_r36_truth_comparison_preserves_pure_longitudinal_error():
    z = np.array([0.,90.,190.,420.])
    truth = np.array([.004,.0035])
    imposed_error = np.array([.001,-.0005])
    times = (truth+imposed_error)[:,None]*z + np.array([11.,-2.])[:,None]
    residual = timing_truth_residuals(times,z,truth)
    np.testing.assert_allclose(residual, imposed_error[:,None]*(z-z.mean()))
    assert np.var(residual) > 0


def test_r26_angular_efficiency_bin_centers_are_labelled_in_degrees():
    field = load_function(4, "_efficiency_center_field")
    assert [field(axis) for axis in ("x", "y", "theta", "phi")] == [
        "center_mm", "center_mm", "center_deg", "center_deg",
    ]


def test_r46_missing_timing_not_counted_in_denominator():
    times = np.array([[2., np.nan], [np.nan, np.inf], [0., 2.]])
    q = np.full(times.shape, 10.)
    active = np.ones_like(times, dtype=bool)
    for weighted in (True, False):
        out = aggregate_strip_times(times, q, active, weighted=weighted)
        np.testing.assert_allclose(out, [2., np.nan, 1.], equal_nan=True)


def test_r53_weighted_timing_graph_downweights_imprecise_edge():
    edges = {("A", "B"): 0., ("B", "C"): 0., ("A", "C"): 3.}
    errors = {("A", "B"): .01, ("B", "C"): .01, ("A", "C"): 1.}
    offsets, components = timing_graph_offsets(["A","B","C"], edges, errors)
    assert components == 1
    assert np.max(np.abs(offsets)) < .001
