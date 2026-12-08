"""Small counterexamples for the reconstruction audit."""

import ast
from collections import defaultdict
from pathlib import Path
import re

import numpy as np
import pandas as pd
import pytest
from scipy.special import ndtri

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.simulated_data_utils import (
    resolve_simulated_z_positions,
)

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    align_event_values, require_event_ids, canonicalize_step1_columns, same_reconstruction_generation,
    acquisition_exposure_intervals, reconstruction_input_metadata,
    write_selftrigger_generation_state, require_current_selftrigger_generation,
    reject_production_row_limit,
)


from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import (
    acquisition_event_uniform, active_timing_strips, aggregate_strip_times,
    gaussian_timing_fit, reference_plane_charge, slopes_from_angles,
    timing_graph_offsets, timing_truth_residuals, summarize_equivalent_crt_ps,
    validate_tsum_offset_matrix, resolve_complete_event_charge, wilson_binomial_bounds,
)


def test_recover_pruned_simulation_geometry_only_for_exact_acquisition(tmp_path):
    registry = tmp_path / "step_final_simulation_params.csv"
    archive = tmp_path / f"rejected_{registry.name}"
    basename = "mi0010258000000"
    dat = tmp_path / f"{basename}.dat"
    dat.write_text("# param_hash=recorded_hash\n")
    row = {
        "file_name": dat.name,
        "param_hash": "recorded_hash",
        "reject_reason": "not_found_in_live_or_metadata",
        **{f"z_plane_{plane}": z for plane, z in enumerate([0, 145, 290, 435], 1)},
    }

    def resolve():
        return resolve_simulated_z_positions(basename, tmp_path, registry, dat_path=dat)

    pd.DataFrame([
        {**row, "param_hash": "another_hash"},
        {**row, "file_name": "mi0010259000000.dat"},
        {**row, "reject_reason": "duplicate_file_name_older_row"},
    ]).to_csv(archive, index=False)
    assert resolve() == (None, "recorded_hash")
    pd.DataFrame([row]).to_csv(archive, index=False)
    assert resolve() == ([0.0, 145.0, 290.0, 435.0], "recorded_hash")
    pd.DataFrame([row, {**row, "z_plane_4": 450}]).to_csv(archive, index=False)
    with pytest.raises(ValueError, match="conflicting archived simulation geometries"):
        resolve()


def load_function(task, name, **scope):
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    path, = scripts.glob(f"STAGE_1/EVENT_DATA/{'STEP_2' if task == 5 else 'STEP_1/COIN_TRIGGER'}/TASK_{task}/script_{task}_*.py")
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
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_slewing import (
        fit_per_channel_polynomial_slewing_model as fit,
    )
    q = np.arange(1., 21.)
    data = pd.DataFrame({"label1": "P1s1", "label2":"P2s1", "Q_sum_1":q,
                         "Q_sum_2":q, "residual":q-q.mean()})
    model, diagnostic = fit(data, context_label="rank-one synthetic sample", degree=1,
                            use_log_qsum=False, residual_column="residual",
                            max_partial_points_per_channel=30000)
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
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_efficiency import _efficiency_center_field as field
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


@pytest.mark.parametrize("frame", [
    pd.DataFrame({"q": [1.0]}),
    pd.DataFrame({"event_id": [1, 1]}),
    pd.DataFrame({"event_id": [1.0, 2.0]}),
    pd.DataFrame({"event_id": [True, False]}),
    pd.DataFrame({"event_id": [1, -2]}),
    pd.DataFrame({"event_id": pd.Series([1, None], dtype="Int64")}),
    pd.DataFrame({"event_id": pd.Series([2**63], dtype="uint64")}),
])
def test_event_identity_rejects_missing_or_invalid_ids(frame):
    with pytest.raises(ValueError, match="event_id"):
        require_event_ids(frame, source="test acquisition")


