"""Publication, identity and recorded exposure for reconstruction artifacts.

The essential reconstruction needs these operations, not the legacy metadata
CSV, scheduling or plotting helpers. Historical names are re-exported by
step1_shared and empty_acquisition for existing consumers.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

from .path_config import get_repo_root


ENVELOPE = "acquisition_envelope"


def atomic_write_parquet(frame, destination, **kwargs):
    """Write a parquet beside its destination, then atomically replace it."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        prefix=f".{destination.stem}.", suffix=destination.suffix or ".parquet",
        dir=destination.parent, delete=False,
    )
    temporary = Path(handle.name)
    handle.close()
    try:
        frame.to_parquet(temporary, **kwargs)
        os.replace(temporary, destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return destination


def require_event_ids(frame: pd.DataFrame, *, source: str | Path) -> pd.Series:
    """Validate acquisition-local identity; never invent IDs from filtered row order."""
    guidance = "Reprocess from the acquisition artifact that preserves original event IDs."
    if "event_id" not in frame.columns:
        raise ValueError(f"{source}: missing event_id. {guidance}")
    ids = frame["event_id"]
    if (
        not isinstance(ids, pd.Series)
        or not pd.api.types.is_integer_dtype(ids.dtype)
        or ids.isna().any()
        or (ids < 0).any()
        or (ids > np.iinfo(np.int64).max).any()
    ):
        raise ValueError(f"{source}: event_id must contain nonnegative int64-compatible integers. {guidance}")
    if ids.duplicated().any():
        raise ValueError(f"{source}: duplicate event_id within acquisition. {guidance}")
    return ids


def capture_event_population(frame, *, source):
    """Snapshot acquisition-local identity and all already-defined activity masks."""
    ids = require_event_ids(frame, source=source).to_numpy(copy=True)
    masks = {
        name: frame[name].to_numpy(copy=True)
        for name in frame.columns
        if name.startswith(("pre_", "pos_")) and "activity" in name
    }
    return ids, masks


def validate_event_population(frame, expected, *, source):
    """Fail closed before publication if rows or upstream masks were changed."""
    actual = require_event_ids(frame, source=source).to_numpy()
    ids, masks = expected
    if not np.array_equal(actual, ids):
        raise ValueError(f"{source}: event population changed (input={len(ids)}, output={len(actual)}); refusing publication")
    for name, values in masks.items():
        if (name not in frame or frame[name].dtype != values.dtype
                or not np.array_equal(frame[name].to_numpy(), values)):
            raise ValueError(f"{source}: upstream activity changed or lost: {name}")


ACQUISITION_EXPOSURE_COLUMNS = (
    "acquisition_start_utc",
    "acquisition_end_utc",
    "acquisition_exposure_basis",
)


def stamp_acquisition_exposure(frame: pd.DataFrame, *, basis: str) -> pd.DataFrame:
    """Preserve available DAQ bounds before event selection, including legacy inputs."""
    start_col, end_col, basis_col = ACQUISITION_EXPOSURE_COLUMNS
    seen = [column in frame for column in (start_col, end_col)]
    if not any(seen):
        times = pd.to_datetime(frame["datetime"], errors="coerce", utc=True)
        return frame.assign(**{start_col: times.min(), end_col: times.max(), basis_col: basis})
    if not all(seen):
        raise ValueError("Acquisition exposure has only one interval endpoint.")
    return frame


def acquisition_exposure_intervals(frame: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Return disjoint inclusive recorded-second intervals without bridging acquisition gaps."""
    stored = frame.attrs.get("acquisition_intervals_utc")
    if stored is not None:
        pairs = pd.DataFrame(stored, columns=["start", "end"])
        starts = pd.to_datetime(pairs["start"], errors="coerce", utc=True)
        ends = pd.to_datetime(pairs["end"], errors="coerce", utc=True)
    else:
        start_col, end_col, _ = ACQUISITION_EXPOSURE_COLUMNS
        if not all(column in frame for column in (start_col, end_col)):
            return []
        pairs = frame[[start_col, end_col]].drop_duplicates()
        starts = pd.to_datetime(pairs[start_col], errors="coerce", utc=True)
        ends = pd.to_datetime(pairs[end_col], errors="coerce", utc=True)
    if starts.isna().any() or ends.isna().any() or (ends < starts).any():
        raise ValueError("Invalid acquisition exposure interval.")
    starts = starts.dt.floor("s")
    ends = ends.dt.floor("s")
    intervals = []
    for start, end in sorted(zip(starts, ends)):
        if intervals and (start - intervals[-1][1]).total_seconds() <= 1:
            intervals[-1] = (intervals[-1][0], max(end, intervals[-1][1]))
        else:
            intervals.append((start, end))
    return intervals


def reconstruction_input_metadata(frame):
    """Retain exposure and per-stage provenance even after all rows are removed."""
    inherited = dict(frame.attrs)
    # Event timestamp bounds represent recorded span, not measured DAQ live time.
    inherited.setdefault("acquisition_exposure_is_measured_live_time", False)
    if "acquisition_intervals_utc" not in inherited:
        inherited["acquisition_intervals_utc"] = [
            [start.isoformat(), end.isoformat()] for start, end in acquisition_exposure_intervals(frame)
        ]
    return inherited


def stamp_reconstruction_artifact(frame, inherited, *, task, source_path, config,
                                  execution_timestamp=None, generation_id=None):
    """Record the executing source and resolved config alongside the archive ID.

    A caller may reserve a generation ID before writing linked metadata.
    """
    import hashlib
    from uuid import uuid4

    from .execution_provenance import execution_provenance

    if generation_id is not None and (not isinstance(generation_id, str) or not generation_id.strip()):
        raise ValueError("Invalid reserved reconstruction generation ID")
    frame.attrs.update(inherited)
    stages = dict(inherited.get("reconstruction_provenance", {}))
    stage = {
        **execution_provenance(get_repo_root(), "task_scripts"),
        "script": Path(source_path).name,
        "generation_id": generation_id if generation_id is not None else uuid4().hex,
        "script_sha256": hashlib.sha256(Path(source_path).read_bytes()).hexdigest(),
        "effective_config_sha256": hashlib.sha256(
            json.dumps(config, sort_keys=True, default=str).encode()
        ).hexdigest(),
    }
    if execution_timestamp is not None:
        stage["execution_timestamp"] = execution_timestamp
    # Re-running an upstream stage invalidates any downstream stamps inherited from it.
    stages = {key: value for key, value in stages.items() if int(key) < task}
    stages[str(task)] = stage
    frame.attrs["reconstruction_provenance"] = stages
    frame.attrs["angular_units"] = "rad"
    frame.attrs["azimuth_frame"] = "detector"
    return frame


def acquisition_envelope(basename, population, frame):
    return {
        "version": 1,
        "acquisition": basename,
        "trigger_population": population,
        "recorded_rows": len(frame),
        "coverage_basis": "task0_parsed_acquisition_span",
        "recorded_intervals_utc": frame.attrs.get("acquisition_intervals_utc"),
    }
