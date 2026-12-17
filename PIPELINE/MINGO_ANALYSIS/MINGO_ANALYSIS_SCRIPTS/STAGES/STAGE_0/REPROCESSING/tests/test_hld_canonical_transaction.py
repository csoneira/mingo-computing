"""Synthetic closure attestations test the opt-in source transaction only."""
import hashlib
import json
from pathlib import Path

import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.REPROCESSING import hld_canonical_transaction as tx

NAME = "mi0126317171353"


@pytest.fixture
def packet(tmp_path, monkeypatch):
    source_dir = tmp_path / "sealed"
    source_dir.mkdir()
    source = source_dir / f"{NAME}.hld"
    source.write_bytes(b"synthetic sealed HLD bytes")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    state = tmp_path / "state"
    state.mkdir()
    lookup = tmp_path / "lookup"
    lookup.mkdir()
    for name in (*tx.REQUIRED_LOOKUPS, "mingo01export2asic.m"):
        (lookup / name).write_bytes(b"synthetic lookup")
    profile = tmp_path / "profile.yaml"
    profile.write_text("synthetic profile\n")
    run_config = tmp_path / "run.csv"
    run_config.write_text("synthetic run config\n")
    closure = tmp_path / "closure.json"
    closure.write_text(json.dumps({
        "version": 1, "producer": "sealed-hld-v1", "station": "1",
        "route": "canonical-step1", "source_path": str(source),
        "file_name": source.name, "size": source.stat().st_size, "sha256": digest,
        "closed": True, "exclusive": True, "historical_reconciled": True,
    }))
    historical = tmp_path / "historical.txt"
    historical.write_text("")
    retired = tmp_path / "retired.txt"
    retired.write_text("")
    workspace = tmp_path / "workspace"
    legacy = tmp_path / "legacy" / f"{NAME}.dat"
    root = tmp_path / "v3"
    root.mkdir()
    (state / ".canonical-hld-owner.json").write_text(json.dumps({
        "version": 1, "station": "1", "route": "canonical-step1",
        "source_dir": str(source_dir), "profile": str(profile),
        "run_config": str(run_config), "root": str(root),
        "legacy_destination": str(legacy), "historical": str(historical),
        "retired": str(retired), "lookup_dir": str(lookup),
    }))
    argv = ["--root", str(root), "--run-config", str(run_config),
            "--step1-config", str(profile), "--minimum-free-bytes", "1"]
    monkeypatch.setattr(tx, "station_arguments", lambda *_: argv)
    monkeypatch.setattr(tx, "station_enabled", lambda *_: True)
    monkeypatch.setattr(tx.guide_step1, "prepare_root", lambda *_: root)
    monkeypatch.setattr(tx.guide_step1, "require_free_space", lambda *_: None)
    return dict(station="1", source=source, closure=closure, state=state,
                workspace=workspace, lookup=lookup, profile=profile,
                run_config=run_config, historical=historical, retired=retired,
                legacy_destination=legacy)


def _stub_octave(workspace, selected, log):
    name = selected[:-4]
    base = workspace / "system/devices/TRB3/mingo01/data/daqData"
    var = base / "varData"
    var.mkdir(parents=True)
    (var / f"{name}.mat").write_bytes(b"synthetic MAT")
    out = base / "asci"
    out.mkdir()
    (out / f".{name}.dat.hld-stage").write_bytes(b"synthetic DAT")
    log.write_text("stub decoder, no physical HLD processed\n")


def test_synthetic_source_transaction_and_receipts(packet, monkeypatch):
    monkeypatch.setattr(tx, "_run_octave", _stub_octave)
    def deliver(_profile, _station, final, **kwargs):
        assert final.read_bytes() == b"synthetic DAT"
        assert kwargs["closed"] and kwargs["exclusive"]
        target = packet["workspace"].parent / "inbox" / final.name
        kwargs["after_transfer"](target)
        return target
    monkeypatch.setattr(tx, "deliver_closed_output", deliver)
    result = tx.transact(**packet)
    assert result.name == f"{NAME}.dat"
    assert packet["source"].read_bytes() == b"synthetic sealed HLD bytes"
    assert (packet["state"] / f"{NAME}.intent.json").is_file()
    assert (packet["state"] / f"{NAME}.receipt.json").is_file()
    with pytest.raises(FileExistsError):
        tx.transact(**packet)


@pytest.mark.parametrize("failure", ["hash", "historical", "paused", "lookup"])
def test_source_preflight_refuses_unqualified_input(packet, monkeypatch, failure):
    if failure == "hash":
        data = json.loads(packet["closure"].read_text())
        data["sha256"] = "0" * 64
        packet["closure"].write_text(json.dumps(data))
    elif failure == "historical":
        packet["historical"].write_text(NAME + "\n")
    elif failure == "paused":
        monkeypatch.setattr(tx, "station_arguments", lambda *_: None)
    else:
        (packet["lookup"] / "mingo01export2asic.m").unlink()
    with pytest.raises((ValueError, FileExistsError, BlockingIOError)):
        tx.transact(**packet)
    assert not packet["workspace"].exists()
    assert not (packet["state"] / f"{NAME}.intent.json").exists()


