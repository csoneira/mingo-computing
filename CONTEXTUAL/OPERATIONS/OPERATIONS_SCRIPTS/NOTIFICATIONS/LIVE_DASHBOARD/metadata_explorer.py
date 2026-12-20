"""Bounded, read-only access to the Stage 1 metadata used by PDF plotters."""
from __future__ import annotations

import csv
import json
from collections import deque
from datetime import datetime
import math
from pathlib import Path
import re

PRINCIPAL = Path("/home/mingo/mingo-computing")
STATIONS = PRINCIPAL / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
CANONICAL_BASE = Path("/home/data/mingo/ESSENTIAL_STEP1_V3")
FILENAME = re.compile(r"task_([0-5])_metadata_([a-z][a-z0-9_]*)\.csv\Z")
MAX_HEADER_BYTES = 256 * 1024
MAX_ROWS = 3000
MAX_WIDE_HEADER_BYTES = 96 * 1024 * 1024
MAX_TAIL_BYTES = 32 * 1024 * 1024
MAX_COLUMN_RESULTS = 100
IDENTITY = {"filename_base", "execution_timestamp", "param_hash"}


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


def header_columns(path: Path, root: Path = STATIONS, *, search: str = "", limit: int = MAX_COLUMN_RESULTS) -> dict:
    """Scan one bounded header and return only matching column names."""
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise FileNotFoundError("Metadata CSV unavailable")
    if len(search) > 160 or limit < 1 or limit > MAX_COLUMN_RESULTS:
        raise ValueError("Invalid column search")
    with path.open("rb") as stream:
        header = stream.readline(MAX_WIDE_HEADER_BYTES + 1)
    if not header.endswith((b"\n", b"\r")) or len(header) > MAX_WIDE_HEADER_BYTES:
        raise ValueError("Metadata header exceeds 96 MiB inspection limit")
    if b'"' in header:
        if len(header) > MAX_HEADER_BYTES:
            raise ValueError("Wide quoted metadata header unsupported")
        names = next(csv.reader([header.decode("utf-8-sig")]))
        matches = [name for name in names if name not in IDENTITY and search.lower() in name.lower()]
        return {"columns": matches[:limit], "column_count": len(names), "matching_count": len(matches),
                "columns_truncated": len(matches) > limit}
    needle = search.lower()
    names = []
    count = matches = 0
    start = 0
    end = len(header.rstrip(b"\r\n"))
    while start <= end:
        stop = header.find(b",", start, end)
        if stop < 0:
            stop = end
        name = header[start:stop].decode("utf-8-sig" if count == 0 else "utf-8")
        count += 1
        if name not in IDENTITY and needle in name.lower():
            matches += 1
            if len(names) < limit:
                names.append(name)
        start = stop + 1
    return {"columns": names, "column_count": count, "matching_count": matches,
            "columns_truncated": matches > limit}


def search_columns(station: int, task: int, kind: str, search: str = "", root: Path = STATIONS) -> dict:
    path = metadata_path(station, task, kind, root)
    return header_columns(path, root, search=search)


