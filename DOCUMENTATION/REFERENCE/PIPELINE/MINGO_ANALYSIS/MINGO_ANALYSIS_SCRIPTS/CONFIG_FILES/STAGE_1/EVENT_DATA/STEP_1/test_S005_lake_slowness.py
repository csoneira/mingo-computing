import numpy as np
import pandas as pd
import pytest
from S005_lake_slowness import describe, summarize, standardize, REF, C


def test_signed_statistics_and_tail_decomposition():
    values=np.arange(-10.,30.)
    d=describe(values)
    assert d["n"]==40
    assert d["negative_fraction"]==.25
    assert sum(d["bias_contributions_lower5_central90_upper5"])==pytest.approx(d["mean_minus_reference"])
    assert d["median"]==9.5


def test_multiplicity_and_pair_diagnostics():
    z=np.array([0.,90.,190.,420.])
    masks=[3,7,15,12]
    frame=pd.DataFrame({"track_fit_accepted":[True,True,True,False],
        "pos_plane_activity":np.array(masks,dtype=np.uint8),"theta":[.1,.2,.3,.4]})
    for k in ("s","det_s","tim_s"):
        frame[k]=np.array([REF-1,REF,REF+1,100.])/1000
    for p in range(4):
        for k in ("xpos","ypos","tsum"):
            frame[f"p{p+1}_{k}"]=[(z[p]/C if k=="tsum" else 0.) if m&(1<<p) else np.nan for m in masks]
    result=summarize(frame,{"z_mm":z.tolist(),"c_mm_ns":C})
    assert result["accepted"]==3
    assert result["methods"]["s"]["multiplicity"]["2"]["mean_minus_reference"]==pytest.approx(-1)
    assert result["methods"]["s"]["multiplicity"]["4"]["mean_minus_reference"]==pytest.approx(1)
    assert result["chord_timing_residual_ps"]["14"]["all"]["mean"]==pytest.approx(0,abs=1e-10)
    assert result["chord_timing_residual_ps"]["12"]["all"]["n"]==3


def test_common_cell_weights_use_real_population():
    a={"accepted":100,"plane_angle_cells":{"12:0-10":{"n":60,"mean":4.},"1234:0-10":{"n":40,"mean":3.}}}
    b={"accepted":100,"plane_angle_cells":{"12:0-10":{"n":20,"mean":3.},"1234:0-10":{"n":80,"mean":3.5}}}
    r=standardize(a,b)
    assert r["real_mean"]==pytest.approx(3.6)
    assert r["sim_reweighted_mean"]==pytest.approx(3.2)
    assert r["real_minus_sim"]==pytest.approx(.4)
