"""Actual simulation ingester entrypoint with isolated STEP_FINAL and v3 roots."""
import csv
import fcntl
import json
from pathlib import Path
import sys

import pytest
import yaml

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.SIMULATION import ingest_simulated_station_data as ingester
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.SIMULATION import canonical_delivery
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1

NAME = "mi0026317171353"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    repo = tmp_path / "legacy"
    source = repo / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/FILES"
    source.mkdir(parents=True)
    (source.parent / ".step-final-publication.lock").touch()
    dat = source / f"{NAME}.dat"
    dat.write_bytes(b"# param_hash=test-hash\nclosed synthetic acquisition\n")
    registry = source.parent / "step_final_simulation_params.csv"
    registry.write_text("file_name,param_hash,z_plane_1,z_plane_2,z_plane_3,z_plane_4\n"
                        f"{dat.name},test-hash,0,90,190,420\n")
    station = repo / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00"
    state = station / "STAGE_0/SIMULATION"
    (state / "canonical_delivery").mkdir(parents=True)
    (state / ingester.HISTORY_REGISTRY_FILENAME).write_text("basename,execution_timestamp\n")
    (state / ingester.LIVE_REGISTRY_FILENAME).write_text("basename,execution_timestamp\n")
    (station / "STAGE_0_TO_1").mkdir()
    v3 = guide_step1.prepare_root(tmp_path / "canonical", "0", True)
    step1 = tmp_path / "step1.yaml"
    step1.write_text("event_data_step1_run_matrix:\n  enabled: false\n")
    profile = tmp_path / "operations.yaml"
    data = {"activation_enabled": True, "stations": {"0": {
        "enabled": True, "root": str(v3), "simulation_registry": str(registry),
        "step1_config": str(step1), "minimum_free_bytes": 1, "max_files": 1}}}
    profile.write_text(yaml.safe_dump(data))
    monkeypatch.setattr(ingester, "get_repo_root", lambda: repo)
    return repo, source, dat, registry, station, state, v3, profile, data


def invoke(setup, monkeypatch, *, canonical=True):
    repo, source, dat, _, _, _, _, profile, _ = setup
    argv = ["ingest_simulated_station_data.py", "--source-dir", str(source)]
    if canonical:
        argv += ["--canonical-profile", str(profile), "--canonical-dat", str(dat),
                 "--canonical-repo-root", str(repo)]
    monkeypatch.setattr(sys, "argv", argv)
    ingester.main()


def invoke_next(setup, monkeypatch, max_files=1):
    repo, source, _, _, _, _, _, profile, _ = setup
    monkeypatch.setattr(sys, "argv", ["ingest_simulated_station_data.py",
        "--source-dir", str(source), "--canonical-profile", str(profile),
        "--canonical-repo-root", str(repo), "--canonical-next",
        "--canonical-max-files", str(max_files)])
    ingester.main()


def add_published(setup, name):
    _, source, _, registry, _, _, _, _, _ = setup
    dat = source / f"{name}.dat"
    dat.write_bytes(b"# param_hash=test-hash\nclosed synthetic acquisition\n")
    with registry.open("a") as handle:
        handle.write(f"{dat.name},test-hash,0,90,190,420\n")
    return dat


def test_real_canonical_delivery_and_receipt(setup, monkeypatch):
    _, _, dat, _, station, state, v3, _, _ = setup
    invoke(setup, monkeypatch)
    target = v3 / "inbox" / dat.name
    assert target.read_bytes() == b"# param_hash=test-hash\nclosed synthetic acquisition\n"
    assert not dat.exists() and not (station / "STAGE_0_TO_1" / dat.name).exists()
    assert (state / ingester.HISTORY_REGISTRY_FILENAME).read_text() == "basename,execution_timestamp\n"
    records = state / "canonical_delivery"
    assert not (records / f"{NAME}.intent.json").exists()
    receipt = json.loads((records / f"{NAME}.receipt.json").read_text())
    assert receipt["state"] == "delivered" and receipt["target"] == str(target)
    with pytest.raises(FileExistsError, match="receipt"):
        invoke(setup, monkeypatch)


