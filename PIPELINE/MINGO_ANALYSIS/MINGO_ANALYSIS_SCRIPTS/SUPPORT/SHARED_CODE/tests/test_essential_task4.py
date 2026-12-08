"""Task 4 receiving boundary, explicit geometry and exact track reconstruction."""
import copy
import hashlib
import importlib.util
import json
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
