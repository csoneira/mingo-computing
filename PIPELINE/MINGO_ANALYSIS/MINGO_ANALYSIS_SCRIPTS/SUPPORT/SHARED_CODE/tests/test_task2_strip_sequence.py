"""The strip-level reconstruction sequence preserves candidate and accepted activity."""
import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    finalize_component_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_strip_filtering import (
    TASK2_STRIP_KEYS, evaluate_local_strip_conditions, publish_accepted_strip_observables,
)


def test_local_conditions_and_accepted_copies_follow_authoritative_masks():
    frame = pd.DataFrame({
        f"p{p}_s{s}_{v}_cal": np.array([1., 1., 1.], dtype=np.float32)
        for p, s in TASK2_STRIP_KEYS for v in ("qsum", "qdif", "tsum", "tdif")
    }, index=[17, 9, 21])
    frame["p1_s1_qsum_cal"] = np.array([2., -1., 2.], dtype=np.float32)
    frame["p1_s2_tsum_cal"] = np.array([20., 1., 1.], dtype=np.float32)
    frame["p1_s1_tdif_cal"] = np.array([0., 1., np.nan], dtype=np.float32)
    frame["pre_strip_activity"] = np.array([3, 1, 1], dtype=np.uint16)
    original = frame.copy(deep=True)
    config = {"enabled": True, "limits": {
        v: {"min": -5., "max": 5.} for v in ("qsum", "qdif", "tsum", "tdif")
    }}
    pre = frame["pre_strip_activity"].to_numpy()
    passes, summary = evaluate_local_strip_conditions(frame, pre, config)
    np.testing.assert_array_equal(pre & passes, np.array([1, 0, 0], dtype=np.uint16))
    assert summary["strip_blocks_tested"] == 4
    assert summary["strip_blocks_zeroed"] == 2  # one bound failure and one NaN
    pd.testing.assert_frame_equal(frame[original.columns], original, check_exact=True)

    post = finalize_component_activity(frame, 2, passes)
    publish_accepted_strip_observables(frame, post)
    np.testing.assert_array_equal(frame["p1_s1_qsum_task2"], [2., 0., 0.])
    np.testing.assert_array_equal(frame["p1_s1_tdif_task2"], [0., 0., 0.])
    np.testing.assert_array_equal(frame["p1_s2_qsum_task2"], [0., 0., 0.])
    assert frame["p1_s1_qsum_task2"].dtype == np.float32
    pd.testing.assert_frame_equal(frame[original.columns], original, check_exact=True)
