#!/usr/bin/env python3
"""S005: descriptive slowness investigation from immutable fitted lakes only.

No Task 4 invocation, no timing calibration or track reconstruction, no source
publication. All signed accepted slownesses are retained, including negative
values. Geometric chord residuals are diagnostics, not unbiased TOF estimators.
"""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    validate_fitted_product, sha256_file,
)

C=299.792458
REF=1000/C
ANGLES=(0,10,20,30,45,60,90)
MASKS=tuple(m for m in range(16) if m.bit_count()>=2)
ROOT=Path("/home/mingo/s003-geometry-truth-20261208")
REAL=Path("/home/mingo/l003-append-lake-validation-20261208/real_station1/FITTED_LAKE/fitted_mi0126317171353.parquet")
SOURCES={
    "experimental":(REAL,"65e66ebc004ab12e810dd616270879d280ded9e227a47f67b9720b835fa1bae9","f6acd6839d9b4666600a87d9049221c7c6dff1d1fc2fdc01593d2159fac967fa",12137,8560),
    "no_slew":(ROOT/"no_slew/lake/FITTED_LAKE/fitted_mi0000001000000.parquet","2463f15ba117f080c25fc755ed1cbde24b2f4d0a7abbe42088b3e2d0a573ca8b","23052f3d1aa61607bda49af0f29f9046c0f7a21481a162a9ea6dfaa244d5e3af",49700,24800),
    "rounded_slew":(ROOT/"rounded_slew/lake/FITTED_LAKE/fitted_mi0000001000000.parquet","de258d9691c64b4a53592581282aaed58382fa51d6a480dc69252e64090b9235","fe734d6e486d3a69bbd5dae1199702f525534481870af2fe395339fd681d3819",49700,24800),
}


def describe(x,reference=REF):
    x=np.asarray(x,float)
    if not len(x):
        return {"n":0}
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite selected diagnostic measurement")
    n=len(x)
    mean=float(x.mean())
    sd=float(x.std())
    q=np.quantile(x,[.05,.16,.5,.84,.95])
    ordered=np.sort(x)
    k=int(.05*n)
    trim=ordered[k:n-k]
    # The three contributions sum exactly (up to rounding) to the bias.
    error=ordered-reference
    parts=(error[:k],error[k:n-k],error[n-k:])
    return {"n":n,"mean":mean,"median":float(q[2]),"std":sd,
        "mean_minus_reference":mean-reference,
        "median_minus_reference":float(q[2]-reference),
        "nominal_independent_mean_se":float(x.std(ddof=1)/np.sqrt(n)) if n>1 else None,
        "central68_halfwidth":float((q[3]-q[1])/2),
        "p05":float(q[0]),"p95":float(q[4]),"trimmed_mean_5pct_each_tail":float(trim.mean()),
        "bias_contributions_lower5_central90_upper5":[float(v.sum()/n) for v in parts],
        "negative_fraction":float((x<0).mean())}


def plane_label(mask):
    return "".join(str(i+1) for i in range(4) if mask&(1<<i))


def accepted_view(frame,geometry):
    accepted=frame.track_fit_accepted.to_numpy(dtype=bool)
    df=frame.loc[accepted].copy()
    mask=df.pos_plane_activity.to_numpy(dtype=np.uint8)
    if not np.isin(mask,MASKS).all():
        raise ValueError("Accepted track without valid plane support")
    theta=np.rad2deg(df.theta.to_numpy(float))
    if not np.isfinite(theta).all() or np.any((theta<0)|(theta>90.6)):
        raise ValueError("Unexpected reconstructed angle")
    # Keep >90 degree rows explicitly as an overflow category rather than
    # dropping or folding. The fit permits theta up to 1.58 rad.
    bins=np.searchsorted(np.array(ANGLES[1:]),theta,side="right")
    z=np.asarray(geometry["z_mm"],float)
    if not np.array_equal(z,[0.,90.,190.,420.]) or geometry["c_mm_ns"]!=C:
        raise ValueError("Unexpected recorded benchmark geometry")
    return df,mask,theta,bins,z


