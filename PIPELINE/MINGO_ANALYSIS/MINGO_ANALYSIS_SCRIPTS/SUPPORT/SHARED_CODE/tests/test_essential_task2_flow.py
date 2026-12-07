"""Verify the calibration sequence and the immutable working population."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import essential_task2_flow as flow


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
    monkeypatch.setattr(flow,"estimate_pedestals",pedestal)
    monkeypatch.setattr(flow,"estimate_tdif",tdif)
    monkeypatch.setattr(flow,"estimate_qdif_polynomials",poly)
    monkeypatch.setattr(flow,"timing_pairs",timing)
    monkeypatch.setattr(flow,"estimate_tsum_offsets",tsum)
    monkeypatch.setattr(flow,"estimate_slewing",slewing)
    monkeypatch.setattr(flow,"main_calibration_support",lambda *a,**k: np.array([1,0],dtype=np.uint16))
    config={k:None for k in ("charge_bounds","topology","raw_tsum_bounds","post_pedestal","post_tdif","post_qtdif","post_tsum")}
    config.update(pedestal={},tdif={},qfb={"predictor":"qsum"},qtdif={"predictor":"tdif"},
                  tsum_topology={},tsum={},slewing_topology={},slewing={},outside_domain_mode="clip")
    values,prov=flow.calibrate_strips(raw,ends,pre,config,{})
    assert trace==["pedestal","tdif","qsum","tdif","tsum","slewing"]
    np.testing.assert_array_equal(values[:,0],[[20,-4,-108,-1],[20,-4,-108,-1]])
    assert pre.tolist()==[1,1]
    assert raw[0,0,0]==100
    assert np.isnan(values[:,1:]).all()
    assert prov["slewing_fit"]["status"]=="unavailable"
