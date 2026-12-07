"""Task-5-style strip-cluster selection using per-file crosstalk thresholds."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_metadata import (
    GENERATION_FIELD, POLICY_FIELD, WRITE_IF_ENABLED, NO_ACCEPTED_CHANNELS,
    EMPTY_POPULATION, CONFIGURED_SELFTRIGGER, NO_NEW_MEASUREMENTS,
    select_generation_calibration_row,
)


def task2_metadata_path(station: str) -> Path:
    return ROOT / (
        f"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/{station}/"
        "STAGE_1/EVENT_DATA/STEP_1/TASK_2/METADATA/task_2_metadata_calibration.csv"
    )


def _comparison_width_fields():
    return {
        f"P{plane}_s{strip}_{kind}_{side}"
        for plane in range(1, 5)
        for strip in range(1, 5)
        for side in ("front", "back")
        for kind in ("Q_width_crosstalk_sigmoid_3strip_10_90", "Q_crosstalk_width_10_90")
    }


def _comparison_thresholds(widths, *, basename):
    """Preserve the historical comparison formula and side-width precedence."""
    thresholds = np.full((4, 4), np.nan, dtype=float)
    missing = []
    for plane in range(1, 5):
        for strip in range(1, 5):
            side_widths = []
            for side in ("front", "back"):
                for name in (
                    f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}",
                    f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}",
                ):
                    try:
                        value = float(widths.get(name))
                    except (TypeError, ValueError):
                        continue
                    if np.isfinite(value) and value > 0:
                        side_widths.append(value)
                        break
            if side_widths:
                thresholds[plane - 1, strip - 1] = float(np.mean(side_widths) / 2.0)
            else:
                missing.append(f"P{plane}s{strip}")
    if missing:
        raise ValueError(f"{basename}: crosstalk thresholds incomplete: {', '.join(missing)}")
    if not np.isfinite(thresholds).all() or np.any(thresholds <= 0):
        raise ValueError(f"{basename}: invalid derived crosstalk threshold")
    return thresholds, 16


def load_artifact_crosstalk_thresholds(
    station: str, basename: str, frame: pd.DataFrame,
) -> tuple[np.ndarray, int]:
    """Resolve comparison widths for the exact artifact supplying the charges.

    Embedded Task 2 widths take precedence, including an explicitly empty
    mapping (unavailable, not permission to borrow historical values).
    Otherwise require a unique generation-bound calibration CSV row. This is
    the historical numerical comparison gate, not production Task 5 activity.
    """
    attrs = frame.attrs
    envelope = attrs.get("acquisition_envelope")
    if envelope is not None and (
        not isinstance(envelope, Mapping) or envelope.get("acquisition") != basename
        or envelope.get("trigger_population") != "coincidence"
    ):
        raise ValueError(f"{basename}: incompatible acquisition envelope for comparison thresholds")
    stage = attrs.get("reconstruction_provenance", {}).get("2", {})
    generation = stage.get("generation_id")
    if not isinstance(generation, str) or not generation.strip():
        raise ValueError(f"{basename}: Task 2 generation unavailable; rebuild the comparison artifact")
    policy = attrs.get(POLICY_FIELD)
    if (policy in {NO_ACCEPTED_CHANNELS, EMPTY_POPULATION, CONFIGURED_SELFTRIGGER}
            or attrs.get("acquisition_state") == "valid_no_accepted_channels"):
        raise ValueError(f"{basename}: no coincidence crosstalk calibration for this artifact")
    if policy not in (None, WRITE_IF_ENABLED, NO_NEW_MEASUREMENTS):
        raise ValueError(f"{basename}: unknown Task 2 calibration metadata policy")
    if "task2_crosstalk_widths" in attrs:
        widths = attrs["task2_crosstalk_widths"]
        if not isinstance(widths, Mapping):
            raise ValueError(f"{basename}: invalid embedded crosstalk width metadata")
        return _comparison_thresholds(widths, basename=basename)

    if attrs.get(POLICY_FIELD) != WRITE_IF_ENABLED:
        raise ValueError(f"{basename}: no generation-bound crosstalk calibration available")
    path = task2_metadata_path(station)
    if not path.is_file():
        raise FileNotFoundError(f"{basename}: Task 2 calibration metadata is missing: {path}")
    required = {"filename_base", GENERATION_FIELD, POLICY_FIELD}
    columns = required | _comparison_width_fields()
    # Read only relevant fields and retain only the matching generation.
    # Do not silently select the latest row, even for an old artifact.
    matches = []
    for chunk in pd.read_csv(path, usecols=lambda name: name in columns,
                             dtype={name: "string" for name in required},
                             chunksize=4096):
        if not required.issubset(chunk.columns):
            raise ValueError(f"{basename}: calibration CSV lacks generation identity")
        selected = chunk.loc[
            chunk["filename_base"].eq(basename).fillna(False)
            & chunk[GENERATION_FIELD].eq(generation).fillna(False)
        ]
        if not selected.empty:
            matches.append(selected)
    metadata = pd.concat(matches, ignore_index=True) if matches else pd.DataFrame(columns=list(required))
    row = select_generation_calibration_row(metadata, basename=basename, artifact_attrs=attrs)
    if row is None:
        raise ValueError(f"{basename}: no exact-generation crosstalk calibration row")
    return _comparison_thresholds(row, basename=basename)


def task5_cluster_1_or_2_mask(
    frame: pd.DataFrame, thresholds: np.ndarray,
) -> np.ndarray:
    """Apply Task-5 at-most-two-adjacent-strips gate above crosstalk edges."""
    charge_columns = []
    for plane in range(1, 5):
        for strip in range(1, 5):
            calibrated = f"p{plane}_s{strip}_qsum_cal"
            ordinary = f"p{plane}_s{strip}_qsum"
            if calibrated in frame.columns:
                charge_columns.append(calibrated)
            elif ordinary in frame.columns:
                charge_columns.append(ordinary)
            else:
                raise KeyError(f"Missing strip Q-sum column: {calibrated}")
    charge = frame.loc[:, charge_columns].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    charge = charge.reshape(-1, 4, 4)
    active = np.isfinite(charge) & (charge > np.asarray(thresholds, dtype=float)[None, :, :])
    counts = active.sum(axis=2)
    indices = np.arange(4, dtype=int)[None, None, :]
    first_active = np.where(active, indices, 4).min(axis=2)
    last_active = np.where(active, indices, -1).max(axis=2)
    adjacent = (counts <= 1) | ((last_active - first_active + 1) == counts)
    return (counts.max(axis=1) <= 2) & adjacent.all(axis=1)
