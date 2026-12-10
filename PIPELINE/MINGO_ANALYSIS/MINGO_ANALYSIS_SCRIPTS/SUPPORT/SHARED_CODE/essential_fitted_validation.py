"""Read-only validation of the compact, ungated Step 1 fitted artifact.

No Step 2 dependency, legacy fitted-lake publication or implicit file reads.
"""
import numpy as np
import pandas as pd

from .essential_columns import INTERNAL_ACTIVITY, TRACK, TRACK_INPUT, TRACK_QUALITY, IDENTITY, RESIDUALS, schema_matches, science_columns
from .essential_geometry import Z_COLUMNS, normalized_z
from .essential_io import validate_mask
from .essential_join_policy import acquisition_timestamp
from .essential_reconstruction import reconstruction_input_activity
from .reconstruction_artifact import require_event_ids


def _align_acquisition(reference,other,basename):
    """Align exact acquisition-local IDs, refusing incomplete/duplicate joins."""
    ids=require_event_ids(reference,source=basename)
    others=require_event_ids(other,source=basename)
    if len(ids)!=len(others) or not pd.Index(ids).isin(others).all():
        raise ValueError("Cross-product event population mismatch")
    return other.set_index("event_id",drop=False).loc[ids].reset_index(drop=True)


def validate_row_fitted(frame,basename,*,listed=None,science=None):
    """Validate primary science; explicit companion products enable support audit.

    Caller selects the same station/acquisition basename. Never infer accepted
    plane activity or read other files implicitly.
    """
    if not frame.columns.is_unique or not schema_matches(frame.columns,4):
        raise ValueError("Invalid compact fitted column schema")
    station=basename[3:4].upper()
    acquisition_timestamp(basename,"1" if station=="I" else station)
    require_event_ids(frame,source=basename)
    if frame.empty or not frame.acquisition_type.eq(1).all():
        raise ValueError("Require nonempty coincidence acquisition")
    if any(frame[key].dtype!=np.float64 for key in (*Z_COLUMNS,*TRACK,*TRACK_INPUT,*TRACK_QUALITY)):
        raise ValueError("Require float64 acquisition geometry, fit inputs, parameters and quality")
    positions=frame[list(Z_COLUMNS)].to_numpy()
    z=normalized_z(positions[0])
    if not np.all(positions==z):
        raise ValueError("Mixed acquisition geometry")
    data=frame.rename(columns=INTERNAL_ACTIVITY)
    validate_mask(data,4)
    accepted=data["track_fit_accepted"].to_numpy()
    if accepted.dtype!=bool:
        raise ValueError("Invalid track acceptance dtype")
    finite=np.isfinite(data[list(TRACK)].to_numpy(dtype=float)).all(axis=1)
    chi,ndf=(data[key].to_numpy() for key in TRACK_QUALITY)
    quality=np.isfinite(chi)
    if (np.isinf(chi).any() or np.isinf(ndf).any()
            or not np.array_equal(quality,np.isfinite(ndf))
            or np.any(quality & (~finite|(chi<0)|(ndf<0)|(ndf>7)|(ndf!=np.floor(ndf))))
            or np.any(accepted & (~quality|(data.pos_event_activity.to_numpy()==0)|(data.s.to_numpy()==0)))):
        raise ValueError("Invalid track acceptance or quality")
    active=None
    if listed is not None:
        if not listed.columns.is_unique or not schema_matches(listed.columns,3):
            raise ValueError("Invalid listed schema")
        upstream=_align_acquisition(frame,listed,basename)
        for key in (*IDENTITY,*Z_COLUMNS,*TRACK_INPUT):
            if not frame[key].reset_index(drop=True).equals(upstream[key]):
                raise ValueError(f"Cross-product value mismatch: {key}")
        upstream=upstream.rename(columns=INTERNAL_ACTIVITY)
        validate_mask(upstream,3)
        planes=upstream.pos_plane_activity.to_numpy()
        if not np.array_equal(data.pre_event_activity.to_numpy(),reconstruction_input_activity(planes,4)):
            raise ValueError("Task4 predecessor PRE mismatch")
        active=((planes[:,None]>>np.arange(4,dtype=np.uint8))&1)!=0
        pre=((upstream.pre_plane_activity.to_numpy()[:,None]>>np.arange(4,dtype=np.uint8))&1)!=0
        values=data[list(TRACK_INPUT)].to_numpy(dtype=float).reshape(len(data),4,4)
        if not np.isnan(values[~pre]).all() or not np.isfinite(values[active]).all() or np.any(values[...,0][active]<=0):
            raise ValueError("Invalid fitted plane magnitude support")
        if np.any(quality & ((active.sum(axis=1)<2)|~np.isin(3*active.sum(axis=1)-ndf,[5,6]))):
            raise ValueError("Track NDF disagrees with accepted plane support")
    if science is not None:
        if not science.columns.is_unique or tuple(science.columns) not in (science_columns(),science_columns(True)):
            raise ValueError("Invalid fitted science schema")
        aligned=_align_acquisition(frame,science,basename)
        if any(aligned[key].dtype!=np.float64 for key in RESIDUALS):
            raise ValueError("Invalid residual dtype")
        residuals=aligned[list(RESIDUALS)].to_numpy(dtype=float).reshape(len(data),6,4)
        if np.isinf(residuals).any() or (active is not None and np.any(np.isfinite(residuals)&~active[:,None,:])):
            raise ValueError("TimTrack residual outside accepted plane support")
    return z