def filter_snapshots(station: int, acquisitions: list[str], base: Path = CANONICAL_BASE) -> dict:
    """Read exact Essential Task 2 calibration records for published acquisitions."""
    if station not in range(5):
        raise ValueError("Invalid station")
    if len(acquisitions) > 20 or any(not re.fullmatch(r"[A-Za-z0-9_]{5,80}", name) for name in acquisitions):
        raise ValueError("Invalid acquisition selection")
    result = {}
    root = base / f"MINGO0{station}"
    if root.is_symlink() or not (root / f".essential-step1-v3-station-{station}").is_file():
        return result
    metadata = root / "metadata"
    if metadata.is_symlink() or not metadata.is_dir():
        return result
    for name in acquisitions:
        path = metadata / f"calibration_{name}.json"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
            continue
        before = (path.stat().st_size, path.stat().st_mtime_ns)
        try:
            record = json.loads(path.read_bytes())
            if (path.stat().st_size, path.stat().st_mtime_ns) != before:
                continue
            if record.get("station") != str(station) or name not in record.get("acquisitions", []):
                continue
            snapshot = record.get("filter_boundaries")
            if not isinstance(snapshot, dict) or snapshot.get("version") != 1:
                continue
            limits = snapshot.get("gate_limits")
            if limits is not None and not isinstance(limits, dict):
                raise ValueError("Invalid recorded gate")
            pairs = [limits[family] for family in ("qsum", "qdif", "tsum", "tdif")] if limits else []
            pairs += [snapshot.get(key) for key in ("post_pedestal", "post_tdif", "post_qtdif", "post_tsum")]
            for pair in pairs:
                if pair is None:
                    continue
                if (not isinstance(pair, list) or len(pair) != 2 or
                    any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in pair) or
                    pair[0] >= pair[1]):
                    raise ValueError("Invalid recorded filter interval")
            result[name] = {"snapshot": snapshot, "record_file": path.name}
        except (OSError, TypeError, KeyError, ValueError, AttributeError):
            continue
    return result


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
                size = path.stat().st_size
                header = header_columns(path, root)
                if not header["column_count"]:
                    continue
                result.append({"station": selected_station, "task": int(match[1]), "kind": match[2],
                               **header,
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
    try:
        with path.open("rb") as stream:
            header = stream.readline(MAX_WIDE_HEADER_BYTES + 1)
        if len(header) > MAX_WIDE_HEADER_BYTES or header and not header.endswith((b"\n", b"\r")):
            return "CSV header exceeds 96 MiB inspection cap or has no newline"
        if len(header) > MAX_HEADER_BYTES and b'"' in header:
            return "wide quoted CSV header unsupported"
        if b'"' not in header:
            return "catalog admission failed; inspect source"
        columns = next(csv.reader([header.decode("utf-8-sig")]), [])
        if not columns:
            return "empty CSV header"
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
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise FileNotFoundError("Metadata CSV unavailable")
    size = path.stat().st_size
    if not column or len(column) > 160:
        raise ValueError("Invalid metadata column")
    if column in IDENTITY:
        raise ValueError("Select a measured column")
    with path.open("rb") as stream:
        header = stream.readline(MAX_WIDE_HEADER_BYTES + 1)
        if not header.endswith((b"\n", b"\r")) or len(header) > MAX_WIDE_HEADER_BYTES:
            raise ValueError("Metadata header exceeds 96 MiB inspection limit")
        if b'"' in header:
            fields = next(csv.reader([header.decode("utf-8-sig")]))
        else:
            fields = header.rstrip(b"\r\n").decode("utf-8-sig").split(",")
        if column not in fields or len(fields) != len(set(fields)):
            raise ValueError("Metadata column unavailable or header duplicated")
        indices = [fields.index(name) if name in fields else None for name in (column,"execution_timestamp","filename_base","param_hash")]
        offset = stream.tell()
        start = max(offset, size - MAX_TAIL_BYTES)
        stream.seek(start)
        if start > offset:
            stream.readline()
        tail = stream.read(MAX_TAIL_BYTES)
    if path.stat().st_size != size:
        raise ValueError("Metadata CSV changed during bounded read; retry")
    if tail and not tail.endswith((b"\n", b"\r")):
        tail = tail.rsplit(b"\n", 1)[0] + b"\n" if b"\n" in tail else b""
    points = deque(maxlen=MAX_ROWS)
    total = valid = 0
    for raw in tail.splitlines():
        if not raw:
            continue
        total += 1
        if b'"' in raw:
            if len(raw) > 8 * 1024 * 1024:
                continue
            values = next(csv.reader([raw.decode("utf-8-sig")]))
            selected = [values[i] if i is not None and i < len(values) else "" for i in indices]
        else:
            selected = []
            wanted = {i: pos for pos, i in enumerate(indices) if i is not None}
            selected = [""] * 4
            start_field = 0
            for i in range(max(wanted, default=-1) + 1):
                stop = raw.find(b",", start_field)
                if stop < 0:
                    stop = len(raw)
                if i in wanted:
                    selected[wanted[i]] = raw[start_field:stop].decode("utf-8", errors="replace")
                start_field = stop + 1
        try:
            value = float(selected[0])
            datetime.strptime(selected[1], "%Y-%m-%d_%H.%M.%S")
        except (ValueError, IndexError):
            continue
        if not math.isfinite(value):
            continue
        valid += 1
        points.append({"time": selected[1], "value": value,
                       "acquisition": selected[2][:80], "param_hash": selected[3][:80]})
    return {"station": station, "task": task, "kind": kind, "column": column,
            "source": f"MINGO{station:02d}/STAGE_1{'/EVENT_DATA/STEP_1' if station == 0 else '_PRODUCTS/EVENT_DATA/METADATA'}/TASK_{task}/{path.name}",
            "updated_unix": path.stat().st_mtime, "bytes": size, "rows": total,
            "sampled_tail_bytes": len(tail), "partial_source": start > offset,
            "numeric_rows": valid, "shown": len(points), "points": list(points)}
