"""Exact selection and physical activity boundary regression."""
import numpy as np
import pytest
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.fit_angular_efficiency import (
    probe_selection, probe_sample, trigger_sets,
)
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.trace_probe_losses import (
    plane_support_trace, trace_rows,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity


def test_probe_indices_are_original_rows_and_target_blind():
    z = np.array([0.,65.,130.,195.])
    x = np.tile(.2*z, (4,1))
    y = np.tile(.1*z, (4,1))
    active = np.ones((4,4), dtype=bool)
    active[0,0] = False
    active[1,1] = False
    x[1,1] = np.nan
    x[2,1] = 10000.
    x[3,[0,2,3]] = 1000.
    combos = trigger_sets(["13"])
    theta, rows = probe_selection(x,y,active,z,1,combos)
    np.testing.assert_array_equal(rows, [1,2])
    sample_theta, hit = probe_sample(x,y,active,z,1,combos)
    np.testing.assert_array_equal(theta, sample_theta)
    np.testing.assert_array_equal(hit, [False,True])


def test_trace_distinguishes_missing_measurement_pair_endpoint_and_plane():
    # Physical bit order: Q/T bits 0/1, corresponding back Q/T 8/9.
    pre = np.array([0,1,3,3|(3<<8),3|(3<<8)], dtype=np.uint64)
    patterns = [(pre, np.full(5, np.iinfo(np.uint64).max,dtype=np.uint64), pre.copy())]
    for task in (1,2,3):
        pre = reconstruction_input_activity(patterns[-1][2],task)
        cond = np.full(5,np.iinfo(pre.dtype).max,dtype=pre.dtype)
        if task == 3:
            cond[:] = 15
            cond[3] = 14
        patterns.append((pre,cond,pre&cond))
    support = plane_support_trace(patterns)
    result = trace_rows(support,np.arange(5),0)
    assert [row["present"] for row in result] == [4,4,3,3,2,2,2,1]
    assert [row["lost_here"] for row in result] == [1,0,1,0,1,0,0,1]
    # Even a locally valid mask cannot invent a predecessor measurement.
    pre,cond,pos = patterns[3]
    bad = pre.copy(); bad[0] = 1
    patterns[3] = (bad,cond,bad&cond)
    with pytest.raises(ValueError,match="predecessor"):
        plane_support_trace(patterns)
