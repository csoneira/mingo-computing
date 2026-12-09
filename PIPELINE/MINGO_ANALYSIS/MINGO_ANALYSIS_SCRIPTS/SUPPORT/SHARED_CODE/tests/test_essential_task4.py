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
    geometry={"z_mm":z.tolist(),"c_mm_ns":c,"tdiff_to_x":scale,"strip_length_mm":300.}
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
    out=module.reconstruct_events(data,cfg,geometry,compact=False)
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
    filtered=module.reconstruct_events(data,cfg,geometry,compact=False)
    np.testing.assert_array_equal(filtered.pos_event_activity,out.pos_event_activity)
    assert not filtered.track_fit_accepted.any()


def test_completed_task3_boundary_and_manifest():
    data,m2=fixture()
    geometry=validate_task2(data,m2,"mi0126317171353","1")
    t3=entry3()
    cfg=t3.load_config(t3.DEFAULT_CONFIG,"1")
    listed=t3.reconstruct_planes(data,cfg,geometry,"mi0126317171353")
    # Explicit fixture of the historical manifest-based reader, not the new path.
    listed.attrs=copy.deepcopy(data.attrs)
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


def test_metadata_free_task3_task4_and_receiver(tmp_path,monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
        validate_row_fitted,prepare_task5_fitted_input,
    )
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import (
        Z_COLUMNS,load_physics,geometry_from_rows,
    )
    historical,_=fixture()
    exposure=("acquisition_start_utc","acquisition_end_utc","acquisition_exposure_basis")
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import publication_frame,science_frame
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import (
        INTERNAL_ACTIVITY,output_columns,TRACK,RESIDUALS,science_columns,
    )
    data=historical.drop(columns=list(exposure))
    data.attrs={}
    for key,value in zip(Z_COLUMNS,(0.,90.,190.,420.)):
        data[key]=np.full(len(data),value,dtype=np.float64)
    data=publication_frame(data,2)
    assert data.shape==(3,75) and tuple(data.columns)==output_columns(2)
    basename="mi0126317171353"
    source=tmp_path/f"calibrated_{basename}.parquet"
    data.to_parquet(source,index=False)
    (tmp_path/"complete.json").write_text("deliberately invalid")
    original=Path.read_text
    def guard(self,*args,**kwargs):
        if self.suffix==".json":
            raise AssertionError("ordinary reconstruction opened metadata")
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,"read_text",guard)
    t3=entry3()
    listed_dir=tmp_path/"task3"
    monkeypatch.setattr(sys,"argv",["task3","1","--input-file",str(source),"--output-dir",str(listed_dir)])
    t3.main()
    listed_path=listed_dir/f"listed_{basename}.parquet"
    listed=pd.read_parquet(listed_path)
    assert listed.shape==(3,27) and listed.attrs=={}
    assert tuple(listed.columns)==output_columns(3)
    assert set(exposure).isdisjoint(listed.columns)
    inherited=[key for key in data.columns if key in listed]
    pd.testing.assert_frame_equal(listed[inherited],data[inherited],check_exact=True)
    (listed_dir/"complete.json").write_text("also invalid")
    t4=entry()
    fitted_dir=tmp_path/"task4"
    monkeypatch.setattr(sys,"argv",["task4","1","--input-file",str(listed_path),"--output-dir",str(fitted_dir)])
    t4.main()
    fitted_path=fitted_dir/f"fitted_{basename}.parquet"
    fitted=pd.read_parquet(fitted_path)
    assert fitted.shape==(3,36) and fitted.attrs=={}
    assert tuple(fitted.columns)==output_columns(4)
    assert set(exposure).isdisjoint(fitted.columns)
    inherited=[key for key in listed.columns if key in fitted]
    pd.testing.assert_frame_equal(fitted[inherited],listed[inherited],check_exact=True)
    assert not (fitted_dir/"complete.json").exists()
    geometry=geometry_from_rows(listed,load_physics())
    private=listed.rename(columns=INTERNAL_ACTIVITY)
    config=t4.load_config(t4.DEFAULT_CONFIG,"1",geometry)
    reconstructed=t4.reconstruct_events(private,config,geometry,compact=True)
    expected=publication_frame(reconstructed,4)
    pd.testing.assert_frame_equal(fitted,expected,check_exact=True)
    science=pd.read_parquet(fitted_dir/f"fitted_science_{basename}.parquet")
    assert science.shape==(3,25) and tuple(science.columns)==science_columns()
    pd.testing.assert_frame_equal(science,science_frame(reconstructed),check_exact=True)
    # Only the historical in-memory reference needs the two extra plane quantities.
    full_planes=t3.reconstruct_planes(data.rename(columns=INTERNAL_ACTIVITY),
        t3.load_config(t3.DEFAULT_CONFIG,"1"),geometry,basename)
    reference=t4.reconstruct_events(full_planes,config,geometry,compact=False)
    pd.testing.assert_frame_equal(fitted[list(TRACK)],
        reference[["x","y","t0","s","xp","yp"]].rename(columns={"x":"x0","y":"y0"}),check_exact=True)
    for name in ("track_fit_eligible","track_fit_attempted","track_fit_successful","track_fit_accepted"):
        np.testing.assert_array_equal(reconstructed[name],reference[name])
    np.testing.assert_array_equal(validate_row_fitted(fitted,basename),[0.,90.,190.,420.])
    np.testing.assert_array_equal(validate_row_fitted(fitted,basename,listed=listed.iloc[::-1],science=science.iloc[::-1]),[0.,90.,190.,420.])
    with pytest.raises(ValueError,match="population mismatch"):
        validate_row_fitted(fitted,basename,listed=listed.iloc[:-1],science=science)
    bad=science.copy()
    bad.loc[0,"event_id"]=bad.loc[1,"event_id"]
    with pytest.raises(ValueError,match="duplicate event_id"):
        validate_row_fitted(fitted,basename,science=bad)
    bad=fitted.copy()
    bad.loc[0,"track_ndf"]=-1.
    with pytest.raises(ValueError,match="track acceptance or quality"):
        validate_row_fitted(bad,basename)
    # A superseded or malformed public compact product must never route to legacy.
    with pytest.raises(ValueError,match="Invalid compact fitted column schema"):
        prepare_task5_fitted_input(fitted.drop(columns=["p1_zpos"]),basename)
    with pytest.raises(ValueError,match="Task5 consumer migration"):
        prepare_task5_fitted_input(fitted,basename,source_path=fitted_path)
    assert "tt_task4_fit" not in fitted
    with pytest.raises(FileExistsError):
        t4.main()


