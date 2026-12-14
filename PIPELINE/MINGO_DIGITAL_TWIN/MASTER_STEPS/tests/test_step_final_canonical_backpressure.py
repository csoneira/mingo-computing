"""STEP_FINAL's actual source gate counts selected canonical ownership."""
import fcntl
import json
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest
import yaml
import pandas as pd

MASTER_STEPS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MASTER_STEPS))
from STEP_FINAL import step_final_daq_to_station_dat as step  # noqa: E402
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1

NAME = "mi0026317171353.dat"


@pytest.fixture
def layout(tmp_path, monkeypatch):
    repo = tmp_path / "legacy"
    out = repo / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
    files = out / "FILES"
    files.mkdir(parents=True)
    legacy = repo / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00"
    state = legacy / "STAGE_0/SIMULATION"
    state.mkdir(parents=True)
    legacy_step1 = legacy / "STAGE_1/EVENT_DATA/STEP_1"
    legacy_step1.mkdir(parents=True)
    root = guide_step1.prepare_root(tmp_path / "canonical", "0", True)
    registry = out / "step_final_simulation_params.csv"
    registry.write_text("file_name,param_hash,z_plane_1,z_plane_2,z_plane_3,z_plane_4\n")
    config = tmp_path / "step1.yaml"
    config.write_text("event_data_step1_run_matrix:\n  enabled: false\n")
    profile = tmp_path / "operations.yaml"
    profile.write_text(yaml.safe_dump({"activation_enabled": True, "stations": {"0": {
        "enabled": True, "root": str(root), "simulation_registry": str(registry),
        "step1_config": str(config), "minimum_free_bytes": 1}}}))
    owner = {"mode": "canonical-step1", "repository_root": str(repo),
             "source_dir": str(files), "profile": str(profile), "root": str(root),
             "registry": str(registry), "baseline_files": {}}
    marker = state / ".canonical-step1-owner.json"
    marker.write_text(json.dumps(owner))
    monkeypatch.setattr(step, "REPO_ROOT", repo)
    monkeypatch.setattr(step, "STATIONS_STEP1_DIR_DEFAULT", legacy_step1)
    return out, files, legacy_step1, root, marker, owner, profile


def snapshot(layout):
    out, files, legacy_step1, _, _, _, _ = layout
    root, baseline = step._canonical_backpressure_owner(out)
    return step.build_pending_backpressure_snapshot(out, files, legacy_step1,
        canonical_root=root, baseline_files=baseline)


def test_legacy_parity_and_canonical_transition(layout):
    out, files, legacy_step1, root, marker, owner, _ = layout
    dat = files / NAME
    dat.write_bytes(b"published")
    assert step.build_pending_backpressure_snapshot(out, files, legacy_step1)["pending_total"] == 1
    marker.unlink()
    assert step._canonical_backpressure_owner(out) == (None, None)
    marker.write_text(json.dumps(owner))
    assert snapshot(layout)["pending_total"] == 1
    (root / "inbox" / NAME).write_bytes(b"delivered")
    assert snapshot(layout)["pending_total"] == 1
    dat.unlink()
    assert snapshot(layout)["pending_total"] == 1
    assert snapshot(layout)["canonical_inbox"] == 1


def test_baseline_saturation_and_custom_output_gate(layout):
    out, files, _, _, marker, owner, _ = layout
    dat = files / NAME
    dat.write_bytes(b"retained baseline")
    info = dat.stat()
    owner["baseline_files"] = {NAME: [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]}
    marker.write_text(json.dumps(owner))
    assert snapshot(layout)["canonical_baseline"] == 1
    args = SimpleNamespace(backpressure_config=out / "missing.conf", backpressure_threshold=1,
                           ignore_backpressure=False)
    # This gate uses the custom output path, not module default output constants.
    assert step._run_step_final(args, out, None, {}, {}, {}, out, out / "journal") is None
    dat.write_bytes(b"changed baseline")
    with pytest.raises(RuntimeError, match="Baseline STEP_FINAL DAT changed"):
        snapshot(layout)


