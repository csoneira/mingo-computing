"""Bounded joined calibration eligibility and independent output identity."""
from datetime import datetime,timedelta,timezone
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import ordered_join_members
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1.COIN_TRIGGER.TASK_2 import script_2_clean_to_cal as task2


def member(i,start,end):
    base=datetime(2026,1,1,tzinfo=timezone.utc)
    return dict(acquisition=f"a{i}",source_sha256=f"source{i}",cleaned_sha256=f"cleaned{i}",
                task0_generation_id=f"raw{i}",task1_generation_id=f"clean{i}",
                start_utc=(base+timedelta(seconds=start)).isoformat(),
                end_utc=(base+timedelta(seconds=end)).isoformat())


def test_join_span_inclusive_and_deterministic_order():
    a,b=member(1,0,10),member(2,7200,7210)
    assert ordered_join_members([b,a],2,2.)==[1,0]
    with pytest.raises(ValueError,match="span"):
        ordered_join_members([a,member(2,7201,7210)],2,2.)
    with pytest.raises(ValueError,match="span"):
        ordered_join_members([a,member(2,5400,5410),member(3,10800,10810)],3,2.)
    with pytest.raises(ValueError,match="2..joined_analysis_files"):
        ordered_join_members([a,b],1,2.)


@pytest.mark.parametrize("key",["acquisition","source_sha256","cleaned_sha256","task0_generation_id","task1_generation_id"])
def test_join_duplicate_identity_rejected(key):
    a,b=member(1,0,10),member(2,100,110)
    b[key]=a[key]
    with pytest.raises(ValueError,match="duplicate"):
        ordered_join_members([a,b],2,2.)


def test_join_overlap_and_utc_validation():
    a=member(1,0,10)
    assert ordered_join_members([a,member(2,10,20)],2,2.)==[0,1]
    with pytest.raises(ValueError,match="Ambiguous equal"):
        ordered_join_members([member(1,0,0),member(2,0,1)],2,2.)
    with pytest.raises(ValueError,match="Overlapping"):
        ordered_join_members([a,member(2,9,20)],2,2.)
    b=member(2,100,110)
    b["start_utc"]="2026-01-01T00:01:40"
    with pytest.raises(ValueError,match="explicit UTC"):
        ordered_join_members([a,b],2,2.)


def test_shared_second_requires_distinct_measured_records():
    stamp=pd.Timestamp("2026-01-01T00:00:10Z")
    a=pd.DataFrame({**{col:[1.] for col in task2.MEASUREMENT_COLUMNS},
                    "datetime":[stamp],"acquisition_type":[1],"event_id":[42]})
    b=a.copy()
    b["event_id"]=0  # IDs are local to each acquisition.
    with pytest.raises(ValueError,match="Duplicate measured"):
        task2.require_distinct_boundary_records(a,b,stamp)
    b[task2.MEASUREMENT_COLUMNS[0]]=2.
    task2.require_distinct_boundary_records(a,b,stamp)


def test_group_run_config_checks_intermediate_regime(tmp_path):
    path=tmp_path/"run.csv"
    path.write_text("test dictionary\nconf,start,end,P1,P2,P3,P4\n"
                    "17,2026-01-01,2026-01-31,0,90,190,420\n")
    a,b=member(1,0,10),member(2,86400*3,86400*3+10)
    geo=dict(source="run_configuration",selection_reason="exact",configuration="17",z_mm=[0.,90.,190.,420.])
    task2.require_group_run_configuration([a,b],path,[geo,geo])
    with path.open("a") as out:
        out.write("18,2026-01-02,2026-01-02,0,100,200,420\n")
    with pytest.raises(ValueError,match="changes within"):
        task2.require_group_run_configuration([a,b],path,[geo,geo])


