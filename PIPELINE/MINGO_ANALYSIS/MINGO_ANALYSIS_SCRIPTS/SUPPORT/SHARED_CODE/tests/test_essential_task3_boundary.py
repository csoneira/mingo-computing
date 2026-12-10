"""Essential Task 3 boundary, configuration, and visible flow regression tests."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.constants import c

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import transverse_strip_geometry
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    CONTRACT, reconstruction_input_activity, measurement_filter_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import STRIP_KEYS, STRIP_COMPONENTS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_boundary import (
    STRIP_SCHEMA, validate_geometry, validate_task2, load_data,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_config import load_config, relation_limits
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import ENVELOPE, acquisition_envelope
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import ACTIVITY_SCHEMA, activity_patterns, validate_activity_patterns
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS, measurement_activity

SCRIPTS=Path(__file__).resolve().parents[3]
NAMES=[f"p{p}_s{s}_{name}_cal" for p,s in STRIP_KEYS for name in STRIP_COMPONENTS]


def entry():
    path=SCRIPTS/"STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_3/script_3_cal_to_list.py"
    spec=importlib.util.spec_from_file_location("essential_task3_entry",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def geometry_manifest():
    centers,_=transverse_strip_geometry(narrow_mm=63.,wide_mm=98.,gap_mm=1.)
    constants={"y_mm":centers.tolist(),"c_mm_ns":c/1e6,"tdiff_to_x":2*c/3e6}
    return {"geometry":{**constants,"z_mm":[0.,90.,190.,420.],
                        "source":"run_configuration","configuration":"17","source_sha256":"a"*64},
            "config":{"station":"1","geometry_constants":copy.deepcopy(constants)}}


def test_station1_actual_filter_limits():
    cfg=load_config(SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL/TASK_3","1")
    assert cfg["weighted"] is True and cfg["charge_weighted_y"] is False
    expected={"qsum":[0.,500.],"qdif":[-8.,8.],"tsum":[-15.,10.],
              "tdif":[-2.,2.],"ypos":[-200.,200.]}
    assert cfg["filter"]["self_bounds"]==expected
    assert cfg["filter"]["pair_mean_bounds"]==expected
    assert cfg["filter"]["pair_abs_differences"]=={"qsum":500.,"qdif":8.,"tsum":15.,"tdif":2.,"ypos":200.}
    changed=relation_limits({"Q_RPC_right":500,"plane_combination_q_sum_sum_right":250,
                             "plane_combination_plane_q_sum_sum_right":300,
                             "plane_combination_detector_q_sum_dif_threshold":20})
    assert changed["self_bounds"]["qsum"]==[0.,300.]
    assert changed["pair_mean_bounds"]["qsum"]==[0.,500.]
    assert changed["pair_abs_differences"]["qsum"]==20.


def test_shared_physical_geometry():
    manifest=geometry_manifest()
    geometry=validate_geometry(manifest)
    assert geometry["interstrip_gap_mm"]==1
    assert geometry["widths_mm"][0]==[63.,63.,63.,98.]
    assert geometry["widths_mm"][1]==[98.,63.,63.,63.]
    assert geometry["z_mm"]==[0.,90.,190.,420.]
    for wrong in (0.,2.):
        bad=copy.deepcopy(manifest)
        centers,_=transverse_strip_geometry(narrow_mm=63.,wide_mm=98.,gap_mm=wrong)
        bad["geometry"]["y_mm"]=centers.tolist()
        bad["config"]["geometry_constants"]["y_mm"]=centers.tolist()
        with pytest.raises(ValueError,match="physical 1 mm"):
            validate_geometry(bad)
    bad=copy.deepcopy(manifest)
    bad["config"]["geometry_constants"]["tdiff_to_x"]=100.
    with pytest.raises(ValueError,match="disagree"):
        validate_geometry(bad)
    bad=copy.deepcopy(manifest)
    bad["geometry"]["z_mm"]=[0.,190.,90.,420.]
    with pytest.raises(ValueError,match="ordered"):
        validate_geometry(bad)


def fixture():
    # Build exactly the essential mask hierarchy from the original endpoint fields.
    raw=np.zeros((3,64),dtype=np.float32)
    for row,p,s in ((0,1,1),(0,1,2),(0,3,1),(1,4,4)):
        for end in ("f","b"):
            raw[row,MEASUREMENT_COLUMNS.index(f"p{p}_s{s}_e{end}_q")]=20.
            raw[row,MEASUREMENT_COLUMNS.index(f"p{p}_s{s}_e{end}_t")]=-110.
    frame=pd.DataFrame(raw,columns=MEASUREMENT_COLUMNS)
    # Seven inherited event/exposure columns.
    frame["event_id"]=np.arange(3,dtype=np.int64)
    frame["datetime"]=pd.date_range("2026-12-07",periods=3,freq="s")
    frame["acquisition_type"]=np.ones(3,dtype=np.int8)
    frame["param_hash"]=""
    # Historical exposure fields are kept only in the historical fixture.
    # Parquet supports ms/us/ns, not second-resolution timestamp storage.
    frame["acquisition_start_utc"]=pd.Series(
        pd.Timestamp("2026-12-07T00:00:00Z"),index=frame.index,dtype="datetime64[ms, UTC]")
    frame["acquisition_end_utc"]=pd.Series(
        pd.Timestamp("2026-12-07T00:00:02Z"),index=frame.index,dtype="datetime64[ms, UTC]")
    frame["acquisition_exposure_basis"]="task0_parsed_acquisition_span"
    bounds={"q":[-1000.,1000.],"t":[-1000.,1000.]}
    pre=measurement_activity(frame)
    conditions=measurement_filter_mask(frame,bounds)
    for task,level,dtype in ((0,"column",np.uint64),(1,"channel",np.uint32),(2,"strip",np.uint16)):
        if task:
            pre=reconstruction_input_activity(pos,task)
            conditions=np.full(len(frame),np.iinfo(dtype).max,dtype=dtype)
            if task==2:
                # Reject P1s2 without removing its published PRE magnitude.
                conditions[0]&=np.uint16(0xfffd)
        pos=pre&conditions
        frame[f"pre_{level}_activity"]=pre
        frame[f"passes_task_{task}"]=conditions
        frame[f"pos_{level}_activity"]=pos
        for key,value in activity_patterns(pre,task).items():
            frame[key]=value
    values=np.full((3,16,4),np.nan)
    values[0,0]=[10.,0.,-110.,0.]
    values[0,1]=[100.,0.,-100.,1.]
    values[0,8]=[20.,0.,-108.,0.]
    values[1,15]=[25.,0.,-101.,0.]
    frame=pd.concat([frame,pd.DataFrame(values.reshape(3,64),columns=NAMES)],axis=1)
    assert frame.shape==(3,160)
    manifest=geometry_manifest()
    calibration={k:np.zeros((4,4)).tolist() for k in ("qf_pedestal","qb_pedestal","tdif_offset_ns","tsum_offset_ns")}
    calibration["tsum_fit"]={"connected_components":1}
    manifest.update(task=2,output="calibrated_mi0126317171353.parquet",contract=CONTRACT,
        activity_schema=ACTIVITY_SCHEMA,magnitude_schema=STRIP_SCHEMA,generation_id="g2",
        upstream_generation_id="g1",rows={"coincidence":3},calibration=calibration)
    digest=hashlib.sha256(json.dumps({**manifest["config"],"geometry":manifest["geometry"]},
                                    sort_keys=True,default=str).encode()).hexdigest()
    frame.attrs.update(essential_reconstruction_contract=CONTRACT,activity_schema=ACTIVITY_SCHEMA,
        essential_task2_magnitude_schema=STRIP_SCHEMA,task0_mapping={"station":"1"},
        task0_measurement_bounds=bounds,task2_geometry=copy.deepcopy(manifest["geometry"]),
        essential_task2_calibration=copy.deepcopy(calibration),
        acquisition_intervals_utc=[["2026-12-07T00:00:00","2026-12-07T00:00:02"]],
        reconstruction_provenance={"0":{"generation_id":"g0"},"1":{"generation_id":"g1"},
            "2":{"generation_id":"g2","effective_config_sha256":digest}})
    frame.attrs[ENVELOPE]=acquisition_envelope("mi0126317171353","coincidence",frame)
    return frame,manifest


def test_strict_reader_and_visible_flow(tmp_path):
    module=entry()
    data,manifest=fixture()
    source=tmp_path/manifest["output"]
    data.to_parquet(source,index=False)
    (tmp_path/"complete.json").write_text(json.dumps(manifest),encoding="utf-8")
    decoded,geometry=load_data(source,"1")
    cfg=load_config(module.DEFAULT_CONFIG,"1")
    out=module.reconstruct_planes(decoded,cfg,geometry,"mi0126317171353")
    pd.testing.assert_frame_equal(decoded,out.iloc[:,:160],check_exact=True)
    assert out.shape==(3,188)
    assert out.pre_plane_activity.tolist()==[5,8,0]
    assert out.pos_plane_activity.tolist()==[5,8,0]
    assert out.p1_qsum.iloc[0]==10.
    assert out.p1_tsum.iloc[0]==1. and out.p3_tsum.iloc[0]==3.
    assert out.p1_xpos.iloc[0]==0. and out.p1_qdif.iloc[0]==0.
    assert -145.<=out.p1_ypos.iloc[0]<-82.
    assert out.loc[2,[f"p{p}_{k}" for p in range(1,5) for k in ("qsum","qdif","tsum","tdif","xpos","ypos")]].isna().all()
    validate_activity_patterns(out,3)


@pytest.mark.parametrize("kind,match",[
    ("generation","generation mismatch"),("calibration","provenance mismatch"),
    ("hash","config hash mismatch"),("mask","acceptance mismatch"),
    ("inactive","Inactive strip PRE"),("accepted","Invalid accepted strip"),
])
def test_bad_input_rejected(kind,match):
    data,m=fixture()
    if kind=="generation":
        m["generation_id"]="wrong"
    elif kind=="calibration":
        m["calibration"]["tsum_offset_ns"][0][0]=42.
    elif kind=="hash":
        data.attrs["reconstruction_provenance"]["2"]["effective_config_sha256"]="wrong"
    elif kind=="mask":
        data.loc[0,"pos_strip_activity"]=np.uint16(0xffff)
    elif kind=="inactive":
        data.loc[2,NAMES[0]]=0.
    elif kind=="accepted":
        data.loc[0,NAMES[0]]=np.nan
    with pytest.raises(ValueError,match=match):
        validate_task2(data,m,"mi0126317171353","1")


def test_essential_task3_identity_and_acceptance_boundary():
    module=entry()
    data,manifest=fixture()
    geometry=validate_task2(data,manifest,"mi0126317171353","1")
    cfg=load_config(module.DEFAULT_CONFIG,"1")
    cfg["filter"]["self_bounds"]["qsum"]=[0.,15.]
    out=module.reconstruct_planes(data,cfg,geometry,"mi0126317171353")
    pd.testing.assert_frame_equal(data,out.iloc[:,:160],check_exact=True)
    assert out.pre_plane_activity.tolist()==[5,8,0]
    assert out.pos_plane_activity.tolist()==[1,0,0]
    assert out.activity_4bit_1bit.tolist()==[1,1,0]
    assert out.p3_qsum.iloc[0]==20.  # PRE magnitude survives local rejection
    assert out.p3_tsum.iloc[0]==3.   # no time re-reference after rejection
    source=Path(module.__file__).read_text()
    assert source.index("population=capture_event_population") < source.index("result=reconstruct_planes")
    assert source.index("validate_event_population(result") < source.index("save_data(result")
    for forbidden in ("topology_task3_charge","pos_strip_activity_in_accepted_planes"):
        assert forbidden not in out
    for invalid in ("missing","duplicate"):
        broken=data.copy()
        if invalid=="missing":
            broken=broken.drop(columns="event_id")
            broken["replacement"]=0
        else:
            broken["event_id"]=1
        with pytest.raises(ValueError,match="event_id"):
            validate_task2(broken,manifest,"mi0126317171353","1")
