"""Essential file boundary: data columns and explicit configuration only."""
from pathlib import Path

import numpy as np
import pandas as pd

from .essential_join_policy import acquisition_timestamp
from .reconstruction_activity import measurement_activity, project_activity
from .essential_reconstruction import reconstruction_input_activity
from .reconstruction_artifact import ACQUISITION_EXPOSURE_COLUMNS,atomic_write_parquet,require_event_ids
from .essential_columns import ACTIVITY_MAP, INTERNAL_ACTIVITY, ACTIVITY_OWNED, MEASUREMENT_COLUMNS, RESIDUALS, output_columns, schema_matches, science_columns

PREFIXES=("raw","cleaned","calibrated","listed","fitted")
COLUMN_COUNTS=tuple(len(output_columns(task)) for task in range(5))
LEVELS=("column","channel","strip","plane","event")


def product_prefix(task, population=1):
    if population not in (1, 2):
        raise ValueError("Unknown acquisition population")
    return ("selftrigger_" if population == 2 else "") + PREFIXES[task]


def product_population(source, task):
    stem = Path(source).stem
    for population in (2, 1):
        if stem.startswith(product_prefix(task, population) + "_"):
            return population
    raise ValueError(f"Require {PREFIXES[task]}_<acquisition>.parquet or selftrigger equivalent")


def external_output(path,checkout):
    """Require a fresh scratch directory, separate from the executing checkout."""
    path=Path(path)
    if path.is_symlink():
        raise ValueError("Symlink output destination")
    path=path.resolve()
    checkout=Path(checkout).resolve()
    if path==checkout or checkout in path.parents or path in checkout.parents:
        raise ValueError("Experimental output must be outside repository")
    if path.exists():
        raise FileExistsError(path)
    return path


def acquisition_name(source,station,task=None):
    """Validate acquisition identity using the filename, never file metadata."""
    source=Path(source)
    if task is None:
        if source.suffix!=".dat":
            raise ValueError("Require acquisition DAT")
        name=source.stem
    else:
        prefix=product_prefix(task,product_population(source,task))+"_"
        if source.suffix!=".parquet" or not source.stem.startswith(prefix):
            raise ValueError(f"Require {prefix}<acquisition>.parquet")
        name=source.stem.removeprefix(prefix)
    acquisition_timestamp(name,station)
    return name


def validate_mask(frame,task,*,require_predecessor=False):
    """Verify one local PRE/condition/POS relation using stored data only."""
    level=LEVELS[task]
    pre,condition,pos=(frame[key].to_numpy() for key in
        (f"pre_{level}_activity",f"passes_task_{task}",f"pos_{level}_activity"))
    for pattern in (pre,condition,pos):
        project_activity(pattern,task,task)  # dtype, shape, reserved bits
    # The writer checks the predecessor transition before dropping its mask.
    expected=pre
    if task==0:
        expected=measurement_activity(frame)
    else:
        previous=f"pos_{LEVELS[task-1]}_activity"
        if previous in frame:
            expected=reconstruction_input_activity(frame[previous].to_numpy(),task)
        elif require_predecessor:
            raise ValueError(f"Missing predecessor POS for Task {task}")
    if not np.array_equal(pre,expected) or not np.array_equal(pos,pre&condition):
        raise ValueError(f"Task {task} activity transition mismatch")


def read_coincidence(source,station,task):
    acquisition_name(source,station,task)
    data=pd.read_parquet(source)
    if not data.columns.is_unique or not schema_matches(data.columns,task):
        raise ValueError(f"Invalid Task {task} column schema")
    required={"event_id","datetime","acquisition_type","param_hash"}
    if not required.issubset(data.columns):
        raise ValueError(f"Missing ordinary Task {task} identity columns")
    if set(ACQUISITION_EXPOSURE_COLUMNS)&set(data.columns):
        raise ValueError("Acquisition-level exposure must not be stored in essential event tables")
    require_event_ids(data,source=source)
    population=product_population(source,task)
    if not data["acquisition_type"].eq(population).all():
        raise ValueError("Require coincidence population" if population==1
                         else "Require selftrigger population")
    # Rename, never materialize duplicate public/private columns.
    data=data.rename(columns=INTERNAL_ACTIVITY)
    validate_mask(data,task)
    data.attrs={}
    return data


def publication_frame(data,task,*,keep_previous=False,keep_ancillary=False):
    if set(ACQUISITION_EXPOSURE_COLUMNS)&set(data.columns):
        raise ValueError("Acquisition-level exposure must not be stored in essential event tables")
    names=output_columns(task,keep_previous,keep_ancillary)
    internal=[INTERNAL_ACTIVITY.get(name,name) for name in names]
    missing=set(internal)-set(data.columns)
    if missing:
        raise ValueError(f"Missing retained Task {task} columns: {sorted(missing)}")
    product=data.loc[:,internal].rename(columns=ACTIVITY_MAP)
    product.attrs={}
    return product


def write_product(data,target,task,*,keep_previous=False,keep_ancillary=False):
    validate_mask(data,task,require_predecessor=True)
    product=publication_frame(data,task,keep_previous=keep_previous,keep_ancillary=keep_ancillary)
    atomic_write_parquet(product,target,engine="pyarrow",compression="zstd",index=False)


def science_frame(data,*,keep_ancillary=False):
    """Actual TimTrack residuals on the same population, before dropping plane POS."""
    require_event_ids(data,source="Task4 science")
    planes=project_activity(data["pos_plane_activity"].to_numpy(),3,3)
    active=((planes[:,None]>>np.arange(4,dtype=np.uint8))&1)!=0
    residuals=data[list(RESIDUALS)].to_numpy(dtype=float).reshape(len(data),6,4)
    if np.isinf(residuals).any() or np.any(np.isfinite(residuals)&~active[:,None,:]):
        raise ValueError("TimTrack residual outside accepted plane support")
    if any(data[key].dtype!=np.float64 for key in RESIDUALS):
        raise ValueError("Require float64 Cartesian residuals")
    product=data.loc[:,science_columns(keep_ancillary)].copy()
    product.attrs={}
    return product


def write_science(data,target,*,keep_ancillary=False):
    product=science_frame(data,keep_ancillary=keep_ancillary)
    atomic_write_parquet(product,target,engine="pyarrow",compression="zstd",index=False)


def active_retention_fraction(frame, task):
    """Fraction of active PRE bits surviving the local filter, across all rows.

    This is an observational quantity, not detector efficiency or truth purity.
    Empty support is undefined, including empty acquisitions.
    """
    pre, condition, pos = (frame[name].to_numpy() for name in ACTIVITY_OWNED[task])
    for pattern in (pre, condition, pos):
        project_activity(pattern, task, task)
    if not np.array_equal(pre & condition, pos):
        raise ValueError(f"Task {task} activity transition mismatch")
    initial = sum(int(value).bit_count() for value in pre)
    retained = sum(int(value).bit_count() for value in pos)
    return retained / initial if initial else float("nan")


def read_active_retention(source, task):
    """Read only the three local masks from a newly written primary product."""
    return active_retention_fraction(
        pd.read_parquet(source, columns=list(ACTIVITY_OWNED[task])), task)