def pair_diagnostics(df,mask,theta,z):
    result={}
    for i,j in combinations(range(4),2):
        sel=((mask&(1<<i))!=0)&((mask&(1<<j))!=0)
        if not sel.any():
            continue
        def values(p,k):
            return df[f"p{p+1}_{k}"].to_numpy(float)
        dt=values(j,"tsum")-values(i,"tsum")
        dx=values(j,"xpos")-values(i,"xpos")
        dy=values(j,"ypos")-values(i,"ypos")
        dz=z[j]-z[i]
        chord=np.sqrt(dx*dx+dy*dy+dz*dz)
        # Chord uses the recorded plane positions, without the fitted time
        # slope. Noisy positions can inflate the length; do not identify
        # chord residuals as pure electronic offsets.
        residual=1000*(dt-chord/C)
        entry={"dz_mm":float(dz),"all":describe(residual[sel],0.),
               "by_plane_combination":{},"by_zenith_deg":{}}
        for m in MASKS:
            take=sel&(mask==m)
            if take.any():
                entry["by_plane_combination"][plane_label(m)]=describe(residual[take],0.)
        for lo,hi in zip(ANGLES[:-1],ANGLES[1:]):
            take=sel&(theta>=lo)&(theta<hi)
            entry["by_zenith_deg"][f"{lo}-{hi}"]=describe(residual[take],0.)
        result[f"{i+1}{j+1}"]=entry
    return result


def summarize(frame,geometry):
    df,mask,theta,bins,z=accepted_view(frame,geometry)
    s=1000*df.s.to_numpy(float)
    mult=np.array([int(m).bit_count() for m in mask])
    methods={}
    for name in ("s","det_s","tim_s"):
        v=1000*df[name].to_numpy(float)
        methods[name]={"all":describe(v),
            "multiplicity":{str(n):describe(v[mult==n]) for n in (2,3,4)},
            "plane_combination":{plane_label(m):describe(v[mask==m]) for m in MASKS},
            "zenith_deg":{label:describe(v[bins==b]) for b,label in enumerate(angle_labels())}}
    cells={}
    for m in MASKS:
        for b,label in enumerate(angle_labels()):
            selected=(mask==m)&(bins==b)
            if selected.any():
                cells[f"{plane_label(m)}:{label}"]=describe(s[selected])
    return {"accepted":len(df),"methods":methods,
            "plane_angle_cells":cells,
            "chord_timing_residual_ps":pair_diagnostics(df,mask,theta,z)}


def angle_labels():
    return [f"{lo}-{hi}" for lo,hi in zip(ANGLES[:-1],ANGLES[1:])]+["90plus"]


def standardize(real,sim,minimum=20):
    """Same observed plane+reconstructed-angle distribution on overlap.

    Real-population weights; cells must have minimum count in each sample.
    This is descriptive standardization, not truth matching or causal proof.
    """
    a,b=real["plane_angle_cells"],sim["plane_angle_cells"]
    cells=[k for k in sorted(a.keys()&b.keys()) if min(a[k]["n"],b[k]["n"])>=minimum]
    nr=sum(a[k]["n"] for k in cells); ns=sum(b[k]["n"] for k in cells)
    if not nr:
        return {"cells":0,"real_count":0,"sim_count":0}
    weights=np.array([a[k]["n"]/nr for k in cells])
    ma=np.array([a[k]["mean"] for k in cells])
    mb=np.array([b[k]["mean"] for k in cells])
    return {"cells":len(cells),"minimum_cell_count":minimum,
            "real_count":nr,"sim_count":ns,
            "real_coverage":nr/real["accepted"],"sim_coverage":ns/sim["accepted"],
            "real_mean":float(weights@ma),"sim_reweighted_mean":float(weights@mb),
            "real_minus_sim":float(weights@(ma-mb)),
            "cells_used":cells}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    hashes={}; result={}
    for arm,(path,ph,mh,rows,accepted) in SOURCES.items():
        manifest=path.with_suffix(".complete.json")
        for p,h in ((path,ph),(manifest,mh)):
            if sha256_file(p)!=h:
                raise ValueError(f"Unexpected saved fitted source {p}")
            hashes[str(p)]=h
        frame,meta=validate_fitted_product(path)
        if frame.shape!=(rows,276) or int(frame.track_fit_accepted.sum())!=accepted:
            raise ValueError(f"Unexpected fitted population {arm}")
        result[arm]=summarize(frame,meta["geometry"])
    report={"reference_ns_per_m":REF,"samples":result,
        "standardized":{arm:standardize(result["experimental"],result[arm]) for arm in ("no_slew","rounded_slew")},
        "input_sha256":hashes,
        "interpretation":"One real acquisition and one shared simulated realization. Signed accepted fits; no positive-only cut. Reconstructed-angle standardization is descriptive; chord residuals mix timing and spatial uncertainty. Nominal SE assumes independent events, not a systematic uncertainty or independent acquisition test."}
    if hashes!={p:sha256_file(p) for p in hashes}:
        raise RuntimeError("Fitted input changed")
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
