#!/usr/bin/env python3
"""Bounded Step 2 chain. Only Task 4 publishes the fitted lake."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
SCRIPTS = next(p for p in HERE.parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
ROOT = SCRIPTS.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import (
    get_repo_root, get_master_config_root,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_derived import source_signature


def gate_revision(config_root):
    """Fingerprint local configuration and code used by the default gate job."""
    event = Path(config_root) / "STAGE_1/EVENT_DATA"
    paths = [p for p in (event / "STEP_2/TASK_5").rglob("*") if p.is_file()]
    # Task 5 references Task 4 parameters, which in turn reference Tasks 2/3.
    for task in range(5):
        paths += [p for p in (event / f"STEP_1/TASK_{task}").glob("*") if p.is_file()]
    paths += [p for p in (event / "STEP_1").glob("*") if p.is_file()]
    paths += [p for p in (HERE / "TASK_5").glob("*.py")]
    paths += [p for p in (SCRIPTS / "SUPPORT/SHARED_CODE").glob("*.py")]
    digest = hashlib.sha256()
    for path in sorted(set(paths)):
        digest.update(str(path).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def generation(path, task):
    attrs = pd.read_parquet(path, columns=[]).attrs
    return attrs.get("reconstruction_provenance", {}).get(str(task), {}).get("generation_id")


def current_gate(source, output, manifest, revision):
    if not output.is_file() or not manifest.is_file():
        return False
    try:
        record = json.loads(manifest.read_text())
        return record == {"source_signature": source_signature(source),
                          "output_signature": source_signature(output),
                          "gate_revision": revision}
    except (OSError, ValueError):
        return False


def write_manifest(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        json.dump(record, handle)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def process_gates(station_root, station, max_files, config_root):
    fitted = station_root / "STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE"
    gated = station_root / "STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
    metadata = station_root / "STAGE_1/EVENT_DATA/STEP_2/TASK_5/METADATA"
    revision = gate_revision(config_root)
    attempted = failures = 0
    for source in sorted(fitted.glob("fitted_*.parquet"), key=lambda p: p.stat().st_mtime_ns):
        basename = source.stem.removeprefix("fitted_")
        output = gated / f"postprocessed_{basename}.parquet"
        manifest = metadata / "GENERATIONS" / f"{basename}.json"
        if current_gate(source, output, manifest, revision):
            continue
        if attempted >= max_files:
            break
        attempted += 1
        try:
            signature = source_signature(source)
            source_generation = generation(source, 4)
            if not source_generation or generation(source, 5):
                raise ValueError("Expected a Task 4 generation without Task 5 provenance")
            prior = source_signature(output) if output.exists() else None
            completed = subprocess.run([sys.executable, "-u", str(HERE / "TASK_5/script_5_fit_to_gated.py"),
                                        str(station), "--input-file", str(source)], check=False)
            if (completed.returncode != 0 or not output.is_file()
                    or source_signature(output) == prior
                    or generation(output, 4) != source_generation
                    or not generation(output, 5)
                    or source_signature(source) != signature
                    or gate_revision(config_root) != revision):
                raise RuntimeError("Gate job did not publish a new matching generation")
            write_manifest(manifest, {"source_signature": signature,
                                      "output_signature": source_signature(output),
                                      "gate_revision": revision})
        except (OSError, ValueError, RuntimeError) as exc:
            failures += 1
            print(f"{source}: {exc}", file=sys.stderr)
    print(f"Station {station}: {attempted} gate attempts, {failures} failures")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", nargs="?", type=int)
    parser.add_argument("--max-files", type=int, default=2)
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()
    if args.max_files < 1:
        parser.error("--max-files must be positive")
    config_root = get_master_config_root()
    config = yaml.safe_load((config_root / "STAGE_1/EVENT_DATA/STEP_2/config_step_2.yaml").read_text())
    stations = [args.station] if args.station is not None else config["stations"]
    if any(type(station) is not int or not 0 <= station <= 4 for station in stations):
        parser.error("Invalid station number")
    if not config.get("enabled", False):
        print("Step 2 disabled in config_step_2.yaml")
        return 0
    roots = get_repo_root() / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
    failures = 0
    for station in stations:
        root = roots / f"MINGO{station:02d}"
        if not root.is_dir():
            continue
        failures += process_gates(root, station, args.max_files, config_root)
        # Characterization uses the fitted generation, not successful gating.
        # A gate failure must not invalidate ungated detector efficiency.
        for script in ("TASK_6/script_6_topology.py", "TASK_7/script_7_efficiency.py"):
            command = [sys.executable, "-u", str(HERE / script), str(station),
                       "--max-files", str(args.max_files)]
            if args.no_plots:
                command.append("--no-plots")
            failures += int(subprocess.run(command, check=False).returncode != 0)
    return int(failures != 0)


if __name__ == "__main__":
    sys.exit(main())
