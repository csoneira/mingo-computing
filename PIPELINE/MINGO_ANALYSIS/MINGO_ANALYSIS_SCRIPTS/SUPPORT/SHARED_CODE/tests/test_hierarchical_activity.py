"""The triangular activity matrix uses only OR; validity is local."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    project_activity, strip_activity, plane_topology,
    validate_activity_transition, reconstructible_strip_activity,
)


def test_all_measurement_bits_project_to_physical_channel_strip_plane():
    raw = np.left_shift(np.uint64(1), np.arange(64, dtype=np.uint64))
    channel = np.arange(64) // 2
    strip = (channel // 8) * 4 + channel % 4
    plane = channel // 8
    for target, bits, dtype in ((1, channel, np.uint32),
                                (2, strip, np.uint16), (3, plane, np.uint8)):
        expected = np.left_shift(dtype(1), bits.astype(dtype))
        np.testing.assert_array_equal(project_activity(raw, 0, target), expected)
    np.testing.assert_array_equal(project_activity(raw, 0, 4), np.ones(64, dtype=np.uint8))


def test_example_and_empty_full_projection():
    # Physical-order string 1001 0110 0000 0010.
    strips = np.array([0, int("1001011000000010"[::-1], 2), 0xffff], dtype=np.uint16)
    planes = project_activity(strips, 2, 3)
    assert planes.tolist() == [0, 11, 15]
    assert plane_topology(planes, 1).tolist() == [0, 124, 1234]
    assert project_activity(strips, 2, 4).tolist() == [0, 1, 1]
    raw = np.array([0, np.iinfo(np.uint64).max], dtype=np.uint64)
    assert project_activity(raw, 0, 1).tolist() == [0, 0xffffffff]
    assert project_activity(raw, 0, 2).tolist() == [0, 0xffff]


def test_projection_composition_and_monotonicity():
    rng = np.random.default_rng(42)
    raw = rng.integers(0, np.iinfo(np.uint64).max, size=256, dtype=np.uint64)
    for intermediate in range(5):
        for target in range(intermediate, 5):
            direct = project_activity(raw, 0, target)
            upstream = project_activity(raw, 0, intermediate)
            np.testing.assert_array_equal(project_activity(upstream, intermediate, target), direct)
            reduced = upstream & np.array(0x55, dtype=upstream.dtype)
            after = project_activity(reduced, intermediate, target)
            np.testing.assert_array_equal(after & direct, after)


def test_task2_partial_strips_visible_but_not_accepted():
    channels = np.array([1, 16, 17, 0, 0x80000000], dtype=np.uint32)
    pre = project_activity(channels, 1, 2)
    paired = strip_activity(channels)
    assert pre.tolist() == [1, 1, 1, 0, 32768]
    assert paired.tolist() == [0, 0, 1, 0, 0]
    frame = pd.DataFrame({"pos_channel_activity": channels, "pre_strip_activity": pre,
                          "passes_task_2": ~pre | paired, "pos_strip_activity": paired})
    validate_activity_transition(frame, 2)
    np.testing.assert_array_equal(reconstructible_strip_activity(frame), paired)
    bad = frame.copy()
    bad["pre_strip_activity"] = paired
    with pytest.raises(ValueError, match="pre-activity"):
        validate_activity_transition(bad, 2)
    bad = frame.copy()
    bad["pos_strip_activity"] = pre
    bad["passes_task_2"] = np.full(len(frame), 0xffff, dtype=np.uint16)
    with pytest.raises(ValueError, match="both accepted endpoints"):
        validate_activity_transition(bad, 2)


@pytest.mark.parametrize("mask,source,target", [
    (np.array([16], dtype=np.uint8), 3, 4),
    (np.array([2], dtype=np.uint8), 4, 4),
    (np.array([1], dtype=np.int64), 1, 2),
    (np.array([1], dtype=np.uint8), 3, 2),
])
def test_projection_rejects_invalid_contract(mask, source, target):
    with pytest.raises(ValueError):
        project_activity(mask, source, target)
