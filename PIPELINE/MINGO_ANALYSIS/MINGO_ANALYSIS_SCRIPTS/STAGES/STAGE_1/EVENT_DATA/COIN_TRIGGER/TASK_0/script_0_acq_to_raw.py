#!/usr/bin/env python3
"""Experimental essential Task 0: load, map, infer, filter, save, exit.

Explicit input and fresh scratch output only. No acquisition moves, scheduler,
legacy fallback, or production publication. See ESSENTIAL_STEP1_REWRITE.md.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys

import pandas as pd
import yaml

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0, str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    measurement_filter_mask, validate_measurement_bounds, validate_task0,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS, measurement_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import (
    capture_event_population,validate_event_population,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import acquisition_name,external_output,write_product
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_progress import task_progress
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_raw_parser import build_step1_raw_input_dataframe
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import configured_run_row
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_simulation_config import simulation_geometry
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    activity_columns, activity_patterns, validate_activity_patterns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_raw_mapping import (
    raw_channel_rename_map,
)

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import GENERATED, column_roles

# Explicit ownership and retention roles for this task's published schema.
GENERATED_COLUMNS=GENERATED[0]
COLUMN_ROLES=column_roles(0)

DEFAULT_CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_0/config_task_0.yaml"


def load_config(path):
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or set(config) != {"expected_columns", "measurement_bounds"}:
        raise ValueError("Essential Task 0 requires expected_columns and measurement_bounds")
    if config["expected_columns"] != 71:
        raise ValueError("Physical mapping requires exactly 71 acquisition columns")
    config["measurement_bounds"] = validate_measurement_bounds(config["measurement_bounds"])
    return config


def map_measurements(frame,station,run_config,source):
    """Map physical columns; apply the historical Station 2 wiring correction."""
    frame=frame.rename(columns={**raw_channel_rename_map(),"column_6":"acquisition_type"})
    if station=="2":
        if run_config is None:
            raise ValueError("Station 2 requires --run-config")
        row=configured_run_row(pd.read_csv(run_config,skiprows=1),source.stem,station)
        conf=float(row["conf"])
        if not math.isfinite(conf):
            raise ValueError("Invalid Station 2 wiring configuration")
        if conf<2:
            for endpoint in ("ef","eb"):
                for quantity in ("q","t"):
                    a,b=(f"p4_s{s}_{endpoint}_{quantity}" for s in (3,4))
                    frame.loc[:,[a,b]]=frame.loc[:,[b,a]].to_numpy()
    return frame


def load_data(source,output,config,station,run_config,simulation_registry):
    name=acquisition_name(source,station)
    frame,read,valid=build_step1_raw_input_dataframe(
        source,None,config["expected_columns"])
    if read!=valid:
        print(f"Rejected {read-valid} malformed records out of {read}",file=sys.stderr)
    if frame.empty:
        raise ValueError("No valid recorded events")
    frame=map_measurements(frame,station,run_config,source)
    param_hash=""
    if station=="0":
        _,param_hash=simulation_geometry(simulation_registry,name,dat_path=source)
    frame["param_hash"]=param_hash
    return frame


def save_data(frame,output,source):
    columns=[
        "event_id","datetime","acquisition_type","param_hash",
        *MEASUREMENT_COLUMNS,
        "pre_column_activity","passes_task_0","pos_column_activity",
        *activity_columns(0,include_occupancy=False),
    ]
    trigger=frame["acquisition_type"]
    for prefix,mask in (("raw",trigger.eq(1)),("selftrigger_raw",trigger.eq(2)),
                        ("auxiliary",~trigger.isin([1,2]))):
        write_product(frame.loc[mask,columns],output/f"{prefix}_{source.stem}.parquet",0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", choices=("0", "1", "2", "3", "4"))
    parser.add_argument("--input-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="Fresh scratch directory outside both checkouts")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--run-config", type=Path)
    parser.add_argument("--simulation-registry", type=Path)
    parser.add_argument("--progress-file",type=Path,help="Guide-owned execution metadata CSV")
    args = parser.parse_args()
    progress=task_progress(args.progress_file,args.station,[args.input_file],0)
    source = args.input_file.resolve(strict=True)
    output=external_output(args.output_dir,CHECKOUT)
    if not source.is_file():
        parser.error("Input must be a regular acquisition file")
    config = load_config(args.config)
    output.mkdir(parents=True, exist_ok=False)

    # LOAD AND MAP: recorded values remain unchanged after physical mapping.
    data = load_data(
        source, output, config, args.station, args.run_config, args.simulation_registry,
    )
    population = capture_event_population(data, source=str(source))
    progress(0.25)

    # INFER: initial measurement presence, in physical bit order.
    pre = measurement_activity(data)
    progress(0.5)

    # BASELINE: both raw hierarchies, before any configured filter.
    for name, pattern in activity_patterns(pre, 0,include_occupancy=False).items():
        data[name] = pattern

    # FILTER: one configured range condition per measurement.
    conditions = measurement_filter_mask(data, config["measurement_bounds"])

    # APPLY: authoritative local acceptance.
    pos = pre & conditions
    data["pre_column_activity"] = pre
    data["passes_task_0"] = conditions
    data["pos_column_activity"] = pos
    progress(0.75)

    # SAVE AND EXIT: no plots, studies, file moves or later tasks.
    validate_task0(data, config["measurement_bounds"])
    validate_activity_patterns(data, 0,include_occupancy=False)
    validate_event_population(data, population, source=str(source))
    save_data(data,output,source)
    progress(0.95)
    print(f"Essential Task 0: {len(data)} events saved to {output}")


if __name__ == "__main__":
    main()
