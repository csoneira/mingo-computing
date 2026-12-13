#!/usr/bin/env python3
"""Read-only Task 2 calibration timeline from canonical calibration JSON only."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

_REPO_IMPORT_ROOT = Path(__file__).resolve().parents[5]
if str(_REPO_IMPORT_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_IMPORT_ROOT))

from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.STATUS_GUI.step1_status_timeline_gui import station_roots, metadata_directory
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration import (
    read_record, _parameters, _value, acquisition_identity,
)

FAMILIES = ("qf_pedestal", "qb_pedestal", "tdif_offset_ns", "qfb_coefficients",
            "qtdif_coefficients", "tsum_offset_ns", "slewing_model")


@dataclass(frozen=True)
class CalibrationPoint:
    station: int
    acquisition: str
    time: datetime
    family: str
    element: str
    coefficient: str
    unit: str
    value: float | None
    status: str
    mode: str
    group: str
    definition: str


def load_calibration_points(roots: dict[int, Path]) -> list[CalibrationPoint]:
    """Only calibration_*.json in each explicitly selected metadata directory.

    Use the same parameter interpretation as QAR, but do not call its
    inventory/table functions (which inspect other metadata/publication paths).
    A point represents an acquisition's stored calibration, not an independent fit.
    """
    points = []
    for station, root in sorted(roots.items()):
        metadata = metadata_directory(root)
        for path in sorted(metadata.glob("calibration_*.json")):
            item = read_record(path, str(station))
            raw = path.read_bytes()
            if path.is_symlink() or hashlib.sha256(raw).hexdigest() != item["record_sha256"]:
                raise ValueError(f"Calibration metadata changed during refresh: {path}")
            record = json.loads(raw)
            name = path.stem.removeprefix("calibration_")
            _, stamp = acquisition_identity(name)
            for family, element, coefficient, unit, value, definition in _parameters(record):
                number = _value(value)
                fingerprint = hashlib.sha256(json.dumps(definition, sort_keys=True).encode()).hexdigest()
                points.append(CalibrationPoint(station, name, stamp, family, element,
                    coefficient, unit, number["value"], number["status"], item["mode"],
                    item["calibration_group_id"], fingerprint))
    return sorted(points, key=lambda p: (p.time, p.station, p.family, p.element, p.coefficient))


def select_points(points, *, family, element, coefficient, station="all", hours=0):
    selected = [p for p in points if p.family == family and p.element == element
                and p.coefficient == coefficient and (station == "all" or str(p.station) == station)]
    if hours > 0 and selected:
        start = max(p.time for p in selected) - timedelta(hours=hours)
        selected = [p for p in selected if p.time >= start]
    return selected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--station-root", action="append", required=True, metavar="STATION=PATH")
    parser.add_argument("--refresh-seconds", type=int, default=30)
    parser.add_argument("--lookback-hours", type=float, default=24,
                        help="Window ending at latest selected acquisition; 0 means all.")
    parser.add_argument("--snapshot", action="store_true", help="Print metadata summary without opening a GUI.")
    args = parser.parse_args(argv)
    if args.refresh_seconds <= 0 or not 0 <= args.lookback_hours < float("inf"):
        parser.error("Require positive refresh and finite nonnegative lookback")
    try:
        roots = station_roots(args.station_root)
        points = load_calibration_points(roots)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Metadata error: {exc}\n")
    if args.snapshot:
        print(f"acquisitions={len({(p.station, p.acquisition) for p in points})}")
        for family in FAMILIES:
            values = [p for p in points if p.family == family]
            print(f"{family}: present={sum(p.status == 'present' for p in values)} total={len(values)}")
        return 0

    import tkinter as tk
    from tkinter import ttk
    window = tk.Tk()
    window.title("Task 2 calibration timeline (acquisition time)")
    window.geometry("1250x800")
    bar = ttk.Frame(window, padding=8)
    bar.pack(fill="x")
    family = tk.StringVar(value=FAMILIES[0])
    element = tk.StringVar(value="P1s1")
    coefficient = tk.StringVar(value="")
    station = tk.StringVar(value="all")
    hours = tk.StringVar(value=str(args.lookback_hours))
    auto = tk.BooleanVar(value=True)
    message = tk.StringVar()
    def combo(label, variable, values, width):
        ttk.Label(bar, text=label).pack(side="left")
        widget = ttk.Combobox(bar, textvariable=variable, values=values, width=width, state="readonly")
        widget.pack(side="left", padx=(4, 12))
        return widget
    fbox = combo("Parameter", family, FAMILIES, 21)
    ebox = combo("Strip", element, [f"P{p}s{s}" for p in range(1,5) for s in range(1,5)], 7)
    cbox = combo("Coefficient index", coefficient, [""], 5)
    sbox = combo("Station", station, ["all", *map(str, sorted(roots))], 5)
    ttk.Label(bar, text="Hours (0=all)").pack(side="left")
    ttk.Entry(bar, textvariable=hours, width=7).pack(side="left", padx=4)
    ttk.Checkbutton(bar, text="Auto refresh", variable=auto).pack(side="left", padx=8)
    canvas = tk.Canvas(window, bg="white", highlightthickness=0)
    canvas.pack(fill="both", expand=True, padx=8)
    table_frame = ttk.Frame(window, padding=8)
    table_frame.pack(fill="both")
    columns = ("station", "acquisition", "time", "value", "unit", "status", "mode", "group", "definition")
    table = ttk.Treeview(table_frame, columns=columns, show="headings", height=12)
    for col in columns:
        table.heading(col, text=col)
        table.column(col, width=180 if col in ("acquisition", "time") else 90)
    scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    table.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    ttk.Label(window, textvariable=message, padding=8).pack(fill="x")
    colors = ("#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b")

    def draw(_event=None):
        keys = sorted({p.coefficient for p in points if p.family == family.get() and p.element == element.get()})
        cbox.configure(values=keys or [""])
        if coefficient.get() not in keys:
            coefficient.set(keys[0] if keys else "")
        try:
            lookback = float(hours.get())
            if not 0 <= lookback < float("inf"):
                raise ValueError
        except ValueError:
            message.set("Enter a finite nonnegative lookback in hours.")
            return
        selected = select_points(points, family=family.get(), element=element.get(),
                                 coefficient=coefficient.get(), station=station.get(), hours=lookback)
        canvas.delete("all")
        table.delete(*table.get_children())
        for point in reversed(selected[-250:]):
            table.insert("", "end", values=(point.station, point.acquisition, str(point.time),
                "" if point.value is None else f"{point.value:.8g}", point.unit, point.status,
                point.mode, point.group[:10], point.definition[:10]))
        valid = [p for p in selected if p.status == "present"]
        message.set(f"{len(selected)} stored values; {len(valid)} finite. Acquisition time, not execution time. "
                    "Pooled/reused records are not independent fits. Definitions may differ; no fitted trend.")
        w, h = max(canvas.winfo_width(), 500), max(canvas.winfo_height(), 180)
        if not valid:
            canvas.create_text(w/2, h/2, text="No finite values for this selection.")
            return
        x0, x1, y0, y1 = 90, w-30, 30, h-50
        first, last = min(p.time for p in valid), max(p.time for p in valid)
        low, high = min(p.value for p in valid), max(p.value for p in valid)
        span = max((last-first).total_seconds(), 1)
        if high == low:
            delta = max(abs(low)*0.05, 0.5)
            low, high = low-delta, high+delta
        canvas.create_line(x0, y0, x0, y1, x1, y1)
        for i in range(5):
            f = i/4
            x, y = x0+f*(x1-x0), y1-f*(y1-y0)
            canvas.create_text(x, y1+18, text=(first+(last-first)*f).strftime("%m-%d %H:%M"))
            canvas.create_text(x0-8, y, text=f"{low+f*(high-low):.5g}", anchor="e")
            canvas.create_line(x0, y, x1, y, fill="#e5e5e5")
        for point in valid:
            x = x0+(point.time-first).total_seconds()/span*(x1-x0)
            y = y1-(point.value-low)/(high-low)*(y1-y0)
            color = colors[point.station]
            canvas.create_oval(x-3, y-3, x+3, y+3, outline=color,
                               fill=color if point.mode == "make" else "")
        canvas.create_text(x0, 12, anchor="w", text="   ".join(f"M{n}: {colors[n]}" for n in sorted(roots))
                           + "   Filled: make; open: file")

    def refresh():
        nonlocal points
        try:
            points = load_calibration_points(roots)
        except (OSError, ValueError, RuntimeError) as exc:
            message.set(f"Metadata error (last successful view retained): {exc}")
            return
        draw()

    def tick():
        if auto.get():
            refresh()
        window.after(args.refresh_seconds*1000, tick)

    for box in (fbox, ebox, cbox, sbox):
        box.bind("<<ComboboxSelected>>", draw)
    ttk.Button(bar, text="Refresh", command=refresh).pack(side="left")
    canvas.bind("<Configure>", draw)
    draw()
    window.after(args.refresh_seconds*1000, tick)
    window.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
