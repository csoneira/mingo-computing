"""Test file-flow state discovery and timeline rendering."""

from __future__ import annotations

import csv
import gzip
import importlib.util
import json
import os
import sys
from datetime import datetime
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "file_flow_tracker.py"
SPEC = importlib.util.spec_from_file_location("file_flow_tracker", MODULE_PATH)
tracker = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
sys.modules[SPEC.name] = tracker
SPEC.loader.exec_module(tracker)


BASE = "mi0126001000000"


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def read_rows(path: Path) -> list[dict[str, str]]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def roots(tmp_path: Path):
    stations = tmp_path / "stations"
    runtime = tmp_path / "runtime"
    processed = tmp_path / "processed"
    station = stations / "MINGO01"
    station.mkdir(parents=True)
    return stations, runtime, processed, station


def lake_file(station: Path, valid: bool = True) -> Path:
    path = (
        station
        / "STAGE_1_PRODUCTS"
        / "EVENT_DATA"
        / "PARQUET_LAKE"
        / f"postprocessed_{BASE}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"PAR1payloadPAR1" if valid else b"broken")
    return path


def task_path(station: Path, task: int, queue: str, prefix: str) -> Path:
    path = (
        station
        / "STAGE_1"
        / "EVENT_DATA"
        / "STEP_1"
        / f"TASK_{task}"
        / "INPUT_FILES"
        / queue
        / f"{prefix}_{BASE}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"PAR1xPAR1")
    return path


def run_tracker(stations: Path, runtime: Path, processed: Path, **kwargs):
    return tracker.run(
        stations=[1],
        stations_root=stations,
        runtime_root=runtime,
        processed_root=processed,
        pipeline_lock_root=processed.parent / "pipeline-locks",
        selection_ranges={1: [(datetime(2026, 1, 1), datetime(2026, 1, 2))]},
        disk_check_path=stations,
        max_repair_disk_percent=101,
        **kwargs,
    )


def test_valid_lake_is_only_processed_authority(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    lake_file(station)
    write_csv(
        station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv",
        ["filename_base", "execution_date", "completion_fraction"],
        [[BASE, "2026-01-01", "1"]],
    )
    run_tracker(stations, runtime, processed, apply=True)
    processed_rows = read_rows(processed / "MINGO01_processed_basenames.csv")
    assert len(processed_rows) == 1
    assert processed_rows[0]["basename"] == BASE
    assert processed_rows[0]["source_csv"].endswith(f"postprocessed_{BASE}.parquet")
    row = read_rows(runtime / "MINGO01_file_flow_latest.csv")[0]
    assert row["lifecycle_state"] == "archived"
    assert row["archive_valid"] == "1"


def test_metadata_only_missing_archive_clears_guards_with_audit(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    guard = station / "STAGE_0/NEW_FILES/METADATA/raw_files_brought.csv"
    write_csv(meta, ["filename_base", "execution_date"], [[BASE, "2026-01-01"]])
    write_csv(guard, ["filename", "bring_timestamp"], [[f"{BASE}.dat", "2026-01-01"]])
    run_tracker(stations, runtime, processed, apply=True)
    assert read_rows(meta) == []
    assert read_rows(guard) == []
    audit = read_rows(runtime / "removed_metadata_rows.csv.gz")
    assert {row["csv_path"] for row in audit} == {str(meta), str(guard)}


def test_completed_task5_is_requeued_and_task5_metadata_pruned(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    source = task_path(station, 5, "COMPLETED_DIRECTORY", "fitted")
    old = datetime(2020, 1, 1).timestamp()
    os.utime(source, (old, old))
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    write_csv(meta, ["filename_base", "execution_date"], [[BASE, "2026-01-01"]])
    run_tracker(stations, runtime, processed, apply=True)
    destination = source.parents[1] / "UNPROCESSED_DIRECTORY" / source.name
    assert destination.exists()
    assert not source.exists()
    assert read_rows(meta) == []


def test_recent_processing_is_protected(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    source = task_path(station, 3, "PROCESSING_DIRECTORY", "calibrated")
    run_tracker(stations, runtime, processed, apply=True, stale_hours=6)
    assert source.exists()
    assert not (source.parents[1] / "UNPROCESSED_DIRECTORY" / source.name).exists()


def test_stale_processing_is_requeued(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    source = task_path(station, 3, "PROCESSING_DIRECTORY", "calibrated")
    old = datetime(2020, 1, 1).timestamp()
    os.utime(source, (old, old))
    run_tracker(stations, runtime, processed, apply=True, stale_hours=6)
    assert (source.parents[1] / "UNPROCESSED_DIRECTORY" / source.name).exists()


def test_invalid_lake_is_quarantined(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    source = lake_file(station, valid=False)
    run_tracker(stations, runtime, processed, apply=True)
    assert not source.exists()
    assert (runtime / "QUARANTINE/MINGO01" / source.name).exists()
    assert read_rows(processed / "MINGO01_processed_basenames.csv") == []


def test_outside_selection_is_reported_but_not_mutated(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    outside = "mi0126003000000"
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    write_csv(meta, ["filename_base", "execution_date"], [[outside, "2026-01-03"]])
    run_tracker(stations, runtime, processed, apply=True)
    assert read_rows(meta)[0]["filename_base"] == outside


def test_multiple_metadata_only_rows_are_removed_in_one_station_pass(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    second = "mi0126001000100"
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    write_csv(
        meta,
        ["filename_base", "execution_date"],
        [[BASE, "2026-01-01"], [second, "2026-01-01"]],
    )
    run_tracker(stations, runtime, processed, apply=True)
    assert read_rows(meta) == []
    audit = read_rows(runtime / "removed_metadata_rows.csv.gz")
    assert {row["filename_base"] for row in audit} == {BASE, second}


def test_recent_metadata_without_archive_is_protected(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    write_csv(
        meta,
        ["filename_base", "execution_date"],
        [[BASE, datetime.now().strftime("%Y-%m-%d %H:%M:%S")]],
    )
    run_tracker(stations, runtime, processed, apply=True, stale_hours=6)
    assert read_rows(meta)[0]["filename_base"] == BASE
    row = read_rows(runtime / "MINGO01_file_flow_latest.csv")[0]
    assert row["lifecycle_state"] == "recent_metadata_pending_archive"


def test_malformed_extra_csv_fields_are_audited_and_removed(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    write_csv(
        meta,
        ["filename_base", "execution_date"],
        [[BASE, "2026-01-01", "unexpected-extra-field"]],
    )
    run_tracker(stations, runtime, processed, apply=True)
    assert read_rows(meta) == []
    audit = read_rows(runtime / "removed_metadata_rows.csv.gz")
    assert len(audit) == 1
    assert "__extra_fields__" in audit[0]["row_json"]
    assert "unexpected-extra-field" in audit[0]["row_json"]


def test_prune_batch_streams_metadata_without_reading_whole_csv(tmp_path, monkeypatch):
    metadata = tmp_path / "task_2_metadata.csv"
    rows = [[f"mi0126001{index + 1:06d}", "2026-01-01"] for index in range(200)]
    rows.append([BASE, "2026-01-01"])
    write_csv(metadata, ["filename_base", "execution_date"], rows)

    def fail_if_materialized(_path):
        raise AssertionError("pruning must stream rows, not call read_csv")

    monkeypatch.setattr(tracker, "read_csv", fail_if_materialized)
    removed = tracker.apply_prune_batch(
        {metadata: {BASE: (1, "streaming_regression_test")}}, tmp_path / "runtime"
    )

    assert removed == 1
    kept = read_rows(metadata)
    assert len(kept) == len(rows) - 1
    assert all(row["filename_base"] != BASE for row in kept)
    audit = read_rows(tmp_path / "runtime" / "removed_metadata_rows.csv.gz")
    assert len(audit) == 1
    assert audit[0]["filename_base"] == BASE


def retirement_fixture(station, runtime):
    source = lake_file(station)
    info = source.stat()
    ledger = runtime / "RETENTION" / "MINGO01.json"
    ledger.parent.mkdir(parents=True)
    data = {"version": 1, "station": 1, "lake_root": str(source.parent.resolve()),
            "archives": [{"filename": source.name, "device": info.st_dev,
                          "inode": info.st_ino, "size": info.st_size,
                          "mtime_ns": info.st_mtime_ns, "status": "retired",
                          "retired_at_utc": datetime.fromtimestamp(info.st_mtime + 1, tracker.timezone.utc).isoformat()}]}
    ledger.write_text(json.dumps(data))
    source.unlink()
    return source, ledger


def test_retention_preserves_metadata_without_fabricating_physical_archive(tmp_path, monkeypatch, capsys):
    stations, runtime, processed, station = roots(tmp_path)
    _, ledger = retirement_fixture(station, runtime)
    meta = station / "STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_status.csv"
    guard = station / "STAGE_0/NEW_FILES/METADATA/raw_files_brought.csv"
    write_csv(meta, ["filename_base", "execution_date"], [[BASE, "2026-01-01"]])
    write_csv(guard, ["filename", "bring_timestamp"], [[BASE+".dat", "2026-01-01"]])
    before = (meta.read_bytes(), guard.read_bytes())
    totals = run_tracker(stations, runtime, processed, apply=True)
    row = read_rows(runtime / "MINGO01_file_flow_latest.csv")[0]
    assert row["lifecycle_state"] == "retired_by_policy"
    assert row["archive_present"] == row["archive_valid"] == row["needs_reprocessing"] == "0"
    assert row["pipeline_consistent"] == "1"
    assert totals["archived"] == totals["actions"] == 0
    assert (meta.read_bytes(), guard.read_bytes()) == before
    assert read_rows(processed / "MINGO01_processed_basenames.csv") == []
    assert tracker.rebuild_processed_list_from_lake(1, processed, stations_root=stations) == 0
    assert tracker.load_retirement_receipts(1, stations, runtime)[BASE].ledger == ledger
    monkeypatch.setattr(tracker, "STATIONS_ROOT", stations)
    monkeypatch.setattr(tracker, "RUNTIME_ROOT", runtime)
    assert tracker.main(["--retired-basenames-only", "--stations", "1"]) == 0
    assert capsys.readouterr().out.strip() == BASE


def test_retirement_conflict_never_prunes_or_claims_completion(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    retirement_fixture(station, runtime)
    source = task_path(station, 3, "UNPROCESSED_DIRECTORY", "calibrated")
    run_tracker(stations, runtime, processed, apply=True)
    row = read_rows(runtime / "MINGO01_file_flow_latest.csv")[0]
    assert row["lifecycle_state"] == "retention_conflict"
    assert row["recommended_action"] == "wait" and source.exists()
    assert read_rows(processed / "MINGO01_processed_basenames.csv") == []
    assert tracker.rebuild_processed_list_from_lake(1, processed, stations_root=stations) == 0


def test_present_archive_overrides_receipt_and_invalid_is_not_hidden(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    source, _ = retirement_fixture(station, runtime)
    source.write_bytes(b"PAR1newPAR1")
    run_tracker(stations, runtime, processed, apply=True)
    assert read_rows(runtime / "MINGO01_file_flow_latest.csv")[0]["lifecycle_state"] == "archived"
    source.write_bytes(b"broken")
    run_tracker(stations, runtime, processed, apply=True)
    row = read_rows(runtime / "MINGO01_file_flow_latest.csv")[0]
    assert row["lifecycle_state"] == "retention_conflict"
    assert source.exists() and read_rows(processed / "MINGO01_processed_basenames.csv") == []


def test_retention_bad_ledger_fails_closed(tmp_path):
    import pytest
    stations, runtime, processed, station = roots(tmp_path)
    _, ledger = retirement_fixture(station, runtime)
    data = json.loads(ledger.read_text())
    data["station"] = 2
    ledger.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="identity/schema mismatch"):
        run_tracker(stations, runtime, processed, apply=True)


def test_realtime_refresh_does_not_preserve_missing_archive(tmp_path):
    realtime_path = MODULE_PATH.with_name("file_flow_realtime.py")
    spec = importlib.util.spec_from_file_location("file_flow_realtime", realtime_path)
    realtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(realtime)
    stations, runtime, processed, station = roots(tmp_path)
    source = lake_file(station)
    run_tracker(stations, runtime, processed, apply=True)
    source.unlink()
    observations, _, _ = realtime.scan_live_artifacts(1, stations_root=stations,
                                                     runtime_root=runtime, active_bases=set())
    assert not observations[BASE].archive_valid and not observations[BASE].archive_present
    retirement_fixture(station, runtime)
    observations, _, _ = realtime.scan_live_artifacts(1, stations_root=stations,
                                                     runtime_root=runtime, active_bases=set())
    state, action, _ = tracker.classify(observations[BASE], 0, 0)
    assert (state, action) == ("retired_by_policy", "none")


def test_retired_newer_metadata_and_active_requests_require_review(tmp_path):
    stations, runtime, processed, station = roots(tmp_path)
    retirement_fixture(station, runtime)
    receipts = tracker.load_retirement_receipts(1, stations, runtime)
    for conflict in ("active", "new_metadata"):
        obs = tracker.FileObservation(1, BASE, retirement=receipts[BASE])
        if conflict == "active":
            obs.active_reprocessing = True
        else:
            obs.newest_metadata_timestamp = receipts[BASE].retired_at + 1
        assert tracker.classify(obs, 0, 0)[:2] == ("retention_conflict", "wait")
        prunes = {}
        assert tracker.repair_observation(obs, stations_root=stations, runtime_root=runtime,
                                          retry_errors=True, pending_prunes=prunes) == []
        assert prunes == {}


def test_stage0_retirement_selection_guard_isolated(tmp_path):
    """Execute only the new shell selection block, never the live producer."""
    import subprocess
    script = (MODULE_PATH.parents[5] / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS"
              / "STAGES/STAGE_0/REPROCESSING/STEP_1/bring_reprocessing_files.sh").read_text()
    start = script.index("# A retired scientific result is historical completion")
    stop = script.index("declare -A processed_basenames=()", start)
    block = script[start:stop]
    ledger = tmp_path / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/FILE_FLOW_TRACKER/RETENTION/MINGO01.json"
    ledger.parent.mkdir(parents=True)
    ledger.touch()
    prefix = r"""
set -eo pipefail
REPO_ROOT="$1"
mode="$2"
station=1
requested_basename=""
declare -A active_reprocessing_basenames=()
declare -A qa_retry_basenames=()
metadata_basenames=(mi0126001000000 mi0126002000000)
log_warn() { printf '%s\n' "$*" >&2; }
log_info() { :; }
python3() {
    if [[ "$mode" == invalid ]]; then return 1; fi
    printf '%s\n' mi0126001000000
}
if [[ "$mode" == explicit ]]; then requested_basename=mi0126001000000; fi
if [[ "$mode" == active ]]; then active_reprocessing_basenames[mi0126001000000]=1; fi
"""
    suffix = '\nprintf "%s\\n" "${metadata_basenames[@]}"\n'
    for mode in ("normal", "active", "invalid", "explicit"):
        result = subprocess.run(["bash", "-c", prefix + block + suffix, "fixture",
                                 str(tmp_path), mode], capture_output=True, text=True, timeout=5)
        if mode in ("invalid", "explicit"):
            assert result.returncode == 1 and not result.stdout
        else:
            assert result.returncode == 0
            assert result.stdout.splitlines() == ["mi0126002000000"]
            if mode == "active":
                assert "receipt revocation" in result.stderr
    ledger.unlink()
    pending = ledger.with_suffix(".pending.json")
    pending.touch()
    result = subprocess.run(["bash", "-c", prefix + block + suffix, "fixture",
                             str(tmp_path), "invalid"], capture_output=True, text=True, timeout=5)
    assert result.returncode == 1 and not result.stdout
    pending.unlink()
    result = subprocess.run(["bash", "-c", prefix + block + suffix, "fixture",
                             str(tmp_path), "invalid"], capture_output=True, text=True, timeout=5)
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["mi0126001000000", "mi0126002000000"]
