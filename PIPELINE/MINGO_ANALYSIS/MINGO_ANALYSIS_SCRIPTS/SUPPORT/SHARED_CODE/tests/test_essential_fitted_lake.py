"""Fitted lake preserves the scientific product; receiver derives topology."""
import copy
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
import importlib.util
from pathlib import Path
import yaml

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    expected_task5_event_charge, prepare_task5_fitted_input, publish_scratch_fitted_lake,
    validate_fitted_frame, validate_fitted_product, sha256_file,
    append_scratch_fitted_lake,require_scratch_lake,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_boundary import validate_task2, PLANE_SCHEMA
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task4_boundary import EVENT_SCHEMA
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import CONTRACT
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import ACTIVITY_SCHEMA
from test_essential_task3_boundary import fixture, entry as entry3
from test_essential_task4 import entry as entry4

BASENAME="mi0126317171353"


def digest(config,geometry):
    return hashlib.sha256(json.dumps({**config,"geometry":geometry},sort_keys=True,default=str).encode()).hexdigest()


@pytest.fixture
def fitted():
    data,m2=fixture()
    # Use the actual configured scale, rather than the idealized 2/3 fixture.
    scale=.666666667*m2["geometry"]["c_mm_ns"]
    m2["geometry"]["tdiff_to_x"]=scale
    m2["config"]["geometry_constants"]["tdiff_to_x"]=scale
    data.attrs["task2_geometry"]=copy.deepcopy(m2["geometry"])
    data.attrs["reconstruction_provenance"]["2"]["effective_config_sha256"]=digest(m2["config"],m2["geometry"])
    geometry=validate_task2(data,m2,BASENAME,"1")
    t3=entry3()
    cfg3=t3.load_config(t3.DEFAULT_CONFIG,"1")
    listed=t3.reconstruct_planes(data,cfg3,geometry,BASENAME)
    listed.attrs=copy.deepcopy(data.attrs)  # historical fixture only
    listed.attrs["reconstruction_provenance"]={**listed.attrs["reconstruction_provenance"],
        "3":{"generation_id":"g3","effective_config_sha256":digest(cfg3,geometry)}}
    listed.attrs.update(task3_geometry=geometry,essential_task3_config=cfg3,essential_task3_magnitude_schema=PLANE_SCHEMA)
    t4=entry4()
    cfg4=t4.load_config(t4.DEFAULT_CONFIG,"1",{**geometry,"strip_length_mm":300.})
    out=t4.reconstruct_events(listed,cfg4,geometry,compact=False)
    out.attrs=copy.deepcopy(listed.attrs)  # historical fixture only
    out.attrs["reconstruction_provenance"]={**out.attrs["reconstruction_provenance"],
        "4":{"generation_id":"g4","effective_config_sha256":digest(cfg4,geometry)}}
    out.attrs.update(task4_geometry=geometry,essential_task4_config=cfg4,
        essential_task4_magnitude_schema=EVENT_SCHEMA,slowness_units="ns/mm")
    manifest={"task":4,"output":f"fitted_{BASENAME}.parquet","contract":CONTRACT,
        "activity_schema":ACTIVITY_SCHEMA,"magnitude_schema":EVENT_SCHEMA,
        "generation_id":"g4","upstream_generation_id":"g3","rows":{"coincidence":len(out)},
        "config":cfg4,"geometry":geometry}
    return out,manifest


def test_receiver_derives_only_two_fields(fitted):
    frame,manifest=fitted
    assert validate_fitted_frame(frame,BASENAME)==manifest["geometry"]
    out=prepare_task5_fitted_input(frame,BASENAME)
    assert frame.shape==(3,276) and out.shape==(3,278)
    pd.testing.assert_frame_equal(out.iloc[:,:276],frame,check_exact=True)
    assert out.attrs==frame.attrs
    assert out.tt_task4_fit.tolist()==[13,4,0]
    assert out.pos_strip_activity_in_accepted_planes.tolist()==[0x0101,0x8000,0]
    np.testing.assert_array_equal(expected_task5_event_charge(out),[30.,25.,np.nan])
    assert out.pos_event_activity.tolist()==[1,1,0]
    assert not out.track_fit_eligible.iloc[1]
    assert "gate_mask" not in frame and "tt_task4_fit" not in frame