def test_bounded_next_excludes_baseline_and_repeats_noop(setup, monkeypatch, capsys):
    _, _, old, _, station, state, v3, _, _ = setup
    invoke_next(setup, monkeypatch, max_files=2)
    assert "status=no_new_file delivered=0" in capsys.readouterr().out
    assert old.is_file() and not (v3 / "inbox" / old.name).exists()
    newer = add_published(setup, "mi0026317171355")
    earlier = add_published(setup, "mi0026317171354")
    invoke_next(setup, monkeypatch, max_files=1)
    assert (v3 / "inbox" / earlier.name).is_file() and newer.is_file()
    invoke_next(setup, monkeypatch, max_files=1)
    assert (v3 / "inbox" / newer.name).is_file()
    assert old.is_file() and not (station / "STAGE_0_TO_1" / old.name).exists()
    assert len(list((state / "canonical_delivery").glob("*.receipt.json"))) == 2
    invoke_next(setup, monkeypatch)
    assert "status=no_new_file delivered=0" in capsys.readouterr().out


def test_pending_intent_blocks_next_even_when_other_file_available(setup, monkeypatch):
    _, _, _, _, _, state, _, _, _ = setup
    invoke_next(setup, monkeypatch)
    source = add_published(setup, "mi0026317171354")
    (state / "canonical_delivery" / f"{NAME}.intent.json").write_text("{}")
    with pytest.raises(FileExistsError, match="Unresolved canonical delivery intent"):
        invoke_next(setup, monkeypatch)
    assert source.is_file()


def test_changed_baseline_blocks_next(setup, monkeypatch):
    _, _, old, _, _, _, _, _, _ = setup
    invoke_next(setup, monkeypatch)
    old.write_bytes(old.read_bytes() + b"unexpected edit\n")
    with pytest.raises(RuntimeError, match="Baseline STEP_FINAL DAT changed"):
        invoke_next(setup, monkeypatch)
    assert old.is_file()


def test_route_root_switch_rejected_without_new_delivery(setup, monkeypatch):
    _, _, _, _, _, _, _, profile, data = setup
    invoke_next(setup, monkeypatch)
    source = add_published(setup, "mi0026317171354")
    other = guide_step1.prepare_root(profile.parent / "other", "0", True)
    data["stations"]["0"]["root"] = str(other)
    profile.write_text(yaml.safe_dump(data))
    with pytest.raises(RuntimeError, match="route identity changed"):
        invoke_next(setup, monkeypatch)
    assert source.is_file() and not (other / "inbox" / source.name).exists()


def test_wrong_profile_registry_rejected_before_owner_selection(setup, monkeypatch):
    _, _, old, _, _, state, _, profile, data = setup
    wrong = profile.parent / "wrong.csv"
    wrong.write_text("file_name,param_hash,z_plane_1,z_plane_2,z_plane_3,z_plane_4\n")
    data["stations"]["0"]["simulation_registry"] = str(wrong)
    profile.write_text(yaml.safe_dump(data))
    with pytest.raises(SystemExit):
        invoke_next(setup, monkeypatch)
    assert old.is_file() and not (state / ingester.CANONICAL_OWNER_FILENAME).exists()


def test_legacy_default_remains_legacy(setup, monkeypatch):
    _, _, dat, _, station, state, v3, _, _ = setup
    invoke(setup, monkeypatch, canonical=False)
    assert not dat.exists()
    assert (station / "STAGE_0_TO_1" / dat.name).is_file()
    assert NAME in ingester.load_imported_basenames(state / ingester.HISTORY_REGISTRY_FILENAME)
    assert not (v3 / "inbox" / dat.name).exists()


