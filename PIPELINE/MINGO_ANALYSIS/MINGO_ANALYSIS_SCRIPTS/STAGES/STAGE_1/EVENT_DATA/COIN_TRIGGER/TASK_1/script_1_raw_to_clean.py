#!/usr/bin/env python3
"""Experimental essential coincidence Task 1; explicit Task 0 input only."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0, str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_channel import (
    LIMITS, RELATIONS, channel_magnitudes, channel_filter_mask, validate_relation_limits,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import capture_event_population,validate_event_population
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import external_output,product_population,product_prefix,read_coincidence,write_product
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_progress import task_progress

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    activity_patterns, validate_activity_patterns,
)

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import GENERATED, column_roles

# Explicit ownership and retention roles for this task's published schema.
GENERATED_COLUMNS=GENERATED[1]
COLUMN_ROLES=column_roles(1)

DEFAULT_CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_1/config_filter_parameters_task_1.csv"


def load_config(path, station):
    """Use only the six active relational thresholds, including station overrides."""
    table = pd.read_csv(path, dtype=str).set_index("parameter", verify_integrity=True)
    station_key = f"station_{station}"
    base = {}
    for key in LIMITS:
        row = table.loc[f"channel_combination_{key}"]
        value = row.get(station_key)
        base[key] = float(row["default"] if pd.isna(value) else value)
    limits = {}
    for relation in RELATIONS:
        limits[relation] = dict(base)
        for key in LIMITS:
            name = f"channel_combination_{relation}_{key}"
            if name in table.index:
                row = table.loc[name]
                value = row.get(station_key)
                limits[relation][key] = float(row["default"] if pd.isna(value) else value)
    validate_relation_limits(limits)
    return {"relation_limits":limits,"station":station}


def load_data(source,station):
    return read_coincidence(source,station,0)


def save_data(data,output,source):
    name=source.stem.removeprefix(product_prefix(0,product_population(source,0))+"_")
    write_product(data,output/f"{product_prefix(1,product_population(source,0))}_{name}.parquet",1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", choices=("0", "1", "2", "3", "4"))
    parser.add_argument("--input-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--progress-file",type=Path,help="Guide-owned execution metadata CSV")
    args = parser.parse_args()
    progress=task_progress(args.progress_file,args.station,[args.input_file],1)
    source = args.input_file.resolve(strict=True)
    output=external_output(args.output_dir,CHECKOUT)
    config = load_config(args.config, args.station)
    output.mkdir(parents=True, exist_ok=False)

    # LOAD: strict input contract, original identity and accepted 64-bit pattern.
    data = load_data(source, args.station)
    population = capture_event_population(data, source=str(source))
    progress(0.25)

    # INFER: charge AND time establish channel presence.
    pre = reconstruction_input_activity(data["pos_column_activity"].to_numpy(), 1)

    # PROJECT: this task PRE, without this or any later local filter.
    for name, pattern in activity_patterns(pre, 1,include_occupancy=False).items():
        data[name] = pattern

    # CALCULATE: channel Q/T are already measured, pair quantities are transient.
    magnitudes, active = channel_magnitudes(data, pre)
    progress(0.5)

    # FILTER: configured self and pair constraints, minimum offender removal.
    conditions = channel_filter_mask(magnitudes, active, config["relation_limits"])

    # APPLY: authoritative channel acceptance.
    pos = pre & conditions
    data["pre_channel_activity"] = pre
    data["passes_task_1"] = conditions
    data["pos_channel_activity"] = pos
    progress(0.75)

    # SAVE AND EXIT: no duplicated accepted Q/T columns or secondary studies.
    validate_activity_patterns(data,1,include_occupancy=False,start_task=1)
    validate_event_population(data, population, source=str(source))
    save_data(data,output,source)
    progress(0.95)
    print(f"Essential Task 1: {len(data)} events saved to {output}")


if __name__ == "__main__":
    main()
