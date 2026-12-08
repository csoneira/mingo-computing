#!/usr/bin/env python3
"""Read-only comparison of saved operational and essential fitted products.

This is a descriptive same-acquisition comparison, not a controlled geometry
experiment. The C026 fitted baseline was reconstructed from a separately
saved historical Task3 product, not from the C026 Task2 output. Never treat
observed differences as attributable to one calibration or algorithm.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from E009_slowness_compare import summary
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    validate_fitted_product, sha256_file,
)

BASE=Path("/home/mingo/c026-linear-replay-20261207/task4_coin_code/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE/fitted_mi0126317171353.parquet")
NEW=Path("/home/mingo/l003-append-lake-validation-20261208/real_station1/FITTED_LAKE/fitted_mi0126317171353.parquet")
HASHES={BASE:"fc7688205abfc12815d2d937396f175ad7143e77ce1442b132b7d86086a6948a",
        NEW:"65e66ebc004ab12e810dd616270879d280ded9e227a47f67b9720b835fa1bae9",
        NEW.with_suffix(".complete.json"):"f6acd6839d9b4666600a87d9049221c7c6dff1d1fc2fdc01593d2159fac967fa"}


def mask_counts(a,b,width):
    bits=np.arange(width,dtype=np.uint64)
    left=(a[:,None].astype(np.uint64)>>bits)&1
    right=(b[:,None].astype(np.uint64)>>bits)&1
    return {"old_bits":int(left.sum()),"new_bits":int(right.sum()),
            "lost_bits":int((left&(1-right)).sum()),"added_bits":int((right&(1-left)).sum()),
            "changed_rows":int((a!=b).sum())}


def numeric_comparison(old,new,mask,*,scale=1.,circular=False):
    a,b=np.asarray(old,float)*scale,np.asarray(new,float)*scale
    common=mask&np.isfinite(a)&np.isfinite(b)
    delta=b[common]-a[common]
    if circular:
        delta=np.arctan2(np.sin(delta),np.cos(delta))
    return {"selected":int(mask.sum()),"old_nonfinite":int((mask&~np.isfinite(a)).sum()),
            "new_nonfinite":int((mask&~np.isfinite(b)).sum()),"exact_equal":int((a[common]==b[common]).sum()),
            "old":summary(a[common]),"new":summary(b[common]),"delta":summary(delta),
            "max_abs_delta":float(np.max(np.abs(delta))) if len(delta) else None}


def compare(old,new):
    if old.event_id.isna().any() or new.event_id.isna().any() or not old.event_id.is_unique or not new.event_id.is_unique:
        raise ValueError("Invalid acquisition identity")
    if len(old)!=len(new) or set(old.event_id)!=set(new.event_id):
        raise ValueError("Acquisition populations differ")
    old=old.set_index("event_id").loc[new.event_id].reset_index()
    np.testing.assert_array_equal(old.event_id,new.event_id)
    for k in ("datetime","acquisition_type"):
        np.testing.assert_array_equal(old[k],new[k])
    out={"rows":len(new),"old_shape":list(old.shape),"new_shape":list(new.shape),
         "mask_comparison":{},"plane_magnitudes":{},"track_magnitudes":{}}
    for level,width in (("column",64),("channel",32),("strip",16),("plane",4),("event",1)):
        k=f"pos_{level}_activity"
        out["mask_comparison"][level]=mask_counts(old[k].to_numpy(),new[k].to_numpy(),width)
    for p in range(1,5):
        common=((old.pos_plane_activity.to_numpy()& (1<<(p-1)))!=0)&((new.pos_plane_activity.to_numpy()&(1<<(p-1)))!=0)
        for k in ("qsum","qdif","tsum","tdif","ypos"):
            name=f"p{p}_{k}"
            if name in old and name in new:
                out["plane_magnitudes"][name]=numeric_comparison(old[name],new[name],common)
            else:
                out["plane_magnitudes"][name]={"unavailable":True}
    accepted0=old.track_fit_accepted.to_numpy(dtype=bool)
    accepted1=new.track_fit_accepted.to_numpy(dtype=bool)
    common=accepted0&accepted1
    same_plane=old.pos_plane_activity.to_numpy()==new.pos_plane_activity.to_numpy()
    same_strip=old.pos_strip_activity.to_numpy()==new.pos_strip_activity.to_numpy()
    out["track_acceptance"]={"old":int(accepted0.sum()),"new":int(accepted1.sum()),
        "lost":int((accepted0&~accepted1).sum()),"added":int((accepted1&~accepted0).sum()),
        "common":int(common.sum()),"common_same_plane":int((common&same_plane).sum()),
        "common_same_plane_strip":int((common&same_plane&same_strip).sum())}
    for prefix in ("","det_","tim_"):
        for k in ("x","y","theta","phi","s","t0"):
            name=prefix+k
            prior="event_"+name
            if prior not in old or name not in new:
                out["track_magnitudes"][name]={"unavailable":True}
                continue
            # Slowness is stored in ns/mm in both implementations; report ns/m.
            scale=1000. if k=="s" else 1.
            out["track_magnitudes"][name]={
                "common_accepted_same_plane":numeric_comparison(old[prior],new[name],common&same_plane,scale=scale,circular=k=="phi"),
                "common_accepted_same_plane_strip":numeric_comparison(old[prior],new[name],common&same_plane&same_strip,scale=scale,circular=k=="phi")}
            if k=="s":
                out["track_magnitudes"][name]["units"]="ns/m"
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists() or args.output.resolve() in [p.resolve() for p in HASHES]:
        raise FileExistsError(args.output)
    if {p:sha256_file(p) for p in HASHES}!=HASHES:
        raise ValueError("Unexpected saved input")
    old=pd.read_parquet(BASE)
    new,_=validate_fitted_product(NEW)
    if old.shape!=(12137,745) or new.shape!=(12137,276):
        raise ValueError("Unexpected saved schema")
    report=compare(old,new)
    report["input_sha256"]={str(p):h for p,h in HASHES.items()}
    report["interpretation"]="Same acquisition, separately saved historical upstream lineage. Observed differences combine geometry, calibration, acceptance and numerical definitions; no causal isolation or intrinsic resolution claim."
    if {p:sha256_file(p) for p in HASHES}!=HASHES:
        raise RuntimeError("Input changed")
    with args.output.open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
