"""Only stateless helpers shared by independent task plotting commands."""
import argparse
from contextvars import ContextVar
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .completed import CompletedAcquisition,WIDTHS,PREFIXES,IDENTITY,bit_support,masks,fresh_output
from .plot_profile import load_profile

STRIPS=tuple(f"p{p}_s{s}" for p in range(1,5) for s in range(1,5))
FORMATS=ContextVar("plot_formats",default=("png",))

def _save(fig,output,name):
    try:
        fig.tight_layout()
        for extension in FORMATS.get():
            fig.savefig(output/Path(name).with_suffix("."+extension),dpi=130)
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
    parser.add_argument("--config",type=Path)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--acquisition",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    profile=load_profile(task,args.config)
    if profile.mode=="none" or not profile.groups:
        return
    view=CompletedAcquisition(args.root,args.acquisition,task=task)
    output=fresh_output(args.output,view.root)
    output.mkdir()
    token=FORMATS.set(profile.formats)
    try:
        if task==0:
            render(view,output,product=profile.population,groups=profile.groups)
        elif task in (2,3):
            render(view,output,groups=profile.groups)
        elif task==4:
            render(view,output,groups=profile.groups)
        else:
            render(view,output,groups=profile.groups)
    finally:
        FORMATS.reset(token)
    view.verify_unchanged()


# Diagonal histograms and lower triangular hexbin counts. Inspired by the
# historical Task4 plot_hexbin_matrix, without its zero-value exclusion.
def matrix_limits(values):
    """Fixed full finite support, shared across every subgroup of a family."""
    values=np.asarray(values,dtype=float)
    if values.ndim!=2:
        raise ValueError("Require rows by variables")
    if np.isinf(values).any():
        raise ValueError("Infinite scientific magnitude")
    limits=[]
    for column in values.T:
        finite=column[np.isfinite(column)]
        if len(finite):
            lo,hi=float(finite.min()),float(finite.max())
            if lo==hi:
                pad=max(abs(lo)*.05,1e-9)
                lo,hi=lo-pad,hi+pad
            else:
                pad=.005*(hi-lo)
                lo,hi=lo-pad,hi+pad
        else:
            lo,hi=-1.,1.
        limits.append((lo,hi))
    return limits


def pair_summary(x,y):
    """Pairwise finite rows, including legitimate zero values."""
    x,y=np.asarray(x,dtype=float),np.asarray(y,dtype=float)
    keep=np.isfinite(x)&np.isfinite(y)
    x,y=x[keep],y[keep]
    r=np.nan
    if len(x)>=3 and np.ptp(x)>0 and np.ptp(y)>0:
        r=float(np.corrcoef(x,y)[0,1])
    return x,y,r


def hexbin_matrix(values,labels,limits,title,output,name,*,bins=40):
    """Count histograms and 2D hexbins on identical physical ranges.

    No magnitude cuts or downsampling. Pairwise NaN handling. The common
    per-figure logarithmic colorbar measures counts per occupied hexagon.
    """
    from matplotlib.colors import LogNorm
    values=np.asarray(values,dtype=float)
    n=len(labels)
    if (values.ndim!=2 or values.shape[1]!=n or len(limits)!=n
            or n<2 or np.isinf(values).any()):
        raise ValueError("Invalid matrix data")
    fig,axes=plt.subplots(n,n,figsize=(2.65*n+1,2.5*n),squeeze=False,
                          layout="constrained")
    cells=[]
    stats=[]
    try:
        for i in range(n):
            for j in range(n):
                ax=axes[i,j]
                if i<j:
                    ax.set_axis_off()
                    continue
                lo,hi=limits[j]
                ax.set_xlim(lo,hi)
                if i==j:
                    v=values[:,j]
                    v=v[np.isfinite(v)]
                    ax.hist(v,bins=np.linspace(lo,hi,bins+1),histtype="step",color="C0")
                    ax.set_title(f"{labels[j]} | n={len(v):,}",fontsize=9)
                    ax.set_ylabel("Count",fontsize=8)
                    stats.append({"x":labels[j],"y":labels[j],"n":len(v),"pearson_r":np.nan})
                else:
                    ylo,yhi=limits[i]
                    x,y,r=pair_summary(values[:,j],values[:,i])
                    ax.set_ylim(ylo,yhi)
                    if len(x):
                        cell=ax.hexbin(x,y,gridsize=bins,extent=(lo,hi,ylo,yhi),
                                       mincnt=1,cmap="turbo",linewidths=0)
                        cells.append(cell)
                    else:
                        ax.text(.5,.5,"No finite pairs",ha="center",va="center",transform=ax.transAxes,fontsize=8)
                    rlabel=f"{r:.3f}" if np.isfinite(r) else "undefined"
                    ax.set_title(f"n={len(x):,} | r={rlabel}",fontsize=8)
                    stats.append({"x":labels[j],"y":labels[i],"n":len(x),"pearson_r":r})
                    if j==0:
                        ax.set_ylabel(labels[i])
                if i==n-1:
                    ax.set_xlabel(labels[j])
                elif i!=j:
                    ax.tick_params(labelbottom=False)
                if j!=0 and i!=j:
                    ax.tick_params(labelleft=False)
                ax.tick_params(labelsize=8)
        if cells:
            maximum=max(float(np.max(c.get_array())) for c in cells)
            norm=LogNorm(vmin=1,vmax=max(2,maximum))
            for cell in cells:
                cell.set_norm(norm)
            fig.colorbar(cells[0],ax=[axes[i,j] for i in range(n) for j in range(i+1)],
                         shrink=.75,label="Count per hexagon (log scale)")
        fig.suptitle(title,fontsize=12)
        for extension in FORMATS.get():
            fig.savefig(output/Path(name).with_suffix("."+extension),dpi=130)
    finally:
        plt.close(fig)
    return stats


