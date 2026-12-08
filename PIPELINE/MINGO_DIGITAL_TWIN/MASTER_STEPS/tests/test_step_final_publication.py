"""Exercise STEP_FINAL restart through its normal CLI entry point."""

import json
from pathlib import Path
import sys

import pandas as pd
import pytest


MASTER_STEPS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MASTER_STEPS))

from STEP_SHARED import publication  # noqa: E402
from STEP_FINAL import step_final_daq_to_station_dat as step  # noqa: E402


@pytest.mark.parametrize(("registry_enabled", "timing_sigma", "isolated"), [
    (False, .500, False), (True, .320, False), (False, .320, True),
])
def test_step_final_resumes_interrupted_multi_file_output(tmp_path, monkeypatch, registry_enabled,
                                                          timing_sigma, isolated):
    out = tmp_path / "out"
    source = tmp_path / "input"
    run = source / ("SIM_RUN_" + "_".join(["001"] * 10))
    run.mkdir(parents=True)
    metadata = {"step": "STEP_1", "config": {"cos_n": 2, "flux_cm2_min": 1.0}}
    metadata = {"step": "STEP_2", "z_positions_raw_mm": [0, 10, 20, 30], "upstream": metadata}
    metadata = {"step": "STEP_3", "config": {"efficiencies": [0.9] * 4}, "upstream": metadata}
    metadata = {"step": "STEP_4", "config": {"time_sigma_ns": timing_sigma}, "upstream": metadata}
    slew = {"model": "strip_common_log1p_tot_v1", "slope_ns": -0.5,
            "pivot_tot_ns": 12.0, "min_tot_ns": 0.0, "max_tot_ns": 54.51674041353878}
    if not registry_enabled:
        slew = {"model": "none"}
    metadata = {"step": "STEP_8", "config": {"slewing": slew}, "upstream": metadata}
    metadata = {"step": "STEP_9", "config": {"trigger_combinations": ["12"]}, "upstream": metadata}
    metadata = {"step": "STEP_10", "simulation_run_id": "test-realization", "upstream": metadata}

    chunk = run / "part.pkl"
    pd.DataFrame({
        **{channel: [0.0] * 3 for channel in step.PAYLOAD_CHANNELS},
        "event_id": [0, 1, 2],
        "T_thick_s": [0.0, 1.0, 2.0],
        "X_gen": [1.0] * 3,
        "Y_gen": [1.0] * 3,
        "Theta_gen": [0.1] * 3,
        "Phi_gen": [0.1] * 3,
    }).to_pickle(chunk)
    (run / "step_10_chunks.chunks.json").write_text(
        json.dumps({"metadata": metadata, "chunks": [str(chunk)]})
    )
    mesh = {"done": 0, "cos_n": 2, "flux_cm2_min": 1.0}
    mesh.update({f"step_{i}_id": "001" for i in range(1, 11)})
    mesh.update({f"eff_p{i}": 0.9 for i in range(1, 5)})
    mesh.update({f"z_p{i}": (i - 1) * 10 for i in range(1, 5)})
    mesh_dir = tmp_path / "mesh" if isolated else tmp_path
    mesh_dir.mkdir(exist_ok=True)
    mesh_path = mesh_dir / "param_mesh.csv"
    pd.DataFrame([mesh]).to_csv(mesh_path, index=False)

    physics = tmp_path / "step_physics.yaml"
    physics.write_text("seed: 123\n")
    (tmp_path / "step_runtime.yaml").write_text(
        f"input_dir: {source}\noutput_dir: {out}\nparam_mesh_dir: {mesh_dir}\n"
        "param_mesh_sim_run: none\ninput_sim_run: all\ninput_collect: baseline_only\n"
        "write_sidecars: true\ntarget_rows: 2\nfiles_per_station_conf: 2\n"
        f"payload_sampling: sequential_random_start\nregistry_enabled: {str(registry_enabled).lower()}\n"
    )
    monkeypatch.setattr(step, "STRUCTURED_LOG_ENABLED", False)
    monkeypatch.setattr(step, "SIM_IMPORT_HISTORY_DEFAULT", tmp_path / "unused-history.csv")
    monkeypatch.setattr(step, "SIMULATED_DATA_DIR_DEFAULT", out)
    monkeypatch.setattr(step, "SIMULATED_DATA_FILES_DIR_DEFAULT", out / "FILES")
    monkeypatch.setattr(step, "STATIONS_STEP1_DIR_DEFAULT", tmp_path / "station")
    argv = ["step_final", "--config", str(physics), "--ignore-backpressure"]
    if isolated:
        runtime = tmp_path / "step_runtime.yaml"
        with runtime.open("a") as stream:
            stream.write(f"isolated_workspace: {tmp_path}\nsidecar_output_dir: {out / 'FILES_SIDECARS'}\n")
            stream.write("param_mesh_mismatch_strategy: skip\n")
        argv += ["--backpressure-threshold", "0"]
        # Assert the real entrypoint does not consult the default queue/history.
        snapshot = step.build_pending_backpressure_snapshot
        watermark = step.load_import_history_high_watermark
        names = step.load_import_history_output_names
        def checked_snapshot(simulated, files, station):
            assert (simulated, files, station) == (out, out/"FILES", tmp_path/"isolated-empty-station-step1")
            return snapshot(simulated, files, station)
        def checked_watermark(path):
            assert path == tmp_path/"isolated-empty-import-history.csv"
            return watermark(path)
        def checked_names(path):
            assert path == tmp_path/"isolated-empty-import-history.csv"
            return names(path)
        monkeypatch.setattr(step, "build_pending_backpressure_snapshot", checked_snapshot)
        monkeypatch.setattr(step, "load_import_history_high_watermark", checked_watermark)
        monkeypatch.setattr(step, "load_import_history_output_names", checked_names)
    monkeypatch.setattr(sys, "argv", argv)

    replace = publication.os.replace

    def interrupt_dat(src, dst):
        if dst.suffix == ".dat" and dst.parent == out / "FILES":
            raise OSError("injected DAT publication interruption")
        return replace(src, dst)

    with monkeypatch.context() as interrupted:
        interrupted.setattr(publication.os, "replace", interrupt_dat)
        with pytest.raises(OSError, match="injected DAT"):
            step.main()
    assert not list((out / "FILES").glob("*.dat"))
    assert (out / ".step-final-publication.json").exists()

    step.main()
    dats = sorted((out / "FILES").glob("*.dat"))
    sidecars = sorted((out / "FILES_SIDECARS").glob("*.parquet"))
    params = pd.read_csv(out / "step_final_simulation_params.csv")
    assert len(dats) == len(sidecars) == 2
    assert params["file_name"].tolist() == [dat.name for dat in dats]
    assert params["simulation_run_id"].tolist() == ["test-realization"] * 2
    assert params["file_id"].nunique() == 2
    assert params["param_hash"].nunique() == 1
    assert params["param_hash_version"].tolist() == [2, 2]
    assert params["rpc_time_sigma_ns"].tolist() == [timing_sigma, timing_sigma]
    assert params["fee_slewing_model"].tolist() == [slew["model"]] * 2
    assert params["fee_slewing_slope_ns"].tolist() == [slew.get("slope_ns", 0.)] * 2
    for key in ("pivot_tot_ns", "min_tot_ns", "max_tot_ns"):
        col = params[f"fee_slewing_{key}"]
        if key in slew:
            assert col.tolist() == pytest.approx([slew[key]] * 2)
        else:
            assert col.isna().all()
    assert all(json.loads(value)["STEP_8"]["slewing"] == slew
               for value in params["effective_upstream_physics_json"])
    assert all(json.loads(value)["STEP_4"]["time_sigma_ns"] == timing_sigma
               for value in params["effective_upstream_physics_json"])
    sidecar_frames = [pd.read_parquet(sidecar) for sidecar in sidecars]
    for dat, frame, file_id in zip(dats, sidecar_frames, params["file_id"]):
        assert frame["file_name"].tolist() == [dat.name] * 2
        assert frame["simulation_run_id"].tolist() == ["test-realization"] * 2
        assert frame["file_id"].tolist() == [file_id] * 2
        assert frame.attrs["effective_upstream_physics"]["STEP_4"]["time_sigma_ns"] == timing_sigma
        assert frame.attrs["effective_upstream_physics"]["STEP_8"]["slewing"] == slew
    assert sidecar_frames[0]["station_datetime"].max() < sidecar_frames[1]["station_datetime"].min()
    if registry_enabled:
        registry = json.loads((out / "step_final_output_registry.json").read_text())
        assert [entry["file_name"] for entry in registry["files"]] == [dat.name for dat in dats]
        assert [entry["file_id"] for entry in registry["files"]] == params["file_id"].tolist()
    assert pd.read_csv(mesh_path)["done"].tolist() == [1]
    assert not (out / ".step-final-publication.json").exists()


