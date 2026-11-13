"""Task-5-style strip-cluster selection using per-file crosstalk thresholds."""

from __future__ import annotations

import csv
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())


def task2_metadata_path(station: str) -> Path:
    return ROOT / (
        f"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/{station}/"
        "STAGE_1/EVENT_DATA/STEP_1/TASK_2/METADATA/task_2_metadata_calibration.csv"
    )


def load_file_crosstalk_thresholds(
    station: str, basenames: list[str],
) -> dict[str, tuple[np.ndarray, int]]:
    """Load per-strip qsum thresholds from Task-2 calibration metadata.

    For each strip, the threshold is half the mean front/back width of the
    three-strip crosstalk sigmoid (its calibrated right-hand 90% edge), as in
    the Task-3 topology helper. Older generic width columns are a fallback.
    The returned integer is the number of strips with usable thresholds.
    """
    path = task2_metadata_path(station)
    if not path.is_file():
        raise FileNotFoundError(f"Task-2 crosstalk metadata is missing: {path}")
    with path.open(encoding="utf-8", newline="") as stream:
        header = next(csv.reader(stream))
    column_index = {name: i for i, name in enumerate(header)}
    if "filename_base" not in column_index or "execution_timestamp" not in column_index:
        raise ValueError(f"Task-2 metadata lacks file/timestamp fields: {path}")

    patterns = [f"^{name}," for name in sorted(set(basenames))]
    command = ["rg", "--no-line-number", "--no-heading", "--color", "never"]
    for pattern in patterns:
        command.extend(("-e", pattern))
    command.append(str(path))
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode not in (0, 1):
        raise RuntimeError(f"Could not search Task-2 metadata ({result.returncode}): {result.stderr.strip()}")

    matching: dict[str, list[list[str]]] = {str(name): [] for name in set(basenames)}
    for row in csv.reader(result.stdout.splitlines()):
        if row and row[0] in matching:
            matching[row[0]].append(row)

    output: dict[str, tuple[np.ndarray, int]] = {}
    missing: dict[str, list[str]] = {}
    timestamp_index = column_index["execution_timestamp"]
    for basename, rows in matching.items():
        if not rows:
            missing[basename] = ["metadata row"]
            continue
        row = max(rows, key=lambda item: item[timestamp_index] if len(item) > timestamp_index else "")
        thresholds = np.full((4, 4), np.nan, dtype=float)
        missing_strips = []
        for plane in range(1, 5):
            for strip in range(1, 5):
                side_widths = []
                for side in ("front", "back"):
                    candidates = (
                        f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}",
                        f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}",
                    )
                    for name in candidates:
                        index = column_index.get(name)
                        if index is None or index >= len(row):
                            continue
                        try:
                            value = float(row[index])
                        except (TypeError, ValueError):
                            continue
                        if np.isfinite(value) and value > 0:
                            side_widths.append(value)
                            break
                if side_widths:
                    thresholds[plane - 1, strip - 1] = float(np.mean(side_widths) / 2.0)
                else:
                    missing_strips.append(f"P{plane}s{strip}")
        if missing_strips:
            missing[basename] = missing_strips
        else:
            output[basename] = (thresholds, 16)

    if missing:
        details = "; ".join(f"{name}: {', '.join(items)}" for name, items in missing.items())
        raise ValueError(f"Crosstalk thresholds are incomplete in Task-2 metadata: {details}")
    return output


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