@pytest.mark.parametrize("kind,match",[
    ("charge","event_charge"),("mask","acceptance mismatch"),
    ("fit","Track acceptance"),("config","configuration hash"),
    ("identity","duplicate event_id"),("gated","ungated"),
])
def test_bad_fitted_product_rejected(fitted,kind,match):
    frame,_=fitted
    if kind=="charge":
        frame.loc[2,"event_charge"]=0.
    elif kind=="mask":
        frame.loc[2,"pos_event_activity"]=np.uint8(1)
    elif kind=="fit":
        frame.loc[1,"track_fit_accepted"]=True
    elif kind=="config":
        frame.attrs["reconstruction_provenance"]["4"]["effective_config_sha256"]="wrong"
    elif kind=="identity":
        frame.loc[1,"event_id"]=frame.loc[0,"event_id"]
    elif kind=="gated":
        frame.attrs["reconstruction_provenance"]["5"]={"generation_id":"g5"}
    with pytest.raises(ValueError,match=match):
        prepare_task5_fitted_input(frame,BASENAME)


def test_legacy_empty_charge_contract_unchanged():
    frame=pd.DataFrame({"pos_plane_activity":np.array([0,1],dtype=np.uint8),
        **{f"p{p}_qsum":[0.,float(p)] for p in range(1,5)}})
    assert prepare_task5_fitted_input(frame,BASENAME) is frame
    np.testing.assert_array_equal(expected_task5_event_charge(frame),[0.,1.])
    frame.attrs["essential_task4_magnitude_schema"]=EVENT_SCHEMA
    with pytest.raises(ValueError,match="incomplete"):
        prepare_task5_fitted_input(frame,BASENAME)


def test_scratch_publication_exact_and_no_overwrite(fitted,tmp_path):
    frame,manifest=fitted
    source_dir=tmp_path/"source"
    source_dir.mkdir()
    source=source_dir/manifest["output"]
    source_manifest=source_dir/"complete.json"
    frame.to_parquet(source,index=False)
    source_manifest.write_text(json.dumps(manifest),encoding="utf-8")
    decoded,_=validate_fitted_product(source)
    pd.testing.assert_frame_equal(decoded,frame,check_exact=True)
    scratch=tmp_path/"new"
    target=publish_scratch_fitted_lake(source,scratch)
    assert target==scratch/"FITTED_LAKE"/source.name
    assert sha256_file(target)==sha256_file(source)
    assert sha256_file(target.with_suffix(".complete.json"))==sha256_file(source_manifest)
    lake_frame,lake_manifest=validate_fitted_product(target)
    pd.testing.assert_frame_equal(lake_frame,frame,check_exact=True)
    assert lake_manifest==manifest
    receiver=prepare_task5_fitted_input(lake_frame,BASENAME,source_path=target)
    assert receiver.tt_task4_fit.tolist()==[13,4,0]
    with pytest.raises(FileExistsError):
        publish_scratch_fitted_lake(source,scratch)
    assert source.is_file() and source_manifest.is_file()
    bad=copy.deepcopy(manifest)
    bad["generation_id"]="wrong"
    source_manifest.write_text(json.dumps(bad))
    with pytest.raises(ValueError,match="manifest mismatch"):
        publish_scratch_fitted_lake(source,tmp_path/"bad")
    assert not (tmp_path/"bad").exists()


