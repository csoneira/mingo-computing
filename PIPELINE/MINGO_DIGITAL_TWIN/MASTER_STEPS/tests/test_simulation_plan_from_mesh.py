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
    with pytest.raises(ValueError, match="stages 1 through 10"):
        reference.run_prefix(spec, through=11)


@pytest.mark.parametrize("model", ["tot_curve_inverse", "linear_q_to_time_factor"])
def test_reference_electronics_chain(tmp_path, model):
    mesh = make_mesh(tmp_path / "mesh.csv")
    configs = bridge.stage_settings()
    for step in (4, 5, 6, 7):
        configs[str(step)]["chunk_rows"] = 13
    configs["8"]["charge_conversion_model"] = model
    if model == "linear_q_to_time_factor":
        configs["8"].pop("tot_to_charge_calibration_path")
        configs["8"].pop("tot_calibration_sha256")
    spec = bridge.build_plan(
        batch_id="electronics", implementation_id="test-code", master_seed=42,
        requests=bridge.mesh_requests(mesh, {"A": 0, "B": 1}, share_group="population"),
        stage_configs=configs,
    )
    plan = json.loads(spec)
    frames = reference.run_prefix(spec, through=8)
    assert len(frames) == 15
    for key, frame in frames.items():
        node = plan["nodes"][key]
        stage = node["step"]
        if stage < 5:
            continue
        parent = node["parent_node_id"]
        parent_frame = frames[parent]
        cfg = node["configuration"]
        rng = np.random.default_rng(cfg["seed"])
        size = plan["nodes"][parent]["configuration"]["chunk_rows"]
        chunks = [parent_frame.iloc[i:i + size].reset_index(drop=True)
                  for i in range(0, len(parent_frame), size)]
        assert len(chunks) > 1
        if stage == 5:
            expected = [reference.differences.prune_step5(
                reference.differences.compute_tdiff_qdiff(chunk, configs["1"]["c_mm_per_ns"],
                                                         cfg["qdiff_width"], rng)) for chunk in chunks]
        elif stage == 6:
            expected = [reference.endpoints.prune_step6(reference.endpoints.compute_front_back(chunk))
                        for chunk in chunks]
        elif stage == 7:
            expected = [reference.offsets.prune_step7(reference.offsets.apply_calibration(chunk, cfg))
                        for chunk in chunks]
        else:
            calibration = None
            if model == "tot_curve_inverse":
                calibration = reference.electronics.TotChargeCalibration.from_csv(
                    cfg["tot_to_charge_calibration_path"])
                threshold = float(calibration.charge_fc_to_width_ns(cfg["charge_threshold_fc"]))
            else:
                threshold = cfg["charge_threshold_fc"] * cfg["q_to_time_factor"]
            expected = []
            for chunk in chunks:
                out = reference.electronics.apply_fee(
                    chunk, cfg["t_fee_sigma_ns"], cfg["q_fee_sigma_ns"], model,
                    cfg["q_to_time_factor"], calibration, cfg["qfront_offsets"], cfg["qback_offsets"], rng)
                out = reference.electronics.apply_threshold(out, threshold)
                out = reference.electronics.apply_charge_offsets(out, cfg["qfront_offsets"], cfg["qback_offsets"])
                expected.append(reference.electronics.prune_step8(out))
        pd.testing.assert_frame_equal(frame, pd.concat(expected, ignore_index=True))
        assert frame["event_id"].tolist() == parent_frame["event_id"].tolist()
        assert not frame.empty


def test_reference_rejects_changed_calibration_before_generation(tmp_path, monkeypatch):
    mesh = make_mesh(tmp_path / "mesh.csv")
    configs = bridge.stage_settings()
    configs["8"]["tot_calibration_sha256"] = "0" * 64
    spec = bridge.build_plan(
        batch_id="changed-calibration", implementation_id="test-code", master_seed=42,
        requests=bridge.mesh_requests(mesh, {"A": 0}), stage_configs=configs,
    )
    def unexpected(**kwargs):
        pytest.fail("Generation must not start with a changed calibration")
    monkeypatch.setattr(reference.generation, "generate_muon_batches", unexpected)
    with pytest.raises(ValueError, match="calibration content differs"):
        reference.run_prefix(spec, through=8)


