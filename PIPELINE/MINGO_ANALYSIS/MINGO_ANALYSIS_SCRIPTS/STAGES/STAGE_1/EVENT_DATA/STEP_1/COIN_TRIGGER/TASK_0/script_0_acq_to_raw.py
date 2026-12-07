#!/usr/bin/env python3
"""Experimental essential Task 0: load, map, infer, filter, save, exit.

Explicit input and fresh scratch output only. No acquisition moves, scheduler,
legacy fallback, or production publication. See ESSENTIAL_STEP1_REWRITE.md.
"""
from __future__ import annotations

import argparse
import json
import hashlib
import math
from pathlib import Path
import sys
from uuid import uuid4

import pandas as pd
import yaml

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0, str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    CONTRACT, measurement_filter_mask, validate_measurement_bounds, validate_task0,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS, measurement_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    ACQUISITION_EXPOSURE_COLUMNS, atomic_write_parquet, build_step1_raw_input_dataframe,
    capture_event_population, reconstruction_input_metadata, stamp_acquisition_exposure,
    stamp_reconstruction_artifact, validate_event_population,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
    ENVELOPE, acquisition_envelope,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.input_file_config import (
    select_input_file_configuration,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.simulated_data_utils import (
    resolve_simulated_z_positions,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    RAW_ACTIVATION_COLUMNS, RAW_ACTIVATION_SCHEMA, raw_activation_patterns,
    validate_raw_activation, raw_activation_summary, local_filter_impact,
)
from analysis_functions import raw_channel_rename_map, station_matches_file

DEFAULT_CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_0/config_task_0_essential.yaml"


def load_config(path):
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or set(config) != {"expected_columns", "measurement_bounds"}:
        raise ValueError("Essential Task 0 requires expected_columns and measurement_bounds")
    if config["expected_columns"] != 71:
        raise ValueError("Physical mapping requires exactly 71 acquisition columns")
    config["measurement_bounds"] = validate_measurement_bounds(config["measurement_bounds"])
    return config


def _task0_configuration_time_bounds(frame, coincidence_mask):
    """Select time interval independently of event ordering."""
    times = pd.to_datetime(frame.loc[coincidence_mask, "datetime"], errors="coerce").dropna()
    if times.empty:
        times = pd.to_datetime(frame["datetime"], errors="coerce").dropna()
    return None if times.empty else (times.min(), times.max())


def map_measurements(frame, station, run_config):
    """Map physical columns; preserve the historical station-2 wiring correction."""
    frame = frame.rename(columns={**raw_channel_rename_map(), "column_6": "acquisition_type"})
    mapping = {"station": station, "run_configuration": None, "plane4_swap_3_4": False}
    if station == "2":
        if run_config is None:
            raise ValueError("Station 2 requires --run-config for the physical wiring mapping")
        bounds = _task0_configuration_time_bounds(frame, frame["acquisition_type"].eq(1))
        if bounds is None:
            raise ValueError("Station 2 lacks valid timestamps for wiring selection")
        selected = select_input_file_configuration(
            pd.read_csv(run_config, skiprows=1), start_time=bounds[0], end_time=bounds[1],
        ).selected_conf
        if selected is None or pd.isna(selected.get("conf")):
            raise ValueError("Station 2 has no usable wiring configuration")
        conf = float(selected["conf"])
        if not math.isfinite(conf):
            raise ValueError("Station 2 wiring configuration must be finite")
        mapping["run_configuration"] = conf
        mapping["run_config_sha256"] = hashlib.sha256(run_config.read_bytes()).hexdigest()
        if conf < 2:
            for endpoint in ("ef", "eb"):
                for quantity in ("q", "t"):
                    a, b = (f"p4_s{s}_{endpoint}_{quantity}" for s in (3, 4))
                    frame.loc[:, [a, b]] = frame.loc[:, [b, a]].to_numpy()
            mapping["plane4_swap_3_4"] = True
    return frame, mapping


def load_data(source, output, config, station, run_config, simulation_registry):
    if not station_matches_file(source.name, station):
        raise ValueError(f"{source.name} does not match station {station}")
    frame, read, valid = build_step1_raw_input_dataframe(
        source, output / "rejected_lines.txt", config["expected_columns"],
    )
    if frame.empty:
        raise ValueError("No valid events; independent exposure would be required for empty acquisition")
    frame = stamp_acquisition_exposure(frame, basis="task0_parsed_acquisition_span")
    frame, mapping = map_measurements(frame, station, run_config)
    if station == "0" and simulation_registry is None:
        raise ValueError("Station 0 requires --simulation-registry for reproducible provenance")
    _, param_hash = resolve_simulated_z_positions(
        source.stem, source.parent, sim_params_path=simulation_registry, dat_path=source,
    )
    if station == "0" and not param_hash:
        raise ValueError("Simulated acquisition lacks traceable parameter hash")
    frame["param_hash"] = param_hash or ""
    if station == "0":
        mapping["simulation_registry_sha256"] = hashlib.sha256(simulation_registry.read_bytes()).hexdigest()
    return frame, mapping, {"read_lines": read, "valid_lines": valid}


def save_data(frame, output, source, config, mapping, parse_counts):
    inherited = reconstruction_input_metadata(frame)
    inherited["essential_reconstruction_contract"] = CONTRACT
    inherited["task0_mapping"] = mapping
    inherited["task0_measurement_bounds"] = config["measurement_bounds"]
    inherited["task0_measurement_columns"] = list(MEASUREMENT_COLUMNS)
    inherited["raw_activation_schema"] = RAW_ACTIVATION_SCHEMA
    generation = uuid4().hex
    columns = [
        "event_id", "datetime", "acquisition_type", "param_hash",
        *ACQUISITION_EXPOSURE_COLUMNS, *MEASUREMENT_COLUMNS,
        "pre_column_activity", "passes_task_0", "pos_column_activity",
        *RAW_ACTIVATION_COLUMNS,
    ]
    trigger = frame["acquisition_type"]
    partitions = (
        ("coincidence", "raw", trigger.eq(1)),
        ("selftrigger", "selftrigger_raw", trigger.eq(2)),
        ("auxiliary", "auxiliary", ~trigger.isin([1, 2])),
    )
    counts, raw_summaries, filter_impacts = {}, {}, {}
    for population, prefix, mask in partitions:
        product = frame.loc[mask, columns].copy()
        product.attrs.update(inherited)
        product.attrs[ENVELOPE] = acquisition_envelope(source.stem, population, product)
        product = stamp_reconstruction_artifact(
            product, inherited, task=0, source_path=__file__, config=config, generation_id=generation,
        )
        atomic_write_parquet(product, output / f"{prefix}_{source.stem}.parquet",
                             engine="pyarrow", compression="zstd", index=False)
        counts[population] = len(product)
        raw_summaries[population] = raw_activation_summary(product)
        filter_impacts[population] = local_filter_impact(
            product["pre_column_activity"].to_numpy(), product["pos_column_activity"].to_numpy(), 64,
        )
    if sum(counts.values()) != len(frame):
        raise RuntimeError("Acquisition partition changed event population")
    # Written last: only directories with this marker are complete experimental products.
    (output / "complete.json").write_text(json.dumps({
        "contract": CONTRACT, "generation_id": generation, "input": str(source),
        "mapping": mapping, "config": config, "parse": parse_counts, "rows": counts,
        "raw_activation_schema": RAW_ACTIVATION_SCHEMA,
        "raw_activation": raw_summaries, "local_filter_impact": filter_impacts,
    }, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", choices=("0", "1", "2", "3", "4"))
    parser.add_argument("--input-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="Fresh scratch directory outside both checkouts")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--run-config", type=Path)
    parser.add_argument("--simulation-registry", type=Path)
    args = parser.parse_args()
    source = args.input_file.resolve(strict=True)
    output = args.output_dir.resolve()
    # The shared provenance helper must report the checkout actually executing.
    if get_repo_root().resolve() != CHECKOUT.resolve():
        parser.error("Path configuration must identify this isolated checkout, not another repository")
    if output == CHECKOUT.resolve() or CHECKOUT.resolve() in output.parents:
        parser.error("Experimental output must be outside the repository")
    if not source.is_file():
        parser.error("Input must be a regular acquisition file")
    config = load_config(args.config)
    output.mkdir(parents=True, exist_ok=False)

    # LOAD AND MAP: recorded values remain unchanged after physical mapping.
    data, mapping, parse_counts = load_data(
        source, output, config, args.station, args.run_config, args.simulation_registry,
    )
    population = capture_event_population(data, source=str(source))

    # INFER: initial measurement presence, in physical bit order.
    pre = measurement_activity(data)

    # BASELINE: both raw hierarchies, before any configured filter.
    for name, pattern in raw_activation_patterns(pre).items():
        data[name] = pattern

    # FILTER: one configured range condition per measurement.
    conditions = measurement_filter_mask(data, config["measurement_bounds"])

    # APPLY: authoritative local acceptance.
    pos = pre & conditions
    data["pre_column_activity"] = pre
    data["passes_task_0"] = conditions
    data["pos_column_activity"] = pos

    # SAVE AND EXIT: no plots, studies, file moves or later tasks.
    validate_task0(data, config["measurement_bounds"])
    validate_raw_activation(data)
    validate_event_population(data, population, source=str(source))
    save_data(data, output, source, config, mapping, parse_counts)
    print(f"Essential Task 0: {len(data)} events saved to {output}")


if __name__ == "__main__":
    main()
