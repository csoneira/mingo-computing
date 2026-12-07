"""Read the current Step 2 acquisition metadata for tabular consumers.

The numerical JSON remains authoritative. CSVs are historical fallback, not
another producer. Never mix individual fields from different generations.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import warnings

import pandas as pd

from .stage1_step2_derived import SCHEMA_VERSION, source_signature

FAMILIES = {"efficiency", "robust_efficiency"}


def _row(result, family, basename):
    values = result.get(family)
    if not isinstance(values, dict):
        return None
    if values.get("filename_base") != basename:
        raise ValueError(f"{family} identity does not match {basename}")
    row = dict(values)
    # Existing QA robust-efficiency plot grouping expects P1_eff etc.
    # This is presentation naming only, not a second estimator.
    if family == "robust_efficiency":
        row = {re.sub(r"^eff([1-4])(?=_|$)", r"P\1_eff", key): value
               for key, value in row.items()}
    row["metadata_source"] = "stage1_step2"
    if family == "efficiency":
        row["efficiency_metadata_available"] = int(bool(
            result.get("efficiency_status", {}).get("available", False)))
    return row


def load_characterization_metadata(station_root, family, legacy):
    """Prefer complete current rows; retain explicitly identified historical rows.

    If a local lake file exists, require its recorded source signature to match.
    An already characterized, subsequently offloaded acquisition may keep its
    published result. A pre-lake diagnostic is not a station product.
    """
    if family not in FAMILIES:
        raise ValueError(f"Unknown characterization family {family!r}")
    root = Path(station_root)
    step2 = root / "STAGE_1/EVENT_DATA/STEP_2"
    directory = step2 / "TASK_6/METADATA"
    lake = root / "STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
    rows = []
    fitted_lake = root / "STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE"
    # Retain old derived records as read-only fallback; new location wins.
    records = {p.name: p for p in (step2 / "ACQUISITIONS").glob("postprocessed_*.json")}
    records.update({p.name: p for p in directory.glob("postprocessed_*.json")})
    records = {p.stem.removeprefix("postprocessed_"): p for p in records.values()}
    records.update({p.stem.removeprefix("fitted_"): p for p in (step2 / "TASK_7/METADATA").glob("fitted_*.json")})
    for basename, path in sorted(records.items()):
        fitted = path.stem.startswith("fitted_")
        source = (fitted_lake if fitted else lake) / f"{path.stem}.parquet"
        try:
            result = json.loads(path.read_text())
            if (result.get("schema_version") != SCHEMA_VERSION
                    or result.get("source_file") != source.name
                    or not result.get("reconstruction_provenance", {}).get("4" if fitted else "5")
                    or (fitted and (result.get("characterization_family") != "efficiency"
                                    or result.get("reconstruction_provenance", {}).get("5")))):
                continue
            if not fitted and (fitted_lake / f"fitted_{basename}.parquet").exists():
                # A universal fitted generation exists; never substitute a stale gated result.
                continue
            if source.exists() and result.get("source_signature") != source_signature(source):
                continue
            row = _row(result, family, basename)
            if row is not None:
                rows.append(row)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            warnings.warn(f"Cannot load characterization record {path}: {exc}")
    if not rows:
        return legacy.assign(metadata_source="legacy_csv") if not legacy.empty else legacy
    current = pd.DataFrame.from_records(rows)
    if legacy.empty or "filename_base" not in legacy:
        return current
    old = legacy.loc[~legacy["filename_base"].astype(str).str.strip().isin(
        current["filename_base"].astype(str))].copy()
    old["metadata_source"] = "legacy_csv"
    return pd.concat([old, current], ignore_index=True, sort=False)

def load_step2_task_csv(station_root, task, filename, legacy):
    """Read task-owned operational/scientific CSVs without writing historical data."""
    path = Path(station_root) / f"STAGE_1/EVENT_DATA/STEP_2/TASK_{task}/METADATA" / filename
    if not path.is_file() or path.stat().st_size == 0:
        return legacy.assign(metadata_source="legacy_csv") if not legacy.empty else legacy
    current = pd.read_csv(path, low_memory=False)
    if "filename_base" not in current or current.empty:
        return legacy.assign(metadata_source="legacy_csv") if not legacy.empty else legacy
    current["metadata_source"] = "stage1_step2"
    if legacy.empty or "filename_base" not in legacy:
        return current
    old = legacy.loc[~legacy["filename_base"].astype(str).str.strip().isin(
        current["filename_base"].astype(str))].copy()
    old["metadata_source"] = "legacy_csv"
    return pd.concat([old, current], ignore_index=True, sort=False)
