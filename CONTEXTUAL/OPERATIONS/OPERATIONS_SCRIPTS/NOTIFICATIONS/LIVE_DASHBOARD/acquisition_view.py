"""Bounded, read-only provenance for one canonical Stage 0 acquisition."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import json
import math
from pathlib import Path

if __package__:
    from .control_view import DATA, INVENTORY_SETTINGS, SUFFIXES, acquisition_time, read_regular, read_yaml
else:
    from control_view import DATA, INVENTORY_SETTINGS, SUFFIXES, acquisition_time, read_regular, read_yaml


def _file(path: Path) -> bool:
    return not path.is_symlink() and path.is_file()


def _metadata(path: Path, name: str) -> dict:
    if not _file(path):
        return {"status": "absent"}
    raw, _ = read_regular(path, 8 * 1024 * 1024)
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if not {"acquisition", "execution_date", "completion_fraction"} <= set(rows.fieldnames or []):
        return {"status": "invalid schema"}
    start = None
    last = None
    for row in rows:
        if row.get("acquisition") != name:
            continue
        try:
            stamp = datetime.fromisoformat(row["execution_date"].replace("Z", "+00:00"))
            fraction = float(row["completion_fraction"])
            if fraction != -1 and not 0 <= fraction <= 1:
                raise ValueError
            retention = float(row["active_retention_fraction"]) if row.get("active_retention_fraction") else None
            if retention is not None and not 0 <= retention <= 1:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return {"status": "invalid metadata row"}
        if fraction == 0:
            start = stamp
        duration = None
        if fraction in (-1, 1):
            if start is not None:
                elapsed = (stamp - start).total_seconds()
                if elapsed > 0:
                    duration = round(elapsed, 3)
            start = None
        last = {"status": "completed" if fraction == 1 else "failed" if fraction == -1 else "running",
                "completion": fraction, "retention": retention, "duration_s": duration,
                "observed_at": stamp.isoformat()}
    return last or {"status": "no row"}


def _calibration(path: Path, name: str) -> dict:
    if not _file(path):
        return {"status": "absent"}
    raw, _ = read_regular(path, 2 * 1024 * 1024)
    record = json.loads(raw)
    if not isinstance(record, dict) or name not in record.get("acquisitions", []):
        return {"status": "identity mismatch"}
    values = record.get("calibration") or {}
    matrices = {}
    for key in ("qf_pedestal", "qb_pedestal", "tdif_offset_ns", "tsum_offset_ns"):
        grid = values.get(key)
        if (isinstance(grid, list) and len(grid) == 4 and
                all(isinstance(row, list) and len(row) == 4 and
                    all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in row)
                    for row in grid)):
            matrices[key] = grid
    return {"status": "present", "mode": record.get("mode"),
            "source": record.get("calibration_source"),
            "selection": record.get("calibration_selection"),
            "matrices": matrices,
            "gate_limits": (record.get("filter_boundaries") or {}).get("gate_limits")}


def detail(station: int, name: str, *, data: Path = DATA) -> dict:
    if station not in range(1, 5) or acquisition_time(name, station) is None:
        raise ValueError("Invalid acquisition")
    station_root = data / f"MINGO0{station}"
    snapshot_path = data / f".database-inventory/MINGO0{station}.json"
    raw, _ = read_regular(snapshot_path, 128 * 1024 * 1024)
    snapshot = json.loads(raw)
    settings, _ = read_yaml(data / INVENTORY_SETTINGS.relative_to(DATA))
    age_hours, max_bytes = settings.get("minimum_backup_age_hours"), settings.get("max_source_bytes")
    if type(age_hours) is not int or age_hours < 1 or type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError("Invalid source eligibility settings")
    now = datetime.now(timezone.utc)
    if (snapshot.get("version") != 1 or snapshot.get("complete") is not True or
            snapshot.get("station") != str(station) or
            not isinstance(snapshot.get("files"), list) or
            len(snapshot["files"]) != snapshot.get("file_count")):
        raise ValueError("Invalid inventory snapshot")
    variants = []
    for row in snapshot["files"]:
        path = row.get("path", "")
        if not isinstance(path, str) or path.startswith("/") or ".." in path.split("/"):
            raise ValueError("Invalid inventory path")
        for suffix in SUFFIXES:
            if path.rsplit("/", 1)[-1] == name + suffix:
                size, mtime = row.get("size"), row.get("mtime")
                source_eligible = (type(size) is int and 0 < size <= max_bytes and
                                   type(mtime) in (int, float) and math.isfinite(mtime) and
                                   now.timestamp() - mtime >= age_hours * 3600 and
                                   acquisition_time(name, station) <= now.isoformat().replace("+00:00", "Z"))
                variants.append({"path": path, "variant": suffix, "bytes": row.get("size"),
                                 "mtime_unix": row.get("mtime"), "source_eligible": source_eligible})
                break
    states = []
    for state in ("inbox", "working", "deferred", "completed"):
        folder = station_root / state / name
        flat = station_root / state / (name + ".dat")
        if folder.is_symlink() or flat.is_symlink():
            states.append({"state": state, "status": "aliased path"})
        elif folder.is_dir() or _file(flat):
            dat = folder / (name + ".dat") if folder.is_dir() else flat
            states.append({"state": state, "status": "present", "dat_bytes": dat.stat().st_size if _file(dat) else None})
    archived = station_root / "completed" / name
    if archived.is_symlink() or not archived.is_dir():
        archived = None
    product_names = {0: ("raw", "selftrigger_raw"), 1: ("cleaned", "selftrigger_cleaned"),
                     2: ("calibrated", "selftrigger_calibrated"),
                     3: ("listed", "selftrigger_listed"),
                     4: ("fitted", "selftrigger_fitted")}
    tasks = []
    for task, prefixes in product_names.items():
        products = {}
        for lane, prefix in zip(("coincidence", "selftrigger"), prefixes):
            filename = f"{prefix}_{name}.parquet"
            lake = station_root / "lake/PARQUET_LAKE" / f"TASK_{task}" / filename
            archive = archived / ("task0" if task == 0 else f"{'selftrigger_' if lane == 'selftrigger' else ''}task{task}") / filename if archived else None
            products[lane] = {"lake": _file(lake), "archive": _file(archive) if archive else False}
            if task == 4:
                science = f"{prefix}_science_{name}.parquet"
                products[lane]["science_lake"] = _file(station_root / "lake/PARQUET_LAKE/TASK_4/SCIENCE" / science)
        metadata = {"coincidence": _metadata(station_root / "metadata" / f"task_{task}.csv", name)}
        if task:
            metadata["selftrigger"] = _metadata(station_root / "metadata" / f"selftrigger_task_{task}.csv", name)
        else:
            metadata["selftrigger"] = {"status": "shared Task 0"}
        tasks.append({"task": task, "metadata": metadata, "products": products})
    calibrations = {lane: _calibration(station_root / "metadata" /
                    f"{'selftrigger_' if lane == 'selftrigger' else ''}calibration_{name}.json", name)
                    for lane in ("coincidence", "selftrigger")}
    receipt = None
    receipt_path = station_root / ".database-delivery" / name / "result.json"
    if _file(receipt_path):
        receipt_raw, _ = read_regular(receipt_path, 64 * 1024)
        receipt = json.loads(receipt_raw)
        if receipt.get("acquisition") != name:
            receipt = {"status": "identity mismatch"}
        else:
            receipt = {key: receipt.get(key) for key in ("status", "reason", "dat_sha256")}
    return {"station": station, "acquisition": name,
            "acquisition_time": acquisition_time(name, station),
            "snapshot_observed_at": snapshot.get("observed_at_utc"),
            "snapshot_observed_at_unix": snapshot.get("observed_at_unix"),
            "remote_variants": variants, "source_rules": {"minimum_backup_age_hours": age_hours,
            "max_source_bytes": max_bytes}, "local_states": states, "delivery_receipt": receipt,
            "tasks": tasks, "calibrations": calibrations}
