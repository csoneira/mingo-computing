"""Bounded cron-log catalog and safe tails for the localhost dashboard."""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import stat

if __package__:
    from .control_view import PRINCIPAL
else:
    from control_view import PRINCIPAL

LOG_ROOT = PRINCIPAL / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS"
DIAGNOSTIC = re.compile(r"\b(?:error|warn(?:ing)?|failed|exception|traceback|fatal)\b", re.I)
SENSITIVE = re.compile(r"password|passwd|secret|credential|bearer|authorization|api[_ -]?key|token|private.key|cookie|https?://|@", re.I)
RUN = re.compile(r"\[CRON_RUN\] status=([^\s]+) exit_code=([^\s]+) elapsed_seconds=([^\s]+)")
STATION = re.compile(r"(?:mingo0|_)([0-4])(?:\.log|$)", re.I)


def _paths(root: Path) -> dict[str, Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Cron log root unavailable")
    result = {}
    for path in root.rglob("*.log"):
        if path.is_symlink() or not path.is_file() or any(parent.is_symlink() for parent in path.parents if parent != root and root in parent.parents):
            continue
        key = path.relative_to(root).as_posix()
        result[key] = path
        if len(result) > 250:
            raise ValueError("Cron log catalog exceeds bound")
    return result


def _tail(path: Path, limit: int) -> list[str]:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Invalid log file")
        size = info.st_size
        offset = max(0, size - limit)
        stream.seek(offset)
        raw = stream.read(limit)
    lines = raw.decode("utf-8", errors="replace").splitlines()
    return lines[1:] if offset and lines else lines


def _safe(line: str) -> str:
    if SENSITIVE.search(line):
        return "[sensitive line omitted]"
    return re.sub(r"/[^\s'\"<>]+", "<PATH>", " ".join(line.split()))[:400]


def catalog(*, root: Path = LOG_ROOT) -> dict:
    entries = []
    for key, path in _paths(root).items():
        stat = path.stat()
        lines = _tail(path, 64 * 1024)
        runs = []
        for line in lines:
            match = RUN.search(line)
            if match:
                runs.append({"time": line[:20], "status": match[1], "exit_code": match[2],
                             "duration_s": float(match[3]) if match[3].replace(".", "", 1).isdigit() else None})
        match = STATION.search(key)
        entries.append({"key": key, "station": int(match[1]) if match else None,
                        "bytes": stat.st_size, "updated_unix": stat.st_mtime,
                        "latest_run": runs[-1] if runs else None,
                        "diagnostic_lines_in_tail": sum(bool(DIAGNOSTIC.search(line)) for line in lines)})
    entries.sort(key=lambda item: item["updated_unix"], reverse=True)
    return {"observed_at": datetime.now(timezone.utc).isoformat(), "logs": entries}


def detail(key: str, *, root: Path = LOG_ROOT, search: str = "", errors_only: bool = False) -> dict:
    if len(key) > 240 or len(search) > 80:
        raise ValueError("Invalid log query")
    path = _paths(root).get(key)
    if path is None:
        raise ValueError("Unknown log")
    lines = _tail(path, 256 * 1024)
    runs = []
    selected = []
    for line in lines:
        match = RUN.search(line)
        if match:
            runs.append({"time": line[:20], "status": match[1], "exit_code": match[2],
                         "duration_s": float(match[3]) if match[3].replace(".", "", 1).isdigit() else None})
        if errors_only and not DIAGNOSTIC.search(line):
            continue
        if search and search.casefold() not in line.casefold():
            continue
        selected.append(_safe(line))
    stat = path.stat()
    return {"key": key, "updated_unix": stat.st_mtime, "bytes": stat.st_size,
            "tail_scope_bytes": min(stat.st_size, 256 * 1024), "matched_lines": len(selected),
            "lines": selected[-200:], "runs": runs[-120:]}
