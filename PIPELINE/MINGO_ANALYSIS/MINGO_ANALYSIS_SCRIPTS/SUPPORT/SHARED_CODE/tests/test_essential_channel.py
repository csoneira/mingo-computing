"""Scientific tests for essential Task 1; independent of legacy diagnostics."""
import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_channel import (
    RELATIONS, channel_magnitudes, channel_filter_mask, channel_relation,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS,
)


def limits():
    return {r: dict(q_sum_left=85., q_sum_right=150., q_dif_threshold=40.,
                    t_sum_left=-125., t_sum_right=-100., t_dif_threshold=4.)
            for r in RELATIONS}


def frame_for(rows):
    frame = pd.DataFrame(np.zeros((len(rows), 64)), columns=MEASUREMENT_COLUMNS)
    pre = np.zeros(len(rows), dtype=np.uint32)
    for i, channels in enumerate(rows):
        for bit, (q, t) in channels.items():
            frame.iloc[i, 2*bit:2*bit+2] = [q, t]
            pre[i] |= np.uint32(1 << bit)
    return frame, pre


def test_relations():
    assert channel_relation(0, 0) == "self"
    assert channel_relation(0, 4) == "same_strip"
    assert channel_relation(0, 1) == "same_plane"
    assert channel_relation(0, 8) == "any"


def test_self_conditions_and_inactive_values():
    frame, pre = frame_for([{0: (85, -125), 1: (150, -100)}, {31: (84, -110)}, {}])
    frame.iloc[2, :2] = [1e12, 1e12]  # rejected upstream: must not enter any pair
    original = frame.copy()
    values, active = channel_magnitudes(frame, pre)
    conditions = channel_filter_mask(values, active, limits())
    # Row 0 has a failed time-difference edge; deterministic tie selects bit 0.
    assert (pre & conditions).tolist() == [2, 0, 0]
    assert int(conditions[2]) == 0xFFFFFFFF
    pd.testing.assert_frame_equal(frame, original)


def test_minimum_cover_star_and_forced_channel():
    frame, pre = frame_for([
        {0: (100, -100), 1: (100, -110), 4: (100, -110), 8: (100, -110)},
        {0: (50, -100), 1: (100, -110), 4: (100, -110)},
        {0: (100, -110), 4: (100, -110)},
    ])
    values, active = channel_magnitudes(frame, pre)
    pos = pre & channel_filter_mask(values, active, limits())
    assert pos.tolist() == [274, 18, 17]


def test_zero_derived_sum_is_subject_to_config_not_missing():
    frame, pre = frame_for([{0: (100, -110), 4: (-100, -110)}])
    bounds = limits()
    bounds["self"]["q_sum_left"] = -150
    bounds["same_strip"]["q_dif_threshold"] = 200
    values, active = channel_magnitudes(frame, pre)
    assert (pre & channel_filter_mask(values, active, bounds)).tolist() == [16]


def test_empty():
    frame, pre = frame_for([])
    values, active = channel_magnitudes(frame, pre)
    assert channel_filter_mask(values, active, limits()).dtype == np.uint32
