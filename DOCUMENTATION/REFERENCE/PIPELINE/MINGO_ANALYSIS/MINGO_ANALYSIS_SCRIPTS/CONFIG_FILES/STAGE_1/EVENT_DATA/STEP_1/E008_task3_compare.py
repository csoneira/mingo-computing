#!/usr/bin/env python3
"""Independent real-product checks and matched timing-only plane comparison.

Not a reconstruction producer. The old Task 2 calibration is used only as a
counterfactual with corrected downstream geometry; no legacy artifact is
published or admitted by the normal Task 3 reader.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from E006_y_geometry_compare import read_product, matrix, support, stats
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import acquisition_event_uniform
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import validate_activity_patterns

COMPONENTS=("qsum","qdif","tsum","tdif","xpos","ypos")


def independent_magnitudes(frame, geometry, config, acquisition):
    """Explicit scalar plane arithmetic, independently of the Task 3 kernels."""
    a=support(frame.pos_strip_activity.to_numpy()).reshape(-1,4,4)
    values=np.stack([matrix(frame,k).reshape(-1,4,4) for k in COMPONENTS[:4]],axis=3)
    y=np.asarray(geometry["y_mm"])
    w=np.asarray(geometry["widths_mm"])
    uniform=acquisition_event_uniform(acquisition,frame.event_id.to_numpy())
    out=np.full((len(frame),4,6),np.nan)
    for row in range(len(frame)):
        for p in range(4):
            indices=np.flatnonzero(a[row,p])
            if not len(indices):
                continue
            q,d,t,td=values[row,p,indices].T
            total=q.sum()
            if config["weighted"]:
                time=np.sum(q*t)/total
                diff=np.sum(q*td)/total
            else:
                time=t.mean()
                diff=td.mean()
            if config["charge_weighted_y"] and len(indices)>1:
                ypos=np.sum(q*y[p,indices])/total
            else:
                k=indices[q.argmax()]
                ypos=y[p,k]+w[p,k]*(uniform[row,p]-.5)
            out[row,p]=[total,d.sum(),time,diff,diff*geometry["tdiff_to_x"],ypos]
        active=np.flatnonzero(a[row].any(axis=1))
        if len(active):
            out[row,active,2]=out[row,active,2]-out[row,active[0],2]+1.
    return out,a.any(axis=2)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--listed",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    paths=[p for f in (args.baseline,args.candidate,args.listed)
           for p in (f,f.with_name("complete.json"))]
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    old,m0=read_product(args.baseline)
    new,m1=read_product(args.candidate)
    listed=pd.read_parquet(args.listed)
    manifest=json.loads(args.listed.with_name("complete.json").read_text())
    if listed.shape!=(12137,188) or new.shape!=(12137,160) or old.shape!=new.shape:
        raise ValueError("Unexpected product shape")
    pd.testing.assert_frame_equal(new,listed.iloc[:,:160],check_exact=True)
    pd.testing.assert_frame_equal(old.iloc[:,:91],new.iloc[:,:91],check_exact=True)
    for name in ("pre_strip_activity","passes_task_2","pos_strip_activity"):
        np.testing.assert_array_equal(old[name],new[name])
    for name in ("qsum","qdif","tdif"):
        np.testing.assert_array_equal(matrix(old,name),matrix(new,name))
    attrs=listed.attrs
    if (manifest["task"]!=3 or manifest["output"]!=args.listed.name
        or manifest["rows"]["coincidence"]!=len(listed)
        or manifest["generation_id"]!=attrs["reconstruction_provenance"]["3"]["generation_id"]
        or manifest["upstream_generation_id"]!=m1["generation_id"]
        or attrs["task3_geometry"]!=manifest["geometry"]
        or attrs["essential_task3_config"]!=manifest["config"]):
        raise ValueError("Task 3 manifest mismatch")
    for key in ("0","1","2"):
        if attrs["reconstruction_provenance"][key]!=new.attrs["reconstruction_provenance"][key]:
            raise ValueError("Upstream generation/provenance changed")
    if attrs["task2_geometry"]!=m1["geometry"] or attrs["essential_task2_calibration"]!=m1["calibration"]:
        raise ValueError("Upstream calibration/geometry changed")
    geometry,config=manifest["geometry"],manifest["config"]
    for key,value in m1["geometry"].items():
        if geometry[key]!=value:
            raise ValueError("Task 3 geometry inconsistent with corrected Task 2")
    if geometry["interstrip_gap_mm"]!=1:
        raise ValueError("Wrong interstrip gap")
    acquisition=args.candidate.stem.removeprefix("calibrated_")
    ref,active=independent_magnitudes(new,geometry,config,acquisition)
    previous,active_old=independent_magnitudes(old,geometry,config,acquisition)
    np.testing.assert_array_equal(active,active_old)
    actual=listed[[f"p{p}_{k}" for p in range(1,5) for k in COMPONENTS]].to_numpy(dtype=float).reshape(-1,4,6)
    np.testing.assert_allclose(actual,ref,rtol=1e-12,atol=1e-10,equal_nan=True)
    np.testing.assert_allclose(previous[:,:,[0,1,3,4,5]],ref[:,:,[0,1,3,4,5]],rtol=0,atol=0,equal_nan=True)
    weights=np.uint8(1)<<np.arange(4,dtype=np.uint8)
    pre=np.sum(active*weights,axis=1,dtype=np.uint8)
    for name in ("pre_plane_activity","passes_task_3","pos_plane_activity"):
        if listed[name].dtype!=np.uint8 or np.any(listed[name].to_numpy()&np.uint8(0xf0)):
            raise ValueError(f"Invalid plane mask: {name}")
    np.testing.assert_array_equal(pre,listed.pre_plane_activity)
    pos=listed.pos_plane_activity.to_numpy()
    np.testing.assert_array_equal(pos,pre&listed.passes_task_3.to_numpy())
    validate_activity_patterns(listed,3)
    accepted=(pos[:,None]&weights)!=0
    if not np.isfinite(actual[accepted]).all() or not np.isnan(actual[~active]).all():
        raise ValueError("Invalid plane magnitude support")
    f=config["filter"]
    selected=actual[:,:,[0,1,2,3,5]]
    keys=("qsum","qdif","tsum","tdif","ypos")
    lo,hi=np.asarray([f["self_bounds"][k] for k in keys]).T
    ml,mh=np.asarray([f["pair_mean_bounds"][k] for k in keys]).T
    delta=np.asarray([f["pair_abs_differences"][k] for k in keys])
    if np.any((selected[accepted]<lo)|(selected[accepted]>hi)):
        raise ValueError("Accepted plane fails self condition")
    pairs=0
    for p in range(4):
        for q in range(p+1,4):
            both=accepted[:,p]&accepted[:,q]
            a,b=selected[both,p],selected[both,q]
            pairs+=int(both.sum())
            if np.any(((a+b)/2<ml)|((a+b)/2>mh)|(abs((a-b)/2)>delta)):
                raise ValueError("Accepted plane pair fails relation")
    # Same corrected downstream geometry and PRE; not selected by old/new
    # timing filters. This is a timing-shift diagnostic, not slowness.
    per_plane={}
    for p in range(4):
        mask=active[:,p]
        per_plane[str(p+1)]=stats((ref[mask,p,2]-previous[mask,p,2])*1000)
    report={"scope":"Matched plane PRE timing differences, both with corrected geometry. No Task 4 fit or slowness estimate.",
        "shape":list(listed.shape),"inherited_160_exact":True,
        "max_abs_reference_delta_by_component":{k:float(np.nanmax(abs(actual[:,:,i]-ref[:,:,i]))) for i,k in enumerate(COMPONENTS)},
        "pre_bits":int(active.sum()),"pos_bits":int(accepted.sum()),
        "pre_multiplicity":np.bincount(active.sum(axis=1),minlength=5).tolist(),
        "pos_multiplicity":np.bincount(accepted.sum(axis=1),minlength=5).tolist(),
        "accepted_pair_checks":pairs,"accepted_relation_violations":0,
        "old_vs_corrected_timing_only_plane_deltas_ps":per_plane,
        "non_timing_magnitudes_identical":True,"hashes":before}
    if before!={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}:
        raise RuntimeError("Read-only input changed")
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
