#!/usr/bin/env python3
"""Read-only E-006-G comparison on identical event/strip support.

Compare post-calibration residuals under a COMMON corrected TOF convention,
and distinguish geometry-only changes from changed timing constants.
No private calibration fit support is inferred; no fitting or replay.
All residual statistics are in ps and are not intrinsic RPC resolution.
"""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = [(p,s) for p in range(1,5) for s in range(1,5)]
LABELS = [f"P{p}s{s}" for p,s in KEYS]
OLD_Y = np.array([[-129.5,-31.5,66.5,147.],[-147.,-66.5,31.5,129.5]]*2)
NEW_Y = np.array([[-113.5,-49.5,14.5,96.],[-96.,-14.5,49.5,113.5]]*2)


def stats(v):
    v=np.asarray(v,dtype=float)
    if not np.isfinite(v).all():
        raise ValueError("Nonfinite residual on evaluated support")
    if not len(v):
        return {"n":0}
    q=np.quantile(v,[.16,.5,.84])
    return {"n":len(v),"mean_ps":float(v.mean()),"std_ps":float(v.std()),
            "rms_ps":float(np.sqrt(np.mean(v*v))),
            "median_ps":float(q[1]),"central68_halfwidth_ps":float((q[2]-q[0])/2),
            "abs_p95_ps":float(np.quantile(abs(v),.95)),"abs_max_ps":float(abs(v).max())}


def read_product(path):
    frame=pd.read_parquet(path)
    manifest=json.loads(path.with_name("complete.json").read_text())
    stamps=frame.attrs["reconstruction_provenance"]
    if (manifest["task"]!=2 or manifest["output"]!=path.name
            or manifest["generation_id"]!=stamps["2"]["generation_id"]
            or manifest["geometry"]!=frame.attrs["task2_geometry"]):
        raise ValueError(f"Unmatched Task 2 product and manifest: {path}")
    if manifest["rows"]["coincidence"]!=len(frame):
        raise ValueError("Manifest row count mismatch")
    return frame,manifest


def matrix(frame,name):
    return frame[[f"p{p}_s{s}_{name}_cal" for p,s in KEYS]].to_numpy(dtype=float)


def support(mask):
    return (mask[:,None] & (np.uint16(1)<<np.arange(16,dtype=np.uint16)))!=0


