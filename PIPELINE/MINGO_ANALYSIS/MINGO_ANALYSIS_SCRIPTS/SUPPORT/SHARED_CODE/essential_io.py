"""Essential file boundary: data columns and explicit configuration only."""
from pathlib import Path

import numpy as np
import pandas as pd

from .essential_join_policy import acquisition_timestamp
from .reconstruction_activity import measurement_activity, project_activity
from .essential_reconstruction import reconstruction_input_activity
from .reconstruction_artifact import ACQUISITION_EXPOSURE_COLUMNS,atomic_write_parquet,require_event_ids
from .essential_columns import ACTIVITY_MAP, INTERNAL_ACTIVITY, MEASUREMENT_COLUMNS, output_columns, schema_matches

PREFIXES=("raw","cleaned","calibrated","listed","fitted")
COLUMN_COUNTS=tuple(len(output_columns(task)) for task in range(5))
LEVELS=("column","channel","strip","plane","event")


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
        prefix=PREFIXES[task]+"_"
        if source.suffix!=".parquet" or not source.stem.startswith(prefix):
            raise ValueError(f"Require {prefix}<acquisition>.parquet")
        name=source.stem.removeprefix(prefix)
    acquisition_timestamp(name,station)
    return name


def validate_mask(frame,task):
    """Verify one local PRE/condition/POS relation using stored data only."""
    level=LEVELS[task]
    pre,condition,pos=(frame[key].to_numpy() for key in
        (f"pre_{level}_activity",f"passes_task_{task}",f"pos_{level}_activity"))
    for pattern in (pre,condition,pos):
        project_activity(pattern,task,task)  # dtype, shape, reserved bits
    # Once raw measurements expire, retain and validate the stored Task0
    # local relation; the original PRE cannot be re-inferred from a projection.
    expected=(measurement_activity(frame) if task==0 and set(MEASUREMENT_COLUMNS)<=set(frame.columns)
              else pre if task==0 else
              reconstruction_input_activity(frame[f"pos_{LEVELS[task-1]}_activity"].to_numpy(),task))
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
    if not data["acquisition_type"].eq(1).all():
        raise ValueError("Require coincidence population")
    # Rename, never materialize duplicate public/private columns.
    data=data.rename(columns=INTERNAL_ACTIVITY)
    for previous in range(task+1):
        validate_mask(data,previous)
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
    product=publication_frame(data,task,keep_previous=keep_previous,keep_ancillary=keep_ancillary)
    atomic_write_parquet(product,target,engine="pyarrow",compression="zstd",index=False)
