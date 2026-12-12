"""Task 0: raw endpoint activity, charge and time; one trigger population."""
import numpy as np
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_common import plt,STRIPS,_save,_hist,_overlay,activity_plot,plane_combinations,read_task,task_main
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import bit_support
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_profile import GROUPS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS


def render(view,output,*,product="raw",groups=None):
    groups=set(GROUPS[0] if groups is None else groups)
    distributions=bool(groups & {"raw_endpoint_charge","raw_endpoint_time"})
    raw,values=read_task(view,0,MEASUREMENT_COLUMNS if distributions else (),product=product)
    if "activity_before_after" in groups:
        activity_plot(0,values,output)
    if not distributions:
        return
    pre,_,pos=values
    a,b=bit_support(pre,64),bit_support(pos,64)
    for var,description in (("q","charge"),("t","time")):
        if f"raw_endpoint_{description}" not in groups:
            continue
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


if __name__=="__main__":
    task_main(0,render,__doc__)
