"""Prove the candidate fitted alias projection is lossless before deployment."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    project_activity, raw_charge_activity, plane_topology, channel_pattern_strings,
    strips_in_accepted_planes, materialize_task4_observables, task4_observable_specs,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.fitted_alias_projection import (
    LEVELS, MANIFEST_KEY, compact_fitted_aliases, restore_fitted_aliases,
)


def fitted_frame():
    raw = np.array([0xffffffffffffffff, 0x303, 0], dtype=np.uint64)
    masks = [project_activity(raw, 0, task) for task in range(5)]
    # A rejected event retains measured plane topology.
    masks[4] = np.array([1, 0, 0], dtype=np.uint8)
    columns = {
        "event_id": [7, 9, 12],
        "pos_strip_activity_in_accepted_planes": strips_in_accepted_planes(masks[2], masks[3]),
        "tt_task0_raw": plane_topology(raw_charge_activity(raw), 16),
        "tt_task1_clean": plane_topology(masks[1], 8),
        "tt_task2_cal": plane_topology(masks[2], 4),
        "tt_task3_list": plane_topology(masks[3], 1),
        "tt_task4_fit": plane_topology(masks[3], 1),
        "topology_task1_channel": channel_pattern_strings(masks[1]),
        "topology_task2_strip": [format(mask, "016b")[::-1] for mask in masks[2]],
        "topology_task3_plane": [format(mask, "04b")[::-1] for mask in masks[3]],
        "topology_task3_charge": ["2222", "1000", "0000"],
        "passes_task_4": np.array([1, 0, 1], dtype=np.uint8),
        "track_fit_accepted": [True, False, False],
        "p2_qsum": [100., 200., 300.],
    }
    for task, level in enumerate(LEVELS):
        columns[f"pos_{level}_activity"] = masks[task]
        columns[f"pre_{level}_activity"] = (raw if task == 0 else
                                            project_activity(masks[task-1], task-1, task))
    for alias, stage, active in task4_observable_specs(masks[2], masks[3]):
        columns[f"{alias}_{stage}"] = np.where(active, np.array([0., -3., 6.]), 0.).astype(np.float32)
    frame = pd.DataFrame(columns, index=[8, 3, 5])
    frame.attrs = {"reconstruction_provenance": {"4": {"generation_id": "test"}}}
    return materialize_task4_observables(frame)


def test_all_102_known_aliases_roundtrip_without_modifying_input():
    frame = fitted_frame()
    original = frame.copy(deep=True)
    compact, report = compact_fitted_aliases(frame)
    assert report["input_columns"] - report["output_columns"] == 102
    assert report["retained_nonidentical"] == []
    assert "p2_qsum_task4_input" in compact
    assert "topology_task3_charge" in compact
    assert "track_fit_accepted" in compact
    assert "passes_task_4" in compact
    assert all(f"pos_{level}_activity" in compact for level in LEVELS)
    restored = restore_fitted_aliases(compact)
    assert restored["tt_task4_fit"].tolist() == [1234, 1, 0]
    pd.testing.assert_frame_equal(restored, original, check_exact=True)
    assert restored.attrs == original.attrs
    pd.testing.assert_frame_equal(frame, original, check_exact=True)
    assert frame.attrs == original.attrs


def test_nonidentical_or_unavailable_aliases_are_never_removed():
    frame = fitted_frame()
    frame.loc[8, "p1_qsum"] = 123.
    frame["tt_task2_cal"] = frame["tt_task2_cal"].astype(np.int64)
    frame = frame.drop(columns="p1_s1_qsum_task2")
    compact, report = compact_fitted_aliases(frame)
    assert {"p1_qsum", "tt_task2_cal"} <= set(report["retained_nonidentical"])
    assert "p1_s1_qsum" in compact
    pd.testing.assert_frame_equal(restore_fitted_aliases(compact), frame, check_exact=True)


def test_legacy_partial_strip_pre_mask_is_retained_if_not_or_projection():
    frame = pd.DataFrame({
        "pos_column_activity": np.array([3], dtype=np.uint64),
        "pos_channel_activity": np.array([1], dtype=np.uint32),
        "pre_strip_activity": np.array([0], dtype=np.uint16),
        "pos_strip_activity": np.array([0], dtype=np.uint16),
        "pos_plane_activity": np.array([0], dtype=np.uint8),
        "pos_event_activity": np.array([0], dtype=np.uint8),
    })
    compact, report = compact_fitted_aliases(frame)
    assert "pre_strip_activity" in report["retained_nonidentical"]
    pd.testing.assert_frame_equal(restore_fitted_aliases(compact), frame, check_exact=True)


def test_parquet_roundtrip_preserves_manifest_provenance_and_order(tmp_path):
    frame = fitted_frame()
    compact, _ = compact_fitted_aliases(frame)
    path = tmp_path / "candidate.parquet"
    compact.to_parquet(path, engine="pyarrow")
    loaded = pd.read_parquet(path, engine="pyarrow")
    restored = restore_fitted_aliases(loaded)
    pd.testing.assert_frame_equal(restored, frame, check_exact=True)
    assert restored.attrs == frame.attrs


def test_projection_rejects_missing_masks_and_gated_product():
    frame = fitted_frame()
    with pytest.raises(ValueError, match="Missing authoritative masks"):
        compact_fitted_aliases(frame.drop(columns="pos_column_activity"))
    with pytest.raises(ValueError, match="ungated product"):
        compact_fitted_aliases(frame.assign(gate_mask=1))


def test_restore_rejects_missing_numerical_source_and_corrupt_manifest():
    compact, _ = compact_fitted_aliases(fitted_frame())
    with pytest.raises(ValueError, match="Unavailable fitted alias dependencies"):
        restore_fitted_aliases(compact.drop(columns="p1_s1_qsum_task2"))
    compact.attrs[MANIFEST_KEY] = {"version": 1, "removed": [["unknown", 0]]}
    with pytest.raises(ValueError, match="Unavailable fitted alias dependencies"):
        restore_fitted_aliases(compact)


def test_float_alias_with_different_signed_zero_is_not_discarded():
    frame = fitted_frame()
    frame.loc[8, "p1_qsum"] = -0.0
    compact, report = compact_fitted_aliases(frame)
    assert "p1_qsum" in report["retained_nonidentical"]
    assert np.signbit(compact.loc[8, "p1_qsum"])


def test_projected_reader_does_not_require_unrelated_numeric_sources():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.fitted_alias_projection import (
        MASK_NAMES, restore_requested_fitted_aliases,
    )
    frame = fitted_frame()
    compact, _ = compact_fitted_aliases(frame)
    partial = compact.loc[:, [*MASK_NAMES, "p1_qsum_task3"]]
    result = restore_requested_fitted_aliases(partial, {"p1_qsum", "pre_strip_activity"})
    assert set(result.columns) == set(partial.columns) | {"p1_qsum", "pre_strip_activity"}
    pd.testing.assert_series_equal(result["p1_qsum"], frame["p1_qsum"])
    pd.testing.assert_series_equal(result["pre_strip_activity"], frame["pre_strip_activity"])
    assert result.attrs == frame.attrs
    assert MANIFEST_KEY in partial.attrs