def test_busy_guard_invalid_root_and_disabled_threshold(layout):
    out, _, _, root, marker, owner, _ = layout
    with (root / ".step1.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError, match="writer busy"):
            snapshot(layout)
    (root / "working" / ".ingress-interrupted").mkdir()
    with pytest.raises(RuntimeError, match="guard unresolved"):
        snapshot(layout)
    (root / "working" / ".ingress-interrupted").rmdir()
    args = SimpleNamespace(backpressure_config=out / "missing.conf", backpressure_threshold=0,
                           ignore_backpressure=False)
    with pytest.raises(RuntimeError, match="requires active"):
        step._run_step_final(args, out, None, {}, {}, {}, out, out / "journal")
    owner["root"] = str(out / "missing-root")
    marker.write_text(json.dumps(owner))
    with pytest.raises(RuntimeError, match="route identity changed"):
        snapshot(layout)


def test_actual_start_and_mid_batch_gate_use_output_path(tmp_path, monkeypatch):
    source = tmp_path / "input"
    run = source / ("SIM_RUN_" + "_".join(["001"] * 10))
    run.mkdir(parents=True)
    metadata = {"step": "STEP_1", "config": {"cos_n": 2, "flux_cm2_min": 1.0}}
    metadata = {"step": "STEP_2", "z_positions_raw_mm": [0, 10, 20, 30], "upstream": metadata}
    metadata = {"step": "STEP_3", "config": {"efficiencies": [0.9] * 4}, "upstream": metadata}
    metadata = {"step": "STEP_4", "config": {"time_sigma_ns": 0.3}, "upstream": metadata}
    metadata = {"step": "STEP_9", "config": {"trigger_combinations": ["12"]}, "upstream": metadata}
    metadata = {"step": "STEP_10", "simulation_run_id": "gate-fixture", "upstream": metadata}
    chunk = run / "part.pkl"
    pd.DataFrame({
        **{channel: [0.0] * 3 for channel in step.PAYLOAD_CHANNELS},
        "event_id": [0, 1, 2], "T_thick_s": [0.0, 1.0, 2.0],
        "X_gen": [1.0] * 3, "Y_gen": [1.0] * 3,
        "Theta_gen": [0.1] * 3, "Phi_gen": [0.1] * 3,
    }).to_pickle(chunk)
    (run / "step_10_chunks.chunks.json").write_text(
        json.dumps({"metadata": metadata, "chunks": [str(chunk)]}))
    mesh = {"done": 0, "cos_n": 2, "flux_cm2_min": 1.0}
    mesh.update({f"step_{i}_id": "001" for i in range(1, 11)})
    mesh.update({f"eff_p{i}": 0.9 for i in range(1, 5)})
    mesh.update({f"z_p{i}": (i - 1) * 10 for i in range(1, 5)})
    pd.DataFrame([mesh]).to_csv(tmp_path / "param_mesh.csv", index=False)
    physics = tmp_path / "step_physics.yaml"
    physics.write_text("seed: 123\n")
    output = tmp_path / "custom-output"
    output.mkdir()
    owner_repo = tmp_path / "owner-repo"
    marker = owner_repo / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00/STAGE_0/SIMULATION/.canonical-step1-owner.json"
    marker.parent.mkdir(parents=True)
    root = guide_step1.prepare_root(tmp_path / "canonical", "0", True)
    registry = output / "step_final_simulation_params.csv"
    registry.write_text("file_name,param_hash,z_plane_1,z_plane_2,z_plane_3,z_plane_4\n")
    profile = tmp_path / "operations.yaml"
    config = tmp_path / "step1.yaml"
    config.write_text("event_data_step1_run_matrix:\n  enabled: false\n")
    profile.write_text(yaml.safe_dump({"activation_enabled": True, "stations": {"0": {
        "enabled": True, "root": str(root), "simulation_registry": str(registry),
        "step1_config": str(config), "minimum_free_bytes": 1}}}))
    marker.write_text(json.dumps({"mode": "canonical-step1", "repository_root": str(owner_repo),
        "source_dir": str(output / "FILES"), "profile": str(profile), "root": str(root),
        "registry": str(registry), "baseline_files": {}}))
    (tmp_path / "step_runtime.yaml").write_text(
        f"input_dir: {source}\noutput_dir: {output}\nparam_mesh_dir: {tmp_path}\n"
        "param_mesh_sim_run: none\ninput_sim_run: all\ninput_collect: baseline_only\n"
        "write_sidecars: false\ntarget_rows: 2\nfiles_per_station_conf: 2\n"
        "payload_sampling: sequential_random_start\nregistry_enabled: false\n")
    monkeypatch.setattr(step, "STRUCTURED_LOG_ENABLED", False)
    monkeypatch.setattr(step, "REPO_ROOT", owner_repo)
    monkeypatch.setattr(step, "SIM_IMPORT_HISTORY_DEFAULT", tmp_path / "unused-history.csv")
    monkeypatch.setattr(step, "STATIONS_STEP1_DIR_DEFAULT", tmp_path / "legacy-step1")
    observed = []
    original = step.build_pending_backpressure_snapshot
    def measured(root, files, legacy, **kwargs):
        assert root == output and files == output / "FILES"
        result = original(root, files, legacy, **kwargs)
        observed.append(result["pending_total"])
        return result
    monkeypatch.setattr(step, "build_pending_backpressure_snapshot", measured)
    warnings = []
    monkeypatch.setattr(step, "_log_warn", warnings.append)
    monkeypatch.setattr(sys, "argv", ["step_final", "--config", str(physics),
                                    "--backpressure-threshold", "1"])
    step.main()
    assert observed[0] == 0 and observed[-1] >= 1 and len(observed) >= 2
    assert any("status=blocked_between_files" in message for message in warnings)
    assert len(list((output / "FILES").glob("mi*.dat"))) == 1
