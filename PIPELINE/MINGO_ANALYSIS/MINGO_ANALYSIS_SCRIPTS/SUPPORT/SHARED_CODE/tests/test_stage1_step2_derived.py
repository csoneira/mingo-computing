"""Stage 1 Step 2: mask-derived statistics and independent lake processing."""
import json

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_topology import (
    PLANE_LABELS, derive_plane_topologies, summarize_topology,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_derived import (
    summarize_acquisition, process_acquisition, is_current,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_efficiency import (
    efficiency_context,
)


def test_mask_projections_and_migrations_ignore_numerical_values():
    frame = pd.DataFrame({
        "pos_column_activity": np.array([1 | (1 << 16), 1 << 48, 2, 0], dtype=np.uint64),
        "pos_channel_activity": np.array([1 | (1 << 8), 1 << 24, 1, 0], dtype=np.uint32),
        "pre_strip_activity": np.array([0x11, 0x1000, 0, 0], dtype=np.uint16),
        "pos_strip_activity": np.array([0x11, 0x1000, 0, 0], dtype=np.uint16),
        "pre_plane_activity": np.array([3, 8, 0, 0], dtype=np.uint8),
        "pos_plane_activity": np.array([1, 8, 0, 0], dtype=np.uint8),
        "pos_event_activity": np.array([1, 0, 0, 0], dtype=np.uint8),
        "p2_qsum": [0., 999., 999., 999.],
    })
    labels = derive_plane_topologies(frame)
    assert labels["tt_task0_raw"].tolist() == [12, 4, 0, 0]
    assert labels["tt_task1_clean"].tolist() == [12, 4, 1, 0]
    assert labels["tt_task2_cal"].tolist() == [12, 4, 0, 0]
    assert labels["tt_task4_fit"].tolist() == [1, 4, 0, 0]
    assert labels["tt_task5_gated"].tolist() == [1, 0, 0, 0]
    topology = summarize_topology(frame, labels)
    for matrix in topology["migration_counts"].values():
        assert np.asarray(matrix).sum() == 4
    migration = np.asarray(topology["migration_counts"]["tt_task4_fit__tt_task5_gated"])
    assert migration[PLANE_LABELS.index(4), 0] == 1
    assert topology["strip_patterns"]["pos_strip_activity_in_accepted_planes"]["mask_counts"] == {
        "0": 2, "1": 1, "4096": 1,
    }
    frame["tt_task4_fit"] = [12, 4, 0, 0]
    with pytest.raises(ValueError, match="disagrees"):
        derive_plane_topologies(frame)


def efficiency_frame():
    # 3 reference planes see all events; plane 4 sees half. True zero X/Y
    # coordinates are valid hits, including at the origin.
    n = 40
    masks = np.array([15] * 20 + [7] * 20, dtype=np.uint8)
    frame = pd.DataFrame({
        "event_id": np.arange(n), "pos_plane_activity": masks,
        "pos_event_activity": np.ones(n, dtype=np.uint8),
        "pos_strip_activity": np.array([0x1111] * 20 + [0x111] * 20, dtype=np.uint16),
    })
    for p in range(1, 5):
        frame[f"p{p}_tdif"] = 0.
        frame[f"p{p}_ypos"] = 0.
        frame[f"p{p}_qsum"] = 1.
    frame.loc[20:, "p4_qsum"] = 0.
    context = efficiency_context(
        {"efficiency_metadata": {"min_pool_events": 1, "min_accepted_events": 1}},
        z_positions=[0., 90., 190., 420.], tdiff_to_x=180.,
        strip_half=150., width_half=150., theta_left_filter=0.,
        theta_right_filter=np.pi/2, phi_left_filter=-np.pi, phi_right_filter=np.pi,
        y_pos_p13=[-100., -25., 25., 100.], y_pos_p24=[-100., -25., 25., 100.],
    )
    context["param_hash"] = "fixture"
    frame.attrs = {
        "task4_efficiency_context": json.loads(json.dumps(context)),
        "reconstruction_provenance": {"4": {"generation_id": "fixture-generation",
                                            "execution_timestamp": "fixture-time"}},
        "acquisition_intervals_utc": [["2026-01-01T00:00:00Z", "2026-01-01T00:00:09Z"]],
    }
    return frame


def test_efficiency_is_read_only_and_uses_measured_topology():
    frame = efficiency_frame()
    before = frame.copy(deep=True)
    result = summarize_acquisition(frame, "fixture")
    pd.testing.assert_frame_equal(frame, before)
    assert result["efficiency_status"]["available"]
    assert result["efficiency"]["efficiency_vector_p4_overall_eff_percent"] == 50.
    assert result["robust_efficiency"]["eff4_overall"] == .5
    assert result["robust_efficiency"]["rate_1234_hz"] == 2.
    assert result["recorded_exposure_seconds"] == 10


def test_historical_file_does_not_invent_efficiency_context():
    frame = efficiency_frame()
    del frame.attrs["task4_efficiency_context"]
    result = summarize_acquisition(frame, "legacy")
    assert result["efficiency_status"]["reason"] == "missing_recorded_task4_efficiency_context"
    assert result["topology"]["plane_counts"]["tt_task4_fit"] == {"123": 20, "1234": 20}
    assert "robust_efficiency" not in result


def test_lake_result_atomic_and_incremental(tmp_path):
    source = tmp_path / "postprocessed_fixture.parquet"
    destination = tmp_path / "derived" / "postprocessed_fixture.json"
    frame = efficiency_frame()
    frame.to_parquet(source, index=False)
    initial = source.read_bytes()
    result = process_acquisition(source, destination, "revision")
    assert result["robust_efficiency"]["eff4_overall"] == .5
    assert json.loads(destination.read_text()) == result
    assert source.read_bytes() == initial
    assert is_current(source, destination, "revision")
    assert not is_current(source, destination, "changed-algorithm")
    frame.iloc[:2].to_parquet(source, index=False)
    assert not is_current(source, destination, "revision")


def test_channel_activation_counts_and_orientation():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_activation import (
        CHANNEL_LABELS, channel_cooccurrence, conditional_from_counts,
    )
    # Bit 0 = P1S1F, bit 4 = P1S1B. Their labels are adjacent in
    # the historical Task 1 matrix even though their bits are not.
    activity = np.array([1, 17, 0, 17, 1 << 8], dtype=np.uint32)
    counts = channel_cooccurrence(activity)
    assert CHANNEL_LABELS[:2] == ["P1S1F", "P1S1B"]
    assert counts[0, 0] == 3 and counts[1, 1] == 2
    assert counts[0, 1] == counts[1, 0] == 2
    conditional = conditional_from_counts(counts)
    assert conditional[0, 1] == pytest.approx(2/3)
    assert conditional[1, 0] == 1.
    assert np.isnan(conditional[2]).all()
    # Independent row-by-row reference, including all 32 channels.
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_activation import BIT_INDICES
    active = ((activity[:, None] >> BIT_INDICES) & 1).astype(np.int64)
    np.testing.assert_array_equal(counts, active.T @ active)

def test_split_tasks_match_combined_and_efficiency_is_gate_independent():
    frame = efficiency_frame()
    combined = summarize_acquisition(frame, "fixture")
    topology = summarize_acquisition(frame, "fixture", family="topology")
    assert "efficiency" not in topology
    assert topology["topology"]["plane_counts"]["tt_task4_accepted"] == combined["topology"]["plane_counts"]["tt_task5_gated"]
    assert "tt_task5_gated" not in topology["topology"]["plane_counts"]
    assert topology["topology"]["migration_counts"]["tt_task4_fit__tt_task4_accepted"] == combined["topology"]["migration_counts"]["tt_task4_fit__tt_task5_gated"]
    assert topology["channel_activation"] == combined["channel_activation"]
    frame["gate_mask"] = np.zeros(len(frame), dtype=np.uint64)
    efficiency = summarize_acquisition(frame, "fixture", family="efficiency")
    assert "topology" not in efficiency and "channel_activation" not in efficiency
    assert efficiency["efficiency"] == combined["efficiency"]
    assert efficiency["robust_efficiency"] == combined["robust_efficiency"]


def test_projected_fitted_file_preserves_topology_and_efficiency(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.fitted_alias_projection import compact_fitted_aliases
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import project_activity
    frame = efficiency_frame()
    # Both F/B and Q/T active on strip 1 of every measured plane.
    channels = np.zeros(len(frame), dtype=np.uint32)
    raw = np.zeros(len(frame), dtype=np.uint64)
    for plane in range(4):
        active = (frame["pos_plane_activity"].to_numpy() & (1 << plane)) != 0
        channels[active] |= np.uint32(0x11 << (8 * plane))
        raw[active] |= np.uint64(0x303 << (16 * plane))
    frame["pos_column_activity"] = raw
    frame["pos_channel_activity"] = channels
    for task, level in enumerate(("column", "channel", "strip", "plane", "event")):
        frame[f"pre_{level}_activity"] = project_activity(raw, 0, task)
    for plane in range(1, 5):
        for kind in ("tdif", "ypos", "qsum"):
            name = f"p{plane}_{kind}"
            frame[f"{name}_task3"] = frame[name].astype(np.float32)
    compact, report = compact_fitted_aliases(frame)
    assert "p1_qsum" in report["removed"]
    assert "p1_qsum" not in compact
    source = tmp_path / "fitted_fixture.parquet"
    compact.to_parquet(source, index=False)
    for family in ("topology", "efficiency"):
        actual = process_acquisition(source, tmp_path / f"{family}.json", "revision", family=family)
        expected = summarize_acquisition(frame, "fixture", family=family)
        assert {key: actual[key] for key in expected} == expected


def test_precontract_file_with_only_accepted_suffix_keeps_full_read_fallback(tmp_path, monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import stage1_step2_derived
    source = tmp_path / "postprocessed_legacy.parquet"
    frame = pd.DataFrame({"p1_qsum_task3": [2.], "legacy_only": [7]})
    frame.to_parquet(source, index=False)
    seen = []
    original = stage1_step2_derived.summarize_acquisition

    def inspect_input(data, *args, **kwargs):
        seen.extend(data.columns)
        return original(data, *args, **kwargs)

    monkeypatch.setattr(stage1_step2_derived, "summarize_acquisition", inspect_input)
    result = process_acquisition(source, tmp_path / "legacy.json", "revision")
    assert result["rows"] == 1
    assert seen == list(frame.columns)
