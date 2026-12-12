"""Task 3: plane activity, combinations, charge and measured hit maps."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import plt,STRIPS,_save,_hist,_overlay,activity_plot,plane_combinations,read_task,task_main
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import bit_support
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import element_correlations


def render(view,output,*,element_patterns=False):
    plane_cols=tuple(f"p{p}_{v}" for p in range(1,5) for v in ("xpos","ypos","tsum","qsum"))
    listed,values=read_task(view,3,plane_cols)
    activity_plot(3,values,output)
    plane_combinations(values[0],values[2],3,output)
    a,b=bit_support(values[0],4),bit_support(values[2],4)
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

    element_correlations(listed,tuple(f"p{p}" for p in range(1,5)),("xpos","ypos","tsum","qsum"),
                         ("X (mm)","Y (mm)","Tsum (ns)","Qsum (cal.)"),
                         b,values[2],output,f"Task 3 | {view.name}",element_patterns=element_patterns)


if __name__=="__main__":
    task_main(3,render,__doc__)
