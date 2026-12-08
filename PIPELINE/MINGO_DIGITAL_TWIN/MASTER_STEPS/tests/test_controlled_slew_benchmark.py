"""Configuration and isolation regression tests for the controlled benchmark."""
from pathlib import Path
import sys
import json

import numpy as np
import pandas as pd
import pytest
import yaml

MASTER=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(MASTER))
import controlled_slew_benchmark as benchmark
from STEP_0 import step_0_setup_to_blank as setup
from STEP_FINAL import step_final_daq_to_station_dat as final


def test_generation_plan_is_bounded_and_stages_exist(tmp_path):
    for step,script in benchmark.SCRIPTS.items():
        assert (MASTER/f"STEP_{step}"/script).is_file()
    p,r=benchmark.isolated_configs(0,tmp_path/"mesh",tmp_path/"mesh")
    assert p["z_positions_override_mm"]==[0.,90.,190.,420.]
    assert p["event_limits_fallback_n_tracks"]==5_000_000
    assert p["event_limits_by_min_efficiency"] is None
    assert p["efficiencies"]==[.95] and p["efficiencies_identical"]
    assert not p["adapt_z_positions_for_station_date_range"]
    assert r["output_dir"]==str(tmp_path/"mesh")
    p1,r1=benchmark.isolated_configs(1,tmp_path/"step1",tmp_path/"mesh")
    assert r1["n_tracks"]==5_000_000
    with pytest.raises(ValueError,match="explicit upstream"):
        benchmark.isolated_configs(7,tmp_path/"step7",tmp_path/"mesh")


def test_two_arms_differ_only_in_slew(tmp_path):
    args=dict(previous=tmp_path/"common",run_id="SIM_RUN_001")
    a,ra=benchmark.isolated_configs(8,tmp_path/"a",tmp_path/"ma",arm="no_slew",**args)
    b,rb=benchmark.isolated_configs(8,tmp_path/"b",tmp_path/"mb",arm="rounded_slew",**args)
    assert a.pop("slewing")=={"model":"none"}
    assert b.pop("slewing")==benchmark.ROUNDED
    assert a==b
    for key in ("output_dir","param_mesh_dir"):
        ra.pop(key);rb.pop(key)
    assert ra==rb


def test_isolated_final_paths_reject_escape(tmp_path,monkeypatch):
    monkeypatch.setattr(final,"STRUCTURED_LOG_ENABLED",False)
    root=tmp_path/"work";root.mkdir()
    out=root/"arm"/"FINAL"
    p,c=benchmark.isolated_configs("FINAL",out,root/"arm"/"mesh",
        previous=root/"input",run_id="SIM_RUN_001",target_rows=12000)
    config,rt=root/"physics.yaml",root/"runtime.yaml"
    cfg={**p,**c}
    assert final.resolve_isolated_final_paths(cfg,out,config,rt)==(
        out,out/"FILES",root/"isolated-empty-station-step1",root/"isolated-empty-import-history.csv")
    with pytest.raises(ValueError,match="outside isolated"):
        final.resolve_isolated_final_paths({**cfg,"param_mesh_dir":str(tmp_path/"outside")},out,config,rt)
    with pytest.raises(ValueError,match="disabled registry"):
        final.resolve_isolated_final_paths({**cfg,"registry_enabled":True},out,config,rt)
    monkeypatch.setattr(final,"STRUCTURED_LOG_ENABLED",True)
    with pytest.raises(ValueError,match="SIM_STRUCTURED_LOGS_ENABLED"):
        final.resolve_isolated_final_paths(cfg,out,config,rt)


def test_manifest_validation_rejects_external_chunks(tmp_path):
    run=tmp_path/"SIM_RUN_001";run.mkdir()
    chunk=run/"part.pkl"
    pd.DataFrame({"event_id":[1,2]}).to_pickle(chunk)
    path=run/"step_7_chunks.chunks.json"
    manifest={"metadata":{"step":"STEP_7"},"row_count":2,"chunks":[str(chunk)]}
    path.write_text(json.dumps(manifest))
    stage=benchmark.validate_manifest(tmp_path,7)
    assert benchmark.read_ids(stage).tolist()==[1,2]
    outside=tmp_path/"outside.pkl"
    chunk.rename(outside)
    manifest["chunks"]=[str(outside)]
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match="outside expected run"):
        benchmark.validate_manifest(tmp_path,7)


def test_step10_match_proves_known_shift_and_rejects_unpaired_noise(tmp_path):
    cfg=benchmark.read_config(8,"physics")
    a=pd.DataFrame({"event_id":[1,2],"daq_jitter_ns":[.1,.2]})
    b=a.copy()
    for p in range(1,5):
        for strip in range(1,5):
            f,bk=cfg["qfront_offsets"][p-1][strip-1],cfg["qback_offsets"][p-1][strip-1]
            for frame in (a,b):
                frame[f"Q_front_{p}_s{strip}"]=[2.+f,0.]
                frame[f"Q_back_{p}_s{strip}"]=[4.+bk,0.]
            for prefix in ("T_front","T_back"):
                name=f"{prefix}_{p}_s{strip}"
                a[name]=[-130.,np.nan]
                b[name]=[-130.-.5*np.log(4/13),np.nan]
    pa,pb=tmp_path/"a.pkl",tmp_path/"b.pkl"
    a.to_pickle(pa);b.to_pickle(pb)
    sa,sb=({"chunks":[str(p)],"row_count":2} for p in (pa,pb))
    result=benchmark.compare_step10_chunks(sa,sb)
    assert result["complete_strip_instances"]==16
    assert result["max_abs_injected_response_error_ns"]<1e-12
    b.loc[0,"T_front_1_s1"]+=.01
    b.to_pickle(pb)
    with pytest.raises(AssertionError):
        benchmark.compare_step10_chunks(sa,sb)