def test_event_identity_and_charge_alignment_preserve_sparse_ids_and_index():
    target = pd.Series([9, 2, 4], index=[70, 20, 50], dtype="int64")
    lookup = pd.DataFrame({"event_id": [2, 9], "event_charge": [12.0, 99.0]})
    aligned = align_event_values(target, lookup, "event_charge", source="listed")
    assert aligned.index.equals(target.index)
    np.testing.assert_allclose(aligned, [99.0, 12.0, np.nan], equal_nan=True)
    with pytest.raises(ValueError, match="duplicate event_id"):
        align_event_values(target, pd.concat([lookup, lookup]), "event_charge", source="listed")
    with pytest.raises(ValueError, match="duplicate event_id"):
        align_event_values(pd.Series([9, 9]), lookup, "event_charge", source="listed")
    empty = pd.DataFrame({"event_id": pd.Series(dtype="int64")})
    assert require_event_ids(empty, source="empty acquisition").empty


def test_coincidence_input_boundaries_require_original_event_ids():
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    for task in range(1, 6):
        path, = scripts.glob(f"STAGE_1/EVENT_DATA/{'STEP_2' if task == 5 else 'STEP_1/COIN_TRIGGER'}/TASK_{task}/script_{task}_*.py")
        source = path.read_text()
        assert "capture_event_population(joined_frame, source=joined_path)" in source
        assert "validate_joined_event_populations(" in source
        assert source.index("capture_event_population(joined_frame") < source.index("validate_joined_event_populations(")
        assert "current row order for" not in source


@pytest.mark.parametrize("values", [[], [np.nan, np.inf], [1.1, 1.2], [-1.0]])
def test_crt_with_no_accepted_pairs_is_missing(values):
    mean, spread, count = summarize_equivalent_crt_ps(values)
    assert np.isnan(mean) and np.isnan(spread)
    assert count == 0


def test_crt_summary_retains_existing_selection_and_units():
    mean, spread, count = summarize_equivalent_crt_ps([0.1, 0.2, 0.3, np.nan])
    assert count == 3
    assert mean == pytest.approx(200)
    assert spread == pytest.approx(np.std([100, 200, 300]))


@pytest.mark.parametrize("offsets", [np.zeros((4, 3)), np.full((4, 4), np.nan),
                                    [[None] * 4] * 4, np.full((4, 4), np.inf)])
def test_invalid_tsum_matrix_is_rejected(offsets):
    with pytest.raises(ValueError, match="finite 4x4"):
        validate_tsum_offset_matrix(offsets)


def test_task2_tsum_calibration_rejects_disconnected_graph():
    metadata = {}
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_tsum import (
        calculate_tsum_calibration,
    )

    def calculate(pairs):
        return calculate_tsum_calibration(
            pairs, pair_offset_lookup={}, metadata=metadata,
            use_high_common_charge_cut=False, q_cut_quantiles=[0.0],
            min_events_per_pair=2, min_events_per_q_cut=2,
            gaussian_tail_probability=0.0,
        )
    pairs = pd.DataFrame({
        "label1": ["P1s1", "P1s1"], "label2": ["P3s1", "P3s1"],
        "Q_sum_1": [10., 10.], "Q_sum_2": [20., 20.],
        "delta_t_corrected": [0.1, 0.3],
    })
    with pytest.raises(ValueError, match="disconnected strip groups"):
        calculate(pairs)
    assert metadata["tsum_calibration_connected_components"] == 15
    assert metadata["tsum_calibration_supported_edges"] == 1
    assert metadata["CRT_valid_pair_count"] == 1
    # Supply all 16 strips with cross-plane connections and known offsets.
    offsets = {f"P{p}s{s}": (p - 1) * 0.1 + (s - 1) * 0.01
               for p in range(1, 5) for s in range(1, 5)}
    connected = []
    for a, b in [(1, 3), (1, 4), (2, 4), (3, 4), (1, 2), (2, 3)]:
        for i, j in [(s, s) for s in range(1, 5)] + [(s, s + 1) for s in range(1, 4)]:
            left, right = f"P{a}s{i}", f"P{b}s{j}"
            for noise in [-0.01, 0.01]:
                connected.append((left, right, 10., 20., offsets[left] - offsets[right] + noise))
    matrix = calculate(pd.DataFrame(connected, columns=pairs.columns))
    np.testing.assert_allclose(matrix, np.array(list(offsets.values())).reshape(4, 4), atol=1e-12)
    assert metadata["tsum_calibration_connected_components"] == 1


