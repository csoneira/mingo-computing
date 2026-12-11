"""Release-local activity and numerical regression tests."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS,
    component_condition_mask,
    finalize_component_activity,
    measurement_activity,
    plane_topology,
)


def test_measurement_activity_parquet_round_trip_and_plane_order(tmp_path):
    frame = pd.DataFrame(0.0, index=[10, 20], columns=MEASUREMENT_COLUMNS)
    frame.loc[10, "p1_s1_ef_q"] = -2
    frame.loc[10, "p4_s4_eb_t"] = 1
    frame.loc[20, "p2_s1_ef_q"] = np.inf
    frame.loc[20, "p4_s4_eb_q"] = np.nan
    original = frame.copy()
    pre = measurement_activity(frame)
    assert pre.tolist() == [1 | (1 << 63), 0]
    pd.testing.assert_frame_equal(frame, original)
    frame["pre_column_activity"] = pre
    frame["pos_column_activity"] = pre
    path = tmp_path / "activity.parquet"
    frame.to_parquet(path)
    restored = pd.read_parquet(path)
    assert restored["pos_column_activity"].dtype == np.uint64
    assert restored["pos_column_activity"].tolist() == pre.tolist()
    assert plane_topology(pre, 16).tolist() == [14, 0]
    assert plane_topology(pre & 0x5555555555555555, 16).tolist() == [1, 0]


def test_channel_activity_requires_both_measurements_for_coincidence():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        channel_activity,
        channel_pattern_strings,
    )

    columns = np.array([3 | (1 << 2) | (2 << 62)], dtype=np.uint64)
    pre = channel_activity(columns, require_both=False)
    matched = channel_activity(columns, require_both=True)
    assert pre.tolist() == [3 | (1 << 31)]
    assert matched.tolist() == [1]
    assert (matched & ~pre).tolist() == [0]
    assert plane_topology(matched, 8).tolist() == [1]
    assert channel_pattern_strings(matched) == ["1" + "0" * 31]


def test_strip_activity_only_pairs_corresponding_accepted_endpoints():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import strip_activity

    channels = np.array([0b00010001, 0b00100001, 0x88000000], dtype=np.uint32)
    strips = strip_activity(channels)
    assert strips.tolist() == [1, 0, 1 << 15]
    assert plane_topology(strips, 4).tolist() == [1, 0, 4]


def test_rejected_planes_do_not_change_original_strip_activity():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        planes_from_strips,
        strips_in_accepted_planes,
    )

    strips = np.array([0x0043, 0x8000], dtype=np.uint16)
    pre = planes_from_strips(strips)
    pos = pre & np.array([1, 15], dtype=np.uint8)
    assert plane_topology(pos, 1).tolist() == [1, 4]
    assert strips_in_accepted_planes(strips, pos).tolist() == [3, 0x8000]
    assert strips.tolist() == [0x0043, 0x8000]


def test_task2_positive_charge_gate_accepts_legitimate_zero_differences():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        positive_calibrated_strip,
    )

    values = np.array([
        [0.1, 0, 0, 0],
        [0, 0.1, 1, 1],
        [-0.1, 0.1, 1, 1],
        [1, 0, np.nan, 0],
        [np.inf, 0, 0, 0],
    ])
    assert positive_calibrated_strip(values).tolist() == [True, False, False, False, False]


@pytest.mark.parametrize("activity_column,topology_column,bits,dtype,activity,expected", [
    ("pos_strip_activity", "tt_task2_cal", 4, np.uint16, [0, 0x0043, 0x8000], [0, 12, 4]),
    ("pos_plane_activity", "tt_task3_list", 1, np.uint8, [0, 3, 8], [0, 12, 4]),
])
def test_upstream_topology_is_derived_only_from_activity(activity_column, topology_column, bits, dtype, activity, expected):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import ensure_activity_topology
    frame = pd.DataFrame({activity_column: np.array(activity, dtype=dtype),
                          "p1_s1_qsum": [100., 0., np.nan], "p4_qsum": [100., 0., 0.]})
    ensure_activity_topology(frame, activity_column, topology_column, bits)
    assert frame[topology_column].tolist() == expected
    ensure_activity_topology(frame, activity_column, topology_column, bits)
    for wrong in (1234, np.nan, 12.5):
        bad = frame.copy()
        bad[topology_column] = bad[topology_column].astype(float)
        bad.loc[1, topology_column] = wrong
        with pytest.raises(ValueError, match="disagrees"):
            ensure_activity_topology(bad, activity_column, topology_column, bits)


def test_activity_topology_rejects_invalid_plane_bits():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import ensure_activity_topology
    frame = pd.DataFrame({"pos_plane_activity": np.array([16], dtype=np.uint8)})
    with pytest.raises(ValueError, match="invalid plane bits"):
        ensure_activity_topology(frame, "pos_plane_activity", "tt_task3_list", 1)


def _task4_handoff_frame():
    # The second row is a rejected detector event with retained measured planes.
    frame = pd.DataFrame({
        "pos_strip_activity": np.array([0x0043, 0x8000, 0], dtype=np.uint16),
        "pos_strip_activity_in_accepted_planes": np.array([3, 0x8000, 0], dtype=np.uint16),
        "pos_plane_activity": np.array([1, 8, 0], dtype=np.uint8),
        "pos_event_activity": np.array([1, 0, 0], dtype=np.uint8),
        "tt_task4_fit": [1, 4, 0],
    })
    for plane in range(1, 5):
        for variable in ("qsum", "qdif", "tsum", "tdif", "xpos", "ypos"):
            name = f"p{plane}_{variable}"
            frame[f"{name}_task3"] = [5., 6., 7.] if variable == "qsum" else [0., 0., 0.]
        for strip in range(1, 5):
            for variable in ("qsum", "qdif", "tsum", "tdif"):
                frame[f"p{plane}_s{strip}_{variable}_task2"] = [3., 4., 5.]
    frame["p2_qsum"] = [100., 100., 100.]
    return frame


def test_task4_materializes_accepted_values_without_raw_aliases():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        materialize_task4_observables, accepted_plane_event_charge,
    )
    frame = _task4_handoff_frame()
    frame = materialize_task4_observables(frame)
    assert frame["p1_qsum"].tolist() == [5., 0., 0.]
    assert frame["p4_qsum"].tolist() == [0., 6., 0.]
    assert frame["p2_qsum"].tolist() == [0., 0., 0.]
    assert frame["p2_qsum_task4_input"].tolist() == [100., 100., 100.]
    assert frame["p1_xpos"].tolist() == [0., 0., 0.]
    assert frame["p1_s1_qsum"].tolist() == [3., 0., 0.]
    assert frame["p2_s3_qsum"].tolist() == [3., 0., 0.]
    assert accepted_plane_event_charge(frame).tolist() == [5., 6., 0.]


def test_task4_rejects_missing_accepted_value_even_with_raw_alias():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import materialize_task4_observables
    frame = _task4_handoff_frame().drop(columns="p2_qsum_task3")
    with pytest.raises(ValueError, match="missing accepted observables"):
        materialize_task4_observables(frame)


def test_task4_compact_output_retains_charge_and_joined_acquisition_identity():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import task4_compact_columns
    frame = pd.DataFrame({
        "event_id": [0, 0],
        "event_charge": [12., 15.],
        "acquisition_type": [0, 1],
        "source_file": ["A", "B"],
        "source_basename": ["a", "b"],
        "p1_qsum_fc": [4., 5.],
        "p1_s1_qsum_fc": [4., 5.],
        "p1_s1_qsum_task2": [12., 15.],
        "task3_charge_weighted_timing": [True, False],
        "topology_task2_strip": ["1" + "0"*15, "0"*15 + "1"],
        "topology_task3_plane": ["1000", "0001"],
        "topology_task3_charge": pd.Series(["1000", pd.NA], dtype="string"),
        "debug_only": [1, 2],
    })
    result = task4_compact_columns(frame, ["event_id", "event_id"], ["source_file", "source_basename"])
    assert result.columns.is_unique
    pd.testing.assert_frame_equal(result, frame.drop(columns="debug_only"), check_like=True)
    with pytest.raises(ValueError, match="missing required"):
        task4_compact_columns(frame.drop(columns="source_file"), ["event_id"], ["source_file"])


def test_event_charge_does_not_count_inactive_or_missing_as_measured():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import accepted_plane_event_charge
    frame = pd.DataFrame({
        "pos_plane_activity": np.array([3, 1, 0, 8], dtype=np.uint8),
        "p1_qsum": [10., np.nan, np.inf, 100.],
        "p2_qsum": [20., 100., 50., 100.],
        "p3_qsum": [99., 100., 50., 100.],
        "p4_qsum": [99., 100., 50., 0.],
    })
    np.testing.assert_equal(accepted_plane_event_charge(frame), [30., np.nan, 0., 0.])


def test_channel_activity_flags_do_not_reject_single_plane_observations():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import channel_activity_flags
    channels = np.array([0, 0x11, 0x80000000, 0x101, 0x80000001], dtype=np.uint32)
    active, coincidence = channel_activity_flags(channels)
    assert active.tolist() == [False, True, True, True, True]
    assert coincidence.tolist() == [False, False, False, True, True]


def test_activity_transition_rejects_reactivation_and_wrong_derived_mask():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import validate_activity_transition
    frame = pd.DataFrame({
        "pos_strip_activity": np.array([0x0013, 0, 0x8000], dtype=np.uint16),
        "pre_plane_activity": np.array([3, 0, 8], dtype=np.uint8),
        "pos_plane_activity": np.array([1, 0, 8], dtype=np.uint8),
        "pos_strip_activity_in_accepted_planes": np.array([3, 0, 0x8000], dtype=np.uint16),
        "passes_task_3": np.array([13, 15, 15], dtype=np.uint8),
    })
    validate_activity_transition(frame, 3)
    bad = frame.copy()
    bad.loc[1, "pos_plane_activity"] = 1
    with pytest.raises(ValueError, match="reactivated"):
        validate_activity_transition(bad, 3)
    bad = frame.copy()
    bad.loc[0, "pre_plane_activity"] = 7
    with pytest.raises(ValueError, match="disagrees"):
        validate_activity_transition(bad, 3)


def test_local_filter_mask_must_explain_every_activity_change():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import validate_activity_transition
    frame = pd.DataFrame({
        "pos_strip_activity": np.array([0x0013], dtype=np.uint16),
        "pre_plane_activity": np.array([3], dtype=np.uint8),
        "pos_plane_activity": np.array([1], dtype=np.uint8),
        "pos_strip_activity_in_accepted_planes": np.array([3], dtype=np.uint16),
        "passes_task_3": np.array([13], dtype=np.uint8),
    })
    validate_activity_transition(frame, 3)
    frame["passes_task_3"] = np.array([15], dtype=np.uint8)
    with pytest.raises(ValueError, match="local filter mask"):
        validate_activity_transition(frame, 3)


def test_selftrigger_safety_gate_does_not_modify_raw_or_reactivate_measurements():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        MEASUREMENT_COLUMNS, measurement_activity, measurement_safety_activity, channel_activity, strip_activity,
    )
    frame = pd.DataFrame({name: [100. if name.endswith("_q") else -120.] * 3 for name in MEASUREMENT_COLUMNS})
    frame.loc[0, "p1_s1_ef_q"] = 1000.
    frame.loc[1, "p1_s1_eb_t"] = 0.
    frame["pos_column_activity"] = measurement_activity(frame)
    # A numerical value on a previously rejected measurement cannot reactivate it.
    frame.loc[2, "pos_column_activity"] = np.uint64(frame.loc[2, "pos_column_activity"]) & ~np.uint64(1)
    original = frame.copy(deep=True)
    mask, counts = measurement_safety_activity(frame, {"enabled": True, "charge": [80., 200.], "time": [-200., -50.]})
    assert counts["charge_values_flagged"] == 1
    assert counts["time_values_flagged"] == 0
    assert counts["charge_values_zeroed"] == 0
    assert (strip_activity(channel_activity(mask, require_both=True)) & 1).tolist() == [0, 0, 0]
    pd.testing.assert_frame_equal(frame, original)


def test_accepted_strip_mean_uses_mask_instead_of_zero_as_missing():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import accepted_strip_plane_mean
    frame = pd.DataFrame({"pos_strip_activity": np.array([3, 0, 0x10], dtype=np.uint16)})
    for plane in range(1, 5):
        for strip in range(1, 5):
            frame[f"p{plane}_s{strip}_tsum_task2"] = [100., 100., 100.]
    frame["p1_s1_tsum_task2"] = [0., 0., 0.]
    frame["p1_s2_tsum_task2"] = [8., 8., 8.]
    values = accepted_strip_plane_mean(frame, "tsum")
    assert values[0, 0] == 4.
    assert np.isnan(values[0, 1]) and np.isnan(values[1]).all()
    assert values[2, 1] == 100.


def test_event_retention_is_distinct_from_accepted_activity():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import event_retention_metrics
    frame = pd.DataFrame({"pos_event_activity": np.array([1, 0, 0, 1], dtype=np.uint8)})
    metrics = event_retention_metrics(frame, 4, "pos_event_activity")
    assert metrics["row_retention_percentage"] == 100.
    assert metrics["active_event_percentage"] == 50.
    assert metrics["inactive_event_count"] == 2
    with pytest.raises(ValueError, match="changed row count"):
        event_retention_metrics(frame.iloc[:3], 4, "pos_event_activity")
    empty = event_retention_metrics(frame.iloc[:0], 0, "pos_event_activity")
    assert empty["retained_event_count"] == 0
    assert np.isnan(empty["active_event_percentage"])


def test_native_event_charge_survives_parquet_without_rounding(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import accepted_plane_event_charge
    frame = pd.DataFrame({
        "pos_plane_activity": np.array([3, 5], dtype=np.uint8),
        "p1_qsum": [12.345678901, 7.654321098],
        "p2_qsum": [21.987654321, 99.],
        "p3_qsum": [99., 18.765432198],
        "p4_qsum": [0., 0.],
    })
    frame["event_charge"] = accepted_plane_event_charge(frame)
    path = tmp_path / "event.parquet"
    frame.to_parquet(path, index=False)
    read = pd.read_parquet(path)
    pd.testing.assert_frame_equal(read, frame)
    np.testing.assert_array_equal(read["event_charge"], accepted_plane_event_charge(read))


@pytest.mark.parametrize("task,level,dtype,pre,passed,expected,topology", [
    (1, "channel", np.uint32, [0x101, 0x11, 0], [1, 0xffffffff, 0xffffffff], [1, 0x11, 0], [1, 1, 0]),
    (2, "strip", np.uint16, [0x13, 0x8000, 0], [0x11, 0xffff, 0xffff], [0x11, 0x8000, 0], [12, 4, 0]),
    (3, "plane", np.uint8, [3, 8, 0], [1, 15, 15], [1, 8, 0], [1, 4, 0]),
])
def test_atomic_local_activity_and_topology(task, level, dtype, pre, passed, expected, topology):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        finalize_component_activity, validate_component_topology,
    )
    frame = pd.DataFrame({"event_id": [3, 4, 5], f"pre_{level}_activity": np.array(pre, dtype=dtype),
                          "pos_strip_activity": np.array([0x13, 0x8000, 0], dtype=np.uint16)})
    result = finalize_component_activity(frame, task, np.array(passed, dtype=dtype))
    assert result.tolist() == expected
    assert frame[["tt_task1_clean", "tt_task2_cal", "tt_task3_list"][task-1]].tolist() == topology
    assert frame["event_id"].tolist() == [3, 4, 5]
    validate_component_topology(frame, task)
    frame.loc[0, ["tt_task1_clean", "tt_task2_cal", "tt_task3_list"][task-1]] = 1234
    with pytest.raises(ValueError, match="topology disagrees"):
        validate_component_topology(frame, task)


def test_comparison_population_is_defined_by_activity_not_numerical_values():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import eligible_component_pair
    mask = np.array([3, 1, 2, 0], dtype=np.uint16)
    assert eligible_component_pair(mask, 0, 1).tolist() == [True, False, False, False]
    assert eligible_component_pair(mask, 0, 0).tolist() == [True, True, False, False]


def test_activity_transition_requires_local_filter_mask_and_rejects_reserved_bits():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import validate_activity_transition
    frame = pd.DataFrame({
        "pos_strip_activity": np.array([0x0013], dtype=np.uint16),
        "pre_plane_activity": np.array([3], dtype=np.uint8),
        "pos_plane_activity": np.array([1], dtype=np.uint8),
        "pos_strip_activity_in_accepted_planes": np.array([3], dtype=np.uint16),
    })
    with pytest.raises(ValueError, match="requires local filter mask"):
        validate_activity_transition(frame, 3)
    frame["passes_task_3"] = np.array([29], dtype=np.uint8)
    with pytest.raises(ValueError, match="invalid bits"):
        validate_activity_transition(frame, 3)
    frame["passes_task_3"] = np.array([13], dtype=np.uint8)
    validate_activity_transition(frame, 3)


def test_task0_cannot_silently_clear_measurements():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        MEASUREMENT_COLUMNS, measurement_activity, validate_activity_transition,
    )
    frame = pd.DataFrame({name: [1.] for name in MEASUREMENT_COLUMNS})
    frame["pre_column_activity"] = measurement_activity(frame)
    frame["pos_column_activity"] = frame["pre_column_activity"].copy()
    validate_activity_transition(frame, 0)
    frame["pos_column_activity"] = np.array([0], dtype=np.uint64)
    with pytest.raises(ValueError, match="pre/post activity must agree"):
        validate_activity_transition(frame, 0)


def test_task2_derivative_estimator_handles_no_crossing():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_estimators import compute_derivative_pedestal_metrics
    sample = np.linspace(80., 100., 1000)
    result = compute_derivative_pedestal_metrics(sample, derivative_threshold=2.)
    assert result["fit_status"] == "no_derivative_above_threshold"
    assert np.isnan(result["offset"])
    assert result["first_positive_index"] is None
    assert result["derivative_density"].size == result["x_smooth_axis"].size


def test_task2_histogram_plateau_preserves_original_bin_indices():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_estimators import histogram_plateau_start
    # The longest qualifying run begins at bin 2; excluding the peak must
    # neither shift the coordinate nor join separated runs across the peak.
    assert histogram_plateau_start(np.array([1, 100, 4, 5, 6, 0]), rel_th=.5, abs_th=2.) == 2
    assert histogram_plateau_start(np.array([4, 100, 4, 4, 0]), rel_th=.5, abs_th=2.) == 2
    assert histogram_plateau_start(np.array([5, 5]), rel_th=.5, abs_th=2.) is None


def test_task2_shifted_gamma_estimator_uses_explicit_fit_limit():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_estimators import fit_shifted_gamma_to_empirical_cdf
    sample = np.array([85., 90., 100., 120., 150., np.nan])
    result = fit_shifted_gamma_to_empirical_cdf(sample, fit_limit=100.)
    assert result["status"] == "insufficient_or_constant_sample"
    assert result["fit_limit"] == 100.
    assert result["sample_count"] == 3
    assert result["excluded_above_limit"] == 2
    np.testing.assert_array_equal(result["x"], [85., 90., 100.])


def test_task3_plane_observables_preserve_zero_and_reject_missing_active_time():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task3_plane_observables import (
        aggregate_plane_observables,
    )

    active = np.array([[True, True, False], [True, True, False], [False, False, False]])
    charges = np.array([[1., 3., 1000.]] * 3)
    times = np.array([[0., 4., 1000.], [0., np.nan, 1000.], [np.nan, 4., 1000.]])
    differences = np.zeros_like(times)
    tsum, tdif, qsum, qdif = aggregate_plane_observables(
        times, differences, charges, differences, active, weighted=True,
    )
    np.testing.assert_equal(tsum, [3., np.nan, 0.])
    np.testing.assert_equal(tdif, [0., np.nan, 0.])
    np.testing.assert_equal(qsum, [4., 4., 0.])
    np.testing.assert_equal(qdif, [0., 0., 0.])


# Preserve the nonplot row-alignment/bitmask regressions from 1944e6a.
@pytest.mark.parametrize("task,dtype,width", [(1, np.uint32, 32), (3, np.uint8, 4)])
def test_condition_mask_combines_validity_and_aligned_offenders(task, dtype, width):
    keys = tuple(range(width))
    index = pd.Index([9, 3, 7, 1])
    pre = np.array([3, 5, 0, 8], dtype=dtype)
    valid = np.array([1, 5, 0, 8], dtype=dtype)
    original = pre.copy()
    offenders = {0: pd.Series([True, False], index=[3, 9]),
                 3: pd.Series([True], index=[1])}
    passed = component_condition_mask(index, keys, offenders, pre, valid)
    full = (1 << width) - 1
    assert passed.tolist() == [full ^ 2, full ^ 1, full, full ^ 8]
    level = "channel" if task == 1 else "plane"
    frame = pd.DataFrame({f"pre_{level}_activity": pre}, index=index)
    if task == 3:
        frame["pos_strip_activity"] = np.array([0x11, 0x101, 0, 0x1000], dtype=np.uint16)
    pos = finalize_component_activity(frame, task, passed)
    assert pos.tolist() == [1, 4, 0, 0]
    np.testing.assert_array_equal(pre, original)
    np.testing.assert_array_equal(frame[f"pre_{level}_activity"], original)


def test_empty_offender_map_and_reserved_bits():
    index = pd.Index([3])
    pre = np.array([1], dtype=np.uint8)
    np.testing.assert_array_equal(component_condition_mask(index, range(4), {}, pre, pre),
                                  np.array([15], dtype=np.uint8))
    with pytest.raises(ValueError, match="Invalid component"):
        component_condition_mask(index, range(4), {}, np.array([16], dtype=np.uint8), pre)
