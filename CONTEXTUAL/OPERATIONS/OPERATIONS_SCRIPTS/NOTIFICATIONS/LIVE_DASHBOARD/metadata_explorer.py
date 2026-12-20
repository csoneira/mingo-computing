"""Bounded, read-only access to the Stage 1 metadata used by PDF plotters."""
from __future__ import annotations

import csv
from collections import deque
from datetime import datetime
import math
from pathlib import Path
import re

PRINCIPAL = Path("/home/mingo/mingo-computing")
STATIONS = PRINCIPAL / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
FILENAME = re.compile(r"task_([0-5])_metadata_([a-z][a-z0-9_]*)\.csv\Z")
MAX_BYTES = 32 * 1024 * 1024
MAX_HEADER_BYTES = 256 * 1024
MAX_COLUMNS = 2500
MAX_ROWS = 3000


def directory(station: int, root: Path = STATIONS) -> Path:
    if station not in range(5):
        raise ValueError("Invalid station")
    base = root / f"MINGO{station:02d}"
    if station == 0:
        return base / "STAGE_1/EVENT_DATA/STEP_1"
    return base / "STAGE_1_PRODUCTS/EVENT_DATA/METADATA"


def metadata_path(station: int, task: int, kind: str, root: Path = STATIONS) -> Path:
    if task not in range(6) or not re.fullmatch(r"[a-z][a-z0-9_]*", kind):
        raise ValueError("Invalid metadata selection")
    base = directory(station, root)
    if station == 0:
        return base / f"TASK_{task}/METADATA/task_{task}_metadata_{kind}.csv"
    return base / f"TASK_{task}/task_{task}_metadata_{kind}.csv"


def checked(path: Path, root: Path = STATIONS) -> int:
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise FileNotFoundError("Metadata CSV unavailable")
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise ValueError("Metadata CSV exceeds read limit")
    return size


def catalog(root: Path = STATIONS, *, station: int | None = None, task: int | None = None) -> list[dict]:
    if station is not None and station not in range(5):
        raise ValueError("Invalid station")
    if task is not None and task not in range(6):
        raise ValueError("Invalid task")
    result = []
    for selected_station in (range(5) if station is None else (station,)):
        base = directory(selected_station, root)
        subdir = f"TASK_{task}" if task is not None else "TASK_*"
        pattern = f"{subdir}/METADATA/*.csv" if selected_station == 0 else f"{subdir}/*.csv"
        for path in sorted(base.glob(pattern)):
            match = FILENAME.fullmatch(path.name)
            if not match or path != metadata_path(selected_station, int(match[1]), match[2], root):
                continue
            try:
                size = checked(path, root)
                with path.open(newline="", encoding="utf-8-sig") as stream:
                    columns = next(csv.reader(stream), [])
                if not columns or len(columns) > MAX_COLUMNS or len(columns) != len(set(columns)):
                    continue
                result.append({"station": selected_station, "task": int(match[1]), "kind": match[2],
                               "columns": [x for x in columns if x not in ("filename_base", "execution_timestamp", "param_hash")],
                               "updated_unix": path.stat().st_mtime, "bytes": size})
            except (OSError, UnicodeError, csv.Error, ValueError):
                continue
    return result


def admission_reason(path: Path, root: Path = STATIONS) -> str:
    """Explain a rejected catalog entry using only bounded header bytes."""
    if path.is_symlink():
        return "symlink source"
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        return "unavailable or outside metadata root"
    if path.stat().st_size > MAX_BYTES:
        return "file exceeds 32 MiB catalog cap"
    try:
        with path.open("rb") as stream:
            header = stream.readline(MAX_HEADER_BYTES + 1)
        if len(header) > MAX_HEADER_BYTES or header and not header.endswith((b"\n", b"\r")):
            if b'"' not in header and header.count(b",") >= MAX_COLUMNS:
                return "header exceeds 2500 columns"
            return "CSV header exceeds 256 KiB inspection cap"
        columns = next(csv.reader([header.decode("utf-8-sig")]), [])
        if not columns:
            return "empty CSV header"
        if len(columns) > MAX_COLUMNS:
            return "header exceeds 2500 columns"
        if len(columns) != len(set(columns)):
            return "duplicate header columns"
    except (OSError, UnicodeError, csv.Error, ValueError):
        return "header unavailable or malformed"
    return "catalog admission failed; inspect source"


