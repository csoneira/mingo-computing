"""Task 4 receiving boundary, explicit geometry and exact track reconstruction."""
import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task4_boundary import (
    PLANE_COLUMNS,validate_task3,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task4_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_boundary import PLANE_SCHEMA,validate_task2
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import CONTRACT
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import ACTIVITY_SCHEMA
from test_essential_task3_boundary import fixture,entry as entry3

SCRIPTS=Path(__file__).resolve().parents[3]


def entry():
    path=SCRIPTS/"STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py"
    spec=importlib.util.spec_from_file_location("essential_task4_entry",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_exact_tracks_and_single_plane_presence():
    module=entry()
    z=np.array([0.,90.,190.,420.])
    c=299.792458
    scale=.666666667*c
    geometry={"z_mm":z.tolist(),"c_mm_ns":c,"tdiff_to_x":scale}
    cfg=load_config(module.DEFAULT_CONFIG,"1",geometry)
    assert cfg["fit_method"]=="both" and not cfg["fixed_speed"]
    assert cfg["anc_sx"]==pytest.approx(scale*.075)
    assert cfg["bounds"]["s"]==[-.15,.15]
    # Two four-plane tracks, one two-plane track, a single plane and no plane.
    # All unaccepted plane values are deliberately finite and wrong.
    pos=np.array([15,15,9,1,0],dtype=np.uint8)
    active=(pos[:,None] & (np.uint8(1)<<np.arange(4,dtype=np.uint8)))!=0
    values=np.full((5,4,6),99999.)
    for row in range(5):
        xp,yp=.1,.2
        x,y=10+xp*z,-20+yp*z
        slowness=1/c
        t=1+slowness*np.sqrt(1+xp*xp+yp*yp)*z
        plane=np.column_stack((np.full(4,20.),np.zeros(4),t,x/scale,x,y))
        values[row,active[row]]=plane[active[row]]
    data=pd.DataFrame(values.reshape(5,24),columns=PLANE_COLUMNS)
    data["pos_plane_activity"]=pos
    data["event_id"]=np.arange(5,dtype=np.int64)
    out=module.reconstruct_events(data,cfg,geometry)
    pd.testing.assert_frame_equal(data,out.iloc[:,:len(data.columns)],check_exact=True)
    assert out.pre_event_activity.tolist()==[1,1,1,1,0]
    assert out.pos_event_activity.tolist()==[1,1,1,1,0]
    assert out.track_fit_eligible.tolist()==[True,True,True,False,False]
    assert out.track_fit_successful.tolist()==[True,True,True,False,False]
    assert out.track_fit_accepted.tolist()==[True,True,True,False,False]
    np.testing.assert_allclose(out.event_charge[:4],[80.,80.,40.,20.])
    assert np.isnan(out.event_charge.iloc[4])
    for key in ("s","det_s","tim_s"):
        np.testing.assert_allclose(out[key][:3],1/c,rtol=1e-8,atol=1e-10)
        assert out[key][3:].isna().all()
    np.testing.assert_allclose(out.x[:3],10.,atol=1e-8)
    np.testing.assert_allclose(out.y[:3],-20.,atol=1e-8)
    np.testing.assert_allclose(out.theta[:3],np.arctan(np.hypot(.1,.2)),atol=1e-8)
    np.testing.assert_allclose(out.phi[:3],np.arctan2(.2,.1),atol=1e-8)
    cfg["bounds"]["s"]=[.01,.02]
    filtered=module.reconstruct_events(data,cfg,geometry)
    np.testing.assert_array_equal(filtered.pos_event_activity,out.pos_event_activity)
    assert not filtered.track_fit_accepted.any()


def test_completed_task3_boundary_and_manifest():
    data,m2=fixture()
    geometry=validate_task2(data,m2,"mi0126317171353","1")
    t3=entry3()
    cfg=t3.load_config(t3.DEFAULT_CONFIG,"1")
    listed=t3.reconstruct_planes(data,cfg,geometry,"mi0126317171353")
    digest=hashlib.sha256(json.dumps({**cfg,"geometry":geometry},sort_keys=True,default=str).encode()).hexdigest()
    listed.attrs["reconstruction_provenance"]={**listed.attrs["reconstruction_provenance"],
        "3":{"generation_id":"g3","effective_config_sha256":digest}}
    listed.attrs.update(task3_geometry=geometry,essential_task3_config=cfg,essential_task3_magnitude_schema=PLANE_SCHEMA)
    manifest={"task":3,"output":"listed_mi0126317171353.parquet","contract":CONTRACT,
        "activity_schema":ACTIVITY_SCHEMA,"magnitude_schema":PLANE_SCHEMA,"generation_id":"g3",
        "upstream_generation_id":"g2","rows":{"coincidence":len(listed)},"config":cfg,"geometry":geometry}
    assert validate_task3(listed,manifest,"mi0126317171353","1")==geometry
    bad=copy.deepcopy(manifest)
    bad["generation_id"]="wrong"
    with pytest.raises(ValueError,match="generation mismatch"):
        validate_task3(listed,bad,"mi0126317171353","1")
    bad=listed.copy()
    bad.loc[0,"pos_plane_activity"]=np.uint8(15)
    with pytest.raises(ValueError,match="acceptance mismatch"):
        validate_task3(bad,manifest,"mi0126317171353","1")


def test_task4_direct_lake_publication_preserves_input(tmp_path,monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
        validate_fitted_product,sha256_file,
    )
    data,m2=fixture()
    # Use the same physical conversion as the validated lake fixture.
    scale=.666666667*m2["geometry"]["c_mm_ns"]
    m2["geometry"]["tdiff_to_x"]=scale
    m2["config"]["geometry_constants"]["tdiff_to_x"]=scale
    data.attrs["task2_geometry"]=copy.deepcopy(m2["geometry"])
    data.attrs["reconstruction_provenance"]["2"]["effective_config_sha256"]=hashlib.sha256(
        json.dumps({**m2["config"],"geometry":m2["geometry"]},sort_keys=True,default=str).encode()).hexdigest()
    basename="mi0126317171353"
    geometry=validate_task2(data,m2,basename,"1")
    t3=entry3()
    cfg3=t3.load_config(t3.DEFAULT_CONFIG,"1")
    listed=t3.reconstruct_planes(data,cfg3,geometry,basename)
    listed.attrs["reconstruction_provenance"]={**listed.attrs["reconstruction_provenance"],
        "3":{"generation_id":"g3","effective_config_sha256":hashlib.sha256(
            json.dumps({**cfg3,"geometry":geometry},sort_keys=True,default=str).encode()).hexdigest()}}
    listed.attrs.update(task3_geometry=geometry,essential_task3_config=cfg3,essential_task3_magnitude_schema=PLANE_SCHEMA)
    source_dir=tmp_path/"source"
    source_dir.mkdir()
    source=source_dir/f"listed_{basename}.parquet"
    manifest_path=source_dir/"complete.json"
    listed.to_parquet(source,index=False)
    manifest_path.write_text(json.dumps({"task":3,"output":source.name,"contract":CONTRACT,
        "activity_schema":ACTIVITY_SCHEMA,"magnitude_schema":PLANE_SCHEMA,"generation_id":"g3",
        "upstream_generation_id":"g2","rows":{"coincidence":len(listed)},"config":cfg3,"geometry":geometry}))
    before=[sha256_file(p) for p in (source,manifest_path)]
    module=entry()
    monkeypatch.setattr(module,"get_repo_root",lambda:module.CHECKOUT)
    scratch=tmp_path/"scratch"
    monkeypatch.setattr(sys,"argv",["task4","1","--input-file",str(source),"--scratch-lake-root",str(scratch)])
    module.main()
    target=scratch/"FITTED_LAKE"/f"fitted_{basename}.parquet"
    actual,manifest=validate_fitted_product(target)
    expected=module.reconstruct_events(listed,module.load_config(module.DEFAULT_CONFIG,"1",geometry),geometry)
    expected.attrs={};actual.attrs={}
    pd.testing.assert_frame_equal(actual,expected,check_exact=True)
    assert manifest["input"]==str(source)
    assert manifest["input_sha256"]==before[0]
    assert manifest["upstream_generation_id"]=="g3"
    assert [sha256_file(p) for p in (source,manifest_path)]==before
    assert not list(tmp_path.glob(".task4-staging-*"))
    target_hash=sha256_file(target)
    with pytest.raises(SystemExit):
        module.main()
    assert sha256_file(target)==target_hash
    assert [sha256_file(p) for p in (source,manifest_path)]==before


    # A distinct synthetic acquisition exercises the actual append CLI.
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE,acquisition_envelope,
    )
    second_basename="mi0126317171354"
    raw2=data.copy(deep=True)
    raw2.attrs=copy.deepcopy(data.attrs)
    raw2.attrs[ENVELOPE]=acquisition_envelope(second_basename,"coincidence",raw2)
    listed2=t3.reconstruct_planes(raw2,cfg3,geometry,second_basename)
    listed2.attrs=copy.deepcopy(listed.attrs)
    listed2.attrs[ENVELOPE]=acquisition_envelope(second_basename,"coincidence",listed2)
    listed2.attrs["reconstruction_provenance"]["3"]["generation_id"]="g3-second"
    source2_dir=tmp_path/"source2"
    source2_dir.mkdir()
    source2=source2_dir/f"listed_{second_basename}.parquet"
    manifest2_path=source2_dir/"complete.json"
    manifest2=json.loads(manifest_path.read_text())
    manifest2.update(output=source2.name,generation_id="g3-second")
    listed2.to_parquet(source2,index=False)
    manifest2_path.write_text(json.dumps(manifest2))
    before2=[sha256_file(p) for p in (source2,manifest2_path)]
    first_manifest_hash=sha256_file(target.with_suffix(".complete.json"))
    monkeypatch.setattr(sys,"argv",["task4","1","--input-file",str(source2),
        "--append-scratch-lake-root",str(scratch)])
    module.main()
    second=scratch/"FITTED_LAKE"/f"fitted_{second_basename}.parquet"
    actual2,metadata2=validate_fitted_product(second)
    expected2=module.reconstruct_events(listed2,module.load_config(module.DEFAULT_CONFIG,"1",geometry),geometry)
    expected2.attrs={};actual2.attrs={}
    pd.testing.assert_frame_equal(actual2,expected2,check_exact=True)
    assert metadata2["input"]==str(source2)
    assert metadata2["input_sha256"]==before2[0]
    assert metadata2["upstream_generation_id"]=="g3-second"
    assert sha256_file(target)==target_hash
    assert sha256_file(target.with_suffix(".complete.json"))==first_manifest_hash
    assert [sha256_file(p) for p in (source2,manifest2_path)]==before2
    assert not list(tmp_path.glob(".task4-staging-*"))


def test_task4_failed_lake_publication_preserves_staging(tmp_path,monkeypatch):
    module=entry()
    source=tmp_path/"listed_mi0126317171353.parquet"
    source.write_bytes(b"immutable input")
    scratch=tmp_path/"scratch"
    def save(data,output,source,config,geometry,*,input_sha256):
        (output/"complete.json").write_text("staged")
    def fail(source,root):
        raise OSError("injected lake failure")
    monkeypatch.setattr(module,"save_data",save)
    monkeypatch.setattr(module,"publish_scratch_fitted_lake",fail)
    with pytest.raises(OSError,match="injected lake failure"):
        module.save_to_scratch_lake(pd.DataFrame(),scratch,source,{}, {},input_sha256=module.sha256_file(source))
    staging=list(tmp_path.glob(".task4-staging-*"))
    assert len(staging)==1 and (staging[0]/"complete.json").read_text()=="staged"
    assert not scratch.exists() and source.read_bytes()==b"immutable input"
