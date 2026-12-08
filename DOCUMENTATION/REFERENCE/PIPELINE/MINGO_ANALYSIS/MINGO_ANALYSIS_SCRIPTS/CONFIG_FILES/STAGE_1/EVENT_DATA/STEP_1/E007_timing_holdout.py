#!/usr/bin/env python3
"""Conditional held-out timing calibration study, not a reconstruction producer.

Use the saved common stages 1–4 (trained on the full acquisition), reconstruct
the exact pre-Tsum private support, then train stages 5–6 on disjoint event
rows. First reproduce the saved full-sample models and outputs. No Task 2
replay, new filter, production writes, or post-timing acceptance selection.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from E006_y_geometry_compare import read_product, matrix, support, compare_population, OLD_Y, NEW_Y
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import strip_magnitudes
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_calibration import (
    endpoints, main_calibration_support, restrict_calibration_support,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_timing import (
    timing_pairs, estimate_tsum_offsets, estimate_slewing, apply_slewing,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)

SEED = 20261208
ATOL = 1e-10  # ns for timing arrays; numerical metadata checked separately


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_metadata(actual, expected, path="root"):
    """Match exact structure/discrete metadata and tightly match floats."""
    actual = json.loads(json.dumps(actual, allow_nan=False))
    expected = json.loads(json.dumps(expected, allow_nan=False))
    def visit(a, b, name):
        if isinstance(b, dict):
            if not isinstance(a, dict) or set(a) != set(b):
                raise ValueError(f"{name}: metadata keys differ")
            for k in b:
                visit(a[k], b[k], name + "." + k)
        elif isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                raise ValueError(f"{name}: metadata array shape differs")
            for i, (x, y) in enumerate(zip(a, b)):
                visit(x, y, f"{name}[{i}]")
        elif isinstance(b, float):
            np.testing.assert_allclose(a, b, rtol=1e-10, atol=1e-12, err_msg=name)
        elif type(a) is not type(b) or a != b:
            raise ValueError(f"{name}: discrete metadata differs: {a!r} vs {b!r}")
    visit(actual, expected, path)


def prepare(old, new, m0, m1):
    if old.shape != (12137,160) or new.shape != old.shape:
        raise ValueError("Unexpected acquisition shape")
    pd.testing.assert_frame_equal(old.iloc[:,:91], new.iloc[:,:91], check_exact=True)
    pre = old.pre_strip_activity.to_numpy()
    np.testing.assert_array_equal(pre, new.pre_strip_activity.to_numpy())
    np.testing.assert_array_equal(pre, reconstruction_input_activity(old.pos_channel_activity.to_numpy(),2))
    if pre.dtype != np.uint16 or int(support(pre).sum()) != 40451:
        raise ValueError("Unexpected PRE")
    c0,c1=m0["config"],m1["config"]
    for k in c0:
        if k != "geometry_constants" and c0[k] != c1[k]:
            raise ValueError(f"Nongeometry config changed: {k}")
    if set(c0)!=set(c1):
        raise ValueError("Config keys changed")
    g0,g1=m0["geometry"],m1["geometry"]
    np.testing.assert_array_equal(g0["y_mm"],OLD_Y)
    np.testing.assert_array_equal(g1["y_mm"],NEW_Y)
    if {k:v for k,v in g0.items() if k!="y_mm"} != {k:v for k,v in g1.items() if k!="y_mm"}:
        raise ValueError("Non-Y geometry changed")
    np.testing.assert_array_equal(g0["z_mm"],[0,90,190,420])
    for key in ("qf_pedestal","qb_pedestal","pedestal_fit","tdif_offset_ns","tdif_fit",
                "qfb_coefficients","qfb_fit","qtdif_coefficients","qtdif_fit"):
        if m0["calibration"][key]!=m1["calibration"][key]:
            raise ValueError(f"Upstream calibration differs: {key}")
    raw=strip_magnitudes(old,pre).astype(float)
    values=raw.copy()
    for k,i in (("qsum",0),("qdif",1),("tdif",3)):
        values[:,:,i]=matrix(old,k)
        np.testing.assert_array_equal(values[:,:,i],matrix(new,k))
    private=main_calibration_support(raw,endpoints(old,pre),pre,
        charge_bounds=c0["charge_bounds"],topology=c0["topology"],raw_tsum_bounds=c0["raw_tsum_bounds"])
    # Qsum is unchanged after pedestal, Tdif after stage 2, Qdif after stage 4.
    # No later stages change those components; saved values exactly recover
    # these private cuts. Raw Tsum has no correction before stage 5.
    for stage,component in (("post_pedestal","qsum"),("post_tdif","tdif"),("post_qtdif","qdif")):
        if c0[stage] is not None:
            private=restrict_calibration_support(values,private,component,c0[stage])
    geometry=[{k:g[k] for k in ("y_mm","z_mm","tdiff_to_x","c_mm_ns")} for g in (g0,g1)]
    return values,pre,private,c0,geometry


def fit_apply(values,pre,private,train,config,geometry):
    # No event in the held-out set enters either fit or its charge quantiles,
    # weights, centering or domain determination.
    pairs=timing_pairs(values[train],private[train],fit_topology=config["tsum_topology"],**geometry)
    offsets,tsum_meta=estimate_tsum_offsets(pairs,**config["tsum"])
    intermediate=values.copy()
    intermediate[:,:,2]=np.where(support(pre),values[:,:,2]+offsets.reshape(16),np.nan)
    fit_support=private[train]
    if config["post_tsum"] is not None:
        fit_support=restrict_calibration_support(intermediate[train],fit_support,"tsum",config["post_tsum"])
    pairs2=timing_pairs(intermediate[train],fit_support,fit_topology=config["slewing_topology"],**geometry)
    model,slew_meta=estimate_slewing(pairs2,**config["slewing"])
    if slew_meta.get("status")!="fit_succeeded" or not model:
        raise ValueError(f"Unavailable slewing fit: {slew_meta}")
    final=apply_slewing(intermediate,pre,model,outside_domain_mode=config["outside_domain_mode"])
    return intermediate,final,{"tsum_offset_ns":offsets.tolist(),"tsum_fit":tsum_meta,
        "slewing_model":model,"slewing_fit":slew_meta,"tsum_pair_rows":len(pairs),
        "slewing_pair_rows":len(pairs2)}


def run(old,new,m0,m1):
    values,pre,private,cfg,geometry=prepare(old,new,m0,m1)
    full=np.ones(len(pre),dtype=bool)
    verification=[]
    for frame,manifest,g in zip((old,new),(m0,m1),geometry):
        _,out,metadata=fit_apply(values,pre,private,full,cfg,g)
        for k in ("tsum_offset_ns","tsum_fit","slewing_model","slewing_fit"):
            assert_metadata(metadata[k],manifest["calibration"][k],k)
        np.testing.assert_allclose(out[:,:,2],matrix(frame,"tsum"),rtol=0,atol=ATOL,equal_nan=True)
        verification.append({"reproduced":True,"tsum_pair_rows":metadata["tsum_pair_rows"],
            "slewing_pair_rows":metadata["slewing_pair_rows"],
            "max_abs_tsum_difference_ns":float(np.nanmax(abs(out[:,:,2]-matrix(frame,"tsum"))))})
    # One predetermined 80/20 split of EVENT rows, not pair rows. Preserve
    # original order inside both sets and never tune split or fit thresholds.
    rng=np.random.default_rng(SEED)
    test=np.zeros(len(pre),dtype=bool)
    test[rng.permutation(len(pre))[:len(pre)//5]]=True
    train=~test
    a0,b0,fit0=fit_apply(values,pre,private,train,cfg,geometry[0])
    a1,b1,fit1=fit_apply(values,pre,private,train,cfg,geometry[1])
    g=geometry[1]
    x=values[test,:,3]*g["tdiff_to_x"]
    active=support(pre[test])
    # Additional fixed timing-independent subset: positive calibrated charge.
    # Do not use the full-sample final POS or fit-specific post-Tsum support.
    positive=active & (values[test,:,0]>0) & np.isfinite(values[test]).all(axis=2)
    result={}
    for name,mask in (("pre",active),("positive_charge_pre",positive)):
        result[name]={}
        for phase,t0,t1 in (("tsum_only",a0,a1),("tsum_and_slewing",b0,b1)):
            result[name][phase]=compare_population(mask,x,t0[test,:,2],t1[test,:,2],
                np.asarray(g["z_mm"]),g["c_mm_ns"],OLD_Y.ravel(),NEW_Y.ravel())
    return {"scope":"Conditional holdout of timing stages 5–6 only; earlier calibrations use full acquisition. No independent acquisition or intrinsic CRT claim.",
        "full_sample_verification":verification,"seed":SEED,"train_events":int(train.sum()),
        "test_events":int(test.sum()),"test_row_indices":np.flatnonzero(test).tolist(),
        "private_pre_tsum_bits":int(support(private).sum()),
        "train_private_bits":int(support(private[train]).sum()),"test_private_bits":int(support(private[test]).sum()),
        "fit_old":fit0,"fit_new":fit1,"heldout":result}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    paths=[args.baseline,args.candidate,args.baseline.with_name("complete.json"),args.candidate.with_name("complete.json")]
    before={str(p):sha(p) for p in paths}
    old,m0=read_product(args.baseline)
    new,m1=read_product(args.candidate)
    report=run(old,new,m0,m1)
    if before!={str(p):sha(p) for p in paths}:
        raise RuntimeError("Input changed during read-only study")
    report["input_sha256"]=before
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