def test_paused_canonical_route_never_falls_back(setup, monkeypatch):
    _, _, dat, _, station, state, v3, profile, data = setup
    data["activation_enabled"] = False
    profile.write_text(yaml.safe_dump(data))
    with pytest.raises(BlockingIOError, match="paused"):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not (station / "STAGE_0_TO_1" / dat.name).exists()
    assert not (v3 / "inbox" / dat.name).exists()
    assert (state / ingester.CANONICAL_OWNER_FILENAME).is_file()
    with pytest.raises(BlockingIOError, match="legacy delivery excluded"):
        invoke(setup, monkeypatch, canonical=False)
    assert dat.is_file() and not (station / "STAGE_0_TO_1" / dat.name).exists()


def test_generator_lock_and_journal_block_before_mutation(setup, monkeypatch):
    _, source, dat, _, _, state, _, _, _ = setup
    lock = source.parent / ".step-final-publication.lock"
    with lock.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError, match="publication busy"):
            invoke(setup, monkeypatch)
    journal = source.parent / ".step-final-publication.json"
    journal.write_text('{"state":"ready"}')
    with pytest.raises(RuntimeError, match="Pending STEP_FINAL"):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not list((state / "canonical_delivery").iterdir())


@pytest.mark.parametrize("change, message", [
    ("missing", "Missing or ambiguous"),
    ("ambiguous", "Missing or ambiguous"),
    ("hash", "DAT header"),
])
def test_configuration_reconciliation(setup, monkeypatch, change, message):
    _, _, dat, registry, _, state, _, _, _ = setup
    header, row = registry.read_text().splitlines()
    if change == "missing":
        registry.write_text(header + "\n")
    elif change == "ambiguous":
        registry.write_text(header + "\n" + row + "\n" + row + "\n")
    else:
        registry.write_text(header + "\n" + row.replace("test-hash", "other-hash") + "\n")
    with pytest.raises(ValueError, match=message):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not list((state / "canonical_delivery").iterdir())


@pytest.mark.parametrize("where", ["history", "retired", "legacy"])
def test_historical_identity_excluded(setup, monkeypatch, where):
    repo, _, dat, _, station, state, _, _, _ = setup
    if where == "history":
        with (state / ingester.HISTORY_REGISTRY_FILENAME).open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerows([["basename", "execution_timestamp"], [NAME, "2026-01-01"]])
    elif where == "retired":
        monkeypatch.setattr(ingester, "load_retired_simulation_basenames", lambda _: {NAME})
    else:
        (station / "STAGE_0_TO_1" / dat.name).write_bytes(b"historical")
    with pytest.raises(FileExistsError):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not list((state / "canonical_delivery").iterdir())


def test_interrupted_receipt_blocks_restart(setup, monkeypatch):
    _, _, dat, _, station, state, v3, _, _ = setup
    original = canonical_delivery._write_new_json
    def fail_receipt(path, payload):
        if path.name.endswith(".receipt.json"):
            raise OSError("injected receipt interruption")
        return original(path, payload)
    monkeypatch.setattr(canonical_delivery, "_write_new_json", fail_receipt)
    with pytest.raises(OSError, match="receipt interruption"):
        invoke(setup, monkeypatch)
    assert not dat.exists() and (v3 / "inbox" / dat.name).is_file()
    assert (state / "canonical_delivery" / f"{NAME}.intent.json").is_file()
    assert (v3 / "working" / f".ingress-{NAME}").is_dir()
    assert not (station / "STAGE_0_TO_1" / dat.name).exists()
    monkeypatch.setattr(canonical_delivery, "_write_new_json", original)
    with pytest.raises(FileExistsError, match="intent"):
        invoke(setup, monkeypatch)


def test_competing_ingester_lock_retains_source(setup, monkeypatch):
    _, _, dat, _, _, state, _, _, _ = setup
    with (state / ingester.LOCK_FILENAME).open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError, match="ingester busy"):
            invoke(setup, monkeypatch)
    assert dat.is_file() and not list((state / "canonical_delivery").iterdir())


