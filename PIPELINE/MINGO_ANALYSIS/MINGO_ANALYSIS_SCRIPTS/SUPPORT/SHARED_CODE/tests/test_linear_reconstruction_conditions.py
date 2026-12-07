"""Local condition construction preserves incoming activity and row alignment."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    component_condition_mask, finalize_component_activity,
)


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
