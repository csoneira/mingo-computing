"""Bounded edits to external Stage 0 selection and station profiles."""
from __future__ import annotations

from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import yaml

try:
    from .control_view import DATA, INVENTORY_SETTINGS, read_regular
except ImportError:
    from control_view import DATA, INVENTORY_SETTINGS, read_regular

APP = Path("/home/mingo/.local/share/mingo-dashboard")
BACKUPS = APP / "config-backups"
MODES = ("random", "recent", "newest", "date_range")


def target(name: str, data: Path = DATA) -> Path:
    if name == "stage0_selection":
        return data / INVENTORY_SETTINGS.relative_to(DATA)
    if name in {f"station_{n}" for n in range(1, 5)}:
        return data / f"station{name[-1]}-operations.yaml"
    raise ValueError("Unknown editable configuration")


def load(name: str, *, data: Path = DATA) -> dict:
    path = target(name, data)
    raw, source = read_regular(path, 65536)
    value = yaml.safe_load(raw)
    if not isinstance(value, dict):
        raise ValueError("Invalid configuration")
    if name == "stage0_selection":
        fields = {"selection_mode": value.get("selection_mode"),
                  "date_start": (value.get("date_range") or {}).get("start"),
                  "date_end": (value.get("date_range") or {}).get("end"),
                  "stations": value.get("stations")}
    else:
        station = name[-1]
        fields = {"activation_enabled": value.get("activation_enabled"),
                  "station_enabled": (value.get("stations") or {}).get(station, {}).get("enabled")}
    return {"name": name, "file": path.name, "sha256": source["sha256"], "fields": fields,
            "editable": True, "updated_unix": source["updated_unix"]}


def history(name: str, *, backups: Path = BACKUPS) -> dict:
    target(name)  # Reject names outside the fixed editable set.
    if backups.is_symlink():
        raise ValueError("Unsafe backup directory")
    if not backups.is_dir():
        return {"name": name, "backups": []}
    if backups.stat().st_uid != os.getuid() or backups.stat().st_mode & 0o077:
        raise ValueError("Unsafe backup directory")
    paths = sorted(backups.glob(f"{name}-*.yaml"), reverse=True)[:20]
    rows = []
    for path in paths:
        if not re.fullmatch(rf"{re.escape(name)}-\d{{8}}T\d{{12}}Z-[a-f0-9]{{12}}\.yaml", path.name):
            continue
        raw, source = read_regular(path, 65536)
        rows.append({"backup": path.name, "saved_at_utc": path.name[len(name) + 1:len(name) + 23],
                     "sha256": source["sha256"], "bytes": len(raw)})
    return {"name": name, "backups": rows}


def iso_day(value):
    if value is None or value == "":
        return None
    if type(value) is not str or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Use YYYY-MM-DD dates")
    if datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") != value:
        raise ValueError("Invalid calendar date")
    return value


def proposed(name: str, current: dict, fields: dict, *, data: Path = DATA) -> dict:
    if type(fields) is not dict:
        raise ValueError("Invalid fields")
    value = dict(current)
    if name == "stage0_selection":
        if set(fields) != {"selection_mode", "date_start", "date_end", "stations"}:
            raise ValueError("Unexpected selection fields")
        mode = fields["selection_mode"]
        start, end = iso_day(fields["date_start"]), iso_day(fields["date_end"])
        stations = fields["stations"]
        if mode not in MODES or type(stations) is not list or not stations or any(type(n) is not int or n not in (1, 2, 3, 4) for n in stations) or len(set(stations)) != len(stations):
            raise ValueError("Invalid selection mode or physical stations")
        if mode == "date_range" and (not start or not end or start > end):
            raise ValueError("Date range mode requires ordered start and end dates")
        value["selection_mode"] = mode
        value["date_range"] = {"start": start, "end": end}
        value["stations"] = sorted(stations)
    else:
        if set(fields) != {"activation_enabled", "station_enabled"} or any(type(v) is not bool for v in fields.values()):
            raise ValueError("Expected two enabled/disabled switches")
        station = name[-1]
        routes = value.get("stations")
        if not isinstance(routes, dict) or station not in routes or not isinstance(routes[station], dict):
            raise ValueError("Missing station route")
        if fields["activation_enabled"] and fields["station_enabled"] and not (value.get("activation_enabled") and routes[station].get("enabled")):
            root = data / f"MINGO0{station}"
            for folder in ("working", "inbox"):
                path = root / folder
                if path.is_symlink() or not path.is_dir() or any(path.iterdir()):
                    raise ValueError(f"Cannot enable station with unavailable or occupied {folder}")
        value["activation_enabled"] = fields["activation_enabled"]
        value["stations"] = dict(routes)
        value["stations"][station] = dict(routes[station], enabled=fields["station_enabled"])
    return value


def update(name: str, expected_sha256: str, fields: dict, *, commit: bool = False,
           data: Path = DATA, backups: Path = BACKUPS, queue: Path = APP / "stage0-queue") -> dict:
    if type(expected_sha256) is not str or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("Invalid source fingerprint")
    if type(commit) is not bool:
        raise ValueError("Invalid save mode")
    path = target(name, data)
    backups.mkdir(mode=0o700, parents=True, exist_ok=True)
    if backups.is_symlink() or backups.stat().st_uid != os.getuid() or backups.stat().st_mode & 0o077:
        raise ValueError("Unsafe backup directory")
    fd = os.open(backups / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        raw, source = read_regular(path, 65536)
        if source["sha256"] != expected_sha256:
            raise ValueError("Configuration changed; reload before saving")
        current = yaml.safe_load(raw)
        if not isinstance(current, dict):
            raise ValueError("Invalid current configuration")
        value = proposed(name, current, fields, data=data)
        encoded = yaml.safe_dump(value, sort_keys=False).encode()
        if len(encoded) > 65536:
            raise ValueError("Configuration too large")
        changed = value != current
        result = {"name": name, "changed": changed, "saved": False,
                  "previous_sha256": expected_sha256, "new_sha256": hashlib.sha256(encoded).hexdigest(),
                  "fields": fields}
        if not commit or not changed:
            return result
        stations = range(1, 5) if name == "stage0_selection" else (int(name[-1]),)
        for station in stations:
            record = queue / f"station_{station}.json"
            if record.is_symlink():
                raise ValueError("Invalid pending queue record")
            if record.is_file():
                job = json.loads(record.read_text())
                if job.get("status") in ("pending", "running"):
                    raise ValueError("Stage 0 intake is pending or running; wait before saving")
        backup = backups / f"{name}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}-{expected_sha256[:12]}.yaml"
        with backup.open("xb") as stream:
            os.chmod(backup, 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temp_fd, temp = tempfile.mkstemp(prefix=".config-", dir=path.parent)
        try:
            with os.fdopen(temp_fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temp, 0o600)
            if hashlib.sha256(read_regular(path, 65536)[0]).hexdigest() != expected_sha256:
                raise ValueError("Configuration changed during save")
            os.replace(temp, path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try: os.fsync(directory)
            finally: os.close(directory)
        finally:
            if os.path.exists(temp): os.unlink(temp)
        result["saved"] = True
        result["backup"] = backup.name
        return result
    finally:
        os.close(fd)
