import numpy as np
import pytest
from S005_lake_slowness import REF
from S005_lake_histograms import histogram,tail_statistics


def test_histogram_conserves_signed_population_and_explicit_overflow():
    result=histogram([-151.,-150.,-2.,0.,3.3,150.,151.])
    assert result["n"]==7
    assert sum(result["counts"])==5
    assert result["underflow"]==result["overflow"]==1


def test_tail_contributions_and_trim_sensitivity():
    x=np.r_[np.full(98,REF),REF-10,REF+30]
    r=tail_statistics(x)
    assert r["mean_minus_reference"]==pytest.approx(.2)
    assert r["median_minus_reference"]==pytest.approx(0.)
    assert r["trim_sensitivity"]["0.01"]["mean"]==pytest.approx(REF)
    d=r["symmetric_distance_diagnostics"]["5.0"]
    assert d["low_n"]==d["high_n"]==1
    assert d["low_contribution_to_mean_bias"]==pytest.approx(-.1)
    assert d["high_contribution_to_mean_bias"]==pytest.approx(.3)
    assert d["inside_contribution_to_mean_bias"]==pytest.approx(0.)


def test_p12_partition_and_timing_diagnostic():
    import pandas as pd
    from S005_lake_histograms import summarize_lake
    from S005_lake_slowness import C
    z=[0.,90.,190.,420.]
    masks=[3,7,15,6]
    frame=pd.DataFrame({"track_fit_accepted":[True]*4,
        "pos_plane_activity":np.array(masks,dtype=np.uint8),
        "theta":[.1,.2,.3,.4],"event_charge":[20.]*4})
    for k in ("s","det_s","tim_s"):
        frame[k]=np.array([REF+1,REF,REF,REF-1])/1000
    for p in range(4):
        for k in ("xpos","ypos","tsum"):
            frame[f"p{p+1}_{k}"]=[(z[p]/C if k=="tsum" else 0.) if m&(1<<p) else np.nan for m in masks]
    out=summarize_lake(frame,{"z_mm":z,"c_mm_ns":C})
    assert out["P12"]["histogram"]["n"]==1
    assert out["all_except_P12"]["histogram"]["n"]==3
    assert out["all"]["histogram"]["n"]==4
    np.testing.assert_array_equal(np.array(out["P12"]["histogram"]["counts"])+out["all_except_P12"]["histogram"]["counts"],out["all"]["histogram"]["counts"])
    for m in ("12","123","1234"):
        assert out["p12_chord_residual_ps_by_topology_angle"][m]["all"]["mean"]==pytest.approx(0.,abs=1e-10)
    assert out["p12_chord_residual_ps_by_topology_angle"]["124"]["all"]["n"]==0