def test_malformed_legacy_history_fails_closed(setup, monkeypatch):
    _, _, dat, _, station, state, _, _, _ = setup
    (state / ingester.HISTORY_REGISTRY_FILENAME).write_text("unknown_column\n")
    with pytest.raises(ValueError, match="registry schema"):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not (station / "STAGE_0_TO_1" / dat.name).exists()


def test_missing_legacy_history_fails_closed(setup, monkeypatch):
    _, _, dat, _, station, state, _, _, _ = setup
    (state / ingester.HISTORY_REGISTRY_FILENAME).unlink()
    with pytest.raises(FileNotFoundError, match="identity registry"):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not (station / "STAGE_0_TO_1" / dat.name).exists()


def test_interrupted_ingress_keeps_source_and_guard(setup, monkeypatch):
    _, _, dat, _, station, state, v3, _, _ = setup
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import ingest_step1
    monkeypatch.setattr(ingest_step1, "_same_device", lambda *_: False)
    def fail_copy(_input, output, **_kwargs):
        output.write(b"partial")
        raise OSError("injected ingress interruption")
    monkeypatch.setattr(ingest_step1.shutil, "copyfileobj", fail_copy)
    with pytest.raises(OSError, match="ingress interruption"):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not (v3 / "inbox" / dat.name).exists()
    assert (state / "canonical_delivery" / f"{NAME}.intent.json").is_file()
    assert (v3 / "working" / f".ingress-{NAME}").is_dir()
    assert not (station / "STAGE_0_TO_1" / dat.name).exists()
    with pytest.raises(FileExistsError, match="intent"):
        invoke(setup, monkeypatch)


def test_receipt_precedes_writer_unlock_and_guard_removal(setup, monkeypatch):
    _, _, dat, _, _, state, v3, _, _ = setup
    original = canonical_delivery._write_new_json
    seen = []
    def check_receipt(path, payload):
        if path.name.endswith(".receipt.json"):
            with guide_step1.station_lock(v3) as acquired:
                assert not acquired
            assert (v3 / "working" / f".ingress-{NAME}").is_dir()
            assert (v3 / "inbox" / dat.name).is_file()
            seen.append(path.name)
        return original(path, payload)
    monkeypatch.setattr(canonical_delivery, "_write_new_json", check_receipt)
    invoke(setup, monkeypatch)
    assert seen == [f"{NAME}.receipt.json"]
    assert not list((v3 / "working").iterdir())
    assert not (state / "canonical_delivery" / f"{NAME}.intent.json").exists()


def test_busy_station_does_not_leave_false_delivery_intent(setup, monkeypatch):
    _, _, dat, _, _, state, v3, _, _ = setup
    with guide_step1.station_lock(v3) as acquired:
        assert acquired
        with pytest.raises(BlockingIOError, match="Station writer busy"):
            invoke(setup, monkeypatch)
    assert dat.is_file()
    assert not list((state / "canonical_delivery").iterdir())
    invoke(setup, monkeypatch)
    assert not dat.exists()


def test_profile_redirect_during_preflight_is_refused(setup, monkeypatch):
    _, _, dat, _, _, state, v3, profile, data = setup
    other = guide_step1.prepare_root(v3.parent / "other", "0", True)
    original = canonical_delivery._digest
    changed = False
    def redirect(path):
        nonlocal changed
        digest = original(path)
        if path == dat and not changed:
            changed = True
            data["stations"]["0"]["root"] = str(other)
            profile.write_text(yaml.safe_dump(data))
        return digest
    monkeypatch.setattr(canonical_delivery, "_digest", redirect)
    with pytest.raises(RuntimeError, match="route changed"):
        invoke(setup, monkeypatch)
    assert dat.is_file()
    assert not list((state / "canonical_delivery").iterdir())
    assert not list((v3 / "inbox").iterdir())
    assert not list((other / "inbox").iterdir())