def test_charge_recovery_does_not_invent_zero_for_missing_components():
    frame = pd.DataFrame({
        "p1_qsum": [10., 10., 0., 10.],
        "p2_qsum": [20., np.nan, 0., np.inf],
        "p3_qsum": [0., 0., 0., 0.],
        "p4_qsum": [0., 0., 0., 0.],
    }, index=[9, 2, 8, 3])
    groups = (tuple(f"p{p}_qsum" for p in range(1, 5)),)
    result, source = resolve_complete_event_charge(frame, total_columns=(), component_groups=groups)
    assert result.index.equals(frame.index)
    np.testing.assert_allclose(result, [30., np.nan, 0., np.nan], equal_nan=True)
    assert source == "+".join(groups[0])
    assert resolve_complete_event_charge(
        frame.drop(columns="p4_qsum"), total_columns=(), component_groups=groups
    ) == (None, None)


def test_charge_recovery_prefers_more_complete_local_source_and_sanitizes_infinity():
    frame = pd.DataFrame({"event_charge": [99., np.inf, np.nan], "other": [1., 2., 3.]})
    result, source = resolve_complete_event_charge(
        frame, total_columns=("event_charge", "other"), component_groups=()
    )
    assert source == "other" and result.tolist() == [1., 2., 3.]
    result, source = resolve_complete_event_charge(
        frame, total_columns=("event_charge",), component_groups=()
    )
    np.testing.assert_allclose(result, [99., np.nan, np.nan], equal_nan=True)
    frame["event_charge"] = 0.
    result, source = resolve_complete_event_charge(
        frame, total_columns=("event_charge",), component_groups=()
    )
    assert source == "event_charge" and result.tolist() == [0., 0., 0.]


def test_wilson_efficiency_bounds_include_boundary_uncertainty():
    lo, hi = wilson_binomial_bounds([0, 10, 0], [10, 10, 0])
    np.testing.assert_allclose(lo[:2], [0., 10 / 11])
    np.testing.assert_allclose(hi[:2], [1 / 11, 1.])
    assert np.isnan(lo[2]) and np.isnan(hi[2])


def test_efficiency_curve_excludes_unknown_trials_and_has_finite_boundary_interval():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_efficiency import _make_efficiency_curve as curve
    payload = curve([0.1, 0.2, 0.3, 0.4, 1.2], [1, 1, np.nan, 2, 0], np.array([0., 1., 2., 3.]))
    np.testing.assert_allclose(payload["den"], [2., 1., 0.])
    np.testing.assert_allclose(payload["eff"], [1., 0., np.nan], equal_nan=True)
    np.testing.assert_allclose(payload["ci_low"], [2 / 3, 0., np.nan], equal_nan=True)
    np.testing.assert_allclose(payload["ci_high"], [1., 0.5, np.nan], equal_nan=True)
    assert (payload["unc"][:2] > 0).all()


@pytest.mark.parametrize("task, name", [(1, "raw_to_diagnostic"), (2, "clean_to_cal")])
def test_selftrigger_completion_follows_all_metadata_writes(task, name):
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    path = scripts / f"STAGE_1/EVENT_DATA/STEP_1/SELF_TRIGGER/TASK_{task}_SELFTRIGGER/script_{task}_selftrigger_{name}.py"
    tree = ast.parse(path.read_text())
    metadata_writes = [node.lineno for node in ast.walk(tree)
                       if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                       and node.func.id == "save_metadata"]
    completion = [node.lineno for node in ast.walk(tree)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                  and node.func.id == "_move" and len(node.args) == 2
                  and isinstance(node.args[1], ast.Name) and node.args[1].id == "completed_path"]
    assert metadata_writes and len(completion) == 1
    assert completion[0] > max(metadata_writes)