@pytest.mark.parametrize("kind",["missing","mixed","nonfinite","unordered","wrong_dtype"])
def test_geometry_columns_reject_invalid_acquisition(kind):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import (
        geometry_from_rows,load_physics,
    )
    frame=pd.DataFrame({"p1_zpos":[0.,0.],"p2_zpos":[90.,90.],"p3_zpos":[190.,190.],"p4_zpos":[420.,420.]})
    if kind=="missing":
        frame=frame.drop(columns="p4_zpos")
    elif kind=="mixed":
        frame.loc[1,"p2_zpos"]=100.
    elif kind=="nonfinite":
        frame.loc[0,"p2_zpos"]=np.nan
    elif kind=="unordered":
        frame["p3_zpos"]=40.
    else:
        frame["p2_zpos"]=frame["p2_zpos"].astype(np.float32)
    with pytest.raises(ValueError):
        geometry_from_rows(frame,load_physics())


def test_compact_residuals_are_actual_timtrack_values(monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import TRACK,RESIDUALS
    module=entry()
    z=np.array([0.,90.,190.,420.])
    c=299.792458
    scale=.666666667*c
    geometry={"z_mm":z.tolist(),"c_mm_ns":c,"tdiff_to_x":scale,"strip_length_mm":300.}
    cfg=module.load_config(module.DEFAULT_CONFIG,"1",geometry)
    # Imperfect observations: residuals need not agree between fitting methods.
    x=10+.1*z+np.array([.5,-1.,2.,.7])
    y=-20+.2*z+np.array([1.,-.6,-1.2,.3])
    t=1+(1/c)*np.sqrt(1+.1**2+.2**2)*z+np.array([.05,-.02,.04,-.03])
    plane=np.column_stack((np.full(4,20.),np.zeros(4),t,x/scale,x,y))
    data=pd.DataFrame([plane.ravel()],columns=PLANE_COLUMNS)
    data["pos_plane_activity"]=np.array([15],dtype=np.uint8)
    data["event_id"]=np.array([0],dtype=np.int64)
    original=module.run_timtrack_batch
    captured=[]
    def record(*args,**kwargs):
        fit,iterations,profile=original(*args,**kwargs)
        captured.append(fit.copy())
        return fit,iterations,profile
    monkeypatch.setattr(module,"run_timtrack_batch",record)
    reference=module.reconstruct_events(data,cfg,geometry,compact=False)
    compact=module.reconstruct_events(data,cfg,geometry,compact=True)
    pd.testing.assert_frame_equal(compact[list(TRACK)],reference[["x","y","t0","s","xp","yp"]].rename(columns={"x":"x0","y":"y0"}),check_exact=True)
    assert np.isfinite(compact["tim_res_t_1"].iloc[0])
    pd.testing.assert_frame_equal(compact[list(RESIDUALS)],captured[1][list(RESIDUALS)],check_exact=True)
    for prefix in ("tim_res", "tim_ext_res"):
        for p in range(1,5):
            np.testing.assert_array_equal(compact[f"{prefix}_x_{p}"] * cfg["ss"],
                                          captured[0][f"{prefix}_tdif_{p}"])
            np.testing.assert_array_equal(compact[f"{prefix}_y_{p}"], captured[0][f"{prefix}_ystr_{p}"])
            np.testing.assert_array_equal(compact[f"{prefix}_t_{p}"], captured[0][f"{prefix}_tsum_{p}"])
    residual=lambda k: compact[[f"tim_res_{k}_{p}" for p in range(1,5)]].to_numpy()
    # Independent X-coordinate prediction from the actual TimTrack parameters.
    tt=captured[0].iloc[0]
    np.testing.assert_array_equal(residual("x")[0], x-(tt.tim_x+tt.tim_xp*z))
    chi=np.sum((residual("x")/cfg["anc_sx"])**2+
               (residual("y")/cfg["anc_sy"])**2+
               (residual("t")/cfg["anc_sts"])**2,axis=1)
    assert not any(key.startswith(("tim_res_tdif_", "tim_ext_res_tdif_",
                                    "tim_res_ystr_", "tim_ext_res_ystr_",
                                    "tim_res_tsum_", "tim_ext_res_tsum_")) for key in compact)
    np.testing.assert_allclose(chi,captured[0]["tim_th_chi"],rtol=1e-12,atol=1e-12)
    assert "tim_event_charge" not in captured[1]
    assert "tim_tt_task3_list" not in captured[1]
    assert "det_tt_task3_list" not in captured[1]
    assert "tim_th_chi" not in captured[1]
    assert "s_err" not in compact


@pytest.mark.parametrize("fixed,detached,expected_ndf",[(False,False,0),(True,False,1),(True,True,0)])
def test_final_track_quality_support_and_nominal_ndf(fixed,detached,expected_ndf):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_event import final_track_quality
    z=np.array([0.,90.,190.,420.])
    active=np.array([[True,False,True,False],[False]*4])
    params=np.array([[10.,20.,1.,.004,.1,.2],[np.nan]*6])
    x=np.array([10.+.1*z,[np.nan]*4])
    y=np.array([20.+.2*z,[np.nan]*4])
    t=np.array([1.+.5+.004*np.sqrt(1+.1**2+.2**2)*z,[np.nan]*4])
    x[0,0]+=2.
    y[0,2]+=3.
    t[0,2]+=.4
    x[0,1]=y[0,1]=t[0,1]=np.nan
    x[0,3]=y[0,3]=t[0,3]=1e6
    chi,ndf=final_track_quality(x,y,t,z,active,params,np.array([True,False]),
        np.array([detached,False]),fixed_speed=fixed,sigma_x=2.,sigma_y=3.,sigma_t=.4,time_offset=.5)
    np.testing.assert_allclose(chi[0],3.,rtol=1e-12,atol=1e-12)
    assert ndf[0]==expected_ndf
    assert np.isnan(chi[1]) and np.isnan(ndf[1])
