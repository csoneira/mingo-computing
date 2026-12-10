"""Read-only QA of the essential Step 1 completed station lake.

The legacy QA product publisher and reprocessing authority are deliberately
not used here. Report observations, never invent exposure or statistical cuts.
"""
from __future__ import annotations

from contextlib import contextmanager
import csv
from datetime import datetime, timedelta
import fcntl
import json
import os
from pathlib import Path
import stat

import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1 import guide_essential as guide
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import (
    ACTIVITY_MAP, IDENTITY, INTERNAL_ACTIVITY, schema_matches,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_validation import validate_row_fitted
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import Z_COLUMNS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import (
    LEVELS, PREFIXES, read_coincidence, validate_mask, external_output,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import WIDTHS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import require_event_ids


@contextmanager
def completed_snapshot(root):
    """Use the writer's existing lock, without creating or changing any file."""
    fd = os.open(root / ".step1.lock", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Invalid essential station lock")
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Essential station writer is active; retry later") from exc
        yield
    finally:
        os.close(fd)


def read_status(path, names):
    """Require one matched start/success pair per completed acquisition."""
    guide.require_regular_file(path)
    expected = set(names)
    starts, finished = {}, {}
    with path.open(newline="", encoding="utf-8") as stream:
        rows = csv.reader(stream, strict=True)
        if tuple(next(rows, ())) != guide.STATUS_FIELDS:
            raise ValueError(f"{path}: invalid status header")
        for row in rows:
            if len(row) != 3:
                raise ValueError(f"{path}: invalid status row width")
            name, date, fraction = row
            if name not in expected:
                raise ValueError(f"{path}: status for noncompleted acquisition {name}")
            timestamp = datetime.fromisoformat(date)
            if timestamp.utcoffset() != timedelta(0):
                raise ValueError(f"{path}: require UTC execution timestamp")
            if fraction == "0.0" and name not in starts:
                starts[name] = date
            elif (fraction == "1.0" and starts.get(name) == date
                  and name not in finished):
                finished[name] = date
            else:
                raise ValueError(f"{path}: invalid status transition for {name}")
    if set(starts) != expected or set(finished) != expected:
        raise ValueError(f"{path}: missing completed status pair")
    return {name: {"filename_base": name, "execution_timestamp": finished[name],
                   "completion_fraction": 1.0} for name in names}


def activity_observation(frame, task):
    """Count accepted components on PRE, not raw condition bits or nonzero values."""
    level = LEVELS[task]
    pre = frame[f"pre_{level}_activity"].to_numpy()
    pos = frame[f"pos_{level}_activity"].to_numpy()
    npre = sum(int(value).bit_count() for value in pre)
    npos = sum(int(value).bit_count() for value in pos)
    return {
        "activity_width": WIDTHS[task], "event_rows": len(frame),
        "pre_components": npre, "pos_components": npos,
        "rejected_components": npre - npos,
        "pre_nonzero_events": int(np.count_nonzero(pre)),
        "pos_nonzero_events": int(np.count_nonzero(pos)),
        "component_retention_fraction": npos / npre if npre else None,
    }


def raw_partition(path, prefix):
    frame = pd.read_parquet(path)
    if not frame.columns.is_unique or not schema_matches(frame.columns, 0):
        raise ValueError(f"{path}: invalid Task 0 partition schema")
    require_event_ids(frame, source=path)
    types = frame["acquisition_type"]
    valid = types.eq(2) if prefix == "selftrigger_raw" else ~types.isin([1, 2])
    if not valid.all():
        raise ValueError(f"{path}: wrong acquisition population")
    validate_mask(frame.rename(columns=INTERNAL_ACTIVITY), 0)
    return frame


def check_transition(previous, current, task):
    if not previous[list(IDENTITY)].reset_index(drop=True).equals(
        current[list(IDENTITY)].reset_index(drop=True)
    ):
        raise ValueError(f"Task {task}: acquisition event identity/order changed")
    upstream = previous[f"pos_{LEVELS[task-1]}_activity"].to_numpy()
    downstream = current[f"pre_{LEVELS[task]}_activity"].to_numpy()
    if not np.array_equal(reconstruction_input_activity(upstream, task), downstream):
        raise ValueError(f"Task {task}: predecessor POS/PRE mismatch")


def _bad_json_constant(value):
    raise ValueError(f"Nonfinite calibration JSON constant: {value}")


def calibration_observation(path, name, station, names, calibrated):
    guide.require_regular_file(path)
    with path.open(encoding="utf-8") as stream:
        record = json.load(stream, parse_constant=_bad_json_constant)
    members = record["acquisitions"]
    if (record["station"] != station or record["mode"] not in ("make", "file")
            or not isinstance(members, list) or not members
            or any(not isinstance(member, str) or member not in names for member in members)
            or len(set(members)) != len(members) or name not in members
            or not isinstance(record["configuration"], str) or not record["configuration"]):
        raise ValueError(f"{path}: invalid calibration provenance")
    z = np.asarray(record["geometry"]["z_mm"], dtype=float)
    if z.shape != (4,) or not np.isfinite(z).all() or not np.all(
        calibrated[list(Z_COLUMNS)].to_numpy() == z
    ):
        raise ValueError(f"{path}: calibration geometry disagrees with product")
    values = record["calibration"]
    if values["charge_difference_convention"] != "back_minus_front":
        raise ValueError(f"{path}: invalid calibration sign convention")
    # One row per fit group, not one independent fit per acquisition.
    row = {"filename_base": members[0], "calibration_group": "|".join(members),
           "group_size": len(members), "mode": record["mode"],
           "configuration": record["configuration"]}
    for key in ("qf_pedestal", "qb_pedestal", "tdif_offset_ns", "tsum_offset_ns"):
        matrix = np.asarray(values[key], dtype=float)
        if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
            raise ValueError(f"{path}: invalid calibration matrix {key}")
        for p in range(4):
            for s in range(4):
                row[f"p{p+1}_s{s+1}_{key}"] = float(matrix[p, s])
    return record, row


def collect_metadata(root, station):
    """Validate a completed snapshot and derive explicitly scoped QA tables."""
    root = guide.prepare_root(root, station)
    with completed_snapshot(root):
        guide.require_single_filesystem(root)
        guide.validate_completed_lake(root, station)
        names = sorted((p.name for p in (root / "completed").iterdir()),
                       key=lambda name: guide.acquisition_timestamp(name, station))
        if not names:
            raise ValueError("No completed essential acquisitions to audit")
        status = [read_status(root / "metadata" / f"task_{task}.csv", names)
                  for task in range(5)]
        tables = {f"task_{task}_metadata_status.csv": list(status[task].values())
                  for task in range(5)}
        for task in range(5):
            tables[f"task_{task}_metadata_activity.csv"] = []
        calibration_records, calibration_rows = {}, {}
        for name in names:
            archive = root / "completed" / name
            previous = None
            for task, prefix in enumerate(PREFIXES):
                frame = read_coincidence(
                    archive / f"task{task}" / f"{prefix}_{name}.parquet", station, task
                )
                if previous is not None:
                    check_transition(previous, frame, task)
                row = {**status[task][name], **activity_observation(frame, task)}
                if task == 0:
                    ids = set(frame["event_id"])
                    for partition in ("selftrigger_raw", "auxiliary"):
                        other = raw_partition(archive / "task0" / f"{partition}_{name}.parquet", partition)
                        if ids.intersection(other["event_id"]):
                            raise ValueError("Task 0 partition event identities overlap")
                        ids.update(other["event_id"])
                        row[f"{partition}_event_rows"] = len(other)
                elif task == 2:
                    record, cal_row = calibration_observation(
                        root / "metadata" / f"calibration_{name}.json",
                        name, station, names, frame,
                    )
                    calibration_records[name] = record
                    group = tuple(record["acquisitions"])
                    calibration_rows[group] = cal_row
                elif task == 4:
                    science = pd.read_parquet(archive / "task4" / f"fitted_science_{name}.parquet")
                    validate_row_fitted(frame.rename(columns=ACTIVITY_MAP), name,
                                        listed=previous.rename(columns=ACTIVITY_MAP), science=science)
                    row["track_accepted_events"] = int(frame["track_fit_accepted"].sum())
                tables[f"task_{task}_metadata_activity.csv"].append(row)
                previous = frame
        for record in calibration_records.values():
            if any(calibration_records[member] != record for member in record["acquisitions"]):
                raise ValueError("Joined calibration records disagree")
        tables["task_2_metadata_calibration.csv"] = list(calibration_rows.values())
        return tables


def publish_metadata(root, station, output):
    """Fresh, external report only. The final manifest denotes a complete run."""
    # Preserve the guide root guard before resolving an explicit input path.
    root = guide.prepare_root(root, station)
    output = external_output(output, guide.CHECKOUT)
    if output == root or root in output.parents or output in root.parents:
        raise ValueError("QA output and essential station root must be separate trees")
    if not output.parent.is_dir():
        raise ValueError("Require existing QA output parent")
    tables = collect_metadata(root, station)
    # No output until all input validation succeeds.
    output.mkdir(exist_ok=False)
    for filename, rows in tables.items():
        with (output / filename).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    manifest = {
        "schema": "essential-step1-qa-v1",
        "station": station, "acquisitions": len(tables["task_0_metadata_status.csv"]),
        "tables": {name: len(rows) for name, rows in tables.items()},
        "scope": "completed product integrity, execution status and observed scientific metadata",
        "statistical_quality": "not_evaluated", "reprocessing_authority": False,
    }
    with (output / "qa_manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    return manifest