def test_canonicalization_rejects_conflicting_aliases_and_exact_duplicates():
    good = pd.DataFrame({"p1_qsum": [1., np.nan], "P1_Q_sum_final": [1., np.nan]})
    assert canonicalize_step1_columns(good).columns.tolist() == ["p1_qsum"]
    with pytest.raises(ValueError, match="Conflicting STEP_1 columns"):
        canonicalize_step1_columns(good.assign(P1_Q_sum_final=[2., np.nan]))
    duplicate = pd.DataFrame([[1, 2]], columns=["p1_qsum", "p1_qsum"])
    with pytest.raises(ValueError, match="Conflicting STEP_1 columns"):
        canonicalize_step1_columns(duplicate)
    collision = pd.DataFrame({"P1_Q_sum_final": [1], "charge_1": [2]})
    with pytest.raises(ValueError, match="Conflicting STEP_1 columns"):
        canonicalize_step1_columns(collision)


def test_geometry_reads_canonical_columns_and_rejects_invalid_positions():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.simulated_data_utils import uniform_event_geometry
    frame = pd.DataFrame({f"z_p{p}": [float(p * 100)] for p in range(1, 5)})
    assert uniform_event_geometry(frame, "canonical") == [100., 200., 300., 400.]
    with pytest.raises(ValueError, match="distinct finite"):
        uniform_event_geometry(frame.assign(z_p2=100.), "duplicate plane")
    with pytest.raises(ValueError, match="incomplete"):
        uniform_event_geometry(frame.drop(columns="z_p4"), "partial")


def test_charge_fallback_requires_shared_explicit_generation():
    attrs = {"reconstruction_provenance": {"3": {"generation_id": "original"}}}
    other = {"reconstruction_provenance": {"3": {"generation_id": "rerun"}}}
    assert same_reconstruction_generation(attrs, attrs, task=3)
    assert not same_reconstruction_generation(attrs, other, task=3)
    assert not same_reconstruction_generation(attrs, {}, task=3)
    assert not same_reconstruction_generation({}, {}, task=3)


def test_stored_exposure_is_validated_and_union_does_not_double_count():
    frame = pd.DataFrame()
    frame.attrs["acquisition_intervals_utc"] = [
        ["2026-01-01T00:00:02Z", "2026-01-01T00:00:04Z"],
        ["2026-01-01T00:00:00Z", "2026-01-01T00:00:03Z"],
    ]
    assert acquisition_exposure_intervals(frame) == [
        (pd.Timestamp("2026-01-01T00:00:00Z"), pd.Timestamp("2026-01-01T00:00:04Z"))
    ]
    assert reconstruction_input_metadata(frame)["acquisition_exposure_is_measured_live_time"] is False
    frame.attrs["acquisition_intervals_utc"] = [["2026-01-02", "2026-01-01"]]
    with pytest.raises(ValueError, match="Invalid acquisition exposure"):
        acquisition_exposure_intervals(frame)


def test_selftrigger_safety_filter_rejects_nonfinite_values_without_mutating_raw():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        MEASUREMENT_COLUMNS, measurement_safety_activity,
    )
    frame = pd.DataFrame({name: np.ones(5) for name in MEASUREMENT_COLUMNS})
    frame["p1_s1_ef_q"] = [np.nan, np.inf, -np.inf, 5., 200.]
    # Deliberately declare these measurements active to test that the local
    # finite-value criterion clears even inconsistent legacy input bits.
    frame["pos_column_activity"] = np.ones(5, dtype=np.uint64)
    original = frame.copy(deep=True)
    mask, counts = measurement_safety_activity(frame, {"enabled": True, "charge": (0, 100), "time": (-100, 100)})
    assert mask.tolist() == [0, 0, 0, 1, 0]
    assert counts["charge_values_flagged"] == 4
    assert counts["charge_values_zeroed"] == 0
    pd.testing.assert_frame_equal(frame, original)