def test_joined_products_use_one_pooled_fit_and_preserve_local_ids(tmp_path,monkeypatch):
    # Test the explicit numerical path with trusted fixture boundaries. Native
    # artifact/source validation is exercised by the real replay.
    sources=[tmp_path/"b.parquet",tmp_path/"a.parquet"]
    outputs=[tmp_path/"out_b",tmp_path/"out_a"]
    for source in sources:
        source.write_bytes(source.name.encode())
    run=tmp_path/"run.csv"; run.write_text("fixture")
    policy=tmp_path/"config_step_1.yaml"
    policy.write_text("joined_analysis_files: 2\njoined_analysis_time_tolerance_hours: 2.0\n")
    frames=[]; records=[]
    for i,source in enumerate(sources):
        pre=np.array([0x11,0x33] if i==0 else [0x33],dtype=np.uint32)
        frame=pd.DataFrame({"event_id":np.arange(len(pre),dtype=np.int64),
                            "pos_channel_activity":pre})
        frame.attrs.update(task0_mapping={"station":"1"},
            reconstruction_provenance={k:{"effective_config_sha256":k} for k in ("0","1")})
        frames.append(frame)
        records.append(member(i,100 if i==0 else 0,110 if i==0 else 10))
    monkeypatch.setattr(task2,"load_data",lambda source,station:frames[sources.index(source)])
    monkeypatch.setattr(task2,"joined_member",lambda source,*args:records[sources.index(source)])
    monkeypatch.setattr(task2,"resolve_geometry",lambda *a:({"z_mm":[0,1,2,3]},
        {"configuration":"17","source_sha256":task2.sha256_file(run)}))
    monkeypatch.setattr(task2,"require_group_run_configuration",lambda *a:None)
    monkeypatch.setattr(task2,"strip_magnitudes",lambda frame,pre:np.zeros((len(pre),16,4)))
    monkeypatch.setattr(task2,"endpoints",lambda frame,pre:np.zeros((len(pre),16,2,2)))
    calls=[]; saved={}
    def fit(raw,ends,pre,config,geometry):
        calls.append(pre.copy())
        values=np.broadcast_to(np.arange(len(pre))[:,None,None],raw.shape).copy()
        conditions=np.array([0xFFFF,0xFFFE,0xFFFF],dtype=np.uint16)
        return values,{"fixture":"one fit"},conditions,pre&conditions
    monkeypatch.setattr(task2,"reconstruct_strips",fit)
    # Avoid pretending the deliberately minimal fixture contains all preceding
    # activity columns; native product assembly is independently tested.
    monkeypatch.setattr(task2,"validate_activity_patterns",lambda *a:None)
    def save(frame,output,source,config,geometry,calibration,*,input_sha256):
        saved[source]=(frame.copy(),calibration)
    monkeypatch.setattr(task2,"save_data",save)
    task2.run_joined(sources,outputs,"1",{"geometry_constants":{}},run,policy)
    assert len(calls)==1 and calls[0].tolist()==[3,1,3]
    assert saved[sources[0]][0].event_id.tolist()==[0,1]
    assert saved[sources[1]][0].event_id.tolist()==[0]
    assert saved[sources[0]][0].p1_s1_qsum_cal.tolist()==[1,2]
    assert saved[sources[1]][0].p1_s1_qsum_cal.tolist()==[0]
    assert saved[sources[0]][0].pos_strip_activity.tolist()==[0,3]
    assert saved[sources[1]][0].pos_strip_activity.tolist()==[3]
    assert saved[sources[0]][1]==saved[sources[1]][1]
    assert [m["acquisition"] for m in saved[sources[0]][1]["joined_analysis"]["members"]]==["a1","a0"]
    # A geometry/mapping disagreement must fail before fitting or publishing.
    incompatible=[tmp_path/"bad_a",tmp_path/"bad_b"]
    frames[1].attrs["task0_mapping"]={"station":"2"}
    with pytest.raises(ValueError,match="Incompatible joined"):
        task2.run_joined(sources,incompatible,"1",{"geometry_constants":{}},run,policy)
    assert len(calls)==1 and not any(path.exists() for path in incompatible)
