"""Algebraic calibration truth checks; no simulated acquisition required."""
import numpy as np
import pytest

from timing_channel_truth import expected_offsets,inferred_channels,compare_offsets,compare_slewing_and_reference_offsets

FRONT=np.array([[-130,-128,-126,-124],[-129,-127,-125,-123],
                [-128,-126,-124,-122],[-127,-125,-123,-121]],dtype=float)
BACK=np.array([[-131,-129,-127,-127],[-128,-128,-127,-126],
               [-129,-127,-126,-125],[-126,-126,-125,-124]],dtype=float)


def test_current_step7_matrices():
    e=expected_offsets(FRONT,BACK)
    np.testing.assert_array_equal(e["tdif_offset_ns"],
        [[-.5,-.5,-.5,-1.5],[.5,-.5,-1,-1.5],[-.5,-.5,-1,-1.5],[.5,-.5,-1,-1.5]])
    np.testing.assert_array_equal(e["tsum_offset_ns"],
        [[0,-2,-4,-5],[-2,-3,-4.5,-6],[-2,-4,-5.5,-7],[-4,-5,-6.5,-8]])
    assert e["reference_tsum_ns"]==-130.5


def test_channel_roundtrip_and_global_gauge():
    rng=np.random.default_rng(20261208)
    f,b=rng.uniform(-140,-110,(2,4,4))
    e=expected_offsets(f,b)
    e2=expected_offsets(f+50,b+50)
    for k in ("tdif_offset_ns","tsum_offset_ns","front_relative_ns","back_relative_ns"):
        np.testing.assert_allclose(e[k],e2[k],rtol=0,atol=1e-13)
    rf,rb=inferred_channels(e["tdif_offset_ns"],e["tsum_offset_ns"])
    np.testing.assert_allclose(rf,f-e["reference_tsum_ns"],rtol=0,atol=1e-13)
    np.testing.assert_allclose(rb,b-e["reference_tsum_ns"],rtol=0,atol=1e-13)


def test_single_channel_perturbation_and_error_sign():
    f,b=FRONT.copy(),BACK.copy()
    f[1,2]+=0.4
    e=expected_offsets(f,b)
    original=expected_offsets(FRONT,BACK)
    assert e["tdif_offset_ns"][1,2]-original["tdif_offset_ns"][1,2]==pytest.approx(-.2)
    assert e["tsum_offset_ns"][1,2]-original["tsum_offset_ns"][1,2]==pytest.approx(-.2)
    cal={"tdif_offset_ns":e["tdif_offset_ns"],"tsum_offset_ns":e["tsum_offset_ns"],
        "tsum_fit":{"gauge":"P1s1=0","connected_components":1}}
    report=compare_offsets(FRONT,BACK,cal)
    assert report["errors"]["front_relative_ns"]["matrix_ns"][1][2]==pytest.approx(.4)
    assert report["errors"]["back_relative_ns"]["max_abs_ns"]<1e-13


def test_invalid_shape_and_gauge_fail():
    with pytest.raises(ValueError,match="finite"):
        expected_offsets(np.zeros((3,4)),BACK)
    with pytest.raises(ValueError,match="gauge"):
        inferred_channels(np.zeros((4,4)),np.ones((4,4)))


def test_centered_slew_reference_removes_nonphysical_constant_difference():
    expected=expected_offsets(FRONT,BACK)
    labels=[f"P{p}s{s}" for p in range(1,5) for s in range(1,5)]
    means=np.linspace(1.7,3.2,16)
    slope=-.5
    pivot=12.
    centered=slope*(np.log1p(pivot)-means)
    # A perfect calibrated correction at common charge is C_true plus
    # fitted S(pivot), with one common reference shift to keep C(P1s1)=0.
    raw=expected["tsum_offset_ns"]+(centered-centered[0]).reshape(4,4)
    cal={"tdif_offset_ns":expected["tdif_offset_ns"],"tsum_offset_ns":raw,
        "tsum_fit":{"gauge":"P1s1=0","connected_components":1},
        "slewing_fit":{"status":"fit_succeeded"},
        "slewing_model":{"degree":1,"charge_coordinate":"signed_log1p(Q_sum)",
            "coefficients":{k:[slope] for k in labels},
            "basis_means":{k:{"1":float(m)} for k,m in zip(labels,means)},
            "domains":{k:{"min":0.,"max":np.log1p(54.51674041353878)} for k in labels}}}
    injected={"slewing":{"model":"strip_common_log1p_tot_v1","slope_ns":slope,
        "pivot_tot_ns":pivot,"min_tot_ns":0.,"max_tot_ns":54.51674041353878}}
    result=compare_slewing_and_reference_offsets(FRONT,BACK,cal,injected,"clip")
    assert result["effective_offsets_at_common_charge"]["all_32_channel_errors"]["max_abs_ns"]<1e-13
    assert all(v["applied_relative_error"]["max_abs_ns"]<1e-13 for v in result["curve"])
    assert compare_offsets(FRONT,BACK,cal)["all_32_channel_errors"]["max_abs_ns"]>.1


def test_no_slew_without_fit_is_not_reported_as_measured_zero_slope():
    e=expected_offsets(FRONT,BACK)
    cal={"tdif_offset_ns":e["tdif_offset_ns"],"tsum_offset_ns":e["tsum_offset_ns"],
         "tsum_fit":{"gauge":"P1s1=0","connected_components":1},"slewing_model":{}}
    result=compare_slewing_and_reference_offsets(FRONT,BACK,cal,{"slewing":{"model":"none"}},"clip")
    assert len(result["missing_fit_labels"])==16
    assert not result["fitted_slopes_ns"]
    assert result["effective_offsets_at_common_charge"]["all_32_channel_errors"]["max_abs_ns"]==0.
