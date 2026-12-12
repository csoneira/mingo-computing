"""Task 1: channel activity and accepted channel Q/T distributions."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import plt,STRIPS,_save,_hist,_overlay,activity_plot,plane_combinations,read_task,task_main
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import bit_support
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS,CHANNEL_KEYS


def render(view,output):
    data,values=read_task(view,1,MEASUREMENT_COLUMNS)
    activity_plot(1,values,output)
    a,b=bit_support(values[0],32),bit_support(values[2],32)
    # Q and T share the local channel acceptance mask, not a raw mask.
    for var in ("q","t"):
        fig,axes=plt.subplots(4,8,figsize=(20,10))
        for bit,(plane,side,strip) in enumerate(CHANNEL_KEYS):
            ax=axes.flat[bit]
            column=f"p{plane}_s{strip}_e{side.lower()}_{var}"
            _overlay(ax,data.loc[a[:,bit],column],data.loc[b[:,bit],column],var.upper())
            ax.set_title(f"P{plane} S{strip} {side}")
        fig.suptitle("Task 1 channel distributions on local PRE/POS support")
        _save(fig,output,f"channel_{var}.png")


if __name__=="__main__":
    task_main(1,render,__doc__)
