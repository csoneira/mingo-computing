"""Publish reconstruction stages for empty or wholly inactive acquisitions."""

from pathlib import Path

import numpy as np
import pandas as pd

from .reconstruction_activity import (
    MEASUREMENT_COLUMNS, accepted_channels, materialize_task4_observables,
    validate_activity_transition, validate_component_topology,
)
from .task2_calibration_metadata import (
    POLICY_FIELD, EMPTY_POPULATION, NO_ACCEPTED_CHANNELS as NO_CHANNEL_CALIBRATION,
    calibration_generation_fields,
)
from .step1_shared import (
    acquisition_exposure_intervals,
    atomic_write_parquet,
    capture_event_population,
    validate_event_population,
    require_current_shared_selftrigger,
    require_event_ids,
    save_metadata,
    stamp_reconstruction_artifact,
)

ENVELOPE = "acquisition_envelope"
NO_ACCEPTED_CHANNELS = "valid_no_accepted_channels"
TOPOLOGIES = ("tt_task0_raw", "tt_task1_clean", "tt_task2_cal", "tt_task3_list",
              "tt_task4_fit", "tt_task5_gated")


def acquisition_envelope(basename, population, frame):
    return {
        "version": 1,
        "acquisition": basename,
        "trigger_population": population,
        "recorded_rows": len(frame),
        "coverage_basis": "task0_parsed_acquisition_span",
        "recorded_intervals_utc": frame.attrs.get("acquisition_intervals_utc"),
    }


def _validate_stage_envelope(frame, *, basename, task):
    population = "selftrigger" if basename.startswith("selftrigger_") else "coincidence"
    description = "empty artifact" if frame.empty else "inactive artifact"
    envelope = frame.attrs.get(ENVELOPE)
    if envelope != acquisition_envelope(basename.removeprefix("selftrigger_"), population, frame):
        raise ValueError(f"{basename}: {description} lacks a matching acquisition envelope")
    if not frame.attrs.get("acquisition_intervals_utc") or not acquisition_exposure_intervals(frame):
        raise ValueError(f"{basename}: {description} lacks recorded acquisition bounds")
    stages = frame.attrs.get("reconstruction_provenance", {})
    if any(not stages.get(str(stage), {}).get("generation_id") for stage in range(task)):
        raise ValueError(f"{basename}: incomplete upstream reconstruction provenance")
    require_event_ids(frame, source=basename)
    if "datetime" not in frame or not pd.api.types.is_datetime64_any_dtype(frame["datetime"]):
        raise ValueError(f"{basename}: invalid empty event timestamp schema")
    if "acquisition_type" not in frame or not pd.api.types.is_integer_dtype(frame["acquisition_type"]):
        raise ValueError(f"{basename}: invalid empty acquisition type schema")

    for stage, level, dtype in ((0, "column", "uint64"), (1, "channel", "uint32"),
                                (2, "strip", "uint16"), (3, "plane", "uint8"),
                                (4, "event", "uint8")):
        if stage >= task:
            break
        for column in (f"pre_{level}_activity", f"pos_{level}_activity"):
            if column not in frame or frame[column].dtype != dtype:
                raise ValueError(f"{basename}: missing or invalid {column}")
        if stage and (f"passes_task_{stage}" not in frame or frame[f"passes_task_{stage}"].dtype != dtype):
            raise ValueError(f"{basename}: missing or invalid passes_task_{stage}")

    return population


def _stage_schema(task, population):
    schema = {TOPOLOGIES[task]: "int16"}
    if task < 5:
        level, dtype = (("channel", "uint32"), ("strip", "uint16"),
                        ("plane", "uint8"), ("event", "uint8"))[task - 1]
        schema.update({f"pre_{level}_activity": dtype, f"pos_{level}_activity": dtype,
                       f"passes_task_{task}": dtype})
    if task == 1:
        if population == "coincidence":
            schema.update({f"{column}_task1": "float32" for column in MEASUREMENT_COLUMNS})
        schema["topology_task1_channel"] = "string"
    if task == 2:
        for p in range(1, 5):
            for s in range(1, 5):
                for name in ("qsum", "qdif", "tsum", "tdif"):
                    for suffix in ("cal", "task2"):
                        dtype = "float64" if population == "selftrigger" or name == "qdif" else "float32"
                        schema[f"p{p}_s{s}_{name}_{suffix}"] = dtype
        schema["topology_task2_strip"] = "string"
    if task == 3:
        for p in range(1, 5):
            for name in ("qsum", "qdif", "tsum", "tdif", "xpos", "ypos"):
                schema[f"p{p}_{name}_task3"] = "float64"
            schema[f"p{p}_qsum_fc"] = "float64"
            for s in range(1, 5):
                schema[f"p{p}_s{s}_qsum_fc"] = "float64"
        schema.update(pos_strip_activity_in_accepted_planes="uint16", topology_task3_plane="string",
                      topology_task3_charge="string")
    if task == 4:
        schema["tt_task3_list"] = "int32"
        schema["event_charge"] = "float64"
        for prefix in ("event", "event_det", "event_tim"):
            schema.update({f"{prefix}_{name}": "float64" for name in ("theta", "phi", "x", "y", "s", "t0")})
        schema.update({f"track_fit_{state}": "bool" for state in ("eligible", "attempted", "successful", "accepted")})
    if task == 5:
        schema.update(tt_task4_fit="int64", tt_task5_post="int16", gate_mask="uint64", gate="string")

    return schema


