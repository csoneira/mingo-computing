"""Read-only operational settings and bounded Stage 0 backup inventory."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

import yaml

PRINCIPAL = Path("/home/mingo/mingo-computing")
DATA = Path("/home/data/mingo/ESSENTIAL_STEP1_V3")
DB_OPERATIONS = PRINCIPAL / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/database-delivery/operations.yaml"
INVENTORY_SETTINGS = DATA / ".database-inventory/config_database_delivery.yaml"
STEP1 = PRINCIPAL / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1"
STEP1_SETTINGS = STEP1 / "config_step_1.yaml"
TASK2_SETTINGS = STEP1 / "TASK_2/config_task_2.yaml"
CALIBRATION_MODES = ("charge_side", "charge_front_back", "q_dif_t_dif_correction", "time_calibration", "time_dif_calibration")
SUFFIXES = (".hld.tar.gz", ".hld-tar-gz", ".hld", ".tar.gz", ".dat")
ACQUISITION = re.compile(r"mi0([0-4I])(\d{2})(\d{3})(\d{2})(\d{2})(\d{2})\Z", re.I)


def read_regular(path: Path, limit: int) -> tuple[bytes, dict]:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        stat = os.fstat(stream.fileno())
        if stat.st_size > limit:
            raise ValueError("Source exceeds read limit")
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Source exceeds read limit")
    return raw, {"label": path.name, "sha256": hashlib.sha256(raw).hexdigest(),
                 "updated_unix": stat.st_mtime}


def read_yaml(path: Path) -> tuple[dict, dict]:
    raw, source = read_regular(path, 1024 * 1024)
    value = yaml.safe_load(raw)
    if not isinstance(value, dict):
        raise ValueError("Invalid operational configuration")
    return value, source


def mode(raw, station: int):
    value = raw[station] if isinstance(raw, list) and station < len(raw) else "make" if isinstance(raw, list) else raw
    if value not in (None, "make", "file"):
        raise ValueError("Invalid calibration mode")
    return value


def operations(*, principal: Path = PRINCIPAL, data: Path = DATA, crontab: bytes | None = None) -> dict:
    db, db_src = read_yaml(principal / DB_OPERATIONS.relative_to(PRINCIPAL))
    inv, inv_src = read_yaml(data / INVENTORY_SETTINGS.relative_to(DATA))
    step1, step_src = read_yaml(principal / STEP1_SETTINGS.relative_to(PRINCIPAL))
    task2, task2_src = read_yaml(principal / TASK2_SETTINGS.relative_to(PRINCIPAL))
    if crontab is None:
        crontab = subprocess.check_output(["/usr/bin/crontab", "-l"], timeout=5)
    active = [line for line in crontab.splitlines() if line.strip() and not line.lstrip().startswith(b"#")]
    rows = []
    for station in range(5):
        profile_path = data / f"station{station}-operations.yaml"
        profile = profile_src = None
        if profile_path.exists() and not profile_path.is_symlink():
            profile, profile_src = read_yaml(profile_path)
        route = db.get("stations", {}).get(str(station), {})
        profile_route = (profile or {}).get("stations", {}).get(str(station), {})
        event = step1.get("event_data_step1_run_matrix", {})
        selftrigger = step1.get("self_trigger_step1_run_matrix", {})
        event_tasks = event.get("stations", {}).get(str(station), event.get("default_tasks", []))
        selftrigger_tasks = selftrigger.get("stations", {}).get(str(station), selftrigger.get("default_tasks", []))
        scheduled = any(line.endswith(b"# mingo-database-delivery-" + str(station).encode()) for line in active)
        step1_scheduled = any(line.endswith(b"# mingo-physical-step1-" + str(station).encode()) for line in active)
        station_root = data / f"MINGO0{station}"
        blockers = []
        if station == 0:
            blockers.append("simulation source")
        if station not in inv.get("stations", []):
            blockers.append("not in backup inventory selection")
        if not db.get("activation_enabled") or not route.get("enabled"):
            blockers.append("database route disabled")
        if not profile or not profile.get("activation_enabled") or not profile_route.get("enabled"):
            blockers.append("automatic Step 1 profile disabled")
        if not step1_scheduled:
            blockers.append("automatic Step 1 job not scheduled")
        for folder, label in (("working", "interrupted processing present"), ("inbox", "canonical inbox occupied")):
            path = station_root / folder
            if path.is_symlink() or not path.is_dir():
                blockers.append(f"{folder} directory unavailable")
            elif any(path.iterdir()):
                blockers.append(label)
        modes = {key: mode(task2.get(key, "make"), station) for key in CALIBRATION_MODES}
        rows.append({"station": station, "kind": "simulation" if station == 0 else "physical",
                     "in_database_inventory": station in inv.get("stations", []),
                     "database_route_enabled": bool(db.get("activation_enabled") and route.get("enabled")),
                     "database_job_scheduled": scheduled,
                     "automatic_step1_scheduled": step1_scheduled,
                     "step1_profile_enabled": bool(profile and profile.get("activation_enabled") and profile_route.get("enabled")),
                     "one_click_blockers": blockers,
                     "step1_profile_source": profile_src,
                     "legacy_event_tasks": event_tasks if event.get("enabled") else [],
                     "legacy_event_matrix_enabled": bool(event.get("enabled")),
                     "legacy_selftrigger_tasks": selftrigger_tasks if selftrigger.get("enabled") else [],
                     "legacy_selftrigger_matrix_enabled": bool(selftrigger.get("enabled")),
                     "task2_modes": modes, "slewing_correction": task2.get("slewing_correction"),
                     "task2_filter_overlay": task2.get("use_filter_parameter_config")})
    return {"rows": rows, "database_selection_mode": inv.get("selection_mode"),
            "database_date_range": inv.get("date_range"),
            "sources": {"database_operations": db_src, "inventory_settings": inv_src,
                        "step1_settings": step_src, "task2_settings": task2_src}}


def filter_settings(station: int, task: int, *, principal: Path = PRINCIPAL) -> dict:
    if station not in range(5) or task not in range(1, 5):
        raise ValueError("Invalid filter selection")
    path = (principal / STEP1.relative_to(PRINCIPAL) / f"TASK_{task}" /
            f"config_filter_parameters_task_{task}.csv")
    raw, source = read_regular(path, 1024 * 1024)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    required = {"parameter", "default", f"station_{station}", "source_task"}
    if not required <= set(reader.fieldnames or []):
        raise ValueError("Invalid filter parameter schema")
    rows = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Malformed filter parameter row")
        name = row["parameter"]
        if not name or len(name) > 160:
            raise ValueError("Invalid filter parameter name")
        station_value = row[f"station_{station}"].strip()
        default = row["default"].strip()
        link = row["source_task"].strip()
        rows.append({"parameter": name, "declared_value": station_value or default or None,
                     "declared_source": f"station_{station}" if station_value else "default" if default else "linked or unset",
                     "source_task": link or None, "default": default or None,
                     "station_override": station_value or None})
    if len(rows) > 1000 or len({row["parameter"] for row in rows}) != len(rows):
        raise ValueError("Invalid filter parameter inventory")
    return {"station": station, "task": task, "source": source, "rows": rows}


def task2_gate(station: int, *, principal: Path = PRINCIPAL) -> dict:
    """Current declared final Task 2 strip gate; no historical linkage implied."""
    if station not in range(5):
        raise ValueError("Invalid station")
    path = (principal / STEP1.relative_to(PRINCIPAL) / "TASK_2/config_calibration_subsample_task_2.yaml")
    raw, source = read_regular(path, 1024 * 1024)
    config = yaml.safe_load(raw)
    gate = config["working_sample"]["final_calibrated_strip_gate"]
    limits = {}
    for family in ("qsum", "qdif", "tsum", "tdif"):
        pair = gate["limits"][family]
        values = []
        for side in ("min", "max"):
            value = pair[side]
            if not isinstance(value, list) or len(value) != 5:
                raise ValueError("Invalid Task 2 gate station limits")
            selected = value[station]
            if isinstance(selected, bool) or not isinstance(selected, (int, float)) or not math.isfinite(selected):
                raise ValueError("Invalid Task 2 gate value")
            values.append(float(selected))
        if values[0] >= values[1]:
            raise ValueError("Invalid Task 2 gate interval")
        limits[family] = {"min": values[0], "max": values[1]}
    stage_filters = {}
    specs = {"qsum": ("charge_pedestal", "qsum_left", "qsum_right"),
             "tdif": ("t_dif", "tdif_abs_max", None),
             "qdif": ("q_tdif", "qdif_abs_max", None),
             "tsum": ("t_sum", "tsum_left", "tsum_right")}
    for family, (stage, left_key, right_key) in specs.items():
        rule = config["calibration_flow"][stage]["post_application_filter"]
        if rule["enabled"] is not True:
            stage_filters[family] = None
            continue
        def selected(key):
            value = rule[key]
            if isinstance(value, list):
                if len(value) != 5:
                    raise ValueError("Invalid Task 2 station filter")
                value = value[station]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Invalid Task 2 filter value")
            return float(value)
        pair = (selected(left_key), selected(right_key)) if right_key else (-selected(left_key), selected(left_key))
        if pair[0] >= pair[1]:
            raise ValueError("Invalid Task 2 filter interval")
        stage_filters[family] = {"min": pair[0], "max": pair[1], "stage": stage}
    return {"station": station, "enabled": gate["enabled"] is True, "limits": limits,
            "stage_filters": stage_filters, "source": source, "historical_provenance": "not_recorded"}


def acquisition_time(name: str, station: int) -> str | None:
    match = ACQUISITION.fullmatch(name)
    if not match or ("1" if match[1].upper() == "I" else match[1]) != str(station):
        return None
    yy, day, hour, minute, second = map(int, match.groups()[1:])
    year = 2000 + yy
    try:
        stamp = datetime(year, 1, 1, hour, minute, second, tzinfo=timezone.utc) + timedelta(days=day - 1)
    except ValueError:
        return None
    return stamp.isoformat().replace("+00:00", "Z") if day >= 1 and stamp.year == year else None


def inventory_timeline(station: int, *, data: Path = DATA, now: datetime | None = None) -> dict:
    """Aggregate the entire sealed remote listing into UTC days, without paging."""
    if station not in range(1, 5):
        raise ValueError("Invalid physical station")
    settings, selection_source = read_yaml(data / INVENTORY_SETTINGS.relative_to(DATA))
    path = data / f".database-inventory/MINGO0{station}.json"
    raw, source = read_regular(path, 128 * 1024 * 1024)
    snapshot = json.loads(raw)
    files = snapshot.get("files")
    if (snapshot.get("version") != 1 or snapshot.get("complete") is not True or
            snapshot.get("station") != str(station) or not isinstance(files, list) or
            len(files) != snapshot.get("file_count")):
        raise ValueError("Incomplete inventory snapshot")
    minimum_age = settings.get("minimum_backup_age_hours")
    maximum_size = settings.get("max_source_bytes")
    selected_stations = settings.get("stations")
    lookback = settings.get("lookback_days")
    if (type(minimum_age) is not int or minimum_age < 1 or
            type(maximum_size) is not int or maximum_size <= 0 or
            type(lookback) is not int or lookback <= 0 or
            settings.get("selection_mode") not in ("random", "recent", "newest", "date_range") or
            type(selected_stations) is not list or not selected_stations or
            any(type(n) is not int or n not in range(1, 5) for n in selected_stations)):
        raise ValueError("Invalid source eligibility settings")
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        raise ValueError("Expected UTC-aware clock")
    epoch = clock.timestamp()
    current_stamp = clock.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    acquisitions: dict[str, dict] = {}
    daily: dict[str, dict] = {}
    recognized_files = 0
    for row in files:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str):
            raise ValueError("Invalid backup row")
        path_text = row["path"]
        relative = PurePosixPath(path_text)
        if not path_text or relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid backup path")
        basename = relative.name
        suffix = next((suffix for suffix in SUFFIXES if basename.endswith(suffix)), None)
        if suffix is None:
            continue
        name = basename[:-len(suffix)]
        stamp = acquisition_time(name, station)
        if stamp is None:
            continue
        day = stamp[:10]
        daily.setdefault(day, {"day": day, "listed_files": 0, "acquisitions": 0,
                               "source_eligible": 0})["listed_files"] += 1
        recognized_files += 1
        size, mtime = row.get("size"), row.get("mtime")
        eligible = (type(size) is int and 0 < size <= maximum_size and
                    type(mtime) in (int, float) and math.isfinite(mtime) and
                    epoch - mtime >= minimum_age * 3600 and stamp <= current_stamp)
        record = acquisitions.setdefault(name, {"day": day, "eligible": False})
        record["eligible"] |= eligible
    for record in acquisitions.values():
        daily[record["day"]]["acquisitions"] += 1
        daily[record["day"]]["source_eligible"] += int(record["eligible"])
    local_counts = {key: 0 for key in ("inbox", "working", "deferred", "completed", "fitted_science")}
    station_root = data / f"MINGO0{station}"
    for state in ("inbox", "working", "deferred", "completed"):
        directory = station_root / state
        if directory.is_symlink() or not directory.is_dir():
            continue
        for entry in directory.iterdir():
            if entry.is_symlink():
                continue
            name = entry.name.removesuffix(".dat")
            record = acquisitions.get(name)
            if record is None or not (entry.is_dir() or entry.is_file()):
                continue
            bucket = daily[record["day"]]
            bucket[state] = bucket.get(state, 0) + 1
            local_counts[state] += 1
            if state == "completed":
                science = station_root / "lake/PARQUET_LAKE/TASK_4/SCIENCE" / f"fitted_science_{name}.parquet"
                if science.is_file() and not science.is_symlink():
                    bucket["fitted_science"] = bucket.get("fitted_science", 0) + 1
                    local_counts["fitted_science"] += 1
    configured = settings.get("date_range") or {}
    return {"station": station, "snapshot_observed_at": snapshot.get("observed_at_utc"),
            "snapshot_observed_at_unix": snapshot.get("observed_at_unix"),
            "snapshot_file_count": len(files), "recognized_files": recognized_files,
            "acquisitions": len(acquisitions),
            "source_eligible_acquisitions": sum(item["eligible"] for item in acquisitions.values()),
            "local_counts": local_counts,
            "snapshot_source": source, "selection_source": selection_source,
            "selection": {"selection_mode": settings.get("selection_mode"),
                          "date_start": str(configured["start"]) if configured.get("start") else None,
                          "date_end": str(configured["end"]) if configured.get("end") else None,
                          "stations": selected_stations,
                          "lookback_days": lookback,
                          "minimum_backup_age_hours": minimum_age},
            "days": [daily[day] for day in sorted(daily)]}


def inventory(station: int, *, page: int = 1, limit: int = 50, start: str = "", end: str = "",
              search: str = "", state: str = "all", data: Path = DATA) -> dict:
    if (station not in range(1, 5) or not 1 <= page <= 100000 or not 1 <= limit <= 100 or
            len(search) > 80 or state not in ("all", "unseen", "completed", "working", "deferred", "inbox")):
        raise ValueError("Invalid inventory query")
    for date in (start, end):
        if date:
            datetime.strptime(date, "%Y-%m-%d")
    if start and end and start > end:
        raise ValueError("Invalid date range")
    path = data / f".database-inventory/MINGO0{station}.json"
    raw, source = read_regular(path, 128 * 1024 * 1024)
    snapshot = json.loads(raw)
    if snapshot.get("version") != 1 or snapshot.get("complete") is not True or snapshot.get("station") != str(station):
        raise ValueError("Invalid inventory snapshot")
    files = snapshot.get("files")
    if not isinstance(files, list) or len(files) != snapshot.get("file_count"):
        raise ValueError("Incomplete inventory snapshot")
    groups = {}
    for row in files:
        path_text = row.get("path", "")
        relative = PurePosixPath(path_text)
        if not path_text or relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid backup path")
        basename = relative.name
        suffix = next((suffix for suffix in SUFFIXES if basename.endswith(suffix)), None)
        if suffix is None:
            continue
        name = basename[:-len(suffix)]
        stamp = acquisition_time(name, station)
        if stamp is None or start and stamp[:10] < start or end and stamp[:10] > end:
            continue
        if search and search.lower() not in name.lower() and search.lower() not in path_text.lower():
            continue
        candidate = {"acquisition": name, "acquisition_time": stamp, "backup_path": path_text,
                     "variant": suffix, "bytes": row.get("size"), "backup_mtime_unix": row.get("mtime")}
        previous = groups.get(name)
        if previous is None or SUFFIXES.index(suffix) < SUFFIXES.index(previous["variant"]):
            groups[name] = candidate
    states = {}
    root = data / f"MINGO0{station}"
    for folder in ("completed", "working", "deferred", "inbox"):
        directory = root / folder
        if directory.is_symlink() or not directory.is_dir():
            continue
        for entry in directory.iterdir():
            name = entry.name.removesuffix(".dat")
            if name in groups and name not in states:
                states[name] = "aliased path; review" if entry.is_symlink() else folder if entry.is_dir() or entry.is_file() else "unknown path"
    for name, row in groups.items():
        row["local_state"] = states.get(name, "unseen in canonical root")
    values = sorted((row for row in groups.values() if state == "all" or
                     row["local_state"] == ("unseen in canonical root" if state == "unseen" else state)),
                    key=lambda row: (row["acquisition_time"], row["acquisition"]), reverse=True)
    offset = (page - 1) * limit
    selected = values[offset:offset + limit]
    return {"station": station, "snapshot_observed_at": snapshot.get("observed_at_utc"),
            "snapshot_observed_at_unix": snapshot.get("observed_at_unix"),
            "snapshot_file_count": len(files), "snapshot_source": source,
            "matching_acquisitions": len(values), "page": page, "limit": limit,
            "rows": selected}
