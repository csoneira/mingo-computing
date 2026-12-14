"""Real repository YAML/mesh bridge and bounded numerical prefix."""
import csv
import json

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED import (
    simulation_plan_from_mesh as bridge,
    simulation_reference_prefix as reference,
)


def make_mesh(path, *, count=5000, done="0"):
    row = {
        "done": done, "param_set_id": "", "param_date": "",
        "step_1_id": "001", "cos_n": 2, "flux_cm2_min": 1.5, "n_tracks": count,
        **{f"z_p{i}": 65 * (i - 1) for i in range(1, 5)},
        **{f"eff_p{i}": .9 for i in range(1, 5)},
        **dict(zip((f"trigger_c{i}" for i in range(1, 5)), ["12", "23", "34", "13"])),
    }
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=row)
        writer.writeheader()
        writer.writerow(row)
        writer.writerow({**row, "z_p4": 220})
    return path


def build(path):
    return bridge.plan_from_mesh(
        mesh=path, selections={"A": 0, "B": 1}, batch_id="reference",
        implementation_id="test-code", master_seed=42, share_group="one-population"
    )


def test_actual_config_and_mesh_read_only(tmp_path):
    path = make_mesh(tmp_path / "mesh.csv")
    before = path.read_bytes()
    data = json.loads(build(path))
    assert path.read_bytes() == before
    assert len(data["nodes"]) == 19
    assert len(data["targets"]) == 2
    stage1 = next(n["configuration"] for n in data["nodes"].values() if n["step"] == 1)
    assert stage1["n_tracks"] == 5000
    assert stage1["chunk_rows"] == 50000
    assert "param_mesh_dir" not in stage1
    step8 = next(n["configuration"] for n in data["nodes"].values() if n["step"] == 8)
    assert len(step8["tot_calibration_sha256"]) == 64


def test_reference_real_kernels_shared_generation(tmp_path):
    path = make_mesh(tmp_path / "mesh.csv")
    plan_json = build(path)
    plan = json.loads(plan_json)
    products = reference.run_prefix(plan_json)
    assert len(products) == 3
    generated_id = next(k for k in products if plan["nodes"][k]["step"] == 1)
    generated = products[generated_id]
    cfg = plan["nodes"][generated_id]["configuration"]
    expected = reference.generation.prune_step1(reference.generation.generate_muon_sample(
        n_tracks=cfg["n_tracks"], xlim=float(cfg["xlim_mm"]), ylim=float(cfg["ylim_mm"]),
        z_plane=float(cfg["z_plane_mm"]), cos_n=cfg["cos_n"], seed=cfg["seed"],
        thick_rate_hz=(2.0 * float(cfg["xlim_mm"])) * (2.0 * float(cfg["ylim_mm"])) / 100.0 * float(cfg["flux_cm2_min"]) / 60.0,
        drop_last_second=True,
    ))
    pd.testing.assert_frame_equal(generated, expected)
    assert not generated.empty
    for key, result in products.items():
        if key == generated_id:
            continue
        assert set(result["event_id"]) <= set(generated["event_id"])
        assert not result.empty
        assert result["tt_crossing"].notna().all()
        cfg2 = plan["nodes"][key]["configuration"]
        bounds, _ = reference.crossing.resolve_active_area_bounds(cfg2)
        direct = reference.crossing.calculate_intersections(
            generated, reference.crossing.normalize_positions(cfg2["z_positions"], True),
            bounds, cfg["c_mm_per_ns"],
        )
        direct = reference.crossing.prune_step2(
            direct[direct["tt_crossing"].notna()].reset_index(drop=True))
        pd.testing.assert_frame_equal(result, direct)


def test_published_rejected_and_work_bounded(tmp_path):
    path = make_mesh(tmp_path / "mesh.csv", done="1")
    with pytest.raises(ValueError, match="unassigned and pending"):
        build(path)
    path = make_mesh(path, count=100000)
    with pytest.raises(ValueError, match="bounded"):
        reference.run_prefix(build(path))


def test_tampered_plan_rejected(tmp_path):
    data = json.loads(build(make_mesh(tmp_path / "mesh.csv")))
    data["batch_id"] = "changed"
    with pytest.raises(ValueError, match="plan identity"):
        reference.run_prefix(json.dumps(data))


def test_reference_avalanche_and_induction_chunked(tmp_path):
    mesh = make_mesh(tmp_path / "mesh.csv")
    configs = bridge.stage_settings()
    configs["2"]["chunk_rows"] = 7
    configs["3"]["chunk_rows"] = 5
    spec = bridge.build_plan(
        batch_id="response", implementation_id="test-code", master_seed=42,
        requests=bridge.mesh_requests(mesh, {"A": 0, "B": 1}, share_group="one-population"),
        stage_configs=configs,
    )
    plan = json.loads(spec)
    frames = reference.run_prefix(spec, through=4)
    assert len(frames) == 7
    again = reference.run_prefix(spec, through=4)
    for key, frame in frames.items():
        pd.testing.assert_frame_equal(frame, again[key])
        node = plan["nodes"][key]
        stage = node["step"]
        if stage not in (3, 4):
            continue
        parent = node["parent_node_id"]
        parent_frame = frames[parent]
        cfg = node["configuration"]
        rng = np.random.default_rng(cfg["seed"])
        size = plan["nodes"][parent]["configuration"]["chunk_rows"]
        chunks = [parent_frame.iloc[i:i + size].reset_index(drop=True)
                  for i in range(0, len(parent_frame), size)]
        assert len(chunks) > 1
        if stage == 3:
            expected = [reference.avalanche.prune_step3(reference.avalanche.build_avalanche(
                chunk, cfg["efficiencies"], cfg["townsend_alpha_per_mm"],
                cfg["avalanche_gap_mm"], cfg["avalanche_electron_sigma"], rng))
                for chunk in chunks]
            assert frame["tt_avalanche"].notna().any()
        else:
            ancestor = plan["nodes"][plan["nodes"][parent]["parent_node_id"]]
            bounds, _ = reference.crossing.resolve_active_area_bounds(ancestor["configuration"])
            readout, _ = reference.induction.resolve_step4_readout_geometry(cfg, bounds)
            expected = [reference.induction.prune_step4(reference.induction.induce_signal(
                reference.induction.select_step4_input_columns(chunk),
                cfg["x_noise_mm"], cfg["time_sigma_ns"], cfg["lorentzian_gamma_mm"],
                cfg["induced_charge_fraction"], readout, rng, None, None))
                for chunk in chunks]
            assert frame["tt_hit"].notna().any()
        pd.testing.assert_frame_equal(frame, pd.concat(expected, ignore_index=True))
        assert frame["event_id"].tolist() == parent_frame["event_id"].tolist()


def test_reference_stage_limit(tmp_path):
    spec = build(make_mesh(tmp_path / "mesh.csv"))
    with pytest.raises(ValueError, match="stages 1 through 4"):
        reference.run_prefix(spec, through=5)
