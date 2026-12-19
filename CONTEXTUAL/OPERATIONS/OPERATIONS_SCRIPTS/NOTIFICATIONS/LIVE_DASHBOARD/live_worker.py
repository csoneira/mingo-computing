"""Installed, low-priority live dashboard refresh entry point."""
from __future__ import annotations
import argparse
import fcntl
import json
from pathlib import Path
from types import SimpleNamespace
import time

from .refresh import refresh, write_json
from .runtime_sources import load_config, configured_roots, scope_identity
from .station_probe import STATIONS, probe

APP=Path("/home/mingo/.local/share/mingo-dashboard")


def update_connectivity(cache, *, now=time.time, observe=probe):
    """One cached read-only DAQ observation per five minutes, never per browser."""
    path=cache/"connectivity.json"
    with (cache/".connectivity.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        try:
            cached=json.loads(path.read_text()) if path.is_file() and not path.is_symlink() else {}
        except (OSError,ValueError):
            cached={}
        stamp=cached.get("observed_at_unix")
        if isinstance(stamp,(int,float)) and 0<=now()-stamp<300 and len(cached.get("stations",[]))==4:
            return
        rows=[observe(station) for station in STATIONS]
        write_json(path,{"observed_at_unix":now(),"stations":rows})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--initial",action="store_true")
    args=parser.parse_args()
    station_base,configured,provenance=load_config(args.config)
    roots=configured_roots(station_base)
    if not roots:
        raise RuntimeError("No compatible live station roots; keep previous snapshot")
    unavailable=[]; sources={}
    for key in ("simulation_times","registry","mesh"):
        path=configured[key]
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
            expected_stations=range(5),unavailable=unavailable,require_clean=args.initial,quiet=not args.initial,
            runtime_provenance=provenance,runtime_scope=scope_identity(station_base,configured,provenance),**sources))
    except BlockingIOError:
        if args.initial:
            raise
        return 0
    update_connectivity(APP/"cache")
    if args.initial or snapshot["built"] or snapshot["errors"]:
        print(json.dumps(dict(elapsed_seconds=time.monotonic()-start,built=snapshot["built"],
            reused=snapshot["reused"],deferred=snapshot["deferred"],inventory=snapshot["inventory"],
            unavailable=unavailable,errors=snapshot["errors"],
            metadata_rows={k:len(snapshot[k]) for k in ("execution","calibration","simulation","parameters")})),flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