def pattern_label(code):
    """Physical P1,P2,P3,P4 order; packed bit 0 is P1."""
    if not 0<=int(code)<=15:
        raise ValueError("Invalid plane combination")
    return f"{int(code):04b}"[::-1]


def element_matrix_data(frame,keys,variables,support):
    """Return event x detector element x variable, retaining identity by axis.

    Each element contributes one row per accepted hit, never cross-pair
    values from distinct strips or planes. Inactive finite data are excluded.
    """
    support=np.asarray(support)
    if support.dtype!=bool or support.shape!=(len(frame),len(keys)):
        raise ValueError("Invalid detector element support")
    columns=[f"{key}_{var}" for key in keys for var in variables]
    values=frame[columns].to_numpy(dtype=float).reshape(len(frame),len(keys),len(variables))
    if not np.isfinite(values[support]).all():
        raise ValueError("Nonfinite accepted detector magnitudes")
    return values


def element_correlations(frame,keys,variables,labels,support,topology,output,title,*,elements=True,patterns=True,element_patterns=False):
    """All-pattern per-element matrices plus one pooled hit matrix per pattern.

    Optional detailed matrices per element AND pattern. Pooled samples are
    hit-weighted and explicitly labelled, not event-weighted.
    """
    if patterns or element_patterns:
        topology=np.asarray(topology)
        if topology.dtype!=np.uint8 or topology.shape!=(len(frame),) or np.any(topology>15):
            raise ValueError("Invalid plane topology")
    values=element_matrix_data(frame,keys,variables,support)
    limits=matrix_limits(values[support])
    folder=output/"correlations"
    folder.mkdir()
    stats=[]
    inventory=[]
    def emit(data,filename,selection,events):
        if not len(data):
            return
        inventory.append({"figure":filename,"selection":selection,"events":int(events),"samples":len(data)})
        for row in hexbin_matrix(data,labels,limits,f"{title}: {selection} | {events:,} events; {len(data):,} hits",
                                 folder,filename):
            stats.append({"figure":filename,**row})
    if elements:
        for j,key in enumerate(keys):
            active=support[:,j]
            emit(values[active,j,:],f"element_{key}.png",f"{key}, all patterns",active.sum())
    counts=[]
    # Independently enumerate the support of each selected matrix family.
    # A missing emit() must not disappear from the dispatcher's expectations.
    support_counts=[]
    if elements or element_patterns:
        support_counts.extend(("",key,int(support[:,j].sum())) for j,key in enumerate(keys))
    if patterns or element_patterns:
        for code in range(16):
            event=topology==code
            selected=support&event[:,None]
            label=pattern_label(code)
            counts.append({"pattern":label,"packed_code":code,"events":int(event.sum()),"accepted_hits":int(selected.sum())})
            if patterns:
                emit(values[selected],f"pattern_{label}.png",f"P1–P4={label}, pooled accepted hits",event.sum())
            if element_patterns:
                support_counts.extend((label,key,int(selected[:,j].sum())) for j,key in enumerate(keys))
                for j,key in enumerate(keys):
                    active=selected[:,j]
                    emit(values[active,j,:],f"pattern_{label}_{key}.png",f"P1–P4={label}, {key}",active.sum())
    write_matrix_tables(folder,inventory,stats,counts,support_counts)


def write_matrix_tables(folder,inventory,stats,counts,support_counts):
    pd.DataFrame(inventory,columns=("figure","selection","events","samples")).to_csv(folder/"matrix_index.csv",index=False)
    pd.DataFrame(stats,columns=("figure","x","y","n","pearson_r")).to_csv(folder/"pair_statistics.csv",index=False)
    pd.DataFrame(counts,columns=("pattern","packed_code","events","accepted_hits")).to_csv(folder/"pattern_counts.csv",index=False)
    pd.DataFrame(support_counts,columns=("pattern","element","accepted_hits")).to_csv(folder/"matrix_support.csv",index=False)


def track_correlations(frame,accepted,labels,columns,output,title,topology=None):
    """One event per accepted final track; optional exact Task3 POS strata."""
    data=frame[list(columns)].to_numpy(dtype=float)
    if not np.isfinite(data[accepted]).all():
        raise ValueError("Nonfinite accepted final track")
    limits=matrix_limits(data[accepted])
    folder=output/"correlations"
    folder.mkdir()
    stats=[]
    inventory=[]
    def emit(selected,name,selection):
        count=int(selected.sum())
        if not count:
            return
        inventory.append({"figure":name,"selection":selection,"events":count,"samples":count})
        for row in hexbin_matrix(data[selected],labels,limits,f"{title}: {selection} | {count:,} tracks",folder,name):
            stats.append({"figure":name,**row})
    emit(accepted,"tracks_all.png","all accepted final tracks")
    counts=[]
    if topology is not None:
        topology=np.asarray(topology)
        if topology.dtype!=np.uint8 or topology.shape!=accepted.shape or np.any(topology>15):
            raise ValueError("Invalid track plane topology")
        for code in range(16):
            selected=accepted&(topology==code)
            label=pattern_label(code)
            counts.append({"pattern":label,"packed_code":code,"events":int((topology==code).sum()),
                           "accepted_hits":int(selected.sum())})
            emit(selected,f"pattern_{label}.png",f"P1–P4={label}, accepted tracks")
    write_matrix_tables(folder,inventory,stats,counts,[("","tracks_all",int(accepted.sum()))])