def compare_population(active,x,t_old,t_new,z,c,old_y,new_y):
    """Same event and strip identity for every old/new statistic."""
    pairs={}
    pooled={k:[] for k in ("geometry_bias","old_old","old_new","new_new","change_common_geometry")}
    n_invalid=0
    def flight(a,b,y,rows):
        return np.sqrt((x[rows,a]-x[rows,b])**2+
                       (y[a]-y[b])**2+(z[a//4]-z[b//4])**2)*1000/c
    finite=np.isfinite(x)&np.isfinite(t_old)&np.isfinite(t_new)
    for a,b in combinations(range(16),2):
        if a//4==b//4:
            continue
        selected=active[:,a]&active[:,b]
        rows=np.flatnonzero(selected&finite[:,a]&finite[:,b])
        n_invalid+=int(selected.sum()-len(rows))
        if not len(rows):
            continue
        lo,ln=flight(a,b,old_y,rows),flight(a,b,new_y,rows)
        to=(t_old[rows,b]-t_old[rows,a])*1000
        tn=(t_new[rows,b]-t_new[rows,a])*1000
        vals={"geometry_bias":ln-lo,"old_old":to-lo,"old_new":to-ln,
              "new_new":tn-ln,"change_common_geometry":tn-to}
        pairs[f"{LABELS[a]}:{LABELS[b]}"]={k:stats(v) for k,v in vals.items()}
        for k,v in vals.items():
            pooled[k].append(v)
    # Triangle closure of TOF on the same event/strip triples. Measured Tsum
    # differences and any additive strip offsets telescope exactly.
    closure={"old":[],"new":[]}
    for a,b,d in combinations(range(16),3):
        if len({a//4,b//4,d//4})!=3:
            continue
        rows=np.flatnonzero(active[:,a]&active[:,b]&active[:,d]&
                            finite[:,a]&finite[:,b]&finite[:,d])
        if not len(rows):
            continue
        for key,y in (("old",old_y),("new",new_y)):
            closure[key].append(flight(a,d,y,rows)-flight(a,b,y,rows)-flight(b,d,y,rows))
    def combine(values):
        return stats(np.concatenate(values)) if values else {"n":0}
    return {"excluded_nonfinite_pairs":n_invalid,"pairs":pairs,
            "pooled":{k:combine(v) for k,v in pooled.items()},
            "triangle_closure":{k:combine(v) for k,v in closure.items()}}


def compare(old,new,old_manifest,new_manifest):
    if old.shape!=new.shape or list(old.columns)!=list(new.columns) or old.shape[1]!=160:
        raise ValueError("Expected matched essential 160-column Task 2 tables")
    pd.testing.assert_frame_equal(old.iloc[:,:91],new.iloc[:,:91],check_exact=True)
    for key in ("pre_strip_activity","passes_task_2","pos_strip_activity"):
        if old[key].dtype!=np.uint16 or new[key].dtype!=np.uint16:
            raise ValueError(f"Invalid mask dtype: {key}")
    pre=old.pre_strip_activity.to_numpy()
    np.testing.assert_array_equal(pre,new.pre_strip_activity.to_numpy())
    old_pos=old.pos_strip_activity.to_numpy()
    new_pos=new.pos_strip_activity.to_numpy()
    for frame,pos in ((old,old_pos),(new,new_pos)):
        np.testing.assert_array_equal(pos,pre&frame.passes_task_2.to_numpy())
    for name in ("qsum","qdif","tdif"):
        np.testing.assert_array_equal(matrix(old,name),matrix(new,name))
    g0,g1=old_manifest["geometry"],new_manifest["geometry"]
    np.testing.assert_array_equal(g0["y_mm"],OLD_Y)
    np.testing.assert_array_equal(g1["y_mm"],NEW_Y)
    if {k:v for k,v in g0.items() if k!="y_mm"}!={k:v for k,v in g1.items() if k!="y_mm"}:
        raise ValueError("Non-Y geometry changed")
    z=np.asarray(g0["z_mm"],dtype=float)
    np.testing.assert_array_equal(z,[0.,90.,190.,420.])
    c=float(g0["c_mm_ns"])
    x=matrix(old,"tdif")*float(g0["tdiff_to_x"])
    t0,t1=matrix(old,"tsum"),matrix(new,"tsum")
    a=support(pre)
    b=support(old_pos&new_pos)
    if not np.isfinite(t0[b]).all() or not np.isfinite(t1[b]).all() or not np.isfinite(x[b]).all():
        raise ValueError("Nonfinite accepted common strip")
    return {"rows":len(old),"pre_bits":int(a.sum()),
            "old_pos_bits":int(support(old_pos).sum()),"new_pos_bits":int(support(new_pos).sum()),
            "lost_bits":int(support(old_pos&~new_pos).sum()),"added_bits":int(support(new_pos&~old_pos).sum()),
            "changed_events":int(np.count_nonzero(old_pos!=new_pos)),
            "common_pos_bits":int(b.sum()),
            "common_pre":compare_population(a,x,t0,t1,z,c,OLD_Y.ravel(),NEW_Y.ravel()),
            "common_pos":compare_population(b,x,t0,t1,z,c,OLD_Y.ravel(),NEW_Y.ravel()),
            "scope":"Matched post-calibration observations, not the private fit sample or an independent validation set."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    old,m0=read_product(args.baseline)
    new,m1=read_product(args.candidate)
    report=compare(old,new,m0,m1)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