def test_decoder_failure_retains_source_intent_and_workspace(packet, monkeypatch):
    def fail(workspace, selected, log):
        raise RuntimeError("stub decoder failed")
    monkeypatch.setattr(tx, "_run_octave", fail)
    with pytest.raises(RuntimeError, match="stub decoder failed"):
        tx.transact(**packet)
    assert packet["source"].is_file()
    assert packet["workspace"].is_dir()
    assert (packet["state"] / f"{NAME}.intent.json").is_file()
    assert not (packet["state"] / f"{NAME}.receipt.json").exists()


@pytest.mark.skipif(__import__("shutil").which("octave") is None, reason="Octave unavailable")
def test_actual_entrypoint_invalid_hld_retains_transaction_evidence(packet):
    """The real Octave entrypoint sees a private invalid HLD and fails closed."""
    with pytest.raises(RuntimeError, match="Checked Octave unpack failed"):
        tx.transact(**packet)
    assert packet["source"].is_file()
    assert (packet["state"] / f"{NAME}.intent.json").is_file()
    assert (packet["state"] / f"{NAME}.octave.log").is_file()
    assert not (packet["state"] / f"{NAME}.receipt.json").exists()


def test_busy_owner_lock_defers_without_intent(packet):
    import fcntl
    lock = packet["state"] / ".canonical-hld.lock"
    with lock.open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError, match="owner busy"):
            tx.transact(**packet)
    assert packet["source"].is_file()
    assert not packet["workspace"].exists()
    assert not (packet["state"] / f"{NAME}.intent.json").exists()


def test_symlink_source_and_alias_identity_manifest_fail_closed(packet):
    source = packet["source"]
    alias = source.with_name("mi0126317171354.hld")
    alias.symlink_to(source)
    packet["source"] = alias
    with pytest.raises(ValueError, match="Selected HLD name/station mismatch|Symlink"):
        tx.transact(**packet)
    packet["source"] = source
    packet["historical"].write_text("mi0I26317171353\n")
    with pytest.raises(ValueError, match="identity manifest"):
        tx.transact(**packet)


def test_real_configuration_and_ingress_with_synthetic_decoder(packet, monkeypatch):
    """Do not mock the run matrix, profile, station lock or DAT ingress."""
    import yaml
    monkeypatch.undo()
    root = packet["workspace"].parent / "v3"
    # The fixture initially creates an empty, uninitialized root.
    root.rmdir()
    tx.guide_step1.prepare_root(root, "1", True)
    config = packet["workspace"].parent / "step1.yaml"
    config.write_text("event_data_step1_run_matrix:\n  enabled: false\n")
    packet["run_config"].write_text(
        "test dictionary\nconf,start,end,P1,P2,P3,P4\n"
        "17,2026-01-01,2026-12-31,0,90,190,420\n")
    packet["profile"].write_text(yaml.safe_dump({
        "activation_enabled": True, "stations": {"1": {
            "enabled": True, "root": str(root), "run_config": str(packet["run_config"]),
            "step1_config": str(config), "minimum_free_bytes": 1}}}))
    monkeypatch.setattr(tx, "_run_octave", _stub_octave)
    target = tx.transact(**packet)
    assert target == root / "inbox" / f"{NAME}.dat"
    assert target.read_bytes() == b"synthetic DAT"
    assert packet["source"].read_bytes() == b"synthetic sealed HLD bytes"
    assert not list((root / "working").iterdir())
    receipt = json.loads((packet["state"] / f"{NAME}.receipt.json").read_text())
    assert receipt["output"] == str(target)
    assert not packet["legacy_destination"].exists()


def test_excluded_run_matrix_checked_before_unpack(packet, monkeypatch):
    calls = []
    def excluded(path, station):
        calls.append((Path(path), station))
        return False
    monkeypatch.setattr(tx, "station_enabled", excluded)
    with pytest.raises(BlockingIOError, match="excluded"):
        tx.transact(**packet)
    assert calls == [(packet["profile"], "1")]
    assert not packet["workspace"].exists()

def test_retained_mat_requires_final_exact_identity(tmp_path):
    directory = tmp_path / "varData"
    temporary = directory / ("tmp_" + NAME)
    temporary.mkdir(parents=True)
    (temporary / (NAME + ".mat")).write_bytes(b"MAT")
    with pytest.raises(RuntimeError, match="identity mismatch"):
        tx.hld_export_publish.verify_retained_mat(tmp_path, NAME)
    final = directory / (NAME + ".mat")
    (temporary / final.name).rename(final)
    temporary.rmdir()
    assert tx.hld_export_publish.verify_retained_mat(tmp_path, NAME) == final
    wrong = directory / "mi0126317171354.mat"
    wrong.write_bytes(b"foreign")
    with pytest.raises(RuntimeError, match="identity mismatch"):
        tx.hld_export_publish.verify_retained_mat(tmp_path, NAME)
