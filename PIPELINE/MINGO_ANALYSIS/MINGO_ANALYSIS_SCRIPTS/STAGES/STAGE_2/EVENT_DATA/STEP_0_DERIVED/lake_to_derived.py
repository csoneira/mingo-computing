#!/usr/bin/env python3
"""Stage 2 Step 0: derive independent acquisition statistics from the Parquet lake."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

_REPO_IMPORT_ROOT = next(p for p in Path(__file__).resolve().parents
                         if p.name == "MINGO_ANALYSIS_SCRIPTS").parents[2]
if str(_REPO_IMPORT_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_IMPORT_ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_derived import (
    analysis_revision, is_current, process_acquisition,
)


def process_lake(lake, output, max_files, revision):
    if lake.resolve() == output.resolve() or lake.resolve() in output.resolve().parents:
        raise ValueError("Derived outputs must be outside the Parquet lake")
    if not lake.is_dir():
        print(f"No lake: {lake}")
        return 0
    sources = sorted(lake.glob("postprocessed_*.parquet"),
                     key=lambda path: path.stat().st_mtime_ns, reverse=True)
    attempted = failures = 0
    for source in sources:
        destination = output / f"{source.stem}.json"
        if is_current(source, destination, revision):
            continue
        if attempted >= max_files:
            break
        attempted += 1
        try:
            result = process_acquisition(source, destination, revision)
            print(f"{source.name}: {result['rows']} rows; "
                  f"efficiency={result['efficiency_status']}")
        except (ValueError, OSError, RuntimeError) as exc:
            failures += 1
            print(f"{source}: {exc}", file=sys.stderr)
    print(f"{lake}: {attempted} attempted, {failures} failed")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", nargs="?", type=int, help="Omit to process existing station lakes")
    parser.add_argument("--max-files", type=int, default=32, help="Maximum new/changed acquisitions per station")
    parser.add_argument("--lake", type=Path, help="Explicit isolated lake for validation")
    parser.add_argument("--output-dir", type=Path, help="Required with --lake")
    args = parser.parse_args()
    if args.max_files < 1 or (args.station is not None and not 0 <= args.station <= 99):
        parser.error("Invalid station or max-files")
    if bool(args.lake) != bool(args.output_dir):
        parser.error("--lake and --output-dir must be supplied together")
    revision = analysis_revision()
    if args.lake:
        return int(process_lake(args.lake, args.output_dir, args.max_files, revision) != 0)
    stations = get_repo_root() / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
    roots = ([stations / f"MINGO{args.station:02d}"] if args.station is not None
             else sorted(stations.glob("MINGO[0-9][0-9]")))
    failures = 0
    for station in roots:
        lake = station / "STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
        output = station / "STAGE_2/EVENT_DATA/STEP_0_DERIVED/ACQUISITIONS"
        failures += process_lake(lake, output, args.max_files, revision)
    return int(failures != 0)


if __name__ == "__main__":
    sys.exit(main())
