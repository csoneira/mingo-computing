#!/usr/bin/env python3
"""Read-only slowness histograms and tail influence from the three S005 lakes.

All accepted signed observations are included; trimming is diagnostic only.
Plots use common fixed bin edges and normalize to the full group population,
even when displaying only the central region. No reconstruction or cuts.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from S005_lake_slowness import SOURCES,REF,MASKS,accepted_view,describe,plane_label
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    validate_fitted_product,sha256_file,
)

EDGES=np.linspace(-150.,150.,1201)
TRIMS=(0.,.01,.025,.05,.10)
DISTANCES=(2.,5.,10.,20.)


def histogram(x,edges=EDGES):
    x=np.asarray(x,float)
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite slowness")
    counts,_=np.histogram(x,bins=edges)
    under=int((x<edges[0]).sum())
    over=int((x>edges[-1]).sum())
    if int(counts.sum())+under+over!=len(x):
        raise AssertionError("Histogram population mismatch")
    return {"n":len(x),"counts":counts.tolist(),"underflow":under,"overflow":over}


def tail_statistics(x):
    x=np.sort(np.asarray(x,float))
    n=len(x)
    if not n:
        return {"n":0}
    out=describe(x)
    out["trim_sensitivity"]={}
    for fraction in TRIMS:
        k=int(n*fraction)
        kept=x[k:n-k]
        out["trim_sensitivity"][str(fraction)]={"n":len(kept),"mean":float(kept.mean()),
            "bias":float(kept.mean()-REF),"low_removed":k,"high_removed":k}
    out["symmetric_distance_diagnostics"]={}
    e=x-REF
    for distance in DISTANCES:
        lo=e<-distance
        hi=e>distance
        mid=~(lo|hi)
        out["symmetric_distance_diagnostics"][str(distance)]={
            "low_n":int(lo.sum()),"high_n":int(hi.sum()),"inside_n":int(mid.sum()),
            "low_contribution_to_mean_bias":float(e[lo].sum()/n),
            "high_contribution_to_mean_bias":float(e[hi].sum()/n),
            "inside_contribution_to_mean_bias":float(e[mid].sum()/n),
            "inside_mean":float(x[mid].mean()) if mid.any() else None}
    return out


def finite_summary(x):
    x=np.asarray(x,float)
    valid=np.isfinite(x)
    return {"n":int(valid.sum()),"missing":int((~valid).sum()),
            "median":float(np.median(x[valid])) if valid.any() else None}


def summarize_lake(frame,geometry):
    df,mask,theta,_,z=accepted_view(frame,geometry)
    s=1000*df.s.to_numpy(float)
    mult=np.array([int(m).bit_count() for m in mask])
    baseline=np.array([z[[i for i in range(4) if m&(1<<i)][-1]]-
                       z[[i for i in range(4) if m&(1<<i)][0]] for m in mask])
    groups={"all":np.ones(len(s),dtype=bool)}
    groups["all_except_P12"]=mask!=3
    groups.update({str(n)+"_planes":mult==n for n in (2,3,4)})
    groups.update({"P"+plane_label(m):mask==m for m in MASKS})
    out={}
    for name,sel in groups.items():
        out[name]={"histogram":histogram(s[sel]),"statistics":tail_statistics(s[sel])}
    # Fixed tail windows are descriptive categories, NOT proposed cuts.
    out["tail_characterization"]={}
    for distance in (5.,10.):
        for label,sel in (("lower",s<REF-distance),("upper",s>REF+distance),
                          ("central",np.abs(s-REF)<=distance)):
            out["tail_characterization"][f"{distance}:{label}"]={
                "n":int(sel.sum()),
                "plane_counts":{plane_label(m):int((sel&(mask==m)).sum()) for m in MASKS},
                "zenith_deg":finite_summary(theta[sel]),
                "z_baseline_mm":finite_summary(baseline[sel]),
                "event_charge":finite_summary(df.event_charge.to_numpy(float)[sel]),
                "abs_method_difference_ns_per_m":finite_summary(1000*np.abs(
                    df.det_s.to_numpy(float)[sel]-df.tim_s.to_numpy(float)[sel]))}
    # Separate exact P1/P2-only tracks from events containing additional planes.
    # A constant electronic offset alone cannot explain a topology-conditioned
    # change without changes in hit/angle/charge populations.
    dt=df.p2_tsum.to_numpy(float)-df.p1_tsum.to_numpy(float)
    dx=df.p2_xpos.to_numpy(float)-df.p1_xpos.to_numpy(float)
    dy=df.p2_ypos.to_numpy(float)-df.p1_ypos.to_numpy(float)
    chord=np.sqrt(dx*dx+dy*dy+(z[1]-z[0])**2)
    residual=1000*(dt-chord/(1000/REF))
    out["p12_chord_residual_ps_by_topology_angle"]={}
    for m in (3,7,11,15):
        entry={}
        for lo,hi in zip((0,10,20,30,45,60),(10,20,30,45,60,90)):
            sel=(mask==m)&(theta>=lo)&(theta<hi)
            entry[f"{lo}-{hi}"]=describe(residual[sel],reference=0.)
        entry["90plus"]=describe(residual[(mask==m)&(theta>=90)],reference=0.)
        entry["all"]=describe(residual[mask==m],reference=0.)
        out["p12_chord_residual_ps_by_topology_angle"][plane_label(m)]=entry
    return out


def plot(result,output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for group in ("all","2_planes","3_planes","4_planes","P12","P23","all_except_P12"):
        for scale in ("central","full"):
            fig,ax=plt.subplots(figsize=(9,5))
            for arm,groups in result.items():
                entry=groups[group]
                h=entry["histogram"]
                if not h["n"]:
                    continue
                density=np.asarray(h["counts"])/(h["n"]*np.diff(EDGES))
                ax.stairs(density,EDGES,label=f"{arm} (N={h['n']})")
            real=result["experimental"][group]["statistics"]
            ax.axvline(REF,linestyle="--",label="1/c")
            if real["n"]:
                ax.axvline(real["mean"],linestyle=":",label="Experimental mean")
                ax.axvline(real["median"],linestyle="-.",label="Experimental median")
            if scale=="central":
                ax.set_xlim(-10,15)
            else:
                ax.set_yscale("log")
                ax.set_xlim(EDGES[0],EDGES[-1])
            ax.set_xlabel("Signed slowness (ns/m)")
            ax.set_ylabel("Probability density (m/ns)")
            ax.set_title(f"{group.replace('_',' ')}: {scale} distribution")
            ax.legend(fontsize=8)
            fig.tight_layout()
            fig.savefig(output/f"{group}_{scale}.png",dpi=150)
            plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError(args.output_dir)
    result={}; hashes={}
    for arm,(path,ph,mh,rows,accepted) in SOURCES.items():
        for p,h in ((path,ph),(path.with_suffix(".complete.json"),mh)):
            if sha256_file(p)!=h:
                raise ValueError(f"Unexpected fitted input {p}")
            hashes[str(p)]=h
        frame,meta=validate_fitted_product(path)
        if frame.shape!=(rows,276) or int(frame.track_fit_accepted.sum())!=accepted:
            raise ValueError("Unexpected fitted population")
        result[arm]=summarize_lake(frame,meta["geometry"])
        if result[arm]["all"]["histogram"]["n"]!=accepted:
            raise ValueError("Accepted population lost")
    if hashes!={p:sha256_file(p) for p in hashes}:
        raise RuntimeError("Input changed")
    args.output_dir.mkdir(parents=False,exist_ok=False)
    report={"reference_ns_per_m":REF,"bin_edges_ns_per_m":EDGES.tolist(),
        "samples":result,"input_sha256":hashes,
        "interpretation":"Full signed accepted distributions. Fixed tails and symmetric rank trimming are sensitivity diagnostics only; no event rejection or calibration change. Samples are one experimental acquisition and two arms of one simulated realization."}
    with (args.output_dir/"histograms.json").open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")
    plot(result,args.output_dir)
    if hashes!={p:sha256_file(p) for p in hashes}:
        raise RuntimeError("Input changed")


if __name__=="__main__":
    main()