def test_case_variant_historical_identity_refused(setup, monkeypatch):
    _, _, dat, _, _, state, _, _, _ = setup
    (state / ingester.HISTORY_REGISTRY_FILENAME).write_text(
        "basename,execution_timestamp\n" + NAME.upper() + ",2026-01-01\n")
    with pytest.raises(FileExistsError, match="historical"):
        invoke(setup, monkeypatch)
    assert dat.is_file()


def test_explicit_delivery_cannot_bypass_other_pending_intent(setup, monkeypatch):
    _, _, dat, _, _, state, v3, _, _ = setup
    (state / "canonical_delivery" / "mi0026317171354.intent.json").write_text("{}")
    with pytest.raises(FileExistsError, match="Unresolved canonical delivery intent"):
        invoke(setup, monkeypatch)
    assert dat.is_file() and not list((v3 / "inbox").iterdir())


def test_profile_redirect_after_owner_binding_is_refused(setup, monkeypatch):
    _, _, dat, _, _, state, v3, profile, data = setup
    other = guide_step1.prepare_root(v3.parent / "other", "0", True)
    original = ingester.select_canonical_owner
    def redirect(*args, **kwargs):
        owner = original(*args, **kwargs)
        data["stations"]["0"]["root"] = str(other)
        profile.write_text(yaml.safe_dump(data))
        return owner
    monkeypatch.setattr(ingester, "select_canonical_owner", redirect)
    with pytest.raises(RuntimeError, match="route changed after owner"):
        invoke(setup, monkeypatch)
    assert dat.is_file()
    assert not list((state / "canonical_delivery").iterdir())
    assert not list((v3 / "inbox").iterdir())
    assert not list((other / "inbox").iterdir())


def test_selected_dat_replacement_between_locks_is_refused(setup, monkeypatch):
    _, _, _, _, _, state, v3, _, _ = setup
    invoke_next(setup, monkeypatch)
    dat = add_published(setup, "mi0026317171354")
    original = ingester.canonical_next_names
    def replace_selected(*args, **kwargs):
        selected = original(*args, **kwargs)
        # Simulate another generator publication replacing selected bytes.
        replacement = dat.with_suffix(".temporary")
        replacement.write_bytes(dat.read_bytes() + b"changed\n")
        replacement.replace(dat)
        return selected
    monkeypatch.setattr(ingester, "canonical_next_names", replace_selected)
    with pytest.raises(RuntimeError, match="Selected STEP_FINAL DAT changed"):
        invoke_next(setup, monkeypatch)
    assert dat.is_file() and not list((v3 / "inbox").iterdir())
    assert not list((state / "canonical_delivery").iterdir())


def test_configured_external_products_delivery(setup, monkeypatch, tmp_path):
    repo, source, dat, registry, station, state, v3, profile, data = setup
    root = tmp_path / "mingo-computing-products"
    root.mkdir()
    new_parent = root / "SIMULATED_DATA"
    source.parent.rename(new_parent)
    source.parent.symlink_to(new_parent, target_is_directory=True)
    config = repo / "CONTEXTUAL/CONFIG/config_paths.yaml"
    config.parent.mkdir(parents=True)
    config.write_text(yaml.safe_dump({"home_path": "~",
        "operational_repository": str(repo), "products_root": str(root),
        "products_layout": "products", "dashboard_sources": None}))
    new_source = new_parent / "FILES"
    new_dat = new_source / dat.name
    new_registry = new_parent / registry.name
    data["stations"]["0"]["simulation_registry"] = str(new_registry)
    profile.write_text(yaml.safe_dump(data))
    invoke((repo, new_source, new_dat, new_registry, station, state, v3, profile, data), monkeypatch)
    assert (v3 / "inbox" / dat.name).is_file()
    assert not new_dat.exists()
    assert source.parent.is_symlink()
    owner = json.loads((state / ingester.CANONICAL_OWNER_FILENAME).read_text())
    assert owner["source_dir"] == str(new_source)
    assert owner["registry"] == str(new_registry)