def empty_stage(frame, *, basename, task):
    """Build the typed downstream interface for one validated empty branch."""
    if not frame.empty:
        raise ValueError(f"{basename}: empty-stage publication requires zero recorded rows")
    population = _validate_stage_envelope(frame, basename=basename, task=task)
    schema = _stage_schema(task, population)
    result = pd.concat([frame.drop(columns=list(schema), errors="ignore"),
                        pd.DataFrame({name: pd.Series(dtype=dtype) for name, dtype in schema.items()})], axis=1)
    result.attrs = dict(frame.attrs)
    return result


def publish_empty_stage(frame, destination, *, basename, task, source_path, config, station_root=None):
    if station_root is not None:
        require_current_shared_selftrigger(station_root, basename, frame.attrs)
    result = empty_stage(frame, basename=basename, task=task)
    stamp_reconstruction_artifact(result, frame.attrs, task=task, source_path=source_path, config=config)
    if task == 2:
        result.attrs[POLICY_FIELD] = EMPTY_POPULATION
    return atomic_write_parquet(result, destination, engine="pyarrow", compression="zstd", index=False)


def _published_task2_generation_fields(destination, expected_policy):
    # A zero-column read retrieves persisted Parquet attrs without loading
    # measurement columns. Link the record to the actual published generation.
    attrs = pd.read_parquet(destination, engine="pyarrow", columns=[]).attrs
    fields = calibration_generation_fields(attrs)
    if fields[POLICY_FIELD] != expected_policy:
        raise ValueError("Published Task 2 calibration policy disagrees with execution")
    return fields


def record_empty_stage(path, basename, execution_timestamp, destination, frame, *, task=None):
    intervals = acquisition_exposure_intervals(frame)
    identity = (_published_task2_generation_fields(destination, EMPTY_POPULATION)
                if task == 2 else {})
    save_metadata(
        Path(path),
        {
            "filename_base": basename,
            "execution_timestamp": execution_timestamp,
            **identity,
            "input_rows": 0,
            "output_rows": 0,
            "acquisition_state": "valid_empty_population",
            "output_path": str(destination),
            "data_first_datetime": intervals[0][0].isoformat(),
            "data_last_datetime": intervals[-1][1].isoformat(),
        },
        replace_existing_basename=True,
    )


def no_accepted_channel_input(frame, task):
    """Recognize only the narrow, observation-free case, not sparse calibration."""
    if frame.empty:
        return False
    if task == 2:
        # Legacy inputs without authoritative activity take the ordinary path.
        return ("pos_channel_activity" in frame
                and not np.any(accepted_channels(frame)))
    if task in (3, 4, 5):
        return frame.attrs.get("acquisition_state") == NO_ACCEPTED_CHANNELS
    raise ValueError("No-accepted-channel handling is defined only for Tasks 2–5")


