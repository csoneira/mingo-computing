"""Read-only, acquisition-local secondary analysis of the Stage 1 Parquet lake."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import stage1_step2_efficiency, stage1_step2_topology, stage1_step2_activation
from . import fitted_alias_projection, reconstruction_activity
from .step1_shared import acquisition_exposure_intervals

SCHEMA_VERSION = 1
FIT_FLAGS = ("track_fit_eligible", "track_fit_attempted", "track_fit_successful", "track_fit_accepted")
HIT_COLUMNS = tuple(f"p{p}_{kind}" for p in range(1, 5) for kind in ("tdif", "ypos", "qsum"))
READ_COLUMNS = {
    "event_id", "param_hash", "acquisition_start_utc", "acquisition_end_utc",
    "acquisition_exposure_basis", "tt_task5_post", "gate_mask",
    "pos_event_activity", "pos_strip_activity_in_accepted_planes",
    *FIT_FLAGS, *HIT_COLUMNS, *stage1_step2_topology.STAGE_LABELS,
    *(f"{prefix}_{level}_activity" for prefix in ("pre", "pos")
      for level in ("column", "channel", "strip", "plane")),
}


def _json_value(value):
    """Strict JSON: missing numerical values are null, not zero or NaN tokens."""
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list, np.ndarray)):
        return [_json_value(item) for item in value]
    if isinstance(value, np.generic):
        return _json_value(value.item())
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if value is pd.NA:
        return None
    return value


def summarize_acquisition(frame, filename_base, *, family=None):
    """Produce secondary metadata without changing any input row or value."""
    if family not in (None, "topology", "efficiency"):
        raise ValueError(f"Unknown characterization family {family!r}")
    labels = stage1_step2_topology.derive_plane_topologies(frame)
    intervals = acquisition_exposure_intervals(frame)
    seconds = (sum(int((end - start).total_seconds()) + 1
                   for start, end in intervals) if intervals else None)
    stages = frame.attrs.get("reconstruction_provenance", {})
    task4 = stages.get("4", {})
    result = {
        "rows": len(frame),
        "recorded_exposure_seconds": seconds,
        "exposure_is_measured_live_time": bool(
            frame.attrs.get("acquisition_exposure_is_measured_live_time", False)),
        "reconstruction_provenance": stages,
    }
    if family in (None, "topology"):
        result.update(
            topology=stage1_step2_topology.summarize_topology(frame, labels, fitted_only=family == "topology"),
            channel_activation=stage1_step2_activation.summarize_channel_activation(frame, labels),
            fit_counts={name: int(frame[name].eq(True).sum()) for name in FIT_FLAGS if name in frame},
        )
    if family == "topology":
        return _json_value(result)
    context = frame.attrs.get("task4_efficiency_context")
    missing = [name for name in HIT_COLUMNS if name not in frame]
    if not task4 or not isinstance(context, dict):
        reason = "missing_recorded_task4_efficiency_context"
    elif "tt_task4_fit" not in labels:
        reason = "missing_authoritative_plane_activity"
    elif missing:
        reason = "missing_hit_columns:" + ",".join(missing)
    else:
        reason = None
    if reason is not None:
        result["efficiency_status"] = {"available": False, "reason": reason}
        return _json_value(result)

    # Recreate the legacy input label from the binary pattern, never from hits.
    # Preserve the measured plane sample even if the global event/fit was rejected.
    measured = frame.assign(tt_task4_fit=labels["tt_task4_fit"])
    if not measured.index.is_unique:
        raise ValueError("Efficiency requires unique acquisition-local row indices")
    payload = stage1_step2_efficiency.efficiency_payload(measured, context)
    identity = {
        "filename_base": filename_base,
        "execution_timestamp": task4.get("execution_timestamp", ""),
        "param_hash": context.get("param_hash", ""),
    }
    result["efficiency_status"] = {
        "available": bool(payload.get("available", False)),
        "reason": payload.get("reason", ""),
    }
    result["efficiency"] = stage1_step2_efficiency._flatten_track_based_efficiency_metadata(
        payload, **identity,
    )
    result["robust_efficiency"] = stage1_step2_efficiency._build_robust_efficiency_row(
        payload, df_events=measured,
        denominator_seconds=float(seconds) if seconds is not None else np.nan,
        **identity,
    )
    return _json_value(result)


def source_signature(path):
    stat = Path(path).stat()
    return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]


def analysis_revision(family=None):
    digest = hashlib.sha256()
    digest.update(str(family).encode())
    paths = [Path(__file__), Path(stage1_step2_topology.__file__),
             Path(fitted_alias_projection.__file__), Path(reconstruction_activity.__file__)]
    if family in (None, "topology"):
        paths.append(Path(stage1_step2_activation.__file__))
    if family in (None, "efficiency"):
        paths.append(Path(stage1_step2_efficiency.__file__))
    for path in paths:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def is_current(source, destination, revision):
    if not destination.is_file():
        return False
    try:
        # Read our compact result, never decode an unchanged acquisition.
        prior = json.loads(destination.read_text())
        return (prior.get("schema_version") == SCHEMA_VERSION
                and prior.get("analysis_revision") == revision
                and prior.get("source_signature") == source_signature(source))
    except (OSError, ValueError):
        return False


def process_acquisition(source, destination, revision, *, family=None):
    """Read selected columns and atomically replace only the derived result."""
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("Derived output must not overwrite the source")
    signature = source_signature(source)
    names = pq.ParquetFile(source).schema_arrow.names
    # Read a canonical accepted plane source only when its requested working
    # alias is absent. Existing legacy products retain their original semantics.
    available = set(names)
    columns = [name for name in names if name in READ_COLUMNS]
    if columns and set(fitted_alias_projection.MASK_NAMES) <= available:
        dependencies = {f"{name}_task3" for name in HIT_COLUMNS if name not in available}
        columns = [name for name in names if name in READ_COLUMNS or name in dependencies]
    if not columns:
        # Preserve the row population even for pre-contract legacy files.
        frame = pd.read_parquet(source)
    else:
        frame = pd.read_parquet(source, columns=columns)
    frame = fitted_alias_projection.restore_requested_fitted_aliases(frame, READ_COLUMNS)
    if columns:
        frame = frame.loc[:, [name for name in frame.columns if name in READ_COLUMNS]]
    if "event_id" in frame and (frame["event_id"].isna().any() or not frame["event_id"].is_unique):
        raise ValueError("Lake acquisition has missing or duplicate event IDs")
    basename = source.stem.removeprefix("postprocessed_").removeprefix("fitted_")
    if family is not None:
        stages = frame.attrs.get("reconstruction_provenance", {})
        if not stages.get("4", {}).get("generation_id") or "5" in stages:
            raise ValueError("Step 2 characterization requires an ungated Task 4 generation")
    result = summarize_acquisition(frame, basename, family=family)
    if family is not None:
        result["characterization_family"] = family
        result["filename_base"] = basename
    result.update(schema_version=SCHEMA_VERSION, analysis_revision=revision,
                  source_file=source.name, source_signature=signature)
    if source_signature(source) != signature:
        raise RuntimeError(f"Acquisition changed during read: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent,
                                         prefix=".derived-", delete=False) as out:
            temp = Path(out.name)
            json.dump(result, out, allow_nan=False, separators=(",", ":"))
            out.write("\n")
        if source_signature(source) != signature:
            raise RuntimeError(f"Acquisition changed before publication: {source}")
        os.replace(temp, destination)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return result
