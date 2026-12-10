"""Verify the calibration sequence and the immutable working population."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1.COIN_TRIGGER.TASK_2 import script_2_clean_to_cal as flow
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import essential_calibration_steps as steps


def test_fit_support_is_private_and_sequence(monkeypatch):
    raw=np.full((2,16,4),np.nan)
    raw[:,0]=[100,0,-110,0]
    pre=np.array([1,1],dtype=np.uint16)
    ends=np.full((2,16,2,2),np.nan)
    ends[:,0]=[[100,-110],[100,-110]]
    trace=[]
    def pedestal(*a,**k):
        trace.append("pedestal")
        return np.full((4,4),80.),np.full((4,4),80.),{}
    def tdif(ends,support,**kwargs):
        trace.append("tdif")
        assert support.tolist()==[1,0]
        return np.ones((4,4)),{}
    def poly(values,support,*,predictor,**kwargs):
        trace.append(predictor)
        assert support.tolist()==[1,0]
        return {(1,1):np.array([2.])},{}
    def timing(values,support,**kwargs):
        assert support.tolist()==[1,0]
        return values.copy()
    def tsum(pairs,**kwargs):
        trace.append("tsum")
        assert pairs[0,0,1]==-4
        return np.full((4,4),2.),{}
    def slewing(pairs,**kwargs):
        trace.append("slewing")
        assert pairs[0,0,2]==-108
        return {},{"status":"unavailable"}
    monkeypatch.setattr(steps,"estimate_pedestals",pedestal)
    monkeypatch.setattr(steps,"estimate_tdif",tdif)
    monkeypatch.setattr(steps,"estimate_qdif_polynomials",poly)
    monkeypatch.setattr(steps,"timing_pairs",timing)
    monkeypatch.setattr(steps,"estimate_tsum_offsets",tsum)
    monkeypatch.setattr(steps,"estimate_slewing",slewing)
    monkeypatch.setattr(flow,"main_calibration_support",lambda *a,**k: np.array([1,0],dtype=np.uint16))
    def filter_once(values, working_pre, **kwargs):
        trace.append("filter")
        np.testing.assert_array_equal(working_pre, pre)
        np.testing.assert_array_equal(values[:,0], [[20,-4,-108,-1],[20,-4,-108,-1]])
        # Deliberately reject the first event, while leaving its computed values.
        return np.array([0xFFFE,0xFFFF],dtype=np.uint16)
    monkeypatch.setattr(flow,"strip_filter_mask",filter_once)
    config={k:None for k in ("charge_bounds","topology","raw_tsum_bounds","post_pedestal","post_tdif","post_qtdif","post_tsum")}
    config.update(pedestal={},tdif={},qfb={"predictor":"qsum"},qtdif={"predictor":"tdif"},
                  tsum_topology={},tsum={},slewing_topology={},slewing={},outside_domain_mode="clip",
                  gate_limits=None,relation_limits={})
    values,prov,conditions,pos=flow.reconstruct_strips(raw,ends,pre,config,{})
    assert trace==["pedestal","tdif","qsum","tdif","tsum","slewing","filter"]
    np.testing.assert_array_equal(conditions,[0xFFFE,0xFFFF])
    np.testing.assert_array_equal(pos,[0,1])
    np.testing.assert_array_equal(values[:,0],[[20,-4,-108,-1],[20,-4,-108,-1]])
    assert pre.tolist()==[1,1]
    assert raw[0,0,0]==100
    assert np.isnan(values[:,1:]).all()
    assert prov["slewing_fit"]["status"]=="unavailable"


def test_full_numeric_chain_with_known_offsets_and_slewing(tmp_path,monkeypatch):
    """Balanced factorial sample: fit gauge and centered slopes are identifiable."""
    from itertools import product
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import strip_filter_mask

    combinations=list(product(range(4),repeat=4))
    charge_levels=list(product((10.,30.),repeat=4))
    n=len(combinations)*len(charge_levels)
    raw=np.full((n,16,4),np.nan)
    ends=np.full((n,16,2,2),np.nan)
    pre=np.zeros(n,dtype=np.uint16)
    z=np.arange(4)*150.
    truth=np.arange(16)*0.05
    for row,(strips,charges) in enumerate(product(combinations,charge_levels)):
        for p,(s,q) in enumerate(zip(strips,charges)):
            bit=4*p+s
            pre[row]|=np.uint16(1<<bit)
            qdif=0.1*q
            t=-120+z[p]/300-truth[bit]+0.02*(q-20)
            raw[row,bit]=[80+q,qdif,t,0.]
            ends[row,bit]=[[80+q-qdif,t],[80+q+qdif,t]]
    medians={f"P{p}_s{s}_{side}":80. for p in range(1,5) for s in range(1,5) for side in ("F","B")}
    topology={"plane_combination":["1111"],"strip_topology":["1000","0100","0010","0001"]}
    config=dict(charge_bounds=None,topology=topology,raw_tsum_bounds=[-150,-100],
                pedestal={"charge_range":[80,100],"historical_medians":medians},
                tdif={"fit_topology":topology,"relative_threshold":0.1,"absolute_threshold":1},
                qfb={"predictor":"qsum","fit_config":topology,"degree":1,"x_bounds":[0,50],
                     "y_bounds":[-10,10],"residual_abs_max":1},
                qtdif={"predictor":"tdif","fit_config":topology,"degree":1,"x_bounds":[-1,1],
                       "y_bounds":[-10,10],"residual_abs_max":1},
                tsum_topology=topology,
                tsum={"use_high_common_charge_cut":False,"q_cut_quantiles":[0],
                      "min_events_per_pair":2,"min_events_per_q_cut":2,"gaussian_tail_probability":0.},
                slewing_topology=topology,slewing={"degree":1,"use_log_qsum":False},
                outside_domain_mode="clip",post_pedestal=[0,50],post_tdif=[-1,1],
                post_qtdif=[-1,1],post_tsum=[-150,-100])
    bounds={r:dict(q_sum_sum_left=0.,q_sum_sum_right=100.,q_sum_dif_threshold=100.,
                   q_dif_sum_threshold=10.,q_dif_dif_threshold=10.,t_sum_sum_left=-150.,
                   t_sum_sum_right=-100.,t_sum_dif_threshold=3.,t_dif_sum_threshold=1.,
                   t_dif_dif_threshold=1.) for r in ("same_strip","same_plane","any")}
    config.update(gate_limits=None, relation_limits=bounds)
    geometry={"y_mm":np.zeros((4,4)).tolist(),"z_mm":z.tolist(),"tdiff_to_x":100.,"c_mm_ns":300.}
    values,prov,conditions,pos=flow.reconstruct_strips(raw,ends,pre,config,geometry)
    np.testing.assert_allclose(np.array(prov["tsum_offset_ns"]).ravel(),truth,atol=1e-10)
    assert prov["slewing_fit"]["status"]=="fit_succeeded"
    assert len(prov["slewing_model"]["coefficients"])==16
    for coeff in prov["slewing_model"]["coefficients"].values():
        np.testing.assert_allclose(coeff,[0.02],atol=1e-10)
    assert prov["qtdif_coefficients"]=={}  # constant zero predictor has no slope support
    active=np.isfinite(raw[:,:,0])
    np.testing.assert_allclose(values[:,:,1][active],0,atol=1e-9)
    np.testing.assert_allclose(values[:,:,2][active],np.broadcast_to(-120+np.repeat(z/300,4),(n,16))[active],atol=1e-9)
    assert np.isnan(values[~active]).all()
    # Valid zero timing/charge differences are not grounds for rejection.
    np.testing.assert_array_equal(pos,pre)
    np.testing.assert_array_equal(pos,pre&conditions)
    np.testing.assert_array_equal(conditions,strip_filter_mask(values,pre,gate_limits=None,relation_limits=bounds))

    # Round-trip actual fitted parameters through JSON. Reuse must not estimate
    # or construct a private calibration population, and must be bit-exact.
    import json
    path=tmp_path/"calibration.json"
    path.write_text(json.dumps({"station":"1","configuration":"test","geometry":geometry,
                                "outside_domain_mode":"clip","calibration":prov},allow_nan=False))
    reused=flow.load_calibration(path,"1",geometry,"test",config)
    def fail(*a,**k):
        raise AssertionError("reuse invoked a calibration estimator")
    for name in ("estimate_pedestals","estimate_tdif","estimate_qdif_polynomials",
                 "estimate_tsum_offsets","estimate_slewing","timing_pairs"):
        monkeypatch.setattr(steps,name,fail)
    monkeypatch.setattr(flow,"main_calibration_support",fail)
    v,c,p=flow.apply_saved_calibration(raw,pre,config,reused)
    np.testing.assert_array_equal(v,values)
    np.testing.assert_array_equal(c,conditions)
    np.testing.assert_array_equal(p,pos)
