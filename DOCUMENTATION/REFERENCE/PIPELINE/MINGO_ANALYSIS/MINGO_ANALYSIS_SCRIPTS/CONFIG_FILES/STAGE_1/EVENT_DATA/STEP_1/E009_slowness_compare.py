#!/usr/bin/env python3
"""Read-only slowness counterfactual, with corrected downstream geometry.

Use saved E-005/E-006-G Task 2 products and corrected Task 3/4 products.
Reconstruct old timing only in memory. Compare identical accepted plane masks;
report selection changes separately. No production or legacy publication.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from E006_y_geometry_compare import read_product,matrix


def load_entry(root,task,name):
    path=root/f"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_{task}/{name}.py"
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def summary(x):
    x=np.asarray(x,dtype=float)
    if not len(x):
        return {"n":0}
    if not np.isfinite(x).all():
        raise ValueError("Invalid comparison support")
    q=np.quantile(x,[.16,.5,.84])
    return {"n":len(x),"mean":float(x.mean()),"std":float(x.std()),
            "rms":float(np.sqrt(np.mean(x*x))),"median":float(q[1]),
            "central68_halfwidth":float((q[2]-q[0])/2)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("baseline","candidate","listed","fitted","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    args=parser.parse_args()
    paths=[p for f in (args.baseline,args.candidate,args.listed,args.fitted) for p in (f,f.with_name("complete.json"))]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    old,m0=read_product(args.baseline)
    new,m1=read_product(args.candidate)
    listed=pd.read_parquet(args.listed)
    fitted=pd.read_parquet(args.fitted)
    m3=json.loads(args.listed.with_name("complete.json").read_text())
    m4=json.loads(args.fitted.with_name("complete.json").read_text())
    for task,frame,manifest,source,prior in ((3,listed,m3,args.listed,m1),(4,fitted,m4,args.fitted,m3)):
        if (manifest["task"]!=task or manifest["output"]!=source.name
            or manifest["rows"]["coincidence"]!=len(frame)
            or manifest["generation_id"]!=frame.attrs["reconstruction_provenance"][str(task)]["generation_id"]
            or manifest["upstream_generation_id"]!=prior["generation_id"]
            or manifest["geometry"]!=frame.attrs[f"task{task}_geometry"]
            or manifest["config"]!=frame.attrs[f"essential_task{task}_config"]):
            raise ValueError("Invalid product provenance")
    pd.testing.assert_frame_equal(old.iloc[:,:91],new.iloc[:,:91],check_exact=True)
    pd.testing.assert_frame_equal(new,listed.iloc[:,:160],check_exact=True)
    pd.testing.assert_frame_equal(listed,fitted.iloc[:,:188],check_exact=True)
    for k in ("pre_strip_activity","passes_task_2","pos_strip_activity"):
        np.testing.assert_array_equal(old[k],new[k])
    for k in ("qsum","qdif","tdif"):
        np.testing.assert_array_equal(matrix(old,k),matrix(new,k))
    geometry=m3["geometry"]
    if m4["geometry"]!=geometry or geometry["interstrip_gap_mm"]!=1:
        raise ValueError("Inconsistent downstream geometry")
    t3=load_entry(Path.cwd(),3,"script_3_cal_to_list")
    t4=load_entry(Path.cwd(),4,"script_4_list_to_fit")
    acquisition=args.candidate.stem.removeprefix("calibrated_")
    previous_planes=t3.reconstruct_planes(old,m3["config"],geometry,acquisition)
    previous=t4.reconstruct_events(previous_planes,m4["config"],geometry)
    np.testing.assert_array_equal(previous.event_id,fitted.event_id)
    same=previous.pos_plane_activity.to_numpy()==fitted.pos_plane_activity.to_numpy()
    a=previous.track_fit_accepted.to_numpy(dtype=bool)
    b=fitted.track_fit_accepted.to_numpy(dtype=bool)
    sc=1/geometry["c_mm_ns"]
    result={"scope":"Same experimental acquisition, same corrected geometry. Relative slowness to c is a reference, not event-specific truth.",
        "rows":len(fitted),"same_plane_mask_events":int(same.sum()),
        "changed_plane_mask_events":int((~same).sum()),
        "old_track_accepted":int(a.sum()),"new_track_accepted":int(b.sum()),
        "lost_track_acceptance":int((a&~b).sum()),"added_track_acceptance":int((b&~a).sum()),"methods":{}}
    for prefix in ("","det_","tim_"):
        u=previous[prefix+"s"].to_numpy(dtype=float)
        v=fitted[prefix+"s"].to_numpy(dtype=float)
        support=same&a&b&np.isfinite(u)&np.isfinite(v)
        def compare(mask):
            return {"old_ns_per_m":summary(1000*u[mask]),"new_ns_per_m":summary(1000*v[mask]),
                "paired_delta_ns_per_m":summary(1000*(v[mask]-u[mask])),
                "old_fractional_reference_error":summary(u[mask]/sc-1),
                "new_fractional_reference_error":summary(v[mask]/sc-1)}
        theta=fitted[prefix+"theta"].to_numpy(dtype=float)*180/np.pi
        result["methods"][prefix or "combined"]={"all":compare(support),
            "positive_both":compare(support&(u>0)&(v>0)),
            "zenith_bins_deg":{f"{lo}-{hi}":compare(support&(theta>=lo)&(theta<hi))
                               for lo,hi in zip((0,10,20,30,45,60),(10,20,30,45,60,90))}}
    if hashes!={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}:
        raise RuntimeError("Read-only input changed")
    result["input_sha256"]=hashes
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
