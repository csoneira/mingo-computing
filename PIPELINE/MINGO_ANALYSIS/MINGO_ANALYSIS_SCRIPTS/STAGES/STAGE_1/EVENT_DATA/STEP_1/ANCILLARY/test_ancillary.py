"""Synthetic isolated fixtures; no production files or execution scripts."""
import copy
import hashlib
import json
import os

import numpy as np
import pandas as pd
import pytest

from .completed import CompletedAcquisition,align,fresh_output,masks
from .compare_calibration import (scalar_comparison,compatible,slewing_comparison,STRIPS,
                                  DIRECT_PEDESTAL,distance_summary,paired_observables)
from . import plot_task_0,plot_task_1,plot_task_2,plot_task_3,plot_task_4
from .plot_task_0 import MEASUREMENT_COLUMNS,STRIPS as STRIP_COLUMNS

A="mi0126317171353"
B="mi0126317172949"


def _root(tmp_path):
    root=tmp_path/"station"
    root.mkdir()
    (root/".essential-step1-v3-station-1").touch()
    (root/"working").mkdir()
    return root


def _write(root,name,task,prefix,frame):
    archive=root/"completed"/name/f"task{task}"/f"{prefix}_{name}.parquet"
    archive.parent.mkdir(parents=True,exist_ok=True)
    frame.to_parquet(archive,index=False)
    directory=root/"lake/PARQUET_LAKE"/f"TASK_{task}"
    if prefix=="fitted_science":
        directory=directory/"SCIENCE"
    directory.mkdir(parents=True,exist_ok=True)
    lake=directory/archive.name
    os.link(archive,lake)
    return lake


def _fixture(root,name=A):
    identity={"event_id":np.array([5,12],dtype=np.int64),
              "datetime":pd.to_datetime(["2026-11-13T17:14:00","2026-11-13T17:14:01"]),
              "acquisition_type":np.array([1,1]),"param_hash":["",""]}
    widths=(64,32,16,4,1)
    types=(np.uint64,np.uint32,np.uint16,np.uint8,np.uint8)
    prefixes=("raw","cleaned","calibrated","listed","fitted")
    paths=[]
    for task,(width,dtype,prefix) in enumerate(zip(widths,types,prefixes)):
        frame=pd.DataFrame(identity)
        for k in ("pre","filter","pos"):
            frame[f"activity_{width}bit_{k}"]=np.array([(1<<width)-1,0],dtype=dtype)
        if task in (0,1):
            frame=frame.assign(**{k:[10.,0.] for k in MEASUREMENT_COLUMNS})
        if task==2:
            frame=frame.assign(**{f"{k}_{v}_cal":[10.,np.nan] for k in STRIP_COLUMNS for v in ("qsum","qdif","tsum","tdif")})
        if task==3:
            frame=frame.assign(**{f"p{p}_{v}":[10.,np.nan] for p in range(1,5) for v in ("xpos","ypos","tsum","qsum")})
        if task==4:
            frame=frame.assign(**{k:[1.,np.nan] for k in ("x0","y0","t0","s","xp","yp","track_chi2")})
            frame["track_ndf"]=[6.,np.nan]
            frame["track_fit_accepted"]=[True,False]
        paths.append(_write(root,name,task,prefix,frame))
        if task==0:
            for extra in ("selftrigger_raw","auxiliary"):
                paths.append(_write(root,name,task,extra,frame.iloc[:0]))
    science=pd.DataFrame({"event_id":identity["event_id"],**{f"tim_{kind}_{axis}_{p}":[.1,np.nan]
        for kind in ("res","ext_res") for axis in ("x","y","t") for p in range(1,5)}})
    paths.append(_write(root,name,4,"fitted_science",science))
    return paths