def test_fee_settings_provenance_matches_existing_contract():
    cfg = bridge.stage_settings()["8"]
    provenance = {}
    *_, threshold, path = reference.electronics.resolve_fee_settings(
        cfg, provenance, expected_calibration_sha256=cfg["tot_calibration_sha256"])
    assert provenance["resolved_charge_threshold_ns"] == threshold
    assert provenance["tot_to_charge_calibration_path"] == str(path)
    assert provenance["tot_calibration_sha256"] == cfg["tot_calibration_sha256"]
    assert provenance["tot_calibration_model"] == "monotone_pchip_with_linear_upper_extrapolation_v1"
    assert provenance["charge_conversion_model"] == "tot_curve_inverse"


def full_chain_spec(tmp_path, *, zero_efficiency=False):
    mesh = make_mesh(tmp_path / "mesh.csv", count=3000)
    configs = bridge.stage_settings()
    configs["1"].update(xlim_mm=150.0, ylim_mm=150.0, chunk_rows=400)
    configs["8"]["chunk_rows"] = 73
    configs["9"]["chunk_rows"] = 41
    requests = bridge.mesh_requests(mesh, {"A": 0, "B": 0}, share_group="population")
    for req in requests:
        if zero_efficiency:
            for i in range(1, 5):
                req["row"][f"eff_p{i}"] = "0"
    # Same population and detector response; different trigger requirements.
    for i in range(1, 5):
        requests[1]["row"][f"trigger_c{i}"] = "1234"
    return bridge.build_plan(
        batch_id="complete-chain", implementation_id="test-code", master_seed=42,
        requests=requests, stage_configs=configs)


def test_full_reference_trigger_and_digitization(tmp_path):
    spec = full_chain_spec(tmp_path)
    plan = json.loads(spec)
    frames = reference.run_prefix(spec, through=10)
    assert len(frames) == 12
    again = reference.run_prefix(spec, through=10)
    for key, frame in frames.items():
        pd.testing.assert_frame_equal(frame, again[key])
        assert frame.attrs == again[key].attrs
        node = plan["nodes"][key]
        stage = node["step"]
        if stage < 9:
            continue
        parent = node["parent_node_id"]
        parent_frame = frames[parent]
        cfg = node["configuration"]
        size = plan["nodes"][parent]["configuration"]["chunk_rows"]
        chunks = [parent_frame.iloc[i:i + size].reset_index(drop=True)
                  for i in range(0, len(parent_frame), size)]
        if stage == 9:
            counter = reference.trigger.GeometricRateCounter()
            expected = [reference.trigger.prune_step9(reference.trigger.apply_trigger(
                chunk, cfg["trigger_combinations"], counter)) for chunk in chunks]
            summary = counter.summary()
            assert len(chunks) > 1
            assert summary["crossing_rows"] == len(parent_frame)
            ideal = reference.trigger.geometric_trigger_passes(
                parent_frame["crossing_mask"], cfg["trigger_combinations"])
            assert summary["unit_efficiency_trigger_rows"] == int(ideal.sum())
            assert summary["actual_trigger_rows"] == len(frame)
            assert len(frame) <= int(ideal.sum())
            assert set(frame["event_id"]) <= set(parent_frame["event_id"])
        else:
            rng = np.random.default_rng(cfg["seed"])
            expected = [reference.digitization.prune_step10(reference.digitization.apply_jitter(
                chunk, cfg["jitter_width_ns"], cfg["tdc_sigma_ns"], rng)) for chunk in chunks]
            summary = parent_frame.attrs["geometric_rate_counters"]
            assert frame["event_id"].tolist() == parent_frame["event_id"].tolist()
            assert (frame["daq_jitter_ns"].abs() <= cfg["jitter_width_ns"] / 2).all()
        pd.testing.assert_frame_equal(frame, pd.concat(expected, ignore_index=True))
        assert frame.attrs["geometric_rate_counters"] == summary
    first = frames[plan["targets"]["A"]]
    second = frames[plan["targets"]["B"]]
    assert not first.empty
    assert set(second["event_id"]) <= set(first["event_id"])


