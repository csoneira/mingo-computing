#!/usr/bin/env python3
"""Experimental essential coincidence Task 1; explicit Task 0 input only."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from uuid import uuid4

import numpy as np
import pandas as pd

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0, str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    CONTRACT, reconstruction_input_activity, validate_task0,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_channel import (
    LIMITS, RELATIONS, channel_magnitudes, channel_filter_mask, validate_relation_limits,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
    ENVELOPE, acquisition_envelope,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_artifact_identity import (
    sha256_file, checked_input_sha256,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    atomic_write_parquet, capture_event_population, reconstruction_input_metadata,
    stamp_reconstruction_artifact, validate_event_population,
)

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    ACTIVITY_SCHEMA, activity_patterns, validate_activity_patterns,
)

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
    return {"relation_limits": limits, "station": station,
            "source_csv_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def load_data(source, station):
    """Read only a complete, matching essential Task 0 coincidence partition."""
    if not source.name.startswith("raw_") or source.suffix != ".parquet":
        raise ValueError("Task 1 requires raw_<acquisition>.parquet coincidence input")
    basename = source.stem.removeprefix("raw_")
    manifest = json.loads((source.parent / "complete.json").read_text(encoding="utf-8"))
    data = pd.read_parquet(source)
    attrs = data.attrs
    if manifest.get("contract") != CONTRACT or attrs.get("essential_reconstruction_contract") != CONTRACT:
        raise ValueError("Input is not an essential Task 0 product")
    if manifest.get("generation_id") != attrs.get("reconstruction_provenance", {}).get("0", {}).get("generation_id"):
        raise ValueError("Task 0 manifest generation mismatch")
    if not manifest.get("generation_id") or manifest.get("rows", {}).get("coincidence") != len(data):
        raise ValueError("Task 0 manifest missing generation or incorrect coincidence row count")
    if Path(manifest["input"]).stem != basename or attrs.get("task0_mapping", {}).get("station") != station:
        raise ValueError("Task 0 acquisition or station mismatch")
    if attrs.get(ENVELOPE) != acquisition_envelope(basename, "coincidence", data):
        raise ValueError("Task 0 acquisition envelope mismatch")
    if not attrs.get("acquisition_intervals_utc") or not data["acquisition_type"].eq(1).all():
        raise ValueError("Input lacks exposure or includes noncoincidence events")
    bounds = attrs["task0_measurement_bounds"]
    if bounds != manifest["config"]["measurement_bounds"]:
        raise ValueError("Task 0 measurement configuration mismatch")
    validate_task0(data, bounds)
    if (attrs.get("activity_schema") != ACTIVITY_SCHEMA
            or manifest.get("activity_schema") != ACTIVITY_SCHEMA):
        raise ValueError("Input lacks the required activity projection schema")
    validate_activity_patterns(data, 0)
    return data


def save_data(data, output, source, config, *, input_sha256):
    generation = uuid4().hex
    inherited = reconstruction_input_metadata(data)
    inherited["essential_task1_relation_limits"] = config["relation_limits"]
    data = stamp_reconstruction_artifact(data, inherited, task=1, source_path=__file__,
                                         config=config, generation_id=generation)
    target = output / f"cleaned_{source.stem.removeprefix('raw_')}.parquet"
    atomic_write_parquet(data, target, engine="pyarrow", compression="zstd", index=False)
    (output / "complete.json").write_text(json.dumps({
        "contract": CONTRACT, "task": 1, "generation_id": generation,
        "input": str(source), "input_sha256": checked_input_sha256(source, input_sha256), "upstream_generation_id": data.attrs["reconstruction_provenance"]["0"]["generation_id"],
        "config": config, "rows": {"coincidence": len(data)}, "output": target.name,
        "activity_schema": ACTIVITY_SCHEMA,
    }, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", choices=("0", "1", "2", "3", "4"))
    parser.add_argument("--input-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    source = args.input_file.resolve(strict=True)
    input_sha256 = sha256_file(source)
    output = args.output_dir.resolve()
    if get_repo_root().resolve() != CHECKOUT.resolve():
        parser.error("Path configuration must identify this isolated checkout")
    if output == CHECKOUT.resolve() or CHECKOUT.resolve() in output.parents:
        parser.error("Experimental output must be outside repository")
    config = load_config(args.config, args.station)
    output.mkdir(parents=True, exist_ok=False)

    # LOAD: strict input contract, original identity and accepted 64-bit pattern.
    data = load_data(source, args.station)
    population = capture_event_population(data, source=str(source))

    # INFER: charge AND time establish channel presence.
    pre = reconstruction_input_activity(data["pos_column_activity"].to_numpy(), 1)

    # PROJECT: this task PRE, without this or any later local filter.
    for name, pattern in activity_patterns(pre, 1).items():
        data[name] = pattern

    # CALCULATE: channel Q/T are already measured, pair quantities are transient.
    magnitudes, active = channel_magnitudes(data, pre)

    # FILTER: configured self and pair constraints, minimum offender removal.
    conditions = channel_filter_mask(magnitudes, active, config["relation_limits"])

    # APPLY: authoritative channel acceptance.
    pos = pre & conditions
    data["pre_channel_activity"] = pre
    data["passes_task_1"] = conditions
    data["pos_channel_activity"] = pos

    # SAVE AND EXIT: no duplicated accepted Q/T columns or secondary studies.
    validate_activity_patterns(data, 1)
    validate_event_population(data, population, source=str(source))
    save_data(data, output, source, config, input_sha256=input_sha256)
    print(f"Essential Task 1: {len(data)} events saved to {output}")


if __name__ == "__main__":
    main()
