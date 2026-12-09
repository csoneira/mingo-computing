"""Only stateless helpers shared by independent task plotting commands."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .completed import CompletedAcquisition,WIDTHS,PREFIXES,IDENTITY,bit_support,masks,fresh_output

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



def read_task(view,task,columns=(),*,product=None):
    width=WIDTHS[task]
    product=PREFIXES[task] if product is None else product
    frame=view.read(product,(*IDENTITY,*columns,*(f"activity_{width}bit_{k}" for k in ("pre","filter","pos"))))
    return frame,masks(frame,task)


def activity_plot(task,values,output):
    pre,_,pos=values
    width=WIDTHS[task]
    a,b=bit_support(pre,width),bit_support(pos,width)
    n,m=a.sum(axis=0),b.sum(axis=0)
    x=np.arange(width)
    fig,ax=plt.subplots(figsize=(max(7,width*.23),4))
    ax.bar(x-.2,n,.4,label="PRE")
    ax.bar(x+.2,m,.4,label="POS")
    ax.set(title=f"Task {task}: {width}-bit activity",ylabel="Events",xlabel="Packed bit index (LSB=0)")
    ax.legend()
    _save(fig,output,"activity_before_after.png")
    retention=np.divide(m,n,out=np.full(width,np.nan),where=n!=0)
    pd.DataFrame({"task":task,"bit":x,"pre_count":n,"pos_count":m,
                  "conditional_retention":retention}).to_csv(output/"activity_counts.csv",index=False)


def plane_combinations(pre,pos,task,output):
    fig,ax=plt.subplots(figsize=(12,4))
    x=np.arange(16)
    ax.bar(x-.2,np.bincount(pre,minlength=16),.4,label="PRE")
    ax.bar(x+.2,np.bincount(pos,minlength=16),.4,label="POS")
    ax.set_xticks(x,[f"{n:04b}"[::-1] for n in x])
    ax.set(title=f"Task {task}: plane combinations (P1–P4)",ylabel="Events")
    ax.legend()
    _save(fig,output,"plane_combinations.png")


def task_main(task,render,description):
    parser=argparse.ArgumentParser(description=description)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--acquisition",required=True)
    parser.add_argument("--output",type=Path,required=True)
    if task==0:
        parser.add_argument("--population",choices=("raw","selftrigger_raw","auxiliary"),default="raw")
    args=parser.parse_args()
    view=CompletedAcquisition(args.root,args.acquisition,task=task)
    output=fresh_output(args.output,view.root)
    output.mkdir()
    if task==0:
        render(view,output,product=args.population)
    else:
        render(view,output)
    view.verify_unchanged()
