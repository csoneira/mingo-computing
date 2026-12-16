"""Scientific tests for the first essential Task 2 slice."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import (
    STRIP_COMPONENTS, STRIP_RELATIONS, strip_magnitudes, apply_strip_offsets, strip_filter_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS,
)


def test_all_strips_mapping_signs_and_inactive_values():
    raw = np.full((16,64), 1e12, dtype=np.float32)
    channels = np.zeros(16, dtype=np.uint32)
    for bit in range(16):
        p,s = divmod(bit,4)
        f,b = 8*p+s, 8*p+s+4
        raw[bit, 2*f:2*f+2] = [100,-120]
        raw[bit, 2*b:2*b+2] = [120,-116]
        channels[bit] = np.uint32((1<<f)|(1<<b))
    pre = reconstruction_input_activity(channels,2)
    frame = pd.DataFrame(raw, columns=MEASUREMENT_COLUMNS)
    original = frame.copy(deep=True)
    values = strip_magnitudes(frame,pre)
    assert values.dtype == np.float32
    assert pre.tolist() == [1<<i for i in range(16)]
    np.testing.assert_array_equal(values[np.arange(16),np.arange(16)],
                                  np.tile([110,10,-118,2],(16,1)))
    assert np.isnan(values[~np.eye(16,dtype=bool)]).all()
    pd.testing.assert_frame_equal(frame,original)


def test_incomplete_channels_and_zero_differences():
    frame = pd.DataFrame(np.full((3,64),100.,dtype=np.float32),columns=MEASUREMENT_COLUMNS)
    channels = np.array([1,16,17],dtype=np.uint32)
    pre = reconstruction_input_activity(channels,2)
    assert pre.tolist() == [0,0,1]
    result = strip_magnitudes(frame,pre)
    assert np.isnan(result[:2]).all()
    np.testing.assert_array_equal(result[2,0],[100,0,100,0])
    assert np.isnan(strip_magnitudes(frame.iloc[:0],pre[:0])).shape == (0,16,4)


def test_offset_signs_and_zero_is_not_missing():
    raw = np.full((2,16,4),np.nan,dtype=np.float32)
    raw[0,0] = [110,10,-118,2]
    raw[1,0] = [0,0,0,0]
    pre = np.array([1,1],dtype=np.uint16)
    args = dict(qf_pedestal=np.full((4,4),80.),qb_pedestal=np.full((4,4),90.),
                tdif_offset=np.full((4,4),2.),tsum_offset=np.full((4,4),3.))
    corrected = apply_strip_offsets(raw,pre,**args)
    np.testing.assert_array_equal(corrected[:,0],[[25,5,-115,0],[-85,-5,3,-2]])
    assert np.isnan(corrected[:,1:]).all()
    assert raw[0,0,0] == 110
    with pytest.raises(ValueError,match="4x4"):
        apply_strip_offsets(raw,pre,**{**args,"tdif_offset":[0]})


def relation_limits():
    return {r:dict(q_sum_sum_left=-5.,q_sum_sum_right=300.,
                  q_sum_dif_threshold=-240.,q_dif_sum_threshold=10.,
                  q_dif_dif_threshold=10.,t_sum_sum_left=-150.,
                  t_sum_sum_right=-100.,t_sum_dif_threshold=3.,
                  t_dif_sum_threshold=1.,t_dif_dif_threshold=1.)
            for r in STRIP_RELATIONS}


def test_final_gate_and_minimum_cover_with_zero_differences():
    values = np.full((4,16,4),np.nan)
    values[0,:3] = [[20,0,-100,0],[20,0,-110,0],[20,0,-110,0]]
    values[1,:2] = [[0,0,-110,0],[20,0,-110,0]]
    values[2,:2] = [[20,0,-110,np.inf],[20,0,-110,0]]
    values[3,15] = [20,0,-110,0]
    pre = np.array([7,3,3,0],dtype=np.uint16)
    old = values.copy()
    conditions = strip_filter_mask(values,pre,gate_limits=None,relation_limits=relation_limits())
    assert conditions.dtype == np.uint16
    assert (pre&conditions).tolist() == [6,2,2,0]
    assert conditions[3] == 0xFFFF
    np.testing.assert_array_equal(values,old)


def test_final_gate_inclusive_and_self_relations():
    values = np.full((2,16,4),np.nan)
    values[:,0] = [[20,0,-100,0],[20,0,-100,2]]
    pre = np.array([1,1],dtype=np.uint16)
    limits = dict(zip(STRIP_COMPONENTS,([20,20],[-1,1],[-100,-100],[-2,2])))
    conditions = strip_filter_mask(values,pre,gate_limits=limits,relation_limits=relation_limits())
    # Both pass the absolute gate; the second fails the stricter self Tdif condition.
    assert (pre&conditions).tolist() == [1,0]
    values[0,0,0] = 19
    assert (pre&strip_filter_mask(values,pre,gate_limits=limits,relation_limits=relation_limits())).tolist() == [0,0]


def test_empty_and_invalid_input():
    frame = pd.DataFrame(columns=MEASUREMENT_COLUMNS,dtype=float)
    pre = np.array([],dtype=np.uint16)
    values = strip_magnitudes(frame,pre)
    assert strip_filter_mask(values,pre,gate_limits=None,relation_limits=relation_limits()).shape == (0,)
    with pytest.raises(ValueError,match="uint16"):
        strip_magnitudes(frame,pre.astype(np.uint32))
    with pytest.raises(ValueError,match="Require same_strip"):
        strip_filter_mask(values,pre,gate_limits=None,relation_limits={})


def test_independent_plane_charge_policy_preserves_other_constraints():
    """Unequal valid avalanche amplitudes must not imply incompatible tracks."""
    values = np.full((5,16,4), np.nan)
    values[0, [0,4]] = [[5,0,-120,0],[45,0,-120,0]]
    values[1, [0,1]] = [[5,0,-120,0],[45,0,-120,0]]
    values[2, [0,4]] = [[5,0,-120,0],[45,0,-100,0]]
    values[3, [0,4]] = [[0,0,-120,0],[45,0,-120,0]]
    values[4, [0,4]] = [[5,20,-120,0],[45,0,-120,0]]
    pre = np.array([17,3,17,17,17], dtype=np.uint16)
    limits = relation_limits()
    for r in limits:
        limits[r]["q_sum_dif_threshold"] = 10.
    limits["any"]["q_sum_sum_right"] = 20.
    original = values.copy()
    legacy = pre & strip_filter_mask(values,pre,gate_limits=None,relation_limits=limits)
    explicit_legacy = pre & strip_filter_mask(values,pre,gate_limits=None,relation_limits=limits,
                                               interplane_charge_compatibility=True)
    candidate = pre & strip_filter_mask(values,pre,gate_limits=None,relation_limits=limits,
                                         interplane_charge_compatibility=False)
    np.testing.assert_array_equal(legacy, explicit_legacy)
    assert int(legacy[0]).bit_count() == 1
    assert candidate[0] == 17
    # Same-plane charge incompatibility and interplane timing incompatibility
    # still reject one strip, even without the interplane charge comparison.
    assert int(candidate[1]).bit_count() == 1
    assert int(candidate[2]).bit_count() == 1
    assert candidate[3] == candidate[4] == 16
    np.testing.assert_array_equal(values, original)
    with pytest.raises(ValueError, match="Boolean"):
        strip_filter_mask(values,pre,gate_limits=None,relation_limits=limits,
                          interplane_charge_compatibility="false")
