"""Task 2: calibrated strip charge, timing, activity and projected topology."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import plt,STRIPS,_save,_hist,_overlay,activity_plot,plane_combinations,read_task,task_main
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import bit_support
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import element_correlations
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_profile import GROUPS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity


def render(view,output,*,groups=None):
    groups=set(GROUPS[2] if groups is None else groups)
    correlation_groups={"element_correlations","pattern_correlations","element_pattern_correlations"}
    needed=tuple(v for v in ("qsum","qdif","tsum","tdif") if f"strip_{v}" in groups or groups&correlation_groups)
    strip_cols=tuple(f"{k}_{v}_cal" for k in STRIPS for v in needed)
    strips,values=read_task(view,2,strip_cols)
    if "activity_before_after" in groups:
        activity_plot(2,values,output)
    pre,_,pos=values
    if "plane_combinations" in groups:
        plane_combinations(reconstruction_input_activity(pre,3),reconstruction_input_activity(pos,3),2,output)
    if not needed:
        return
    a,b=bit_support(pre,16),bit_support(pos,16)
    for var in ("qsum","tdif","tsum","qdif"):
        if f"strip_{var}" not in groups:
            continue
        fig,axes=plt.subplots(4,4,figsize=(15,11))
        for j,key in enumerate(STRIPS):
            ax=axes.flat[j]
            col=f"{key}_{var}_cal"
            _overlay(ax,strips.loc[a[:,j],col],strips.loc[b[:,j],col],var)
            ax.set_title(key)
        fig.suptitle(f"Task 2 calibrated {var}: before/after local filter")
        _save(fig,output,f"strip_{var}.png")

    if groups&correlation_groups:
        element_correlations(strips,STRIPS,("qsum_cal","qdif_cal","tsum_cal","tdif_cal"),
                             ("Qsum (cal.)","Qdif (cal.)","Tsum (ns)","Tdif (ns)"),
                             b,reconstruction_input_activity(pos,3) if groups&{"pattern_correlations","element_pattern_correlations"} else None,output,
                             f"Task 2 | {view.name}",elements="element_correlations" in groups,
                             patterns="pattern_correlations" in groups,element_patterns="element_pattern_correlations" in groups)


if __name__=="__main__":
    task_main(2,render,__doc__)
