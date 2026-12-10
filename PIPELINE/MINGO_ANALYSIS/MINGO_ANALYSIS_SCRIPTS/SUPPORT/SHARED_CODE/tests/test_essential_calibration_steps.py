"""Stage contracts: fit support is not the application mask."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import essential_calibration_steps as steps


def test_pedestal_and_timing_application_preserves_pre():
    pre=np.array([3,0],dtype=np.uint16)
    raw=np.full((2,16,4),np.nan)
    raw[0,:2]=[12.,4.,8.,3.]
    qf=np.full((4,4),2.)
    qb=np.full((4,4),6.)
    values=steps.apply_pedestals(raw,pre,qf,qb)
    np.testing.assert_array_equal(values[0,:2],[[8.,2.,8.,3.],[8.,2.,8.,3.]])
    steps.apply_tdif_offset(values,pre,np.full((4,4),3.))
    steps.apply_tsum_offset(values,pre,np.full((4,4),-2.))
    np.testing.assert_array_equal(values[0,:2],[[8.,2.,6.,0.],[8.,2.,6.,0.]])
    assert np.isnan(values[0,2:]).all() and np.isnan(values[1]).all()
    np.testing.assert_array_equal(raw[0,:2],[[12.,4.,8.,3.],[12.,4.,8.,3.]])


def test_tdif_fit_private_support_application_on_pre(monkeypatch):
    pre=np.array([3],dtype=np.uint16)
    support=np.array([1],dtype=np.uint16)
    values=np.full((1,16,4),np.nan)
    values[0,:2]=[10.,0.,5.,4.]
    endpoints=np.zeros((1,16,2,2))
    def fit(raw,mask,**kwargs):
        assert raw is endpoints
        np.testing.assert_array_equal(mask,support)
        return np.full((4,4),4.),{"fit":"fixture"}
    monkeypatch.setattr(steps,"estimate_tdif",fit)
    result,after,offset,provenance=steps.calibrate_tdif(values,endpoints,pre,support,
                  {"tdif":{},"post_tdif":(-1.,1.)})
    np.testing.assert_array_equal(result[0,:2,3],[0.,0.])
    np.testing.assert_array_equal(after,[1])
    np.testing.assert_array_equal(pre,[3])
    assert provenance=={"fit":"fixture"} and offset.shape==(4,4)


def test_pedestal_estimator_uses_pre_not_private_support(monkeypatch):
    pre=np.array([3],dtype=np.uint16)
    support=np.array([1],dtype=np.uint16)
    raw=np.full((1,16,4),np.nan)
    raw[0,:2]=[10.,0.,5.,4.]
    endpoints=np.zeros((1,16,2,2))
    def fit(ends,mask,**kwargs):
        assert ends is endpoints
        np.testing.assert_array_equal(mask,pre)
        return np.full((4,4),2.),np.full((4,4),4.),{"fit":"fixture"}
    monkeypatch.setattr(steps,"estimate_pedestals",fit)
    result,after,*_=steps.calibrate_pedestals(raw,endpoints,pre,support,
                  {"pedestal":{},"post_pedestal":(1.,9.)})
    np.testing.assert_array_equal(result[0,:2,0],[7.,7.])
    np.testing.assert_array_equal(after,support)
