"""One-time, manifest-bounded legacy archive retirement transaction.

Library only: no CLI or scheduled execution. A reviewed operator must establish
exclusive maintenance ownership, verify dependencies and raw/config retention,
and supply the exact authorized subset and protected basenames. The assertion
is not itself a lock or proof of ownership. No v3 products or other roots.
"""
from __future__ import annotations

import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path

import file_flow_tracker as tracker


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new_json(path, data):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def identity(info):
    return {"device": info.st_dev, "inode": info.st_ino, "size": info.st_size,
            "mtime_ns": info.st_mtime_ns, "nlink": info.st_nlink}


def regular_matches(info, record):
    return stat.S_ISREG(info.st_mode) and identity(info) == {
        key: record[key] for key in ("device", "inode", "size", "mtime_ns", "nlink")
    } and info.st_nlink == 1


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def retire_archives(station, stations_root, runtime_root, candidates, *,
                    protected_basenames, exclusive_maintenance_confirmed=False):
    """Retire only approved old legacy products and publish durable receipts.

    Each candidate is a normalized P001 record with absolute backing path and
    original device/inode/size/mtime_ns/nlink. At most the approved station
    counts; no newly eligible replacements. The caller must independently
    verify these records against the actual immutable approved manifest.
    The latest 100 are always protected, even if the manifest is stale.
    If interrupted, the durable pending plan blocks patched consumers;
    preserve it and the journal for manual reconciliation. Never retry
    automatically. Only a confirmed, durably removed archive earns a receipt.
    """
    if exclusive_maintenance_confirmed is not True:
        raise PermissionError("Verified exclusive maintenance ownership required")
    if type(station) is not int or station not in (0, 1):
        raise ValueError("Only approved Stations 0 and 1")
    stations_root, runtime_root = Path(stations_root), Path(runtime_root)
    lake = (stations_root / f"MINGO{station:02d}" / "STAGE_1_PRODUCTS"
            / "EVENT_DATA" / "PARQUET_LAKE").resolve(strict=True)
    runtime_root = runtime_root.resolve(strict=True)
    if not lake.is_dir() or not runtime_root.is_dir() or (
            lake == runtime_root or lake in runtime_root.parents or runtime_root in lake.parents):
        raise ValueError("Separate lake and runtime directory trees required")
    if any((parent / f".essential-step1-v3-station-{s}").exists()
           for parent in (lake, *lake.parents) for s in range(5)):
        raise ValueError("Never retire v3 task-partitioned products")
    receipts = tracker.load_retirement_receipts(station, stations_root, runtime_root)
    folder = runtime_root / "RETENTION"
    ledger = folder / f"MINGO{station:02d}.json"
    pending = ledger.with_suffix(".pending.json")
    journal = ledger.with_suffix(".journal.jsonl")
    completed_plan = ledger.with_suffix(".plan.json")
    # This one-time operation does not append to/replace prior receipts.
    if receipts or any(path.exists() or path.is_symlink() for path in (ledger, pending, journal, completed_plan)):
        raise RuntimeError("Prior retirement state requires operator review")
    if folder.is_symlink():
        raise ValueError("Symlink retirement directory")
    candidates = list(candidates)
    if len(candidates) > {0: 1431, 1: 1043}[station]:
        raise ValueError("Candidate count exceeds authorized station bound")
    pattern = re.compile(rf"postprocessed_(mi{station:02d}\d{{11}})\.parquet")
    records = {}
    for entry in candidates:
        path = Path(entry["path"])
        match = pattern.fullmatch(path.name)
        if (not path.is_absolute() or path.parent != lake or match is None
                or tracker.event_time_from_base(match.group(1)) is None or path.name in records
                or any(type(entry.get(key)) is not int or entry[key] <= 0
                       for key in ("device", "inode", "size", "mtime_ns", "nlink"))
                or entry["nlink"] != 1):
            raise ValueError(f"Invalid authorized candidate: {path}")
        records[path.name] = dict(entry)
    protected = set(protected_basenames)
    planned, skipped = [], {}
    lake_fd = os.open(lake, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        # Metadata only, direct completed legacy files; no recursive walk.
        present = {}
        for name in os.listdir(lake_fd):
            if pattern.fullmatch(name):
                info = os.stat(name, dir_fd=lake_fd, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError(f"Unexpected legacy archive type: {name}")
                present[name] = info
        keep = set(sorted(present, key=lambda name: (present[name].st_mtime_ns, name),
                          reverse=True)[:100])
        for name, entry in sorted(records.items()):
            base = pattern.fullmatch(name).group(1)
            if name in keep or base in protected:
                skipped[name] = "retained_or_protected"
            elif name not in present or not regular_matches(present[name], entry):
                skipped[name] = "identity_changed_or_missing"
            elif present[name].st_mtime_ns > int(datetime.now(timezone.utc).timestamp()*1e9):
                skipped[name] = "future_mtime"
            elif not tracker.is_valid_parquet(lake / name):
                # Same legacy PAR1 validation contract as tracker; not a
                # full scientific or regenerability check.
                skipped[name] = "invalid_legacy_archive"
            else:
                planned.append(entry)
        if not planned:
            return {"retired": [], "skipped": skipped, "ledger": None}
        folder.mkdir(mode=0o700, exist_ok=True)
        sync_directory(runtime_root)
        plan = {"version": 1, "station": station, "lake_root": str(lake),
                "planned_at_utc": utc_now(), "planned": planned, "skipped": skipped}
        # Persist the complete intent before any destructive operation.
        write_new_json(pending, plan)
        sync_directory(folder)
        retired = []
        with journal.open("x", encoding="utf-8") as log:
            log.flush()
            os.fsync(log.fileno())
            sync_directory(folder)
            try:
                for entry in planned:
                    name = Path(entry["path"]).name
                    info = os.stat(name, dir_fd=lake_fd, follow_symlinks=False)
                    if not regular_matches(info, entry):
                        raise RuntimeError(f"Candidate changed after preflight: {name}")
                    os.unlink(name, dir_fd=lake_fd)
                    receipt = {key: entry[key] for key in ("device", "inode", "size", "mtime_ns")}
                    receipt.update(filename=name, status="retired", retired_at_utc=utc_now(),
                                   allocated_bytes=info.st_blocks*512)
                    retired.append(receipt)
                    log.write(json.dumps(receipt, sort_keys=True) + "\n")
                    log.flush()
            finally:
                # Preserve observed progress on ordinary exceptions as well.
                # A crash can still leave an incomplete journal; the pending
                # plan then requires manual reconciliation before any resume.
                os.fsync(lake_fd)
                log.flush()
                os.fsync(log.fileno())
        temporary = ledger.with_suffix(".publish.tmp")
        write_new_json(temporary, {"version": 1, "station": station,
                                   "lake_root": str(lake), "archives": retired})
        os.link(temporary, ledger, follow_symlinks=False)
        sync_directory(folder)
        temporary.unlink()
        # Retain the original durable plan as audit evidence.
        os.link(pending, completed_plan, follow_symlinks=False)
        sync_directory(folder)
        pending.unlink()
        sync_directory(folder)
        return {"retired": retired, "skipped": skipped, "ledger": str(ledger)}
    finally:
        os.close(lake_fd)
