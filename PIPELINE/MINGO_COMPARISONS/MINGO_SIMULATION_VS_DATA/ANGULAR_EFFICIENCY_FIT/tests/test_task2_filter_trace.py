"""Diagnostic regression: isolate false plane rejection without changing the filter."""
import numpy as np
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.trace_task2_filters import (
    variants,counts,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import strip_filter_mask


def settings():
    limits={r:dict(q_sum_sum_left=0.,q_sum_sum_right=100.,q_sum_dif_threshold=10.,
                   q_dif_sum_threshold=10.,q_dif_dif_threshold=10.,
                   t_sum_sum_left=-200.,t_sum_sum_right=-50.,t_sum_dif_threshold=5.,
                   t_dif_sum_threshold=2.,t_dif_dif_threshold=2.)
            for r in ("same_strip","same_plane","any")}
    return limits


def test_charge_pair_counterfactual_and_baseline():
    values=np.full((2,16,4),np.nan)
    values[0,0]=[5,0,-120,0]
    values[0,4]=[45,0,-120,0]
    values[1,0]=[0,0,-120,0]
    values[1,4]=[45,0,-120,0]
    pre=np.full(2,17,dtype=np.uint16)
    relations=settings()
    cond=strip_filter_mask(values,pre,gate_limits=None,relation_limits=relations)
    cases,error=variants(values,pre,cond,None,relations)
    assert error is None
    assert cases["positive_finite"].tolist()==[17,16]
    assert cases["self_only"].tolist()==[17,16]
    assert cases["no_pair_charge"].tolist()==[17,16]
    assert cases["no_pair_qsum_difference"].tolist()==[17,16]
    np.testing.assert_array_equal(cases["no_pair_time"],cases["baseline"])
    assert int(cases["baseline"][0]).bit_count()==1
    assert counts(cases["no_pair_charge"],cases["baseline"],np.array([0]),0)["present"]==1
    bad=cond.copy();bad[0]^=np.uint16(1)
    result,error=variants(values,pre,bad,None,relations)
    assert result is None and error["mismatched_rows"]==1


def test_absolute_gate_and_self_gate_separated():
    values=np.full((2,16,4),np.nan)
    values[:,0]=[[20,0,-120,0],[20,0,-120,3]]
    pre=np.ones(2,dtype=np.uint16)
    limits=settings()
    gate={"qsum":[0,100],"qdif":[-20,20],"tsum":[-200,-50],"tdif":[-4,4]}
    limits["same_strip"]["t_dif_sum_threshold"]=1.
    cond=strip_filter_mask(values,pre,gate_limits=gate,relation_limits=limits)
    result,error=variants(values,pre,cond,gate,limits)
    assert error is None
    assert result["absolute_gate"].tolist()==[1,1]
    assert result["self_only"].tolist()==[1,0]
    assert result["baseline"].tolist()==[1,0]


def test_configuration_path_resolves_to_existing_task2_files():
    from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.trace_task2_filters import CONFIG
    assert (CONFIG / 'config_task_2.yaml').is_file()
    assert (CONFIG / 'config_filter_parameters_task_2.csv').is_file()


def test_interplane_candidate_does_not_remove_within_plane_charge_constraints():
    values=np.full((2,16,4),np.nan)
    values[0,[0,4]]=[[5,0,-120,0],[45,0,-120,0]]
    values[1,[0,1]]=[[5,0,-120,0],[45,0,-120,0]]
    pre=np.array([17,3],dtype=np.uint16)
    limits=settings()
    cond=strip_filter_mask(values,pre,gate_limits=None,relation_limits=limits)
    cases,error=variants(values,pre,cond,None,limits)
    assert error is None
    assert cases["no_interplane_charge"][0]==17
    assert cases["no_interplane_charge"][1]==cases["baseline"][1]
    assert cases["no_within_plane_pair_charge"][0]==cases["baseline"][0]
    assert cases["no_within_plane_pair_charge"][1]==3
    assert cases["no_pair_charge"].tolist()==[17,3]
