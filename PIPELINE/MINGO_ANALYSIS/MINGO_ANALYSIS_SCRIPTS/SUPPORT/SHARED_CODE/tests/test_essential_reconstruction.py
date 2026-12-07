"""Scientific tests for the essential Task 0 and mixed-granularity rules."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    measurement_filter_mask, reconstruction_input_activity, validate_task0,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS, measurement_activity, project_activity,
)


def test_all_64_raw_bits_and_range_bounds():
    values = np.eye(64, dtype=float) * 1000
    values[0, 0] = -1000
    data = pd.DataFrame(values, columns=MEASUREMENT_COLUMNS)
    bounds = {"q": [-1000, 1000], "t": [-1000, 1000]}
    pre = measurement_activity(data)
    expected = np.left_shift(np.uint64(1), np.arange(64, dtype=np.uint64))
    np.testing.assert_array_equal(pre, expected)
    passed = measurement_filter_mask(data, bounds)
    np.testing.assert_array_equal(pre & passed, expected)
    data["pre_column_activity"], data["passes_task_0"], data["pos_column_activity"] = pre, passed, pre & passed
    validate_task0(data, bounds)


def test_independent_filters_and_missing_measurements():
    data = pd.DataFrame(np.zeros((1, 64)), columns=MEASUREMENT_COLUMNS)
    data.iloc[0, :8] = [1001, -999, -1001, 100, np.nan, np.inf, 0, -1000]
    bounds = {"q": [-1000, 1000], "t": [-1000, 0]}
    pre = measurement_activity(data)
    passed = measurement_filter_mask(data, bounds)
    assert int(pre[0]) == 0b10001111
    assert int((pre & passed)[0]) == 0b10000010
    assert int(passed[0]) & (1 << 6)  # zero passes range, never establishes presence
    data["pre_column_activity"], data["passes_task_0"], data["pos_column_activity"] = pre, passed, pre & passed
    validate_task0(data, bounds)
    data["pos_column_activity"] = pre
    with pytest.raises(ValueError, match="pre AND filter"):
        validate_task0(data, bounds)


def test_reconstruction_is_not_occupancy():
    raw = np.array([0, 1, 2, 3, 0x303], dtype=np.uint64)
    channels = reconstruction_input_activity(raw, 1)
    assert channels.tolist() == [0, 0, 0, 1, 17]
    assert project_activity(raw, 0, 1).tolist() == [0, 1, 1, 1, 17]
    strips = reconstruction_input_activity(channels, 2)
    assert strips.tolist() == [0, 0, 0, 0, 1]
    planes = reconstruction_input_activity(strips, 3)
    assert planes.tolist() == [0, 0, 0, 0, 1]
    assert reconstruction_input_activity(planes, 4).tolist() == [0, 0, 0, 0, 1]


def test_empty_and_high_bit():
    data = pd.DataFrame(columns=MEASUREMENT_COLUMNS, dtype=float)
    bounds = {"q": [-1000, 1000], "t": [-1000, 1000]}
    assert measurement_filter_mask(data, bounds).dtype == np.uint64
    raw = np.array([0xC000000000000000], dtype=np.uint64)
    assert reconstruction_input_activity(raw, 1).tolist() == [1 << 31]


@pytest.mark.parametrize("bounds", [
    {"q": [0, 1]}, {"q": [1, 0], "t": [0, 1]},
    {"q": [0, float("inf")], "t": [0, 1]},
])
def test_bad_configuration_fails(bounds):
    data = pd.DataFrame(np.zeros((1, 64)), columns=MEASUREMENT_COLUMNS)
    with pytest.raises(ValueError):
        measurement_filter_mask(data, bounds)
