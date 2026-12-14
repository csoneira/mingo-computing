"""Regression for scheduler exact prefix admission and nonmutating repair."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
import pandas as pd
import pytest

DT = Path(__file__).resolve().parents[2]
def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, DT / relative)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

@pytest.mark.parametrize("kind", ["unrelated_child", "missing_payload", "valid"])
def test_cache_counts_only_exact_valid_requested_run(tmp_path, monkeypatch, kind):
    helper = module("refresh_work_cache", "ORCHESTRATOR/helpers/refresh_step_work_cache.py")
    root = tmp_path / "intersteps"
    root.mkdir()
    mesh = tmp_path / "param_mesh.csv"
    pd.DataFrame([{"done":0, **{f"step_{i}_id":"001" for i in range(1,11)}}]).to_csv(mesh,index=False)
    first = root / "STEP_1_TO_2/SIM_RUN_001"
    first.mkdir(parents=True)
    (first / "muon_sample_10.pkl").write_bytes(b"presence-only fixture")
    second = root / ("STEP_2_TO_3/SIM_RUN_001_002" if kind=="unrelated_child" else "STEP_2_TO_3/SIM_RUN_001_001")
    second.mkdir(parents=True)
    if kind!="missing_payload":
        (second / "step_2.pkl").write_bytes(b"presence-only fixture")
    out = tmp_path / "cache.csv"
    monkeypatch.setattr(sys,"argv",["refresh",str(mesh),str(root),str(out),str(tmp_path/"state.csv"),str(tmp_path/"stuck.csv"),str(tmp_path/"broken.csv"),"0","1800"])
    assert helper.main()==0
    with out.open() as handle:
        rows=list(csv.DictReader(handle))
    # Inspect the existing public scheduler state schema, not private globals.
    step2=next(row for row in rows if row["step"]=="2")
    assert int(step2["has_work"]) == (0 if kind=="valid" else 1)

def test_legacy_repair_never_rewrites_live_mesh(tmp_path):
    helper = module("repair_mesh", "ORCHESTRATOR/maintenance/repair_param_mesh_step_ids.py")
    assert helper.KEY_COLUMNS_BY_STEP["step_1_id"] == ["cos_n","flux_cm2_min","n_tracks"]
    mesh=tmp_path/"param_mesh.csv"
    raw=b"done,step_1_id,cos_n,flux_cm2_min,n_tracks\n0,001,2,1.5,1000\n"
    mesh.write_bytes(raw)
    with pytest.raises(RuntimeError,match="Automatic mesh ID rewriting is disabled"):
        helper.repair_param_mesh_step_ids(mesh,apply=True)
    assert mesh.read_bytes()==raw
