"""Task 6 compact topology with explicit independent expected populations."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_2.TASK_6.script_6_compact_topology import compact_topology

def fixture():
    identity = pd.DataFrame({"event_id":[8,2,5],
                             "datetime":pd.to_datetime(["2026-01-01"]*3),
                             "acquisition_type":[1]*3,"param_hash":[""]*3})
    # Event 8 accepts all planes. Event 2 is time-only (no raw charge
    # topology and no reconstructed channels). Event 5 loses planes and
    # fails detector acceptance, but retains measured plane 1.
    masks = [
        (64,np.uint64,[0xffffffffffffffff,0xaaaaaaaaaaaaaaaa,0xffffffffffffffff],[0xffffffffffffffff]*3),
        (32,np.uint32,[0xffffffff,0,0xffffffff],[0xffffffff]*3),
        (16,np.uint16,[0xffff,0,0xffff],[0xffff,0xffff,0xff]),
        (4,np.uint8,[15,0,3],[15,15,1]),
        (1,np.uint8,[1,0,1],[1,1,0]),
    ]
    frames=[]
    for width,dtype,pre,filt in masks:
        frame=identity.copy()
        p,f=np.asarray(pre,dtype=dtype),np.asarray(filt,dtype=dtype)
        for label,values in (("pre",p),("filter",f),("pos",p&f)):
            frame[f"activity_{width}bit_{label}"]=values
        frames.append(frame)
    return frames

def test_counts_and_migration_match_independent_population():
    frames=fixture()
    out=compact_topology([frame.iloc[::-1] if i<4 else frame for i,frame in enumerate(frames)])
    assert out["plane_counts"]["tt_task0_raw"] == {"0":1,"1234":2}
    assert out["plane_counts"]["tt_task2_cal"] == {"0":1,"12":1,"1234":1}
    assert out["plane_counts"]["tt_task4_fit"] == {"0":1,"1":1,"1234":1}
    assert out["plane_counts"]["tt_task4_accepted"] == {"0":2,"1234":1}
    assert out["unavailable_stages"] == []
    migration=np.asarray(out["migration_counts"]["tt_task4_fit__tt_task4_accepted"])
    assert migration.sum()==3
    assert migration[1,0]==1
    assert migration[15,15]==1
    assert migration[0,0]==1
    assert out["strip_patterns"]["pos_strip_activity_in_accepted_planes"]["mask_counts"] == {"0":1,"15":1,"65535":1}

@pytest.mark.parametrize("defect,message",[
    ("missing","Missing or duplicate"),
    ("identity","Event identity mismatch"),
    ("population","Event population mismatch"),
    ("local","Local activity relation mismatch"),
    ("transition","Task 2 POS to Task 3 PRE mismatch"),
    ("trigger","Require coincidence population"),
])
def test_bad_input_rejected(defect,message):
    frames=fixture()
    if defect=="missing": frames[0]=frames[0].drop(columns="param_hash")
    if defect=="identity": frames[0].loc[0,"param_hash"]="other"
    if defect=="population": frames[0].loc[0,"event_id"]=99
    if defect=="local": frames[3].loc[2,"activity_4bit_pos"]=np.uint8(3)
    if defect=="transition": frames[3].loc[2,"activity_4bit_pre"]=np.uint8(1)
    if defect=="trigger": frames[0].loc[0,"acquisition_type"]=2
    with pytest.raises(ValueError,match=message):
        compact_topology(frames)

def test_empty_acquisition():
    out=compact_topology([frame.iloc[:0] for frame in fixture()])
    assert out["plane_counts"]["tt_task4_fit"]=={}
    assert np.asarray(out["migration_counts"]["tt_task4_fit__tt_task4_accepted"]).sum()==0
