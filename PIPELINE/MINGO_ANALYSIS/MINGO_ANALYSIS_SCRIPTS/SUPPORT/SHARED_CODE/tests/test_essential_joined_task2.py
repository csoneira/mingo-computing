"""Filename-only grouping and preservation of each event's own numerical support."""
from datetime import datetime
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import acquisition_timestamp,ordered_join_members,compatible_run_group
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.COIN_TRIGGER.TASK_2 import script_2_clean_to_cal as task2

A="mi0126317171353"
B="mi0126317172949"


def test_filename_timestamp_and_inclusive_group_span():
    assert acquisition_timestamp(A,"1")==datetime(2026,11,13,17,13,53)
    assert acquisition_timestamp("mi0124366235959","1")==datetime(2024,12,31,23,59,59)
    assert ordered_join_members(["mi0125001000000","mi0124366235959"],"1",2,1/3600)==[1,0]
    assert ordered_join_members(["mi0126317191353",A],"1",2,2.)==[1,0]
    with pytest.raises(ValueError,match="span"):
        ordered_join_members([A,"mi0126317191354"],"1",2,2.)
    with pytest.raises(ValueError,match="span"):
        ordered_join_members([A,"mi0126317184353","mi0126317201353"],"1",3,2.)
    with pytest.raises(ValueError,match="count"):
        ordered_join_members([A,B],"1",1,2.)


@pytest.mark.parametrize("name",["mi0126366000000","mi0126000000000","mi0126317240000",
                                  "mi0126317176060","mi012631717135","mi0126317171353.dat",
                                  "mi0226317171353","mi0126317171353_copy"])
def test_invalid_filename_rejected(name):
    with pytest.raises(ValueError):
        acquisition_timestamp(name,"1")


def test_duplicate_names_and_alias_timestamps_rejected():
    with pytest.raises(ValueError,match="Duplicate"):
        ordered_join_members([A,A],"1",2,2.)
    with pytest.raises(ValueError,match="Ambiguous"):
        ordered_join_members([A,"mi0I26317171353"],"1",2,2.)


def test_group_run_config_checks_intermediate_regime():
    table=pd.DataFrame({"conf":[17],"start":["2026-01-01"],"end":["2026-01-31"],
                        "P1":[0],"P2":[90],"P3":[190],"P4":[420]})
    names=["mi0126001000000","mi0126004000000"]
    assert compatible_run_group(table,names,"1")
    table.loc[1]=[18,"2026-01-02","2026-01-02",0,100,200,420]
    assert not compatible_run_group(table,names,"1")


def test_joined_products_fit_once_and_preserve_local_ids(tmp_path,monkeypatch):
    sources=[tmp_path/f"cleaned_{B}.parquet",tmp_path/f"cleaned_{A}.parquet"]
    outputs=[tmp_path/"out_b",tmp_path/"out_a"]
    run=tmp_path/"run.csv"
    run.write_text("fixture\nconf,start,end,P1,P2,P3,P4\n17,2026-01-01,2026-12-31,0,90,190,420\n")
    policy=tmp_path/"config_step_1.yaml"
    policy.write_text("joined_analysis_files: 2\njoined_analysis_time_tolerance_hours: 2.0\n")
    frames=[]
    for i,source in enumerate(sources):
        bits=np.array([0x11,0x33] if i==0 else [0x33],dtype=np.uint32)
        frames.append(pd.DataFrame({"event_id":np.arange(len(bits),dtype=np.int64),"pos_channel_activity":bits}))
    monkeypatch.setattr(task2,"load_data",lambda source,station:frames[sources.index(source)])
    monkeypatch.setattr(task2,"strip_magnitudes",lambda frame,pre:np.zeros((len(pre),16,4)))
    monkeypatch.setattr(task2,"endpoints",lambda frame,pre:np.zeros((len(pre),16,2,2)))
    calls=[]; saved={}
    def fit(raw,ends,pre,config,geometry,*,progress=None):
        calls.append(pre.copy())
        values=np.broadcast_to(np.arange(len(pre))[:,None,None],raw.shape).copy()
        conditions=np.array([0xFFFF,0xFFFE,0xFFFF],dtype=np.uint16)
        return values,{"fixture":"one fit"},conditions,pre&conditions
    monkeypatch.setattr(task2,"reconstruct_strips",fit)
    monkeypatch.setattr(task2,"validate_activity_patterns",lambda *a,**k:None)
    def save(frame,output,source,path,record,*,keep_previous=False):
        saved[source]=(frame.copy(),record)
    monkeypatch.setattr(task2,"save_data",save)
    config={"geometry_constants":{},"calibration_file":None,"outside_domain_mode":"clip",
            "gate_limits":{"qsum":(-10,10),"qdif":(-4,4),"tsum":(-180,-70),"tdif":(-1.5,1.5)},
            "relation_limits":{},"post_pedestal":(-25,500),"post_tdif":(-1.5,1.5),
            "post_qtdif":(-4,4),"post_tsum":(-180,-70)}
    task2.run_acquisitions(sources,outputs,"1",config,run,None,policy)
    assert len(calls)==1 and calls[0].tolist()==[3,1,3]
    assert saved[sources[0]][0].event_id.tolist()==[0,1]
    assert saved[sources[1]][0].event_id.tolist()==[0]
    assert saved[sources[0]][0].p1_s1_qsum_cal.tolist()==[1,2]
    assert saved[sources[1]][0].p1_s1_qsum_cal.tolist()==[0]
    assert saved[sources[0]][0].pos_strip_activity.tolist()==[0,3]
    assert saved[sources[1]][0].pos_strip_activity.tolist()==[3]
    assert saved[sources[0]][1]==saved[sources[1]][1]
    assert saved[sources[0]][1]["acquisitions"]==[A,B]
    assert saved[sources[0]][1]["filter_boundaries"]["post_tdif"]==(-1.5,1.5)
    for frame,record in saved.values():
        np.testing.assert_array_equal(frame[["p1_zpos","p2_zpos","p3_zpos","p4_zpos"]],np.tile([0.,90.,190.,420.],(len(frame),1)))
        assert all(frame[key].dtype==np.float64 for key in ("p1_zpos","p2_zpos","p3_zpos","p4_zpos"))


def test_time_rejection_before_any_acquisition_read(tmp_path,monkeypatch):
    sources=[tmp_path/f"cleaned_{A}.parquet",tmp_path/f"cleaned_{B}.parquet"]
    policy=tmp_path/"join.yaml"
    policy.write_text("joined_analysis_files: 2\njoined_analysis_time_tolerance_hours: 0.001\n")
    def fail(*a,**k):
        raise AssertionError("read before filename selection")
    monkeypatch.setattr(task2,"load_data",fail)
    with pytest.raises(ValueError,match="span"):
        task2.run_acquisitions(sources,[tmp_path/"a",tmp_path/"b"],"1",{},None,None,policy)
