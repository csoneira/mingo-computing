"""Temporary calibration support and production estimator tests."""
import numpy as np
import pandas as pd
import pytest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_calibration import (
    endpoints,charge_selection,topology_rows,main_calibration_support,
    restrict_calibration_support,estimate_pedestals,estimate_tdif,
    estimate_qdif_polynomials,apply_qdif_polynomials,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import strip_magnitudes
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS


def acquisition(n,pre):
    frame = pd.DataFrame(np.tile([100.,-110.],(n,32)),columns=MEASUREMENT_COLUMNS)
    return frame,strip_magnitudes(frame,pre),endpoints(frame,pre)


def test_sequential_complete_strip_selection():
    pre = np.array([0x1113,0x1113,0x1113,0],dtype=np.uint16)
    frame,raw,ends = acquisition(4,pre)
    # P1s1 loses one endpoint; no half-strip contribution to plane/detector sums.
    ends[0,0,0,0] = 60
    ends[1,0,:,0] = 160
    bounds = {"channel":[65,200],"strip":[70,150],"plane":[65,500],"detector":[150,1000]}
    np.testing.assert_array_equal(charge_selection(ends,pre,bounds),[0x1112,0x1112,0x1113,0])
    assert pre.tolist()==[0x1113,0x1113,0x1113,0]
    assert np.isnan(ends[3]).all()


def test_topology_exact_and_physical_order():
    pre = np.array([0x1111,0x1112,0x1101,0x1011,0x1113,0],dtype=np.uint16)
    assert topology_rows(pre,["1111"],["1000","0100"]).tolist()==[True,True,False,False,False,False]
    assert topology_rows(pre,["1011"],["1000"]).tolist()==[False,False,True,False,False,False]
    with pytest.raises(ValueError):
        topology_rows(pre,[112],["1000"])


def test_private_row_and_postfilter_support():
    pre = np.array([0x1111,0x1111,1,0],dtype=np.uint16)
    frame,raw,ends = acquisition(4,pre)
    raw[1,0,2] = -70
    selected = main_calibration_support(raw,ends,pre,charge_bounds=None,
        topology={"plane_combination":["1111"],"strip_topology":["1000"]},raw_tsum_bounds=[-120,-100])
    assert selected.tolist()==[0x1111,0,0,0]
    raw[0,0,3] = 1.6
    assert restrict_calibration_support(raw,selected,"tdif",[-1.5,1.5]).tolist()==[0x1110,0,0,0]
    assert pre.tolist()==[0x1111,0x1111,1,0]


def test_pedestal_same_kind_fallback_and_no_fabricated_offsets():
    pre=np.array([7],dtype=np.uint16)
    _,_,ends=acquisition(1,pre)
    medians={f"P{p}_s{s}_{end}":float(80+p+s) for p in range(1,5) for s in range(1,5) for end in ("F","B")}
    front,back,provenance=estimate_pedestals(ends,pre,charge_range=[80,100],historical_medians=medians)
    assert front[0,0]==82 and back[3,3]==88
    assert all("historical" in x["source"] for x in provenance.values())
    with pytest.raises(RuntimeError,match="No successful"):
        estimate_pedestals(ends,pre,charge_range=[80,100],historical_medians={})


def test_pedestal_direct_fit_and_current_median():
    pre=np.full(60,7,dtype=np.uint16)
    _,_,ends=acquisition(60,pre)
    ends[:,0,:,0]=np.linspace(85,95,60)[:,None]
    front,back,provenance=estimate_pedestals(ends,pre,charge_range=[80,100],historical_medians={})
    assert front[0,0]==pytest.approx(90,abs=0.1)
    assert back[3,3]==pytest.approx(90,abs=0.1)
    assert provenance["P1_s1_F"]["fit_n"]==60
    assert "current acquisition" in provenance["P4_s4_B"]["source"]


def test_tdif_fit_offsets_and_missing_support():
    pre=np.full(40,0xFFFF,dtype=np.uint16)
    _,_,ends=acquisition(40,pre)
    ends[:,: ,1,1] = -106
    config=dict(fit_topology={"plane_combination":["1111"],"strip_topology":["1111"]},
                relative_threshold=0.1,absolute_threshold=1.)
    offsets,prov=estimate_tdif(ends,pre,**config)
    np.testing.assert_array_equal(offsets,np.full((4,4),2.))
    assert prov["P4_s4"]["fit_n"]==40
    with pytest.raises(ValueError,match="unavailable offsets"):
        estimate_tdif(ends,np.zeros_like(pre),**config)


def test_polynomial_fit_and_apply_preserves_support():
    pre=np.full(30,1,dtype=np.uint16)
    _,values,_=acquisition(30,pre)
    x=np.linspace(0,10,30)
    values[:,0,0]=x
    values[:,0,1]=1+0.2*x
    coeff,provenance=estimate_qdif_polynomials(values,pre,predictor="qsum",
        fit_config={"plane_combination":["1000"],"strip_topology":["1000"]},degree=1,
        x_bounds=[-1,11],y_bounds=[-1,5],residual_abs_max=1)
    assert set(coeff)=={(1,1)}
    assert provenance["P4_s4"]["status"]=="unavailable_no_correction"
    corrected=apply_qdif_polynomials(values,pre,coeff,predictor="qsum")
    np.testing.assert_allclose(corrected[:,0,1],0,atol=1e-10)
    assert np.isnan(corrected[:,1:]).all()
    np.testing.assert_array_equal(values[:,0,1],1+0.2*x)


def test_all_physical_plane_patterns_and_legacy_label_rejection():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        four_bit_pattern_code,four_bit_pattern_label,plane_topology,
    )
    for code in range(16):
        label=four_bit_pattern_label(code)
        assert len(label)==4 and four_bit_pattern_code(label)==code
        expected=sum((c=="1")<<i for i,c in enumerate(label))
        assert expected==code
        strip_mask=sum(1<<(4*i) for i in range(4) if code&(1<<i))
        pre=np.array([strip_mask],dtype=np.uint16)
        assert topology_rows(pre,[label],["1000"]).tolist()==[True]
    assert four_bit_pattern_label(3)=="1100"
    assert plane_topology(np.array([3],dtype=np.uint8),1).tolist()==[12]
    for invalid in (12,1234,"12","1234","110","11000",None,True):
        with pytest.raises(ValueError,match="four-bit pattern"):
            four_bit_pattern_code(invalid)
