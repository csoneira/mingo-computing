"""Installed, low-priority live dashboard refresh entry point."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from types import SimpleNamespace
import time

from .refresh import refresh

APP=Path("/home/mingo/.local/share/mingo-dashboard")
STATION_BASE=Path("/home/data/mingo/ESSENTIAL_STEP1_V3")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--initial",action="store_true")
    args=parser.parse_args()
    config=json.loads(args.config.read_text(encoding="utf-8"))
    roots=[]
    for station in range(5):
        root=STATION_BASE/f"MINGO0{station}"
        marker=root/f".essential-step1-v3-station-{station}"
        if marker.is_file() and not marker.is_symlink() and not root.is_symlink():
            roots.append(f"{station}={root}")
    if not roots:
        raise RuntimeError("No compatible live station roots; keep previous snapshot")
    unavailable=[]; sources={}
    for key in ("simulation_times","registry","mesh"):
        raw=config.get(key)
        path=Path(raw) if raw else None
        if path is not None and path.is_file():
            sources[key]=str(path.resolve(strict=True))
        else:
            sources[key]=None
            unavailable.append(key)
    start=time.monotonic()
    try:
        snapshot=refresh(SimpleNamespace(station_root=roots,cache=APP/"cache",
            bins=100,limit=5,max_new=35,calibration_limit=100,parameter_limit=2000,
            sim_days=7,backfill=True,minimum_free_bytes=5368709120,
            expected_stations=range(5),unavailable=unavailable,require_clean=args.initial,quiet=not args.initial,**sources))
    except BlockingIOError:
        if args.initial:
            raise
        return 0
    if args.initial or snapshot["built"] or snapshot["errors"]:
        print(json.dumps(dict(elapsed_seconds=time.monotonic()-start,built=snapshot["built"],
            reused=snapshot["reused"],deferred=snapshot["deferred"],inventory=snapshot["inventory"],
            unavailable=unavailable,errors=snapshot["errors"],
            metadata_rows={k:len(snapshot[k]) for k in ("execution","calibration","simulation","parameters")})),flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
