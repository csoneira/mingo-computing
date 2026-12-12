"""Task 4: final tracks, nominal fit quality and actual TimTrack residuals."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import plt,STRIPS,_save,_hist,_overlay,activity_plot,plane_combinations,read_task,task_main
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import bit_support
import pandas as pd
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import align
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import track_correlations
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_profile import GROUPS


def render(view,output,*,groups=None):
    groups=set(GROUPS[4] if groups is None else groups)
    columns=[]
    if groups-{"activity_before_after"}:
        columns.append("track_fit_accepted")
    if "track_distributions" in groups:
        columns.extend(("x0","y0","t0","s","xp","yp"))
    if "track_quality" in groups:
        columns.extend(("track_chi2","track_ndf"))
    if "track_correlations" in groups:
        columns.extend(("x0","y0","xp","yp","s"))
    fitted,values=read_task(view,4,tuple(dict.fromkeys(columns)))
    if "activity_before_after" in groups:
        activity_plot(4,values,output)
    if not columns:
        return
    accepted=fitted.track_fit_accepted.to_numpy()
    if accepted.dtype!=bool:
        raise ValueError("Invalid track acceptance flag")
    if "track_correlations" in groups:
        topology=view.track_plane_topology(fitted) if "by_plane_combination" in groups else None
        track_correlations(fitted,accepted,("X0 (mm)","Y0 (mm)","xp","yp","s (ns/mm)"),
                           ("x0","y0","xp","yp","s"),output,f"Task 4 | {view.name}",topology)
    if "track_distributions" in groups:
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
    if "track_quality" in groups:
        fig,axes=plt.subplots(1,2,figsize=(12,4))
        chi=fitted.loc[accepted,"track_chi2"].to_numpy(dtype=float)
        chi=chi[np.isfinite(chi)]
        positive=accepted&(fitted.track_ndf>0)
        reduced=(fitted.loc[positive,"track_chi2"]/fitted.loc[positive,"track_ndf"]).to_numpy(dtype=float)
        reduced=reduced[np.isfinite(reduced)]
        chi_edges=np.histogram_bin_edges(chi,bins=60) if len(chi) else None
        reduced_edges=np.histogram_bin_edges(reduced,bins=60) if len(reduced) else None
        for ndf in sorted(fitted.loc[accepted,"track_ndf"].dropna().unique()):
            subset=accepted&(fitted.track_ndf==ndf)
            _hist(axes[0],fitted.loc[subset,"track_chi2"],f"NDF={ndf:g}",chi_edges)
            if ndf>0:
                _hist(axes[1],fitted.loc[subset,"track_chi2"]/ndf,f"NDF={ndf:g}",reduced_edges)
        axes[0].set_xlabel("Final weighted residual sum")
        axes[1].set_xlabel("Final chi2 / nominal NDF (>0)")
        for ax in axes:
            if ax.has_data():
                ax.legend()
        _save(fig,output,"track_quality.png")
    if groups & {"timtrack_res","timtrack_ext_res"}:
        kinds=tuple(k for k in ("res","ext_res") if "timtrack_"+k in groups)
        residuals=tuple(f"tim_{kind}_{axis}_{plane}" for kind in kinds for axis in ("x","y","t") for plane in range(1,5))
        science=align(fitted,view.read("fitted_science",residuals))
        statistics=[]
        for kind in kinds:
            fig,axes=plt.subplots(3,4,figsize=(15,9))
            for i,axis in enumerate(("x","y","t")):
                for j in range(4):
                    key=f"tim_{kind}_{axis}_{j+1}"
                    data=science[key].to_numpy(dtype=float)
                    if np.isinf(data).any():
                        raise ValueError(f"Nonfinite residual: {key}")
                    data=data[accepted&np.isfinite(data)]
                    ax=axes[i,j]
                    _hist(ax,data,"accepted final tracks")
                    ax.set_title(f"Plane {j+1}, n={len(data)}")
                    ax.set_xlabel(f"{axis.upper()} residual ({'ns' if axis=='t' else 'mm'})")
                    median=float(np.median(data)) if len(data) else np.nan
                    mad=float(np.median(np.abs(data-median))) if len(data) else np.nan
                    statistics.append({"residual":key,"n":len(data),"median":median,"mad":mad,
                                       "rms":float(np.sqrt(np.mean(data**2))) if len(data) else np.nan})
            fig.suptitle("Actual TimTrack "+("ordinary" if kind=="res" else "leave-one-out")+" residuals")
            _save(fig,output,f"timtrack_{kind}.png")
        pd.DataFrame(statistics).to_csv(output/"residual_summary.csv",index=False)
    view.verify_unchanged()


if __name__=="__main__":
    task_main(4,render,__doc__)
