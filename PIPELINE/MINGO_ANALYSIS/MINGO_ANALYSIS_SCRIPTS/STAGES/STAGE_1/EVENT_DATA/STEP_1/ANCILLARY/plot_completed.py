"""First bounded set of legacy-inspired plots, from completed data only."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .completed import CompletedAcquisition,WIDTHS,PREFIXES,IDENTITY,align,bit_support,masks,fresh_output

# Reuse only the pure scientific projection, never import a task or the guide.
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS

STRIPS=tuple(f"p{p}_s{s}" for p in range(1,5) for s in range(1,5))


def _save(fig,output,name):
    try:
        fig.tight_layout()
        fig.savefig(output/name,dpi=130)
    finally:
        plt.close(fig)


def _hist(ax,values,label,edges=None):
    v=np.asarray(values,dtype=float)
    v=v[np.isfinite(v)]
    if not len(v):
        return
    ax.hist(v,bins=edges if edges is not None else 60,histtype="step",label=f"{label} (n={len(v)})")


def _overlay(ax,pre,pos,label):
    # Identical bins and absolute counts, no silent clipping or normalization.
    pre=np.asarray(pre,dtype=float)
    pre=pre[np.isfinite(pre)]
    if not len(pre):
        ax.text(.5,.5,"No finite PRE data",ha="center",transform=ax.transAxes)
    else:
        edges=np.histogram_bin_edges(pre,bins=60)
        _hist(ax,pre,"PRE",edges)
        _hist(ax,pos,"POS",edges)
        ax.legend(fontsize=7)
    ax.set_xlabel(label)


def _activity(views,output):
    fig,axes=plt.subplots(5,1,figsize=(14,12),squeeze=False)
    rows=[]
    for task,(pre,condition,pos) in enumerate(views):
        width=WIDTHS[task]
        a,b=bit_support(pre,width),bit_support(pos,width)
        x=np.arange(width)
        ax=axes[task,0]
        ax.bar(x-.2,a.sum(axis=0),.4,label="PRE")
        ax.bar(x+.2,b.sum(axis=0),.4,label="POS")
        ax.set(title=f"Task {task}: {width}-bit activity",ylabel="Events",xlabel="Packed bit index")
        ax.legend()
        for k,(n,m) in enumerate(zip(a.sum(axis=0),b.sum(axis=0))):
            rows.append({"task":task,"bit":k,"pre_count":int(n),"pos_count":int(m),
                         "conditional_retention":float(m/n) if n else np.nan})
    _save(fig,output,"activity_before_after.png")
    pd.DataFrame(rows).to_csv(output/"activity_counts.csv",index=False)

    fig,axes=plt.subplots(2,1,figsize=(12,7))
    for task,ax in zip((2,3),axes):
        pre,_,pos=views[task]
        # Convert accepted strips to plane topology using OR; no stored aliases.
        if task==2:
            pre=reconstruction_input_activity(pre,3)
            pos=reconstruction_input_activity(pos,3)
        x=np.arange(16)
        ax.bar(x-.2,np.bincount(pre,minlength=16),.4,label="PRE")
        ax.bar(x+.2,np.bincount(pos,minlength=16),.4,label="POS")
        ax.set_xticks(x,[f"{n:04b}" for n in x])
        ax.set(title=f"Task {task}: plane combinations (P4…P1)",ylabel="Events")
        ax.legend()
    _save(fig,output,"plane_combinations.png")


def render(view,output):
    # One acquisition at a time; column projection, exact event alignment.
    raw=view.read("raw",(*IDENTITY,*MEASUREMENT_COLUMNS,*(f"activity_64bit_{k}" for k in ("pre","filter","pos"))))
    frames=[raw]
    views=[masks(raw,0)]
    for task in range(1,5):
        width=WIDTHS[task]
        frame=align(raw,view.read(PREFIXES[task],(*IDENTITY,*(f"activity_{width}bit_{k}" for k in ("pre","filter","pos")))))
        values=masks(frame,task)
        if not np.array_equal(values[0],reconstruction_input_activity(views[-1][2],task)):
            raise ValueError(f"Task {task} predecessor PRE mismatch")
        frames.append(frame)
        views.append(values)
    _activity(views,output)
    pre,_,pos=views[0]
    a,b=bit_support(pre,64),bit_support(pos,64)
    for var,description in (("q","charge"),("t","time")):
        fig,axes=plt.subplots(4,4,figsize=(16,12))
        for j,key in enumerate(STRIPS):
            ax=axes.flat[j]
            columns=[f"{key}_e{end}_{var}" for end in ("f","b")]
            values=[raw.loc[a[:,MEASUREMENT_COLUMNS.index(col)],col].to_numpy(dtype=float) for col in columns]
            combined=np.concatenate(values)
            combined=combined[np.isfinite(combined)]
            edges=np.histogram_bin_edges(combined,bins=60) if len(combined) else None
            for end,col in zip(("f","b"),columns):
                bit=MEASUREMENT_COLUMNS.index(col)
                _hist(ax,raw.loc[a[:,bit],col],f"{end.upper()} PRE",edges)
                _hist(ax,raw.loc[b[:,bit],col],f"{end.upper()} POS",edges)
            ax.set_title(key)
            if ax.has_data():
                ax.legend(fontsize=6)
        fig.suptitle(f"Raw endpoint {description} distributions")
        _save(fig,output,f"raw_endpoint_{description}.png")

    strip_cols=tuple(f"{k}_{v}_cal" for k in STRIPS for v in ("qsum","qdif","tsum","tdif"))
    strips=align(raw,view.read("calibrated",strip_cols))
    pre,_,pos=views[2]
    a,b=bit_support(pre,16),bit_support(pos,16)
    for var in ("qsum","tdif","tsum","qdif"):
        fig,axes=plt.subplots(4,4,figsize=(15,11))
        for j,key in enumerate(STRIPS):
            ax=axes.flat[j]
            col=f"{key}_{var}_cal"
            _overlay(ax,strips.loc[a[:,j],col],strips.loc[b[:,j],col],var)
            ax.set_title(key)
        fig.suptitle(f"Task 2 calibrated {var}: before/after local filter")
        _save(fig,output,f"strip_{var}.png")
    plane_cols=tuple(f"p{p}_{v}" for p in range(1,5) for v in ("xpos","ypos","qsum"))
    listed=align(raw,view.read("listed",plane_cols))
    a,b=bit_support(views[3][0],4),bit_support(views[3][2],4)
    fig,axes=plt.subplots(2,4,figsize=(16,7))
    for j in range(4):
        p=j+1
        _overlay(axes[0,j],listed.loc[a[:,j],f"p{p}_qsum"],listed.loc[b[:,j],f"p{p}_qsum"],"Qsum")
        x=listed.loc[b[:,j],f"p{p}_xpos"]
        y=listed.loc[b[:,j],f"p{p}_ypos"]
        keep=np.isfinite(x)&np.isfinite(y)
        if keep.any():
            axes[1,j].hist2d(x[keep],y[keep],bins=50)
        axes[0,j].set_title(f"Plane {p}")
        axes[1,j].set(xlabel="X (mm)",ylabel="Y (mm)",title=f"POS hit map, n={int(keep.sum())}")
    _save(fig,output,"plane_charge_and_hit_maps.png")

    fitted=align(raw,view.read("fitted",("x0","y0","t0","s","xp","yp","track_fit_accepted","track_chi2","track_ndf")))
    accepted=fitted.track_fit_accepted.to_numpy()
    if accepted.dtype!=bool:
        raise ValueError("Invalid track acceptance flag")
    fig,axes=plt.subplots(2,4,figsize=(15,7))
    for ax,key in zip(axes.flat,("x0","y0","t0","s","xp","yp")):
        _hist(ax,fitted.loc[accepted,key],"accepted tracks")
        ax.set_xlabel(key)
    theta=np.degrees(np.arctan(np.hypot(fitted.xp,fitted.yp)))
    phi=np.degrees(np.arctan2(fitted.yp,fitted.xp))
    for ax,v,label in ((axes.flat[6],theta,"Zenith magnitude (deg)"),(axes.flat[7],phi,"Slope azimuth (deg)")):
        _hist(ax,v[accepted],"accepted tracks")
        ax.set_xlabel(label)
    fig.suptitle("Published final track parameters")
    _save(fig,output,"track_distributions.png")

    fig,axes=plt.subplots(1,2,figsize=(12,4))
    n=b.sum(axis=1)
    chi=fitted.loc[accepted,"track_chi2"].to_numpy(dtype=float)
    chi=chi[np.isfinite(chi)]
    positive=accepted&(fitted.track_ndf>0)
    reduced=(fitted.loc[positive,"track_chi2"]/fitted.loc[positive,"track_ndf"]).to_numpy(dtype=float)
    reduced=reduced[np.isfinite(reduced)]
    chi_edges=np.histogram_bin_edges(chi,bins=60) if len(chi) else None
    reduced_edges=np.histogram_bin_edges(reduced,bins=60) if len(reduced) else None
    for count in (2,3,4):
        subset=accepted&(n==count)
        _hist(axes[0],fitted.loc[subset,"track_chi2"],f"{count} planes",chi_edges)
        valid=subset&(fitted.track_ndf>0)
        _hist(axes[1],fitted.loc[valid,"track_chi2"]/fitted.loc[valid,"track_ndf"],f"{count} planes",reduced_edges)
    axes[0].set_xlabel("Final weighted residual sum")
    axes[1].set_xlabel("Final chi2 / nominal NDF (>0)")
    for ax in axes:
        if ax.has_data():
            ax.legend()
    _save(fig,output,"track_quality.png")

    residuals=tuple(f"tim_{kind}_{axis}_{p}" for kind in ("res","ext_res") for axis in ("x","y","t") for p in range(1,5))
    science=align(raw,view.read("fitted_science",residuals))
    statistics=[]
    for kind in ("res","ext_res"):
        fig,axes=plt.subplots(3,4,figsize=(15,9))
        for i,axis in enumerate(("x","y","t")):
            for j in range(4):
                key=f"tim_{kind}_{axis}_{j+1}"
                values=science[key].to_numpy(dtype=float)
                if np.isinf(values).any() or np.any(np.isfinite(values)&~b[:,j]):
                    raise ValueError(f"Invalid residual support: {key}")
                values=values[accepted&np.isfinite(values)]
                ax=axes[i,j]
                _hist(ax,values,"accepted final tracks")
                ax.set_title(f"Plane {j+1}, n={len(values)}")
                ax.set_xlabel(f"{axis.upper()} residual ({'ns' if axis=='t' else 'mm'})")
                median=float(np.median(values)) if len(values) else np.nan
                mad=float(np.median(np.abs(values-median))) if len(values) else np.nan
                statistics.append({"residual":key,"n":len(values),"median":median,"mad":mad,
                                   "rms":float(np.sqrt(np.mean(values**2))) if len(values) else np.nan})
        fig.suptitle("Actual TimTrack "+("ordinary" if kind=="res" else "leave-one-out")+" residuals")
        _save(fig,output,f"timtrack_{kind}.png")
    pd.DataFrame(statistics).to_csv(output/"residual_summary.csv",index=False)
    view.verify_unchanged()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--acquisition",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    view=CompletedAcquisition(args.root,args.acquisition)
    output=fresh_output(args.output,view.root)
    output.mkdir()
    render(view,output)


if __name__=="__main__":
    main()