def test_step0_explicit_geometry_requires_no_station_dictionary(tmp_path, monkeypatch):
    mesh=tmp_path/"mesh"
    physics,runtime=benchmark.isolated_configs(0,mesh,mesh)
    assert "station_config_root" not in runtime
    # Deliberately absent path, with a spy proving no enumeration occurs.
    runtime["station_config_root"]=str(tmp_path/"absent-stations")
    physics_path=tmp_path/"physics.yaml"
    runtime_path=tmp_path/"runtime.yaml"
    physics_path.write_text(yaml.safe_dump(physics))
    runtime_path.write_text(yaml.safe_dump(runtime))
    def unexpected_station_read(*args, **kwargs):
        pytest.fail("Fixed geometry must not enumerate station files")
    monkeypatch.setattr(setup,"list_station_config_files",unexpected_station_read)
    monkeypatch.setattr(sys,"argv",["step0","--config",str(physics_path),"--runtime-config",str(runtime_path)])
    setup.main()
    rows=pd.read_csv(mesh/"param_mesh.csv")
    assert len(rows)==1 and rows.n_tracks.iloc[0]==benchmark.N_TRACKS
    np.testing.assert_array_equal(rows[[f"z_p{i}" for i in range(1,5)]].iloc[0].to_numpy(dtype=float),benchmark.Z_MM)
    np.testing.assert_allclose(rows[[f"eff_p{i}" for i in range(1,5)]].iloc[0].to_numpy(dtype=float),.95)
    assert [str(rows[f"trigger_c{i}"].iloc[0]) for i in range(1,5)]==["12","23","34","13"]
    meta=json.loads((mesh/"param_mesh_metadata.json").read_text())
    assert meta["station_config_root"] is None
    assert meta["station_dictionary_used"] is False


@pytest.mark.parametrize("required_by", ["adapt_z_positions_for_station_date_range",
    "adapt_trigger_combinations_for_station_date_range","no_override"])
def test_step0_station_dependent_geometry_still_requires_dictionary(tmp_path,monkeypatch,required_by):
    mesh=tmp_path/"mesh"
    physics,runtime=benchmark.isolated_configs(0,mesh,mesh)
    if required_by=="no_override":
        physics.pop("z_positions_override_mm")
    else:
        physics[required_by]=True
    runtime["station_config_root"]=str(tmp_path/"absent-stations")
    p,r=tmp_path/"physics.yaml",tmp_path/"runtime.yaml"
    p.write_text(yaml.safe_dump(physics));r.write_text(yaml.safe_dump(runtime))
    monkeypatch.setattr(sys,"argv",["step0","--config",str(p),"--runtime-config",str(r)])
    with pytest.raises(FileNotFoundError,match="station_config_root not found"):
        setup.main()
    assert not mesh.exists()


def test_final_product_uses_public_geometry_schema(tmp_path):
    output=tmp_path/"FINAL"
    (output/"FILES").mkdir(parents=True)
    (output/"FILES_SIDECARS").mkdir()
    dat=output/"FILES/mi0000001000000.dat"
    dat.write_text("# metadata\nfirst event\nsecond event\n")
    physics={"STEP_7":benchmark.read_config(7,"physics"),
        "STEP_8":{"slewing":{"model":"none"}},
        "STEP_4":{"readout_geometry_mm":{"planes":{}}}}
    for p in range(1,5):
        widths=np.array([63.,63.,63.,98.] if p%2 else [98.,63.,63.,63.])
        centers=np.array([-113.5,-49.5,14.5,96.] if p%2 else [-96.,-14.5,49.5,113.5])
        physics["STEP_4"]["readout_geometry_mm"]["planes"][str(p)]={"strip_y_bounds_mm":
            np.column_stack((centers-widths/2,centers+widths/2)).tolist()}
    truth=pd.DataFrame({"event_id":[2,3],"sim_event_id":[10,11],"file_name":[dat.name]*2,
        "param_hash":["hash"]*2,"X_gen":[1.,2.],"Y_gen":[3.,4.],"Theta_gen":[.1,.2],"Phi_gen":[.3,.4]})
    truth.attrs["effective_upstream_physics"]=physics
    truth.to_parquet(output/"FILES_SIDECARS"/f"sidecar_{dat.stem}.parquet",index=False)
    index=output/"step_final_simulation_params.csv"
    row={"file_name":dat.name,"param_hash":"hash",**{f"z_plane_{k}":v for k,v in enumerate(benchmark.Z_MM,1)}}
    pd.DataFrame([row]).to_csv(index,index=False)
    assert benchmark.validate_final_product(output,"no_slew",2)["rows"]==2
    pd.DataFrame([{**row,"z_plane_4":421.}]).to_csv(index,index=False)
    with pytest.raises(AssertionError):
        benchmark.validate_final_product(output,"no_slew",2)
