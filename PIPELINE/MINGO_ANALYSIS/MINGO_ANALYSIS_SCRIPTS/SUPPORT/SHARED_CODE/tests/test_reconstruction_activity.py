import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS,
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
