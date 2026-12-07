#!/usr/bin/env python3
"""Stage 1 Step 2: derive independent acquisition statistics from the Parquet lake."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import time
from datetime import datetime, timezone

import yaml

_REPO_IMPORT_ROOT = next(p for p in Path(__file__).resolve().parents
                         if p.name == "MINGO_ANALYSIS_SCRIPTS").parents[2]
if str(_REPO_IMPORT_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_IMPORT_ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_derived import (
    analysis_revision, is_current, process_acquisition,
)


def _record_execution(metadata_dir, task, source, timestamp, elapsed, status, error=""):
    """Keep operational records separate from numerical acquisition metadata."""
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import save_metadata
    identity = {"filename_base": source.stem.removeprefix("postprocessed_").removeprefix("fitted_"),
                "execution_timestamp": timestamp}
    for kind, values in (
        ("execution", {"execution_status": status, "error": error,
                       "total_execution_time_minutes": elapsed / 60}),
        ("status", {"completion_fraction": 1.0 if status == "completed" else 0.0,
                    "execution_status": status}),
        ("profiling", {"total_s": elapsed}),
    ):
        save_metadata(metadata_dir / f"task_{task}_metadata_{kind}.csv", {**identity, **values})


def process_lake(lake, output, max_files, revision, plot_settings=None, plot_root=None, *, task, family):
    if plot_settings:
        from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_plots import (
            plot_signature, plots_current, publish_plots,
        )
        if lake.resolve() == plot_root.resolve() or lake.resolve() in plot_root.resolve().parents:
            raise ValueError("Plot outputs must be outside the Parquet lake")
    plot_attempted = plot_failures = 0
    if lake.resolve() == output.resolve() or lake.resolve() in output.resolve().parents:
        raise ValueError("Derived outputs must be outside the Parquet lake")
    if not lake.is_dir():
        print(f"No lake: {lake}")
        return 0
    sources = sorted(lake.glob("fitted_*.parquet"),
                     key=lambda path: path.stat().st_mtime_ns, reverse=True)
    attempted = failures = 0
    for source in sources:
        destination = output / f"{source.stem}.json"
        current = is_current(source, destination, revision)
        if not current:
            if attempted >= max_files:
                if not plot_settings or plot_attempted >= plot_settings["max_files"]:
                    break
                continue
            attempted += 1
            timestamp = datetime.now(timezone.utc).isoformat()
            started = time.perf_counter()
            status, error = "completed", ""
            try:
                result = process_acquisition(source, destination, revision, family=family)
                print(f"{source.name}: {result['rows']} rows; "
                      f"family={family}")
            except (ValueError, OSError, RuntimeError) as exc:
                failures += 1
                status, error = "failed", str(exc)
                print(f"{source}: {exc}", file=sys.stderr)
            finally:
                try:
                    _record_execution(output, task, source, timestamp,
                                      time.perf_counter() - started, status, error)
                except (OSError, ValueError, RuntimeError) as exc:
                    failures += 1
                    print(f"{source}: metadata write failed: {exc}", file=sys.stderr)
            if status != "completed":
                continue
        if plot_settings and plot_attempted < plot_settings["max_files"]:
            try:
                signature = plot_signature(destination, plot_settings)
                plot_dir = plot_root / source.stem
                if not plots_current(plot_dir, signature):
                    plot_attempted += 1
                    count = publish_plots(destination, plot_dir, plot_settings, signature)
                    print(f"{source.name}: {count} plots")
            except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
                plot_failures += 1
                print(f"{source}: plot failure: {exc}", file=sys.stderr)
        if attempted >= max_files and (not plot_settings or plot_attempted >= plot_settings["max_files"]):
            break
    print(f"{lake}: {attempted} attempted, {failures} failed; "
          f"{plot_attempted} plot attempts, {plot_failures} plot failures")
    return failures + plot_failures


def main(task, family):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", nargs="?", type=int, help="Omit to process existing station lakes")
    parser.add_argument("--max-files", type=int, default=32, help="Maximum new/changed acquisitions per station")
    parser.add_argument("--lake", type=Path, help="Explicit isolated lake for validation")
    parser.add_argument("--output-dir", type=Path, help="Required with --lake")
    parser.add_argument("--no-plots", action="store_true", help="Only update numerical results")
    parser.add_argument("--plot-config", type=Path, help="Override the Step 2 plot configuration")
    args = parser.parse_args()
    if args.max_files < 1 or (args.station is not None and not 0 <= args.station <= 99):
        parser.error("Invalid station or max-files")
    if bool(args.lake) != bool(args.output_dir):
        parser.error("--lake and --output-dir must be supplied together")
    plot_settings = None
    if not args.no_plots:
        scripts_root = next(p for p in Path(__file__).resolve().parents
                            if p.name == "MINGO_ANALYSIS_SCRIPTS")
        config_path = args.plot_config or scripts_root / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/config_plots.yaml"
        settings = yaml.safe_load(config_path.read_text()) or {}
        if settings.get("enabled", False):
            from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_plots import FAMILIES
            families = settings.get("families", list(FAMILIES))
            max_plot_files = settings.get("max_files", 2)
            if (not isinstance(families, list) or set(families) - set(FAMILIES)
                    or not isinstance(max_plot_files, int) or max_plot_files < 1):
                parser.error("Invalid Step 2 plot families or max_files")
            plot_settings = {"families": families, "max_files": max_plot_files,
                             "include_by_tt": bool(settings.get("include_by_tt", False))}
    if plot_settings:
        allowed = {"topology", "activation", "fit"} if family == "topology" else {"efficiency"}
        plot_settings["families"] = [name for name in plot_settings["families"] if name in allowed]
    revision = analysis_revision(family)
    if args.lake:
        return int(process_lake(args.lake, args.output_dir, args.max_files, revision,
                                plot_settings, args.output_dir / 'PLOTS', task=task, family=family) != 0)
    stations = get_repo_root() / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
    roots = ([stations / f"MINGO{args.station:02d}"] if args.station is not None
             else sorted(stations.glob("MINGO[0-9][0-9]")))
    failures = 0
    for station in roots:
        lake = station / "STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE"
        output = station / f"STAGE_1/EVENT_DATA/STEP_2/TASK_{task}/METADATA"
        failures += process_lake(lake, output, args.max_files, revision,
                                 plot_settings, output.parent / 'PLOTS', task=task, family=family)
    return int(failures != 0)

