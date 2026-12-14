"""DT001: mathematical boundary cases, without writing simulation products."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from STEP_1 import step_1_blank_to_generated as step1
from STEP_6 import step_6_triggered_to_timing as step6
from STEP_7 import step_7_timing_to_uncalibrated as step7
from STEP_9 import step_9_threshold_to_trigger as step9


def test_exact_zero_time_is_calibrated_and_missing_time_remains_nan():
    index = [10, 20, 30, 40]
    frame = pd.DataFrame({
        "T_sum_meas_1_s1": [0., 2., np.nan, 2.],
        "T_diff_1_s1": [0., 2., np.nan, -2.],
        "Y_mea_1_s1": [100., 100., 0., 100.],
        "q_diff_1_s1": [0., 0., 0., 0.],
    }, index=index)
    endpoints = step6.compute_front_back(frame)
    before = endpoints.copy(deep=True)
    offsets = {"tfront_offsets": [[-130] * 4] * 4,
               "tback_offsets": [[-131] * 4] * 4}
    result = step7.apply_calibration(endpoints, offsets)
    np.testing.assert_allclose(result["T_front_1_s1"], [-130., -130., np.nan, -126.])
    np.testing.assert_allclose(result["T_back_1_s1"], [-131., -127., np.nan, -131.])
    pd.testing.assert_frame_equal(endpoints, before)
    assert result.index.equals(endpoints.index)
    assert result.columns.equals(endpoints.columns)
    pd.testing.assert_series_equal(result["Q_front_1_s1"], before["Q_front_1_s1"])
    pd.testing.assert_series_equal(result["Q_back_1_s1"], before["Q_back_1_s1"])


@pytest.mark.parametrize("value", [-1, 16, 257, 3.5, np.inf, np.nan, "bad"])
def test_geometric_trigger_rejects_invalid_four_bit_masks(value):
    with pytest.raises(ValueError, match="integer values from 0 to 15"):
        step9.geometric_trigger_passes(pd.Series([value]), ["12"])


def test_geometric_trigger_accepts_zero_and_full_mask():
    result = step9.geometric_trigger_passes(pd.Series([0, 1, 2, 3, 15]), ["12"])
    assert result.tolist() == [False, False, False, True, True]


@pytest.mark.parametrize("size", [0, -1, 1.5, True])
def test_generation_rejects_invalid_batch_size(size):
    kwargs = dict(n_tracks=5, xlim=10., ylim=10., z_plane=10.,
                  cos_n=2., seed=42, thick_rate_hz=1.,
                  drop_last_second=False, batch_size=size)
    with pytest.raises(ValueError, match="batch_size must be a positive integer"):
        step1.generate_muon_sample(**kwargs)
    with pytest.raises(ValueError, match="batch_size must be a positive integer"):
        list(step1.generate_muon_batches(**kwargs))