def _hashes(paths):
    return {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def test_completed_acquisition_product_scopes(tmp_path):
    root=_root(tmp_path)
    _fixture(root)
    expected=(
        {"raw","selftrigger_raw","auxiliary"},
        {"cleaned"},
        {"calibrated"},
        {"listed"},
        {"fitted","fitted_science"},
    )
    for task,products in enumerate(expected):
        assert CompletedAcquisition(root,A,task=task).allowed_products==products
    assert CompletedAcquisition(root,A).allowed_products=={
        "raw","selftrigger_raw","auxiliary","cleaned","calibrated","listed","fitted","fitted_science"
    }


@pytest.mark.parametrize("task,module,products,figure",[
    (0,plot_task_0,{"raw"},"raw_endpoint_charge.png"),
    (1,plot_task_1,{"cleaned"},"channel_q.png"),
    (2,plot_task_2,{"calibrated"},"strip_qsum.png"),
    (3,plot_task_3,{"listed"},"plane_charge_and_hit_maps.png"),
    (4,plot_task_4,{"fitted","fitted_science"},"timtrack_ext_res.png"),
])
def test_read_only_task_plot_smoke(tmp_path,monkeypatch,task,module,products,figure):
    root=_root(tmp_path)
    paths=_fixture(root)
    before=_hashes(paths)
    view=CompletedAcquisition(root,A,task=task)
    out=fresh_output(tmp_path/"figures",root)
    out.mkdir()
    original=pd.read_parquet
    seen=[]
    def scoped_read(path,*args,**kwargs):
        product=next((k for k,v in view.paths.items() if v==path),None)
        assert product in products, f"Unexpected scientific input: {path}"
        seen.append(product)
        return original(path,*args,**kwargs)
    monkeypatch.setattr(pd,"read_parquet",scoped_read)
    module.render(view,out)
    assert set(seen)==products
    assert (out/"activity_before_after.png").stat().st_size>0
    assert (out/figure).stat().st_size>0
    if task==4:
        stats=pd.read_csv(out/"residual_summary.csv")
        assert len(stats)==24 and (stats.n==1).all()
    forbidden=next(p for p in view.paths if p not in products and p not in view.allowed_products)
    with pytest.raises(ValueError,match="outside diagnostic task scope"):
        view.read(forbidden,())
    with pytest.raises(ValueError,match="separate comparison"):
        view.calibration()
    assert _hashes(paths)==before


@pytest.mark.parametrize("product",["selftrigger_raw","auxiliary"])
def test_empty_task0_population(tmp_path,product):
    root=_root(tmp_path)
    _fixture(root)
    view=CompletedAcquisition(root,A,task=0)
    out=tmp_path/"figures"
    out.mkdir()
    plot_task_0.render(view,out,product=product)
    counts=pd.read_csv(out/"activity_counts.csv")
    assert (counts.pre_count==0).all() and (counts.pos_count==0).all()
    assert counts.conditional_retention.isna().all()


@pytest.mark.parametrize("damage",["missing","copied","symlink","guard"])
def test_incomplete_or_nonimmutable_acquisition_rejected(tmp_path,damage):
    root=_root(tmp_path)
    paths=_fixture(root)
    path=paths[-1]
    archive=root/"completed"/A/"task4"/path.name
    if damage=="guard":
        (root/"working/.publishing").mkdir()
    else:
        path.unlink()
        if damage=="copied":
            path.write_bytes(archive.read_bytes())
        if damage=="symlink":
            path.symlink_to(archive)
    with pytest.raises((ValueError,RuntimeError)):
        CompletedAcquisition(root,A)


def test_alignment_and_output_guard(tmp_path):
    root=_root(tmp_path)
    ref=pd.DataFrame({"event_id":[4,8],"param_hash":["a","b"]})
    pd.testing.assert_frame_equal(align(ref,ref.iloc[::-1]),ref)
    with pytest.raises(ValueError,match="population"):
        align(ref,ref.iloc[:1])
    with pytest.raises(ValueError,match="identity"):
        align(ref,ref.assign(param_hash=["x","y"]))
    with pytest.raises(ValueError,match="disjoint"):
        fresh_output(root/"plots",root)


def _record(names,value):
    a=np.full((4,4),value).tolist()
    t=np.full((4,4),value).tolist()
    t[0][0]=0.
    c={key:a for key in ("qf_pedestal","qb_pedestal","tdif_offset_ns")}
    c.update(tsum_offset_ns=t,tsum_fit={"gauge":"P1s1=0","pairs":{}},
             pedestal_fit={f"P{p}_s{s}_{side}":{"source":DIRECT_PEDESTAL,"fit_n":10}
                            for p in range(1,5) for s in range(1,5) for side in ("F","B")},
             tdif_fit={f"P{p}_s{s}":{"status":"plateau_midpoint","fit_n":10}
                       for p in range(1,5) for s in range(1,5)},
             charge_difference_convention="back_minus_front",arithmetic="float64_calibration",
             fit_support_policy="complete_strip_mask",missing_polynomial_policy="explicit_reference_skip")
    return {"station":"1","configuration":17,"geometry":{},"outside_domain_mode":"clip","mode":"make",
            "acquisitions":names,"calibration":c}


def test_historical_distance_and_fallback_not_counted_as_improvement():
    a,b=_record([A],10.),_record([A,B],4.)
    history=[_record([str(i)],v) for i,v in enumerate((2.,3.,4.))]
    b["calibration"]["pedestal_fit"]["P1_s1_F"]["source"]="configured historical three-strip crosstalk median"
    table=scalar_comparison([a],b,history,{"P1_s1_F":4.})
    row=table.loc[(table.family=="qf_pedestal")&(table.channel=="P1_s1_F")].iloc[0]
    assert np.isnan(row.distance_change) and row.pooled_abs_configured_distance==0.
    assert np.isnan(row.configured_distance_change_direct_only)
    nohistory=scalar_comparison([a],b,[],{"P1_s2_F":3.})
    row=nohistory.loc[(nohistory.family=="qf_pedestal")&(nohistory.channel=="P1_s2_F")].iloc[0]
    assert np.isnan(row.distance_change)
    assert row.configured_distance_change_direct_only==-6.
    counts=distance_summary(nohistory.configured_distance_change_direct_only)
    assert counts=={"comparable":1,"closer":1,"farther":0,"unchanged":0,"median_distance_change":-6.}
    row=table.loc[(table.family=="tdif_offset_ns")&(table.channel=="P1_s1")].iloc[0]
    assert row.history_median==3. and row.distance_change==-6.
    assert scalar_comparison([a],b,[])["distance_change"].isna().all()
    bad=copy.deepcopy(a)
    bad["mode"]="file"
    with pytest.raises(ValueError,match="File-mode"):
        compatible(b,bad)


def test_slewing_common_domain_accounts_for_centering():
    a,b=_record([A],1.),_record([A,B],2.)
    for record,mean,domain in ((a,2.,(0.,4.)),(b,3.,(1.,5.))):
        record["calibration"]["slewing_fit"]={"status":"fit_succeeded","fit_n":100}
        record["calibration"]["slewing_model"]={"charge_coordinate":"Q_sum","coefficients":{"P1s1":[2.]},
            "basis_means":{"P1s1":{"1":mean}},"domains":{"P1s1":{"min":domain[0],"max":domain[1]}}}
    row=slewing_comparison([a],b).iloc[0]
    assert row.domain_min==1. and row.domain_max==4.
    assert row.rms_difference_ns==pytest.approx(2.)


def test_paired_observables_require_identical_cleaned_input(tmp_path):
    a=tmp_path/"a"
    b=tmp_path/"b"
    a.mkdir()
    b.mkdir()
    r1,r2=_root(a),_root(b)
    _fixture(r1)
    _fixture(r2)
    result=paired_observables(CompletedAcquisition(r1,A),CompletedAcquisition(r2,A))
    row=result.loc[result.observable=="track_fit_accepted"].iloc[0]
    assert row.single_n==row.pooled_n==row.common_n==1
    row=result.loc[result.observable=="tim_ext_res_t_1"].iloc[0]
    assert row.common_n==1 and row.single_rms==pytest.approx(.1)
    path=r2/"lake/PARQUET_LAKE/TASK_1"/f"cleaned_{A}.parquet"
    frame=pd.read_parquet(path)
    frame.loc[0,MEASUREMENT_COLUMNS[0]]=11.
    with path.open("wb") as stream:
        frame.to_parquet(stream,index=False)  # corrupt synthetic fixture; preserve hard-link inode
    with pytest.raises(AssertionError):
        paired_observables(CompletedAcquisition(r1,A),CompletedAcquisition(r2,A))