def test_parameter_hash_tracks_calibration_content_without_realization_or_path():
    stage = {
        "step": "STEP_8",
        "simulation_run_id": "first",
        "config": {"seed": 1, "tot_calibration_sha256": "digest-a", "tot_to_charge_calibration_path": "/source"},
    }
    relocated = {
        **stage,
        "simulation_run_id": "second",
        "config": {**stage["config"], "seed": 2, "tot_to_charge_calibration_path": "/copy"},
    }
    changed = {**stage, "config": {**stage["config"], "tot_calibration_sha256": "digest-b"}}

    def hash_for(meta):
        return step.compute_physical_param_hash({"cos_n": 2}, step.lineage_physics(meta))

    assert hash_for(stage) == hash_for(relocated)
    assert hash_for(stage) != hash_for(changed)


def test_mesh_completion_survives_row_pruning_and_preserves_independent_realizations(tmp_path):
    mesh = tmp_path / "mesh.csv"
    pd.DataFrame({
        "param_set_id": [101, None, 103],
        "done": [0, 0, 0],
        "cos_n": [2.0, 2.0, 2.0],
    }).to_csv(mesh, index=False)

    assert step.mark_mesh_row_done(mesh, 103)
    assert pd.read_csv(mesh)["done"].tolist() == [0, 0, 1]

    params = tmp_path / "published.csv"
    pd.DataFrame({"param_set_id": [101, 103]}).to_csv(params, index=False)
    assert step.reconcile_mesh_done_from_sim_params(mesh, params) == 1
    assert pd.read_csv(mesh)["done"].tolist() == [1, 0, 1]



