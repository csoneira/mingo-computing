"""Independent truth tables and no-further-filter equivalence for all five levels."""
import numpy as np
import pandas as pd
import pytest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    WIDTHS, activity_columns, activity_patterns, validate_activity_patterns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)


def test_every_strip_all_sixteen_measurement_combinations():
    raw, expected = [], []
    for plane in range(4):
        for strip in range(4):
            f = plane * 8 + strip
            b = f + 4
            for code in range(16):
                raw.append(((code & 3) << (2*f)) | (((code >> 2) & 3) << (2*b)))
                ca = (int((code & 3) == 3) << f) | (int((code >> 2) == 3) << b)
                co = (int(bool(code & 3)) << f) | (int(bool(code & 12)) << b)
                sa = int(code == 15) << (plane*4+strip)
                so = int(code != 0) << (plane*4+strip)
                expected.append((ca, co, sa, so, int(code == 15) << plane,
                                 int(code != 0) << plane, int(code == 15), int(code != 0)))
    result = activity_patterns(np.array(raw, dtype=np.uint64), 0)
    assert tuple(result) == activity_columns(0)
    for j, (name, dtype) in enumerate(zip(result, (np.uint32, np.uint32, np.uint16, np.uint16,
                                                  np.uint8, np.uint8, np.uint8, np.uint8))):
        np.testing.assert_array_equal(result[name], np.array(expected, dtype=np.uint64)[:, j])
        assert result[name].dtype == dtype


def test_all_plane_combinations_and_no_back_projection():
    raw = np.array([sum(0xFFFF << (16*p) for p in range(4) if code & (1 << p))
                    for code in range(16)], dtype=np.uint64)
    assert activity_patterns(raw, 0)["activity_64bit_4bit"].tolist() == list(range(16))
    assert activity_patterns(raw, 0)["activity_64bit_4bit_or"].tolist() == list(range(16))
    for task, count in enumerate([8, 6, 2, 1, 0]):
        assert len(activity_columns(task)) == count


@pytest.mark.parametrize("task", range(5))
def test_identity_filters_equal_projection(task):
    dtype = (np.uint64, np.uint32, np.uint16, np.uint8, np.uint8)[task]
    width = WIDTHS[task]
    rng = np.random.default_rng(42)
    raw = np.array([0, (1 << width)-1, *(int(x) & ((1 << width)-1)
                    for x in rng.bit_generator.random_raw(64))], dtype=dtype)
    result = activity_patterns(raw, task)
    current = raw
    for target in range(task+1, 5):
        current = reconstruction_input_activity(current, target)
        full = np.array((1 << WIDTHS[target])-1, dtype=current.dtype)
        current = current & full
        np.testing.assert_array_equal(result[f"activity_{width}bit_{WIDTHS[target]}bit"], current)
    assert all(len(v) == 0 for v in activity_patterns(raw[:0], task).values())


def test_each_row_uses_its_own_source_and_rejects_corruption():
    raw = np.array([0x303, 1 << 63], dtype=np.uint64)
    pos = np.array([0x301, 0], dtype=np.uint64)
    channels = np.array([16, 0], dtype=np.uint32)
    frame = pd.DataFrame({"pre_column_activity": raw, "pos_column_activity": pos,
                          "pre_channel_activity": channels,
                          "pos_channel_activity": np.zeros_like(channels),
                          **activity_patterns(raw, 0),
                          **activity_patterns(channels, 1)})
    validate_activity_patterns(frame, 1)
    assert frame["activity_64bit_16bit"].tolist() == [1, 0]
    assert frame["activity_64bit_4bit_or"].tolist() == [1, 8]
    assert frame["activity_32bit_16bit"].tolist() == [0, 0]
    assert frame["activity_32bit_16bit_or"].tolist() == [1, 0]
    frame.loc[0, "activity_32bit_16bit"] = np.uint16(1)
    with pytest.raises(ValueError, match="inconsistent activity projection"):
        validate_activity_patterns(frame, 1)


def test_pre_filter_rows_are_not_post_filter_rows():
    # One fully measured strip in P1 and P2; Task 0 rejects P2 QF.
    raw = np.array([0x03030303], dtype=np.uint64)
    task0_pos = raw & np.uint64(0xFFFFFFFFFFFEFFFF)
    pre1 = reconstruction_input_activity(task0_pos, 1)
    # Task 1 rejects the remaining front endpoint in P1.
    pos1 = pre1 & np.uint32(0xFFFFFFFE)
    pre2 = reconstruction_input_activity(pos1, 2)
    assert activity_patterns(raw, 0)["activity_64bit_4bit"].tolist() == [3]
    assert activity_patterns(pre1, 1)["activity_32bit_4bit"].tolist() == [1]
    assert activity_patterns(pos1, 1)["activity_32bit_4bit"].tolist() == [0]
    assert pre2.tolist() == [0]
    frame = pd.DataFrame({"pre_column_activity": raw, "pos_column_activity": task0_pos,
                          "pre_channel_activity": pre1, "pos_channel_activity": pos1,
                          "pre_strip_activity": pre2, "pos_strip_activity": pre2,
                          **activity_patterns(raw, 0), **activity_patterns(pre1, 1),
                          **activity_patterns(pre2, 2)})
    validate_activity_patterns(frame, 2)
    # A row derived from POS instead of PRE must fail validation.
    for name, pattern in activity_patterns(pos1, 1).items():
        frame[name] = pattern
    with pytest.raises(ValueError, match="inconsistent activity projection"):
        validate_activity_patterns(frame, 2)