def test_selftrigger_derived_observables_follow_upstream_activity():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        MEASUREMENT_COLUMNS, accepted_measurements,
    )
    path = Path(__file__).resolve().parents[3] / "STAGES/STAGE_1/EVENT_DATA/STEP_1/SELF_TRIGGER/TASK_2_SELFTRIGGER/script_2_selftrigger_clean_to_cal.py"
    node = next(n for n in ast.parse(path.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == "_build_and_calibrate_components")
    namespace = {"np": np, "pd": pd, "MEASUREMENT_COLUMNS": MEASUREMENT_COLUMNS,
                 "accepted_measurements": accepted_measurements}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
    frame = pd.DataFrame({name: np.array([100., 100.]) if name.endswith("_q") else np.array([-100., -100.])
                          for name in MEASUREMENT_COLUMNS})
    frame["pos_column_activity"] = np.array([0xffffffffffffffff, 0xffffffffffffffff], dtype=np.uint64)
    matrices = {key: np.zeros((4, 4)) for key in ("qf", "qb", "tsum", "tdif")}
    result = namespace["_build_and_calibrate_components"](frame, matrices, np.array([1, 0], dtype=np.uint16))
    assert result["p1_s1_qsum_cal"].tolist() == [100., 0.]
    assert result["p1_s1_tsum_cal"].tolist() == [-100., 0.]
    assert result["p1_s1_tdif_cal"].tolist() == [0., 0.]
    assert result["p1_s2_qsum_cal"].tolist() == [0., 0.]
    pd.testing.assert_frame_equal(result.loc[:, frame.columns], frame)


def test_selftrigger_generation_guard_blocks_empty_pending_and_stale_products(tmp_path):
    attrs = {"reconstruction_provenance": {"0": {"generation_id": "first"}}}
    require_current_selftrigger_generation(tmp_path, "run", attrs)  # legacy
    write_selftrigger_generation_state(tmp_path, "run", state="ready", generation_id="first")
    require_current_selftrigger_generation(tmp_path, "run", attrs)
    with pytest.raises(ValueError, match="stale or unavailable"):
        require_current_selftrigger_generation(tmp_path, "run", {})
    for state in ("pending", "empty"):
        write_selftrigger_generation_state(tmp_path, "run", state=state)
        with pytest.raises(ValueError, match="stale or unavailable"):
            require_current_selftrigger_generation(tmp_path, "run", attrs)
    write_selftrigger_generation_state(tmp_path, "run", state="ready", generation_id="second")
    with pytest.raises(ValueError, match="stale or unavailable"):
        require_current_selftrigger_generation(tmp_path, "run", attrs)


def test_production_row_limit_is_rejected_before_publication():
    reject_production_row_limit({"last_file_test": False, "limit_number": 10})
    reject_production_row_limit({"last_file_test": True, "limit_number": None})
    with pytest.raises(ValueError, match="cannot publish production"):
        reject_production_row_limit({"last_file_test": True, "limit_number": 10})


def test_connected_weighted_graph_rejects_numerically_rank_deficient_solution():
    labels = ["A", "B", "C"]
    edges = {("A", "B"): 2., ("B", "C"): 3.}
    errors = {("A", "B"): 0.001, ("B", "C"): 1e15}
    with pytest.raises(ValueError, match="numerically rank-deficient"):
        timing_graph_offsets(labels, edges, errors)


def test_weighted_connected_graph_recovers_identifiable_offsets():
    labels = ["A", "B", "C"]
    edges = {("A", "B"): 2., ("B", "C"): 3.}
    errors = {("A", "B"): 0.001, ("B", "C"): 1.}
    offsets, components = timing_graph_offsets(labels, edges, errors)
    assert components == 1
    np.testing.assert_allclose(offsets, [0., -2., -5.], atol=1e-12, rtol=0)


def test_disconnected_graph_still_reports_component_count():
    offsets, components = timing_graph_offsets(["A", "B", "C"], {("A", "B"): 2.})
    assert components == 2
    np.testing.assert_allclose(offsets, [0., -2., 0.])


def test_task0_configuration_bounds_are_order_independent():
    bounds = load_function(0, "_task0_configuration_time_bounds")
    frame = pd.DataFrame({"datetime": pd.to_datetime(["2025-01-02", "2025-01-03", "2025-01-01", "2025-01-05"])})
    mask = pd.Series([True, True, True, False])
    expected = (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-01-03"))
    assert bounds(frame, mask) == expected
    assert bounds(frame.iloc[::-1], mask.iloc[::-1]) == expected


def test_task0_configuration_bounds_fallback_to_valid_all_trigger_times():
    bounds = load_function(0, "_task0_configuration_time_bounds")
    frame = pd.DataFrame({"datetime": ["2025-01-05", "invalid", "2025-01-02"]})
    assert bounds(frame, pd.Series([False, True, False])) == (pd.Timestamp("2025-01-02"), pd.Timestamp("2025-01-05"))
    assert bounds(frame.iloc[1:2], pd.Series([True], index=[1])) is None


def test_efficiency_fiducial_bounds_use_independent_axis_dimensions():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_efficiency import _resolve_track_efficiency_plane_bounds as bounds
    assert bounds({}, 1, 150., 100.) == (-150., 150., -100., 100.)
    cfg = {"x_by_plane": {1: {"left": -130., "right": 140.}}, "y_by_plane": {1: {"left": -120., "right": 80.}}}
    assert bounds(cfg, 1, 150., 100.) == (-130., 140., -100., 80.)


def test_task4_publication_does_not_quantize_scientific_observables():
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    path, = scripts.glob("STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_4/script_4_*.py")
    tree = ast.parse(path.read_text())
    # No production invocation of the legacy rounding helper.
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                   and node.func.id == "round_array_to_significant_digits"
                   for node in ast.walk(tree))


def test_task2_candidate_gate_only_flags_before_final_activity():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_strip_filtering import (
        apply_task2_final_calibrated_strip_gate,
    )

    frame = pd.DataFrame({
        f"p{p}_s{s}_{v}_cal": [1., 1., 1.]
        for p in range(1, 5) for s in range(1, 5) for v in ("qsum", "qdif", "tsum", "tdif")
    })
    frame["p1_s1_qsum_cal"] = [5., 100., 100.]
    before = frame.copy(deep=True)
    config = {"enabled": True, "limits": {v: {"min": -10., "max": 10.} for v in ("qsum", "qdif", "tsum", "tdif")}}
    summary = apply_task2_final_calibrated_strip_gate(
        frame, config, candidate_activity=np.array([1, 1, 0], dtype=np.uint16))
    assert summary["strip_blocks_tested"] == 2
    assert summary["rows_affected"] == 1
    assert frame["filter_task2_calibrated_strip_P1_s1_pass"].tolist() == [True, False, True]
    assert not any(name.endswith("_task2") for name in frame)
    pd.testing.assert_frame_equal(frame.loc[:, before.columns], before)


def test_task5_labels_are_projection_of_overlapping_gate_bits():
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    path, = scripts.glob("STAGE_1/EVENT_DATA/STEP_2/TASK_5/script_5_*.py")
    node = next(n for n in ast.parse(path.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == "apply_task5_gates")
    namespace = {"np": np, "pd": pd,
                 "_evaluate_task5_gate_expression": lambda frame, gate: frame[gate["name"]].to_numpy(dtype=bool)}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
    frame = pd.DataFrame({"first": [True, False, True, False], "second": [True, True, False, False]})
    gates = [{"name": "first", "bit_value": 1}, {"name": "second", "bit_value": 8}]
    result = namespace["apply_task5_gates"](frame, gates)
    assert result["gate_mask"].tolist() == [9, 8, 1, 0]
    assert result["gate"].tolist() == ["first|second", "second", "first", "none"]
    assert len(result) == 4


def test_local_acceptance_blocks_precede_monitoring():
    scripts = Path(__file__).resolve().parents[3] / "STAGES"
    pairs = [
        (2, "candidate_strip_activity = pre_strip_activity & strip_input_pass", "pos_strip_activity = finalize_component_activity(working_df, 2", "plot_slewing_relative_tsum_vs_qsum_after_correction(\n    working_df,"),
        (3, "valid_plane_activity = pre_plane_activity.copy()", "pos_plane_activity = finalize_component_activity(working_df, 3", "task3_pre_plane_block_summary = normalize_task3_plane_component_blocks("),
        (4, "# LOCAL EVENT ACCEPTANCE:", 'working_df["track_fit_accepted"] = (', "# Monitoring below observes the completed event"),
    ]
    for task, start, finish, monitoring in pairs:
        path, = scripts.glob(f"STAGE_1/EVENT_DATA/{'STEP_2' if task == 5 else 'STEP_1/COIN_TRIGGER'}/TASK_{task}/script_{task}_*.py")
        source = path.read_text()
        start_at = source.index(start)
        finish_at = source.index(finish, start_at)
        assert finish_at < source.index(monitoring, start_at)


def test_task3_diagnostic_populations_use_explicit_pre_and_post_masks():
    snapshot = load_function(3, "_task3_plane_charge_arrays")
    pattern = load_function(3, "build_task3_full_strip_pattern_series")
    frame = pd.DataFrame({
        "pre_plane_activity": np.array([3, 5, 0], dtype=np.uint8),
        "pos_plane_activity": np.array([1, 4, 0], dtype=np.uint8),
        "pos_strip_activity": np.array([0x0013, 0x0201, 0], dtype=np.uint16),
        "pos_strip_activity_in_accepted_planes": np.array([3, 0x0200, 0], dtype=np.uint16),
        **{f"p{p}_qsum": [0., 200., 999.] for p in range(1, 5)},
        **{f"p{p}_qsum_task3": [0., 200., 999.] for p in range(1, 5)},
    }, index=[20, 40, 90])
    original = frame.copy(deep=True)
    _, pre_q, pre_signals = snapshot(frame, "initial")
    _, post_q, post_signals = snapshot(frame, "filtered")
    np.testing.assert_array_equal(np.column_stack(pre_signals), [
        [True, True, False, False], [True, False, True, False], [False]*4,
    ])
    np.testing.assert_array_equal(np.column_stack(post_signals), [
        [True, False, False, False], [False, False, True, False], [False]*4,
    ])
    assert pre_q[0][0] == post_q[0][0] == 0.
    assert np.isnan(post_q[0][1]) and np.isnan(post_q[0][2])
    assert np.isnan(post_q[1]).all()
    assert pattern(frame, "pos_strip_activity").tolist() == [
        "1100100000000000", "1000000001000000", "0"*16,
    ]
    assert pattern(frame, "pos_strip_activity_in_accepted_planes").tolist() == [
        "1100000000000000", "0000000001000000", "0"*16,
    ]
    pd.testing.assert_frame_equal(frame, original)


def test_task3_charge_topology_does_not_reactivate_rejected_planes():
    classify = load_function(3, "compute_task3_charge_topology_codes")
    frame = pd.DataFrame({
        "pos_plane_activity": np.array([1, 4, 0], dtype=np.uint8),
        **{f"p{p}_qsum_task3": [0., 200., 999.] for p in range(1, 5)},
        "topology_task2_strip": ["1100100000000000", "1000000001000000", "0"*16],
    }, index=[20, 40, 90])
    original = frame.copy(deep=True)
    codes, digits = classify(frame, 100.)
    assert codes.tolist() == ["1000", "0020", "0000"]
    assert codes.index.equals(frame.index)
    assert digits[0+1].tolist() == [1, 0, 0]
    assert digits[3].tolist() == [0, 2, 0]
    pd.testing.assert_frame_equal(frame, original)
    with pytest.raises(ValueError, match="finite and positive"):
        classify(frame, np.nan)
    frame.loc[20, "p1_qsum_task3"] = np.inf
    with pytest.raises(ValueError, match="nonfinite accepted plane charge"):
        classify(frame, 100.)


def test_task3_missing_streamer_threshold_is_not_inactive_detector_metadata():
    store = load_function(3, "store_task3_charge_topology_metadata")
    frame = pd.DataFrame({"pos_plane_activity": np.array([1, 0], dtype=np.uint8)})
    metadata = {}
    store(metadata, frame, None, None, None, None, None, None, None, denominator_seconds=None)
    assert metadata == {
        "charge_topology_total_events": 2,
        "charge_topology_streamer_threshold_qsum": "",
        "charge_topology_unclassified_event_count": 2,
    }



@pytest.mark.parametrize("exposure", [10.0, None, 0.0, -1.0, np.nan, np.inf])
def test_task3_charge_topology_rates_require_recorded_exposure(exposure):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
        add_normalized_count_metadata,
        prune_redundant_count_metadata,
    )

    # No timestamp columns: rate calculation must use the supplied exposure
    # and must not infer a second denominator from selected event timestamps.
    frame = pd.DataFrame(index=[20, 40, 90])
    codes = pd.Series(["1111", "2000", "0000"], index=frame.index)
    digits = {
        plane: np.array([int(code[plane - 1]) for code in codes], dtype=np.int8)
        for plane in range(1, 5)
    }
    reference = pd.Series([1234, 1, 0], index=frame.index, dtype="Int64")
    invalid = pd.Series([1234, 0, 0], index=frame.index, dtype="Int64")
    excluded = pd.Series([1234, pd.NA, 0], index=frame.index, dtype="Int64")
    store = load_function(
        3, "store_task3_charge_topology_metadata",
        compute_empirical_efficiency_from_tt_counts=lambda counts: {},
    )
    metadata = {}
    store(
        metadata, frame, codes, digits, reference, reference, invalid, excluded,
        100.0, denominator_seconds=exposure,
    )
    assert metadata["charge_topology_code_1111_count"] == 1
    assert metadata["charge_topology_any_streamer_count"] == 1
    assert metadata["charge_topology_plane_2_streamer_count"] == 0
    assert metadata["charge_topology_streamer_plane_multiplicity_0_count"] == 2

    valid = exposure is not None and np.isfinite(exposure) and exposure > 0
    if valid:
        assert metadata["charge_topology_code_1111_rate_hz"] == 0.1
        assert metadata["charge_topology_global_rate_hz_without_streamers"] == 0.2
        assert metadata["charge_topology_plane_2_streamer_rate_hz"] == 0.0
        assert metadata["charge_topology_excluded_rate_hz_streamer_as_invalid_no_transference"] == 0.1
    else:
        assert not any("rate_hz" in key for key in metadata)

    # Exercise the actual downstream generic publication transformations.
    add_normalized_count_metadata(metadata, exposure if valid else 0, log_fn=lambda *_: None)
    prune_redundant_count_metadata(metadata, log_fn=lambda *_: None)
    if valid:
        assert metadata["charge_topology_code_1111_rate_hz"] == 0.1
        assert "charge_topology_code_1111_count" not in metadata
    else:
        assert metadata["charge_topology_code_1111_count"] == 1
        assert metadata["charge_topology_any_streamer_count"] == 1
        assert metadata["charge_topology_plane_2_streamer_count"] == 0
        assert not any("rate_hz" in key for key in metadata)


def test_legacy_plane_charge_topology_alias_is_distinct_from_strip_pattern():
    frame = pd.DataFrame({
        "plane_charge_topology_code": ["1020", "0000"],
        "topology_task2_strip": ["1000000010000000", "0"*16],
    })
    canonical = canonicalize_step1_columns(frame)
    assert canonical["topology_task3_charge"].tolist() == ["1020", "0000"]
    assert canonical["topology_task2_strip"].tolist() == frame["topology_task2_strip"].tolist()