def test_random_payload_time_order_keeps_truth_paired():
    payload, sidecar, offsets = step.chronological_payloads(
        ["third", "first", "second"], [{"id": 3}, {"id": 1}, {"id": 2}], [10.5, 6., 6.]
    )
    assert payload == ["first", "second", "third"]
    assert [record["id"] for record in sidecar] == [1, 2, 3]
    assert offsets == [0., 0., 4.5]


def test_fee_slewing_parameter_fields_and_hash_identity():
    enabled = {"model": "strip_common_log1p_tot_v1", "slope_ns": -0.5,
               "pivot_tot_ns": 12.0, "min_tot_ns": 0.0, "max_tot_ns": 54.51674041353878}
    physics = {"STEP_8": {"slewing": enabled}}
    flat = step.fee_slewing_parameter_columns(physics)
    assert flat == {f"fee_slewing_{key}": value for key, value in enabled.items()}
    unknown = step.fee_slewing_parameter_columns({})
    assert all(value is None for value in unknown.values())
    disabled = step.fee_slewing_parameter_columns({"STEP_8": {}})
    assert disabled["fee_slewing_model"] == "none"
    assert disabled["fee_slewing_slope_ns"] == 0.
    assert disabled["fee_slewing_pivot_tot_ns"] is None
    h = step.compute_physical_param_hash({}, physics)
    for key, value in (("slope_ns", -0.4), ("pivot_tot_ns", 10.), ("max_tot_ns", 50.)):
        other = {"STEP_8": {"slewing": {**enabled, key: value}}}
        assert step.compute_physical_param_hash({}, other) != h
    assert step.compute_physical_param_hash({}, {"STEP_8": {"slewing": {"model": "none"}}}) != h
