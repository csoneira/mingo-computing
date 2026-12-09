"""Retirement transaction tests: temporary fixtures only, no live pipeline."""
import importlib.util
import json
import os
from pathlib import Path
import sys

import pytest

MODULE_PATH = Path(__file__).parents[1]
# Use the same sibling module import as the eventual operator wrapper.
sys.path.insert(0, str(MODULE_PATH))
import retire_legacy_archives as retire
tracker = retire.tracker


def fixture(tmp_path):
    stations = tmp_path / "stations"
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    lake = stations / "MINGO01/STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
    lake.mkdir(parents=True)
    files = []
    for i in range(103):
        name = f"postprocessed_mi0126001{i//60:02d}{i%60:02d}00.parquet"
        path = lake / name
        path.write_bytes(b"PAR1fixturePAR1")
        stamp = 1_700_000_000_000_000_000 + i*1_000_000_000
        os.utime(path, ns=(stamp, stamp))
        files.append(path)
    candidates = [{"path": str(path), **retire.identity(path.stat())} for path in files[:4]]
    return stations, runtime, lake, files, candidates


def test_retention_receipts_protect_newest_and_explicit_dependencies(tmp_path):
    stations, runtime, lake, files, candidates = fixture(tmp_path)
    protected = tracker.basename_from_text(files[1].name)
    result = retire.retire_archives(1, stations, runtime, candidates,
            protected_basenames={protected}, exclusive_maintenance_confirmed=True)
    assert {row["filename"] for row in result["retired"]} == {files[0].name, files[2].name}
    assert not files[0].exists() and not files[2].exists()
    assert files[1].exists() and all(path.exists() for path in files[3:])
    assert len(list(lake.iterdir())) == 101
    receipts = tracker.load_retirement_receipts(1, stations, runtime)
    assert set(receipts) == {tracker.basename_from_text(files[i].name) for i in (0, 2)}
    ledger = Path(result["ledger"])
    assert not ledger.with_suffix(".pending.json").exists()
    assert len(json.loads(ledger.with_suffix(".plan.json").read_text())["planned"]) == 2
    assert len(ledger.with_suffix(".journal.jsonl").read_text().splitlines()) == 2


@pytest.mark.parametrize("promoted_to_newest", [False, True])
def test_unapproved_or_changed_source_never_removed(tmp_path, promoted_to_newest):
    stations, runtime, lake, files, candidates = fixture(tmp_path)
    with pytest.raises(PermissionError):
        retire.retire_archives(1, stations, runtime, candidates, protected_basenames=set())
    files[0].write_bytes(b"PAR1differentPAR1")
    # Separate identity mismatch from retention precedence. A normal write
    # updates mtime, moving the original oldest file into the newest 100.
    # Preserve its original mtime in the first case to test changed size alone.
    stamp = files[-1].stat().st_mtime_ns + 1_000_000_000 if promoted_to_newest else candidates[0]["mtime_ns"]
    os.utime(files[0], ns=(stamp, stamp))
    result = retire.retire_archives(1, stations, runtime, candidates[:1],
            protected_basenames=set(), exclusive_maintenance_confirmed=True)
    expected = "retained_or_protected" if promoted_to_newest else "identity_changed_or_missing"
    assert not result["retired"] and result["skipped"][files[0].name] == expected
    assert files[0].read_bytes() == b"PAR1differentPAR1"
    assert all(path.exists() for path in files)
    assert not (runtime/"RETENTION").exists()


def test_interrupted_transaction_blocks_consumers_and_retry(tmp_path, monkeypatch):
    stations, runtime, lake, files, candidates = fixture(tmp_path)
    original = os.unlink
    def fail(name, *args, **kwargs):
        if str(name) == files[1].name:
            raise OSError("Injected unlink failure")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(retire.os, "unlink", fail)
    with pytest.raises(OSError, match="Injected unlink"):
        retire.retire_archives(1, stations, runtime, candidates[:2],
                protected_basenames=set(), exclusive_maintenance_confirmed=True)
    ledger = runtime/"RETENTION/MINGO01.json"
    pending = ledger.with_suffix(".pending.json")
    assert pending.is_file() and len(json.loads(pending.read_text())["planned"]) == 2
    assert not ledger.exists() and not files[0].exists() and files[1].exists()
    with pytest.raises(RuntimeError, match="Unreconciled"):
        tracker.load_retirement_receipts(1, stations, runtime)
    with pytest.raises(RuntimeError, match="Unreconciled"):
        tracker.rebuild_processed_list_from_lake(1, tmp_path/"processed",
                    stations_root=stations, runtime_root=runtime)
    with pytest.raises(RuntimeError, match="Unreconciled"):
        retire.retire_archives(1, stations, runtime, candidates[:2],
                protected_basenames=set(), exclusive_maintenance_confirmed=True)


def test_manifest_cannot_escape_lake_or_duplicate(tmp_path):
    stations, runtime, lake, files, candidates = fixture(tmp_path)
    outside = tmp_path / files[0].name
    outside.write_bytes(b"PAR1outsidePAR1")
    for bad in ([candidates[0], candidates[0]],
                [{"path": str(outside), **retire.identity(outside.stat())}]):
        with pytest.raises(ValueError, match="Invalid authorized candidate"):
            retire.retire_archives(1, stations, runtime, bad, protected_basenames=set(),
                                   exclusive_maintenance_confirmed=True)
    assert outside.exists() and all(path.exists() for path in files)


def test_simulation_retirement_receipts_and_pending(tmp_path):
    source = MODULE_PATH.parents[4]/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/SIMULATION/ingest_simulated_station_data.py"
    spec = importlib.util.spec_from_file_location("simulation_ingress_retention_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = tmp_path/"repo"
    stations = root/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
    lake = stations/"MINGO00/STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
    lake.mkdir(parents=True)
    runtime = root/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/FILE_FLOW_TRACKER"
    folder = runtime/"RETENTION"
    folder.mkdir(parents=True)
    assert module.load_retired_simulation_basenames(root) == set()
    name = "postprocessed_mi0000001000000.parquet"
    ledger = folder/"MINGO00.json"
    ledger.write_text(json.dumps({"version":1,"station":0,"lake_root":str(lake),
        "archives":[{"filename":name,"device":1,"inode":1,"size":8,"mtime_ns":1,
                     "status":"retired","retired_at_utc":"2026-12-09T00:00:00+00:00"}]}))
    assert module.load_retired_simulation_basenames(root) == {"mi0000001000000"}
    ledger.with_suffix(".pending.json").touch()
    with pytest.raises(RuntimeError, match="Unreconciled"):
        module.load_retired_simulation_basenames(root)
