"""Configuration and isolation regression tests for the controlled benchmark."""
from pathlib import Path
import sys
import json

import pandas as pd
import pytest

MASTER=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(MASTER))
import controlled_slew_benchmark as benchmark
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
