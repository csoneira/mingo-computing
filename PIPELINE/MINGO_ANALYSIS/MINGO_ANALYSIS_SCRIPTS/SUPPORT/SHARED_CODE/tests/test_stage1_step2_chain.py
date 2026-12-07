"""The Step 2 guide binds gate publication to an immutable fitted generation."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import should_write_step1_metadata

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
GUIDE = SCRIPTS / "STAGES/STAGE_1/EVENT_DATA/STEP_2/guide_step_2.py"
spec = importlib.util.spec_from_file_location("step2_guide", GUIDE)
guide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)


def test_gate_scheduler_uses_existing_fitted_generation_and_skips_current(tmp_path, monkeypatch):
    lake = tmp_path / "STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE"
    lake.mkdir(parents=True)
    source = lake / "fitted_mi0126317171353.parquet"
    frame = pd.DataFrame({"event_id": [1, 2]})
    frame.attrs["reconstruction_provenance"] = {"4": {"generation_id": "fit1"}}
    frame.to_parquet(source, index=False)
    assert guide.generation(source, 4) == "fit1"
    before = source.read_bytes()
    signature = guide.source_signature(source)
    output = lake.parent / "PARQUET_LAKE/postprocessed_mi0126317171353.parquet"
    calls = []

    def fake_gate(command, check):
        calls.append(command)
        assert Path(command[-1]) == source
        gated = pd.read_parquet(source)
        gated.attrs["reconstruction_provenance"]["5"] = {"generation_id": "gate1"}
        output.parent.mkdir(exist_ok=True)
        gated.to_parquet(output, index=False)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(guide.subprocess, "run", fake_gate)
    monkeypatch.setattr(guide, "gate_revision", lambda root: "config1")
    assert guide.process_gates(tmp_path, 1, 1, tmp_path) == 0
    assert guide.process_gates(tmp_path, 1, 1, tmp_path) == 0
    assert len(calls) == 1
    assert source.read_bytes() == before
    assert guide.source_signature(source) == signature
    monkeypatch.setattr(guide, "gate_revision", lambda root: "config2")
    assert guide.process_gates(tmp_path, 1, 1, tmp_path) == 0
    assert len(calls) == 2


def test_step2_metadata_policy_independent_of_step1(tmp_path):
    root = tmp_path / "config"
    event = root / "STAGE_1/EVENT_DATA"
    for step, value in [(1, "false"), (2, "true")]:
        directory = event / f"STEP_{step}"
        directory.mkdir(parents=True)
        (directory / f"config_step_{step}.yaml").write_text(f"metadata_outputs:\n  execution: {value}\n")
    one = tmp_path / "station/STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA/task_4_metadata_execution.csv"
    two = tmp_path / "station/STAGE_1/EVENT_DATA/STEP_2/TASK_7/METADATA/task_7_metadata_execution.csv"
    assert not should_write_step1_metadata(one, master_config_root=root)[0]
    assert should_write_step1_metadata(two, master_config_root=root)[0]


def test_step2_parameter_references_use_authoritative_step1(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.config_loader import load_parameter_overrides

    event = tmp_path / "STAGE_1/EVENT_DATA"
    def write(relative, rows):
        path = event / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("parameter,default,station_1,source_task\n" + rows)
        return path

    write("STEP_1/TASK_3/config_filter_parameters_task_3.csv", "timing,2,3,\n")
    write("STEP_1/TASK_4/config_parameters_task_4.csv", "position,100,200,\ntiming,,,task_3_filter\n")
    # Stale copies must not override the owning task.
    write("STEP_2/TASK_4/config_parameters_task_4.csv", "position,999,999,\n")
    consumer = write("STEP_2/TASK_5/config_parameters_task_5.csv", "position,,,task_4\ntiming,,,task_3_filter\n")
    assert load_parameter_overrides(consumer, "1") == {"position": 200, "timing": 3}
    assert load_parameter_overrides(consumer, "2") == {"position": 100, "timing": 2}


def test_gate_revision_tracks_upstream_parameter_changes(tmp_path):
    event = tmp_path / "STAGE_1/EVENT_DATA"
    for task in (2, 3, 4):
        source = event / f"STEP_1/TASK_{task}/config_parameters_task_{task}.csv"
        source.parent.mkdir(parents=True)
        source.write_text("original")
        before = guide.gate_revision(tmp_path)
        source.write_text("changed")
        assert guide.gate_revision(tmp_path) != before
