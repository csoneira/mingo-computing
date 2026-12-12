"""Task 2: calibrated strip charge, timing, activity and projected topology."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import plt,STRIPS,_save,_hist,_overlay,activity_plot,plane_combinations,read_task,task_main
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import bit_support
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import element_correlations
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity


def render(view,output,*,element_patterns=False):
    strip_cols=tuple(f"{k}_{v}_cal" for k in STRIPS for v in ("qsum","qdif","tsum","tdif"))
    strips,values=read_task(view,2,strip_cols)
    activity_plot(2,values,output)
    pre,_,pos=values
    plane_combinations(reconstruction_input_activity(pre,3),reconstruction_input_activity(pos,3),2,output)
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

    element_correlations(strips,STRIPS,("qsum_cal","qdif_cal","tsum_cal","tdif_cal"),
                         ("Qsum (cal.)","Qdif (cal.)","Tsum (ns)","Tdif (ns)"),
                         b,reconstruction_input_activity(pos,3),output,
                         f"Task 2 | {view.name}",element_patterns=element_patterns)


if __name__=="__main__":
    task_main(2,render,__doc__)