def no_accepted_channel_stage(frame, *, basename, task, gate_transform=None):
    """Preserve recorded rows while skipping estimators with no accepted input.

    Accepted observables use the normal inactive zero placeholders; no fitted
    constants or fit coordinates are manufactured. Task 5 still evaluates the
    configured gates, including the inclusive all-events diagnostic.
    """
    if not no_accepted_channel_input(frame, task):
        raise ValueError(f"{basename}: no-accepted-channel publication is not applicable")
    population = _validate_stage_envelope(frame, basename=basename, task=task)
    expected = capture_event_population(frame, source=basename)
    timestamps = pd.to_datetime(frame["datetime"], utc=True, errors="raise").dt.floor("s")
    covered = pd.Series(False, index=frame.index)
    for start, end in acquisition_exposure_intervals(frame):
        covered |= timestamps.between(start, end)
    if timestamps.isna().any() or not covered.all():
        raise ValueError(f"{basename}: inactive events outside recorded coverage")
    if np.any(accepted_channels(frame)):
        raise ValueError(f"{basename}: inactive state conflicts with accepted channels")
    # Validate upstream transitions, including candidate and pass masks, rather
    # than trusting a state marker or treating numerical zeros as occupancy.
    for previous in range(1, task):
        validate_activity_transition(frame, previous)
        if previous in (2, 3):
            validate_component_topology(frame, previous)
    for level in ("strip", "plane", "event")[:task - 2]:
        if frame[f"pos_{level}_activity"].ne(0).any():
            raise ValueError(f"{basename}: inactive state conflicts with accepted {level} activity")

    source = frame.copy()
    if task == 4:
        source = materialize_task4_observables(source)
    schema = _stage_schema(task, population)
    if task == 4:
        for name in ("xp", "yp", "x_err", "y_err", "s_err", "t0_err",
                     "theta_err", "phi_err"):
            schema[f"event_{name}"] = "float64"
        schema.update(filter_task4_event_pass="bool", filter_task4_final_pass="bool")
    if task == 5:
        # Gate labels and masks must be supplied by the actual configured
        # evaluator. No hard-coded bit numbers, and no fabricated gate results.
        schema.pop("gate_mask")
        schema.pop("gate")
        schema["filter_task5_tt_task5_gated_pass"] = "bool"
        schema["transferred_task5_fit_to_gated"] = "string"

    values = {}
    for name, dtype in schema.items():
        value = 0
        if dtype == "string":
            value = {"topology_task2_strip": "0" * 16,
                     "topology_task3_plane": "0000",
                     "transferred_task5_fit_to_gated": "0_0"}.get(name, pd.NA)
        elif dtype == "bool":
            value = False
        elif task == 4 and name.startswith("event_") and name != "event_charge":
            value = np.nan
        values[name] = pd.Series(value, index=source.index, dtype=dtype)
    result = pd.concat([source.drop(columns=list(schema), errors="ignore"),
                        pd.DataFrame(values, index=source.index)], axis=1)
    result.attrs = dict(frame.attrs)
    if task == 5:
        if gate_transform is None:
            raise ValueError("Task 5 inactive publication requires configured gate evaluation")
        result = gate_transform(result)
        if ("gate_mask" not in result or result["gate_mask"].dtype != np.uint64
                or "gate" not in result or result["gate"].isna().any()):
            raise ValueError("Task 5 inactive publication has invalid gate outputs")
        if result["tt_task5_gated"].ne(0).any() or result["tt_task5_post"].ne(0).any():
            raise ValueError("Task 5 inactive publication cannot accept events")
    validate_event_population(result, expected, source=basename)
    for name in ("datetime", "acquisition_type"):
        if not result[name].reset_index(drop=True).equals(frame[name].reset_index(drop=True)):
            raise ValueError(f"{basename}: inactive publication changed {name}")
    validate_activity_transition(result, task)
    if task in (2, 3):
        validate_component_topology(result, task)
    result.attrs = dict(frame.attrs)
    result.attrs["acquisition_state"] = NO_ACCEPTED_CHANNELS
    result.attrs["task2_calibration_status"] = "not_attempted_no_accepted_channels"
    result.attrs[POLICY_FIELD] = NO_CHANNEL_CALIBRATION
    if task >= 4:
        result.attrs["task4_fit_status"] = "not_attempted_no_accepted_channels"
    return result


def publish_no_accepted_channel_stage(frame, destination, *, basename, task,
                                      source_path, config, station_root=None,
                                      gate_transform=None):
    if station_root is not None:
        require_current_shared_selftrigger(station_root, basename, frame.attrs)
    result = no_accepted_channel_stage(frame, basename=basename, task=task,
                                       gate_transform=gate_transform)
    stamp_reconstruction_artifact(result, result.attrs.copy(), task=task,
                                  source_path=source_path, config=config)
    result.attrs["reconstruction_provenance"][str(task)]["acquisition_state"] = NO_ACCEPTED_CHANNELS
    return atomic_write_parquet(result, destination, engine="pyarrow",
                                compression="zstd", index=False)


def record_no_accepted_channel_stage(path, basename, execution_timestamp, destination, frame, *, task):
    intervals = acquisition_exposure_intervals(frame)
    metadata = {
        "filename_base": basename,
        "execution_timestamp": execution_timestamp,
        "input_rows": len(frame),
        "output_rows": len(frame),
        "retained_event_count": len(frame),
        "active_event_count": 0,
        "inactive_event_count": len(frame),
        "row_retention_percentage": 100.0,
        "active_event_percentage": 0.0,
        "inactive_event_percentage": 100.0,
        "acquisition_state": NO_ACCEPTED_CHANNELS,
        "task2_calibration_status": "not_attempted_no_accepted_channels",
        "output_path": str(destination),
        "data_first_datetime": intervals[0][0].isoformat(),
        "data_last_datetime": intervals[-1][1].isoformat(),
    }
    if task == 2:
        metadata.update(_published_task2_generation_fields(destination, NO_CHANNEL_CALIBRATION))
    if task >= 4:
        metadata["task4_fit_status"] = "not_attempted_no_accepted_channels"
    save_metadata(Path(path), metadata, replace_existing_basename=True)
