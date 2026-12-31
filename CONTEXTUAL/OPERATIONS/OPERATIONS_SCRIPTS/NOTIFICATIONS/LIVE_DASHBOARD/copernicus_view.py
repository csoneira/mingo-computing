"""Bounded, read-only views of locally staged Copernicus hourly CSV results."""
from __future__ import annotations

import csv
from datetime import datetime
import io
import math
from pathlib import Path

if __package__:
    from .control_view import PRINCIPAL, read_regular
else:
    from control_view import PRINCIPAL, read_regular

LOCATIONS = {
    1: {"name": "Madrid", "latitude": 40.4168, "longitude": -3.7038},
    2: {"name": "Warsaw", "latitude": 52.2297, "longitude": 21.0122},
    3: {"name": "Puebla", "latitude": 19.0413, "longitude": -98.2062},
    4: {"name": "Monterrey", "latitude": 25.6866, "longitude": -100.3161},
}
FIELDS = ("temp_ground", "temp_100mbar", "height_100mbar")


def _date(value: str) -> str:
    if not value:
        return ""
    return datetime.strptime(value, "%Y-%m-%d").date().isoformat()


def result(station: int, *, start: str = "", end: str = "", principal: Path = PRINCIPAL) -> dict:
    if station not in LOCATIONS:
        raise ValueError("Invalid Copernicus station")
    start, end = _date(start), _date(end)
    if start and end and start > end:
        raise ValueError("Invalid Copernicus date range")
    path = (principal / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS" /
            f"MINGO0{station}/STAGE_1/COPERNICUS/big_copernicus_data.csv")
    if not path.exists():
        return {"station": station, "location": LOCATIONS[station], "status": "missing", "points": [], "days": []}
    raw, source = read_regular(path, 8 * 1024 * 1024)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if not {"Time", *FIELDS} <= set(reader.fieldnames or ()):
        raise ValueError("Invalid Copernicus CSV schema")
    observations = {}
    invalid = 0
    for row in reader:
        try:
            stamp = datetime.fromisoformat(row["Time"].strip())
            if stamp.tzinfo is not None:
                raise ValueError
            values = [float(row[field]) for field in FIELDS]
            if not all(math.isfinite(value) for value in values):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            invalid += 1
            continue
        observations[stamp] = values
    ordered = sorted(observations.items())
    days = {}
    for stamp, _ in ordered:
        day = stamp.date().isoformat()
        days[day] = days.get(day, 0) + 1
    selected = [(stamp, values) for stamp, values in ordered if
                (not start or stamp.date().isoformat() >= start) and
                (not end or stamp.date().isoformat() <= end)]
    step = max(1, math.ceil(len(selected) / 4000))
    sampled = selected[::step]
    return {"station": station, "location": LOCATIONS[station], "status": "available",
            "source": source, "rows": len(ordered), "invalid_rows": invalid,
            "first_time": ordered[0][0].isoformat() if ordered else None,
            "last_time": ordered[-1][0].isoformat() if ordered else None,
            "complete_days": sum(count == 24 for count in days.values()),
            "days": [{"day": day, "hours": count} for day, count in sorted(days.items())],
            "selected_rows": len(selected), "sample_step": step,
            "points": [{"time": stamp.isoformat(), **dict(zip(FIELDS, values))}
                       for stamp, values in sampled]}