def test_real_gate_expressions_on_receiver_only_topology(fitted):
    frame,_=fitted
    received=prepare_task5_fitted_input(frame,BASENAME)
    scripts=Path(__file__).resolve().parents[3]
    task=scripts/"STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5"
    spec=importlib.util.spec_from_file_location("task5_gate_analysis",task/"analysis_functions.py")
    analysis=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(analysis)
    working=analysis.add_task5_strip_topology_gate_columns(received)
    config=yaml.safe_load((scripts/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_gates_task_5.yaml").read_text())
    for name,gate in config["gates"].items():
        expected=[True,True,False]
        if name=="all_events":
            expected=[True,True,True]
        elif name=="any_plane_has_nonadjacent_strips":
            expected=[False,False,False]
        assert working.eval(gate["expression"],engine="python").tolist()==expected
    pd.testing.assert_frame_equal(working.iloc[:,:276],frame,check_exact=True)


def write_fixture_acquisition(fitted, directory, basename, generation):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE,acquisition_envelope,
    )
    frame,manifest=fitted
    frame=frame.copy(deep=True)
    frame.attrs=copy.deepcopy(frame.attrs)
    manifest=copy.deepcopy(manifest)
    frame.attrs[ENVELOPE]=acquisition_envelope(basename,"coincidence",frame)
    frame.attrs["reconstruction_provenance"]["4"]["generation_id"]=generation
    manifest.update(output=f"fitted_{basename}.parquet",generation_id=generation)
    directory.mkdir()
    path=directory/manifest["output"]
    frame.to_parquet(path,index=False)
    (directory/"complete.json").write_text(json.dumps(manifest),encoding="utf-8")
    return path


def test_append_immutable_acquisitions_and_concurrent_duplicate(fitted,tmp_path):
    a=write_fixture_acquisition(fitted,tmp_path/"a",BASENAME,"g4a")
    b=write_fixture_acquisition(fitted,tmp_path/"b","mi0126317171354","g4b")
    root=tmp_path/"scratch"
    first=publish_scratch_fitted_lake(a,root)
    original={p:sha256_file(p) for p in (a,b,first,first.with_suffix(".complete.json"))}
    def append():
        try:
            return append_scratch_fitted_lake(b,root)
        except FileExistsError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:append(),range(2)))
    assert results.count(None)==1
    second=next(p for p in results if p is not None)
    assert sorted(p.name for p in first.parent.glob("*.parquet"))==sorted([a.name,b.name])
    for src,dst in ((a,first),(b,second)):
        assert sha256_file(src)==sha256_file(dst)
        assert sha256_file(src.parent/"complete.json")==sha256_file(dst.with_suffix(".complete.json"))
        frame,_=validate_fitted_product(dst)
        assert len(frame)==3
    with pytest.raises(FileExistsError):
        append_scratch_fitted_lake(a,root)
    assert original=={p:sha256_file(p) for p in original}


def test_append_rejects_unmarked_foreign_and_incomplete_lakes(fitted,tmp_path):
    a=write_fixture_acquisition(fitted,tmp_path/"a",BASENAME,"g4a")
    b=write_fixture_acquisition(fitted,tmp_path/"b","mi0126317171354","g4b")
    unmarked=tmp_path/"unmarked"
    (unmarked/"FITTED_LAKE").mkdir(parents=True)
    with pytest.raises(ValueError,match="initialized experimental"):
        append_scratch_fitted_lake(a,unmarked)
    assert not list((unmarked/"FITTED_LAKE").iterdir())
    root=tmp_path/"scratch"
    first=publish_scratch_fitted_lake(a,root)
    with pytest.raises(ValueError,match="station or checkout mismatch"):
        require_scratch_lake(root,"0")
    orphan=first.parent/"fitted_mi0126317171355.complete.json"
    orphan.write_text("{}")
    before={p:sha256_file(p) for p in first.parent.iterdir()}
    with pytest.raises(ValueError,match="Incomplete scratch publication"):
        append_scratch_fitted_lake(b,root)
    assert before=={p:sha256_file(p) for p in first.parent.iterdir()}


def test_interrupted_append_does_not_expose_parquet(fitted,tmp_path,monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import essential_fitted_lake as lake
    a=write_fixture_acquisition(fitted,tmp_path/"a",BASENAME,"g4a")
    b=write_fixture_acquisition(fitted,tmp_path/"b","mi0126317171354","g4b")
    root=tmp_path/"scratch"
    first=publish_scratch_fitted_lake(a,root)
    original=sha256_file(first)
    link=lake.os.link
    def fail(source,target):
        if target.name==b.name:
            raise OSError("injected link failure")
        return link(source,target)
    monkeypatch.setattr(lake.os,"link",fail)
    with pytest.raises(OSError,match="injected link failure"):
        append_scratch_fitted_lake(b,root)
    assert not (first.parent/b.name).exists()
    assert (first.parent/b.with_suffix(".complete.json").name).exists()
    assert sha256_file(first)==original
    assert b.is_file()
    with pytest.raises(ValueError,match="Incomplete scratch publication"):
        append_scratch_fitted_lake(b,root)
