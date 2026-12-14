"""Run committed synthetic station inputs in fresh isolated scratch storage."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import (
    guide_step1, ingest_step1,
)

EXAMPLES = Path(__file__).resolve().parent / "STATION_INPUTS"
SCRIPTS = REPO / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA"
STATIONS = tuple(str(i) for i in range(5))


def run_example(station, work, *, full_step1=False):
    """Copy one fixture, exercise sealed ingress, then run reconstruction."""
    if station not in STATIONS:
        raise ValueError("Invalid example station")
    work = Path(work).resolve()
    if work == REPO or REPO in work.parents or work in REPO.parents:
        raise ValueError("Examples require a fresh external scratch directory")
    work.mkdir(exist_ok=False)
    fixture = EXAMPLES / f"MINGO0{station}"
    source = fixture / f"mi0{station}25001120000.dat"
    sealed = work / "sealed"
    sealed.mkdir()
    copy = Path(shutil.copyfile(source, sealed / source.name))
    root = guide_step1.prepare_root(work / "station", station, True)
    config = ({"simulation_registry": fixture / "simulation_registry.csv"} if station == "0"
              else {"run_config": fixture / "run_config.csv"})
    target = ingest_step1.deliver_sealed_dat(copy, root, station, 1, **config)
    config_args = [arg for key, path in config.items()
                   for arg in ("--" + key.replace("_", "-"), str(path))]
    paths = work / "paths.yaml"
    paths.write_text(json.dumps({"repo_root": str(REPO)}), encoding="utf-8")
    env = {**os.environ, "DATAFLOW_PATHS_CONFIG": str(paths),
           "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    def execute(script, *args):
        subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       check=True, env=env, timeout=120)
    if full_step1:
        execute("guide_step1.py", "--station", station, "--root", root,
                "--max-files", 1, "--minimum-free-bytes", 1, *config_args)
    else:
        raw = work / "task0"
        execute("COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py", station,
                "--input-file", target, "--output-dir", raw, *config_args)
        execute("COIN_TRIGGER/TASK_1/script_1_raw_to_clean.py", station,
                "--input-file", raw / f"raw_{source.stem}.parquet",
                "--output-dir", work / "task1")
    return work


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--station", choices=(*STATIONS, "all"), default="all")
    parser.add_argument("--full-step1", action="store_true",
                        help="Attempt Tasks 0–4; tiny fixtures are not calibration references")
    args = parser.parse_args()
    base = Path(tempfile.mkdtemp(prefix="mingo-station-examples-"))
    print(f"Example scratch directory: {base}", flush=True)
    for station in STATIONS if args.station == "all" else (args.station,):
        run_example(station, base / f"MINGO0{station}", full_step1=args.full_step1)


if __name__ == "__main__":
    main()