def quality(station: int, root: Path = STATIONS) -> dict:
    """Summarize bounded legacy metadata headers without reading their rows."""
    if station not in range(5):
        raise ValueError("Invalid station")
    files = catalog(root, station=station)
    rows = [{"task": item["task"], "kind": item["kind"], "columns": len(item["columns"]),
             "updated_unix": item["updated_unix"], "bytes": item["bytes"]} for item in files]
    admitted = {(item["task"], item["kind"]) for item in rows}
    base = directory(station, root)
    tasks, invalid_files = [], []
    for task in range(6):
        pattern = (f"TASK_{task}/METADATA/task_{task}_metadata_*.csv" if station == 0 else
                   f"TASK_{task}/task_{task}_metadata_*.csv")
        candidates = [path for path in base.glob(pattern)
                      if FILENAME.fullmatch(path.name) and path == metadata_path(station, task, FILENAME.fullmatch(path.name)[2], root)]
        accepted = [item for item in rows if item["task"] == task]
        invalid_files.extend({"task": task, "file": path.name, "reason": admission_reason(path, root)} for path in candidates
                             if (task, FILENAME.fullmatch(path.name)[2]) not in admitted)
        tasks.append({"task": task, "files": len(accepted),
                      "unreadable_or_invalid": max(0, len(candidates) - len(accepted)),
                      "latest_file_unix": max((item["updated_unix"] for item in accepted), default=None),
                      "bytes": sum(item["bytes"] for item in accepted)})
    return {"station": station, "files": rows, "tasks": tasks, "unadmitted_files": invalid_files[:100],
            "unadmitted_truncated": len(invalid_files) > 100,
            "scope": "legacy metadata CSV headers; canonical execution status is separate"}


def plot(station: int, task: int, kind: str, column: str, root: Path = STATIONS) -> dict:
    path = metadata_path(station, task, kind, root)
    size = checked(path, root)
    if not column or len(column) > 160:
        raise ValueError("Invalid metadata column")
    points = deque(maxlen=MAX_ROWS)
    total = valid = 0
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(fields) > MAX_COLUMNS or len(fields) != len(set(fields)) or column not in fields:
            raise ValueError("Metadata column unavailable")
        if column in ("filename_base", "execution_timestamp", "param_hash"):
            raise ValueError("Select a measured column")
        for row in reader:
            total += 1
            if total > 200000:
                raise ValueError("Metadata row limit exceeded")
            try:
                value = float(row[column])
            except (TypeError, ValueError):
                continue
            if not math.isfinite(value):
                continue
            stamp = row.get("execution_timestamp") or ""
            try:
                datetime.strptime(stamp, "%Y-%m-%d_%H.%M.%S")
            except (TypeError, ValueError):
                continue
            valid += 1
            points.append({"time": stamp, "value": value,
                           "acquisition": (row.get("filename_base") or "")[:80],
                           "param_hash": (row.get("param_hash") or "")[:80]})
    return {"station": station, "task": task, "kind": kind, "column": column,
            "source": f"MINGO{station:02d}/STAGE_1{'/EVENT_DATA/STEP_1' if station == 0 else '_PRODUCTS/EVENT_DATA/METADATA'}/TASK_{task}/{path.name}",
            "updated_unix": path.stat().st_mtime, "bytes": size, "rows": total,
            "numeric_rows": valid, "shown": len(points), "points": list(points)}