def test_zero_trigger_acceptance_preserves_denominators(tmp_path):
    spec = full_chain_spec(tmp_path, zero_efficiency=True)
    plan = json.loads(spec)
    frames = reference.run_prefix(spec, through=10)
    for target in plan["targets"].values():
        frame = frames[target]
        assert frame.empty
        summary = frame.attrs["geometric_rate_counters"]
        assert summary["status"] == "available"
        assert summary["crossing_rows"] > 0
        assert summary["unit_efficiency_trigger_rows"] > 0
        assert summary["actual_trigger_rows"] == 0
        assert "daq_jitter_ns" in frame


def test_mesh_same_row_requests_are_independent(tmp_path):
    path = make_mesh(tmp_path / "mesh.csv")
    requests = bridge.mesh_requests(path, {"A": 0, "B": 0}, share_group="population")
    requests[1]["row"]["trigger_c1"] = "1234"
    assert requests[0]["row"]["trigger_c1"] == "12"
    assert requests[0]["row"] is not requests[1]["row"]


def test_persistent_reference_reuse_and_new_branch(tmp_path, monkeypatch):
    root = tmp_path / "store"
    root.mkdir()
    mesh = make_mesh(tmp_path / "mesh.csv")
    configs = bridge.stage_settings()
    kwargs = dict(batch_id="persisted-study", implementation_id="test-code",
                  master_seed=42, stage_configs=configs)
    first = bridge.build_plan(**kwargs, requests=bridge.mesh_requests(
        mesh, {"A": 0}, share_group="population"))
    initial = reference.run_prefix(first, through=2, store=reference.ReferenceProductStore(root))
    assert len(list(root.iterdir())) == 2

    def unexpected(**kwargs):
        pytest.fail("A compatible generation must not be repeated")
    monkeypatch.setattr(reference.generation, "generate_muon_batches", unexpected)
    second = bridge.build_plan(**kwargs, requests=bridge.mesh_requests(
        mesh, {"A": 0, "B": 1}, share_group="population"))
    resumed = reference.run_prefix(second, through=2, store=reference.ReferenceProductStore(root))
    assert len(resumed) == 3
    assert len(list(root.iterdir())) == 3
    for key, frame in initial.items():
        pd.testing.assert_frame_equal(frame, resumed[key])
    assert len(set(resumed) - set(initial)) == 1


def test_reference_store_binds_exact_parent_and_detects_corruption(tmp_path):
    store = reference.ReferenceProductStore(tmp_path)
    frame = pd.DataFrame({"event_id": [1, 2]})
    product_id = store.commit("child", "parent-one", frame)
    result, restored_id = store.load("child", "parent-one")
    pd.testing.assert_frame_equal(result, frame)
    assert product_id == restored_id
    assert store.load("child", "parent-two") is None
    with pytest.raises(FileExistsError):
        store.commit("child", "parent-one", frame)
    path = next(tmp_path.glob("*/events.pkl"))
    with path.open("ab") as handle:
        handle.write(b"corruption")
    with pytest.raises(ValueError, match="payload digest mismatch"):
        store.load("child", "parent-one")


@pytest.mark.parametrize("zero_efficiency", [False, True])
def test_streaming_matches_full_reference(tmp_path, zero_efficiency, monkeypatch):
    spec = full_chain_spec(tmp_path, zero_efficiency=zero_efficiency)
    expected = reference.run_prefix(spec, through=10)
    root = tmp_path / "stream"
    root.mkdir()
    products = reference.run_stream(
        spec, store=reference.ReferenceProductStore(root), max_work=100000)
    assert set(products) == set(expected)
    plan = json.loads(spec)
    for key, product in products.items():
        chunks = list(product.iter_frames())
        size = plan["nodes"][key]["configuration"]["chunk_rows"]
        assert all(len(chunk) <= size for chunk in chunks)
        actual = pd.concat(chunks, ignore_index=True)
        actual.attrs.update(product.metadata)
        pd.testing.assert_frame_equal(actual, expected[key])
        assert actual.attrs == expected[key].attrs
        assert product.row_count == len(actual)
    def unexpected(*args, **kwargs):
        pytest.fail("A committed stage must not be recalculated")
    monkeypatch.setattr(reference.generation, "generate_muon_batches", unexpected)
    monkeypatch.setattr(reference.digitization, "apply_jitter", unexpected)
    resumed = reference.run_stream(
        spec, store=reference.ReferenceProductStore(root), max_work=100000)
    assert {k: v.product_id for k, v in resumed.items()} == {
        k: v.product_id for k, v in products.items()}


