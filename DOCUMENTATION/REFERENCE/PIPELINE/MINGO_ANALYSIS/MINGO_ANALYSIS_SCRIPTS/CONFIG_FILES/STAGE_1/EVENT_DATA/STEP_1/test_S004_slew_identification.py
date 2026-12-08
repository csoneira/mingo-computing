"""Synthetic slope and true-charge-coordinate checks for S-004."""
import numpy as np
import pytest
from S004_slew_identification import pair_design,fit_slopes,physical_charge_report,LABELS


def test_joint_pair_fit_recovers_slope_with_unknown_relative_constants():
    rng=np.random.default_rng(42)
    a=np.repeat(np.arange(16),100)
    b=(a+rng.integers(1,16,size=len(a)))%16
    q1=rng.uniform(1,50,size=len(a));q2=rng.uniform(1,50,size=len(a))
    x1,x2=np.log1p(q1),np.log1p(q2)
    design,incidence=pair_design(a,b,x1,x2)
    rhs=-.5*design.sum(axis=1)+incidence@np.linspace(-.4,.4,15)
    result=fit_slopes(design,incidence,rhs,joint=True)
    assert result["rank"]==31
    assert result["slope_error_ns"]["max_abs"]<1e-12
    assert result["residual_ns"]["max_abs"]<1e-12


def test_true_charge_reference_accounts_for_pedestal_displacement():
    zeros=np.zeros((4,4)).tolist()
    e=np.linspace(.1,2.,16)
    cal={"qf_pedestal":e.reshape(4,4).tolist(),"qb_pedestal":e.reshape(4,4).tolist(),
        "tdif_offset_ns":zeros,"tsum_offset_ns":zeros,
        "tsum_fit":{"gauge":"P1s1=0","connected_components":1},
        "slewing_model":{"degree":1,"charge_coordinate":"signed_log1p(Q_sum)",
            "coefficients":{k:[-.5] for k in LABELS},
            "domains":{k:{"min":-2.,"max":5.} for k in LABELS},
            "basis_means":{k:{"1":np.log(13.)} for k in LABELS}}}
    ph={"STEP_7":{"tfront_offsets":zeros,"tback_offsets":zeros},
        "STEP_8":{"qfront_offsets":zeros,"qback_offsets":zeros,
            "slewing":{"model":"strip_common_log1p_tot_v1","slope_ns":-.5,"pivot_tot_ns":12.,
                       "min_tot_ns":0.,"max_tot_ns":54.51674041353878}}}
    out=physical_charge_report(cal,ph,"clip")
    np.testing.assert_allclose(out["mean_endpoint_pedestal_error_ns"],e.reshape(4,4))
    np.testing.assert_allclose(out["curve"]["5.0"]["fitted_relative_ns"],-.5*np.log((6-e)/(13-e)))
    assert out["curve"]["12.0"]["error_ns"]["max_abs"]==0.
    assert out["effective_offsets_at_true_charge"]["all_32_channel_errors"]["rms_ns"]>0


def test_exact_serialization_can_exceed_original_guard_without_physics_error():
    from S004_slew_identification import serialize_float32,verify_serialized_response
    q=1.942158616714499
    t=-133.3862509969509
    injected={"slope_ns":-.5,"pivot_tot_ns":12.,"min_tot_ns":0.,"max_tot_ns":54.51674041353878}
    off=np.full((16,2),90.)
    a=np.empty((1,16,2,2))
    a[:,:,:,0]=q+90.
    a[:,:,:,1]=t
    b=a.copy()
    b[:,:,:,1]+=-.5*np.log((1+q)/13)
    selected=np.ones((1,16),dtype=bool)
    ep0,ep1=serialize_float32(a),serialize_float32(b)
    _,_,_,_,report=verify_serialized_response(ep0,ep1,a,b,off,selected,injected)
    assert report["original_guard_exceedances"]==16
    assert report["pre_serialization_endpoint_error_ns"]["max_abs"]<1e-12
    assert report["exact_float32_serialized_endpoint_match"]
    ep1[0,0,0,1]+=.001
    with pytest.raises(AssertionError):
        verify_serialized_response(ep0,ep1,a,b,off,selected,injected)
