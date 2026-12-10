"""Timing geometry, identifiability and independent slewing application."""
import numpy as np
import pandas as pd
import pytest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_timing import (
    LABELS,PAIR_COLUMNS,timing_pairs,estimate_tsum_offsets,estimate_slewing,apply_slewing,
)


def test_pair_geometry_keeps_valid_zero_tdif():
    v=np.full((2,16,4),np.nan)
    v[:,0]=[20,0,-110,0]
    v[:,5]=[30,0,-109,0]
    pre=np.array([0x21,1],dtype=np.uint16)
    pairs=timing_pairs(v,pre,fit_topology={"plane_combination":["1100"],"strip_topology":["1000","0100"]},
                       y_mm=np.tile([0,30,60,90],(4,1)),z_mm=[0,150,300,450],tdiff_to_x=100,c_mm_ns=300)
    assert len(pairs)==1
    assert pairs.iloc[0]["label1"]=="P1s1" and pairs.iloc[0]["label2"]=="P2s2"
    assert pairs.iloc[0]["delta_t_corrected"]==pytest.approx(1-np.hypot(30,150)/300)


def test_tsum_connected_solution_and_disconnected_rejection():
    expected=np.arange(16)*0.1
    pairs=pd.DataFrame([(LABELS[a],LABELS[b],20.,30.,expected[a]-expected[b])
                        for a in range(16) for b in range(a+1,16) if a//4!=b//4
                        for _ in range(4)],columns=PAIR_COLUMNS)
    cfg=dict(use_high_common_charge_cut=False,q_cut_quantiles=[0.],
             min_events_per_pair=2,min_events_per_q_cut=2,gaussian_tail_probability=0.)
    offsets,prov=estimate_tsum_offsets(pairs,**cfg)
    np.testing.assert_allclose(offsets.ravel(),expected,atol=1e-12)
    assert prov["connected_components"]==1 and prov["gauge"]=="P1s1=0"
    with pytest.raises(ValueError,match="disconnected"):
        estimate_tsum_offsets(pairs.iloc[:4],**cfg)


def test_centered_slewing_fit_and_strip_local_application():
    q1=np.tile([1.,2.,3.],3)
    q2=np.repeat([10.,20.,30.],3)
    residual=-0.3*(q2-q2.mean())-0.2*(q1-q1.mean())
    pairs=pd.DataFrame({"label1":"P1s1","label2":"P2s1","Q_sum_1":q1,"Q_sum_2":q2,
                        "delta_t_corrected":residual})
    model,prov=estimate_slewing(pairs,degree=1,use_log_qsum=False)
    assert prov["status"]=="fit_succeeded"
    np.testing.assert_allclose(model["coefficients"]["P1s1"],[0.2],atol=1e-12)
    np.testing.assert_allclose(model["coefficients"]["P2s1"],[-0.3],atol=1e-12)
    v=np.full((3,16,4),np.nan,dtype=np.float32)
    v[:,0]=[[3,0,-110,0],[4,0,-110,0],[3,0,0,0]]
    pre=np.ones(3,dtype=np.uint16)
    corrected=apply_slewing(v,pre,model,outside_domain_mode="clip")
    np.testing.assert_allclose(corrected[:,0,2],[-110.2,-110.2,-0.2],atol=1e-5)
    skipped=apply_slewing(v,pre,model,outside_domain_mode="skip")
    assert skipped[1,0,2]==-110
    assert np.isnan(corrected[:,1:]).all()
    assert v[0,0,2]==-110 and corrected.dtype==v.dtype


def test_slewing_rank_deficiency_is_not_a_measured_zero_model():
    pairs=pd.DataFrame({"label1":"P1s1","label2":"P2s1","Q_sum_1":[1.,2.,3.],
                        "Q_sum_2":[1.,2.,3.],"delta_t_corrected":[0.,1.,2.]})
    model,prov=estimate_slewing(pairs,degree=1,use_log_qsum=False)
    assert not model
    assert prov["status"]=="rank_deficient_or_nonfinite"
