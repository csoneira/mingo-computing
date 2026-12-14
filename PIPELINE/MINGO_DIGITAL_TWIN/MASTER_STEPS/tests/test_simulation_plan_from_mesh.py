"""Real repository YAML/mesh bridge and bounded numerical prefix."""
import csv
import json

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
        n_tracks=cfg["n_tracks"], xlim=cfg["xlim_mm"], ylim=cfg["ylim_mm"],
        z_plane=cfg["z_plane_mm"], cos_n=cfg["cos_n"], seed=cfg["seed"],
        thick_rate_hz=1.5 * (2 * cfg["xlim_mm"]) * (2 * cfg["ylim_mm"]) / 100 / 60,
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
