"""Historical activity, receiver and diagnostics regressions, outside Step 1 release."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS,
    measurement_activity,
    plane_topology,
)


def test_task3_charge_converts_each_accepted_strip_and_preserves_missing():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_order_comparison import (
        add_task3_charge_fc_columns,
    )

    class NonlinearCalibration:
        @staticmethod
        def width_ns_to_charge_fc(widths):
            return widths ** 2

    frame = pd.DataFrame({
        "pos_strip_activity": np.array([3, 3, 3], dtype=np.uint16),
        "pos_strip_activity_in_accepted_planes": np.array([3, 3, 0], dtype=np.uint16),
        "p1_s1_qsum_task2": [2, 2, 2],
        "p1_s2_qsum_task2": [3, np.nan, 3],
        "p1_s3_qsum_task2": [100, 100, 100],
    })
    add_task3_charge_fc_columns(frame, NonlinearCalibration())
    assert frame["p1_s3_qsum_fc"].tolist() == [0, 0, 0]
    assert frame["p1_qsum_fc"].iloc[0] == 13
    assert np.isnan(frame["p1_qsum_fc"].iloc[1])
    assert frame["p1_qsum_fc"].iloc[2] == 0


def test_shared_selftrigger_names_preserve_population_and_resolve_station():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reprocessing_utils import (
        canonical_processing_basename,
        infer_station_number_from_processing_name,
    )

    filename = "calibrated_selftrigger_mi0126317171353.parquet"
    assert canonical_processing_basename(filename) == "selftrigger_mi0126317171353"
    assert infer_station_number_from_processing_name(filename) == 1


def _task5_activity_frame():
    # The second row is a rejected detector event with retained measured planes.
    return pd.DataFrame({
        "pos_strip_activity": np.array([0x0043, 0x8000, 0], dtype=np.uint16),
        "pos_strip_activity_in_accepted_planes": np.array([3, 0x8000, 0], dtype=np.uint16),
        "pos_plane_activity": np.array([1, 8, 0], dtype=np.uint8),
        "pos_event_activity": np.array([1, 0, 0], dtype=np.uint8),
        "tt_task4_fit": [1, 4, 0],
    })


def test_task5_accepts_consistent_masks_including_rejected_and_empty_rows():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import validate_task5_activity
    frame = _task5_activity_frame()
    original = frame.copy(deep=True)
    validate_task5_activity(frame)
    validate_task5_activity(frame.iloc[:0])
    pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize("column,row,value,error", [
    ("pos_event_activity", 0, 2, "invalid bits"),
    ("pos_plane_activity", 0, 16, "invalid bits"),
    ("pos_strip_activity_in_accepted_planes", 0, 0x43, "effective strip activity disagrees"),
    ("pos_strip_activity_in_accepted_planes", 0, 0, "effective strip activity disagrees"),
    ("pos_plane_activity", 0, 9, "accepted plane lacks"),
    ("pos_event_activity", 2, 1, "accepted event lacks"),
    ("tt_task4_fit", 0, 1234, "measured topology disagrees"),
    ("tt_task4_fit", 0, 2, "measured topology disagrees"),
])
def test_task5_rejects_inconsistent_activity(column, row, value, error):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import validate_task5_activity
    frame = _task5_activity_frame()
    frame.loc[row, column] = value
    with pytest.raises(ValueError, match=error):
        validate_task5_activity(frame)


def test_task5_rejects_missing_or_wrong_mask_dtype():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import validate_task5_activity
    frame = _task5_activity_frame()
    with pytest.raises(ValueError, match="missing"):
        validate_task5_activity(frame.drop(columns="pos_plane_activity"))
    frame["pos_strip_activity"] = frame["pos_strip_activity"].astype(float)
    with pytest.raises(ValueError, match="uint16"):
        validate_task5_activity(frame)


def test_population_contract_detects_loss_duplication_reorder_and_reactivation():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
        capture_event_population, validate_event_population,
    )
    frame = pd.DataFrame({"event_id": [2, 5, 9], "pos_strip_activity": np.array([3, 0, 1], dtype=np.uint16)})
    expected = capture_event_population(frame, source="A")
    validate_event_population(frame.assign(qsum=[1., 0., 2.]), expected, source="A")
    for changed in (frame.iloc[:2], frame.iloc[::-1], frame.iloc[[0, 0, 2]], frame.assign(event_id=[2, 5, 10])):
        with pytest.raises(ValueError):
            validate_event_population(changed, expected, source="A")
    modified = frame.copy()
    modified.loc[1, "pos_strip_activity"] = 1
    with pytest.raises(ValueError, match="upstream activity"):
        validate_event_population(modified, expected, source="A")


def test_joined_population_contract_allows_acquisition_local_id_overlap_and_empty_partition():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
        capture_event_population, validate_joined_event_populations,
    )
    a = pd.DataFrame({"event_id": [1, 2]})
    b = pd.DataFrame({"event_id": [1, 3]})
    expected = {key: capture_event_population(frame, source=key)
                for key, frame in (("A", a), ("B", b), ("C", a.iloc[:0]))}
    joined = pd.concat([a.assign(source="A"), b.assign(source="B")], ignore_index=True)
    validate_joined_event_populations(joined, expected, source_column="source")
    for changed in (joined.iloc[:-1], joined.drop(columns="source"), joined.assign(source="A")):
        with pytest.raises(ValueError):
            validate_joined_event_populations(changed, expected, source_column="source")


def test_extracted_task4_plot_is_read_only():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_diagnostic_plots import plot_ts_with_side_hist
    frame = pd.DataFrame({"datetime": pd.date_range("2026-01-01", periods=3), "x": [0., 1., 2.]})
    original = frame.copy(deep=True)
    titles = []
    plot_ts_with_side_hist(frame, ["x"], "datetime", "test",
                           hist_params=lambda values, max_bins: (3, (0., 3.)),
                           finish=lambda fig, title: titles.append(title))
    assert titles == ["test"]
    pd.testing.assert_frame_equal(frame, original)


def test_legacy_topology_helpers_prefer_persisted_masks():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
        add_topology_task1_channel, add_topology_task1_column,
        add_topology_task1_channel_qt, add_topology_task2_strip,
    )
    # Raw numerical columns are deliberately absent. The bit pattern alone is sufficient.
    frame = pd.DataFrame({"pos_column_activity": np.array([3, 0x100, 0], dtype=np.uint64)})
    add_topology_task1_channel(frame)
    assert frame["topology_task1_channel"].str.count("1").tolist() == [1, 1, 0]
    add_topology_task1_column(frame)
    assert frame["topology_task1_column"].str.count("1").tolist() == [1, 1, 0]
    add_topology_task1_channel_qt(frame)
    assert frame["topology_task1_channel_qt"].str.count("1").tolist() == [1, 0, 0]
    frame["pos_channel_activity"] = np.array([0, 1, 0], dtype=np.uint32)
    add_topology_task1_channel(frame)
    assert frame["topology_task1_channel"].str.count("1").tolist() == [0, 1, 0]
    frame["pos_strip_activity"] = np.array([0, 1, 0x8000], dtype=np.uint16)
    add_topology_task2_strip(frame, {(1, 1): 9999.})
    assert frame["topology_task2_strip"].tolist() == ["0" * 16, "1" + "0" * 15, "0" * 15 + "1"]


def test_task3_extracted_histogram_populations_preserve_zero_and_rejected_rows():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task3_diagnostic_plots import (
        plane_observable_populations, render_plane_observable_histograms,
    )
    import matplotlib.pyplot as plt
    frame = pd.DataFrame({
        "pre_plane_activity": np.array([1, 1, 0, 1], dtype=np.uint8),
        "pos_plane_activity": np.array([1, 0, 0, 0], dtype=np.uint8),
        "p1_xpos_task3_input": [0., 12., 50., np.nan],
        "p1_xpos_task3": [0., 12., 50., 0.],
    }, index=[3, 5, 9, 15])
    original = frame.copy(deep=True)
    before, after = plane_observable_populations(frame, 1, "xpos")
    np.testing.assert_array_equal(before, [0., 12.])
    np.testing.assert_array_equal(after, [0.])
    fig = render_plane_observable_histograms(frame, {})
    try:
        assert len(fig.axes) == 24
    finally:
        plt.close(fig)
    pd.testing.assert_frame_equal(frame, original)
    with pytest.raises(ValueError, match="requires pos_plane_activity"):
        plane_observable_populations(frame.drop(columns="pos_plane_activity"), 1, "xpos")


def test_task3_extracted_activation_renderer_is_read_only():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task3_diagnostic_plots import render_plane_activation_before_after
    import matplotlib.pyplot as plt
    before = np.array([[1., .5], [.8, 1.]])
    after = np.array([[1., .25], [1., 1.]])
    labels = ["P1", "P2"]
    initial = {"labels": labels, "signal_matrix": before}
    filtered = {"labels": labels, "signal_matrix": after}
    fig = render_plane_activation_before_after(initial, filtered)
    try:
        assert fig is not None
        assert len(fig.axes) == 3
    finally:
        plt.close(fig)
    np.testing.assert_array_equal(before, [[1., .5], [.8, 1.]])
    np.testing.assert_array_equal(after, [[1., .25], [1., 1.]])
    assert render_plane_activation_before_after(initial, {"labels": labels, "signal_matrix": np.ones((1, 1))}) is None


def test_task2_activation_population_distinguishes_charge_from_occupancy():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_activation_diagnostics import (
        strip_activation_population, store_task2_strip_activation_snapshot,
    )
    frame = pd.DataFrame({
        "pre_strip_activity": np.array([3, 1, 0], dtype=np.uint16),
        "pos_strip_activity": np.array([1, 0, 0], dtype=np.uint16),
        **{f"p{p}_s{s}_qsum_{suffix}": [0., 10., 999.]
           for p in range(1, 5) for s in range(1, 5) for suffix in ("cal", "task2")},
    }, index=[20, 40, 90])
    original = frame.copy(deep=True)
    labels, pre_q, pre_signals = strip_activation_population(frame, "initial")
    _, post_q, post_signals = strip_activation_population(frame, "filtered")
    assert labels[:2] == ["P1S1", "P1S2"]
    assert pre_signals[0].tolist() == [True, True, False]
    assert pre_signals[1].tolist() == [True, False, False]
    assert post_signals[0].tolist() == [True, False, False]
    assert not post_signals[1].any()
    assert pre_q[0][0] == post_q[0][0] == 0.
    assert np.isnan(post_q[0][1:]).all()
    assert np.isnan(post_q[1]).all()
    activation_meta = {}
    snapshot = store_task2_strip_activation_snapshot(
        activation_meta=activation_meta, scalar_meta={}, df=frame,
        snapshot_label="filtered", tt_series=pd.Series([1, 0, 0], index=frame.index),
        streamer_high_charge_factor_value=2.,
    )
    assert snapshot["signal_matrix"][0, 0] == 1.
    assert snapshot["signal_matrix"][0, 1] == 0.
    assert snapshot["streamer_matrix"].size == 0
    assert activation_meta["streamer_rate_strip_P1S1"] == ""
    pd.testing.assert_frame_equal(frame, original)


def test_task2_strip_histograms_preserve_physical_zero_and_do_not_mutate():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_diagnostic_plots import strip_observable_populations
    frame = pd.DataFrame({
        "pre_strip_activity": np.array([1, 1, 0, 1], dtype=np.uint16),
        "pos_strip_activity": np.array([1, 0, 0, 0], dtype=np.uint16),
        "p1_s1_tdif_cal": [0., -3., 77., np.nan],
        "p1_s1_tdif_task2": [0., -3., 77., 0.],
    })
    original = frame.copy(deep=True)
    before, after = strip_observable_populations(frame, 1, 1, "tdif")
    np.testing.assert_array_equal(before, [0., -3.])
    np.testing.assert_array_equal(after, [0.])
    pd.testing.assert_frame_equal(frame, original)
    with pytest.raises(ValueError, match="requires pos_strip_activity"):
        strip_observable_populations(frame.drop(columns="pos_strip_activity"), 1, 1, "tdif")


def test_task2_standalone_activation_renderers_validate_shape_and_are_read_only():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_diagnostic_plots import (
        render_strip_activation_before_after, render_filtered_streamer_matrix,
    )
    import matplotlib.pyplot as plt
    before = np.array([[1., .5], [.8, 1.]])
    after = np.array([[1., .25], [1., 1.]])
    labels = ["P1S1", "P1S2"]
    initial = {"labels": labels, "signal_matrix": before}
    filtered = {"labels": labels, "signal_matrix": after, "streamer_matrix": after}
    for fig in (render_strip_activation_before_after(initial, filtered),
                render_filtered_streamer_matrix(filtered)):
        try:
            assert fig is not None
        finally:
            plt.close(fig)
    np.testing.assert_array_equal(before, [[1., .5], [.8, 1.]])
    np.testing.assert_array_equal(after, [[1., .25], [1., 1.]])
    assert render_strip_activation_before_after(initial, {"labels": labels, "signal_matrix": np.ones((1, 1))}) is None
    assert render_filtered_streamer_matrix({"labels": labels, "streamer_matrix": np.ones((1, 1))}) is None