def test_stream_failure_does_not_publish_partial_product(tmp_path):
    store = reference.ReferenceProductStore(tmp_path)
    def interrupted():
        yield pd.DataFrame({"event_id": [1]})
        raise RuntimeError("interrupted")
    with pytest.raises(RuntimeError, match="interrupted"):
        store.commit_stream("node", None, interrupted(), {}, max_chunk_rows=2)
    assert store.load_stream("node", None) is None
    assert not list(tmp_path.iterdir())


def test_stream_verifies_chunks_and_work_limit(tmp_path):
    root = tmp_path / "stream"
    root.mkdir()
    store = reference.ReferenceProductStore(root)
    spec = full_chain_spec(tmp_path)
    with pytest.raises(ValueError, match="bounded execution limit"):
        reference.run_stream(spec, store=store, max_work=1)
    product = store.commit_stream("node", None,
        iter([pd.DataFrame({"event_id": [1, 2]})]), {}, max_chunk_rows=2)
    payload = next(product.path.glob("part_*.pkl"))
    with payload.open("ab") as handle:
        handle.write(b"changed")
    with pytest.raises(ValueError, match="chunk digest mismatch"):
        store.load_stream("node", None)


def test_explicit_stream_publication_matches_existing_dat_and_csv_contract(tmp_path):
    from datetime import datetime
    from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED import simulation_reference_publication as pub
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_simulation_config import simulation_geometry
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_raw_parser import build_step1_raw_input_dataframe

    spec = full_chain_spec(tmp_path)
    root = tmp_path / "store"
    root.mkdir()
    store = reference.ReferenceProductStore(root)
    products = reference.run_stream(spec, store=store, max_work=100000)
    kwargs = dict(store=store, output=tmp_path / "publication", start_time=datetime(2025, 1, 1),
                  requested_rows=30, seed=7, param_set_id=1, max_work=100000)
    dat, csv, sidecar = pub.publish_example(spec, "A", **kwargs)
    assert dat.name == "mi0025001000000.dat"
    registry = pd.read_csv(csv)
    assert len(registry) == 1
    row = registry.iloc[0]
    assert row["file_name"] == dat.name and row["selected_rows"] == 30
    assert row["param_hash_version"] == 2 and len(row["param_hash"]) == 64
    assert dat.read_text().splitlines()[0] == "# param_hash=" + row["param_hash"]
    assert all(len(line.split()) == 71 for line in dat.read_text().splitlines()[1:])
    frame, read, valid = build_step1_raw_input_dataframe(dat, None, 71)
    assert read == valid == len(frame) == 30
    z, identity = simulation_geometry(csv, dat.stem, dat_path=dat)
    assert identity == row["param_hash"]
    np.testing.assert_array_equal(z, [0, 65, 130, 195])
    truth = pd.read_parquet(sidecar)
    assert truth["event_id"].tolist() == frame["event_id"].tolist()
    plan = json.loads(spec)
    product = products[plan["targets"]["A"]]
    assert row["simulation_run_id"] == product.realization_id
    source = pd.concat(list(product.iter_frames()), ignore_index=True)
    start = int(row["sample_start_index"])
    assert truth["sim_event_id"].tolist() == source.iloc[start:start+30]["event_id"].tolist()
    expected = [pub.final.build_payload(item._asdict()).split()
                for item in source.iloc[start:start+30].itertuples(index=False)]
    assert [line.split()[7:] for line in dat.read_text().splitlines()[1:]] == expected
    assert not (dat.parent / ".publication.json").exists()
    with pytest.raises(FileExistsError):
        pub.publish_example(spec, "A", **kwargs)


def test_explicit_publication_requires_completed_products(tmp_path):
    from datetime import datetime
    from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED import simulation_reference_publication as pub
    spec = full_chain_spec(tmp_path)
    root = tmp_path / "store"
    root.mkdir()
    output = tmp_path / "publication"
    with pytest.raises(ValueError, match="Missing completed STEP 1"):
        pub.publish_example(spec, "A", store=reference.ReferenceProductStore(root),
                            output=output, start_time=datetime(2025, 1, 1),
                            requested_rows=30, seed=7, param_set_id=1, max_work=100000)
    assert not output.exists()
