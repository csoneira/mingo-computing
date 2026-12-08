import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED.sim_fee_slewing import apply_slewing, resolve_slewing, slew_delay

CFG={"model":"strip_common_log1p_tot_v1","slope_ns":-.6,"pivot_tot_ns":10.,"min_tot_ns":0.,"max_tot_ns":50.}


def test_injected_curve_and_invariant_tdif():
    frame=pd.DataFrame({"T_front_1_s1":[-130.,-130.,-130.,np.nan,-130.],
        "T_back_1_s1":[-131.,-131.,-131.,-131.,-131.],
        "Q_front_1_s1":[2.,10.,100.,2.,0.],
        "Q_back_1_s1":[2.,10.,100.,2.,2.]})
    old=frame.copy(deep=True)
    out=apply_slewing(frame,CFG)
    expected=-.6*(np.log1p([2.,10.,50.])-np.log1p(10.))
    np.testing.assert_allclose((out.T_front_1_s1-frame.T_front_1_s1)[:3],expected,atol=1e-13)
    np.testing.assert_allclose(out.T_back_1_s1-frame.T_back_1_s1,[*expected,0.,0.],atol=1e-13)
    np.testing.assert_allclose(out.T_back_1_s1-out.T_front_1_s1,frame.T_back_1_s1-frame.T_front_1_s1,atol=1e-13)
    pd.testing.assert_frame_equal(out.filter(like="Q_"),frame.filter(like="Q_"))
    pd.testing.assert_frame_equal(frame,old)
    pd.testing.assert_frame_equal(apply_slewing(frame,{"model":"none"}),frame)
    pd.testing.assert_frame_equal(apply_slewing(frame,{**CFG,"slope_ns":0.}),frame)


def test_invalid_config():
    for cfg in ({**CFG,"slope_ns":.6},{**CFG,"pivot_tot_ns":60.},{"model":"unknown"}):
        with pytest.raises(ValueError):
            resolve_slewing(cfg)
