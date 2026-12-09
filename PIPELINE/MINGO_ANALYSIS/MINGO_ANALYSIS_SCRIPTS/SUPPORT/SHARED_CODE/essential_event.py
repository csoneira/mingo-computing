"""Event reconstruction operations, on explicit accepted plane membership."""
import numpy as np

from .essential_plane import plane_support, PLANE_COMPONENTS

PLANE_COLUMNS=tuple(f"p{p}_{k}" for p in range(1,5) for k in PLANE_COMPONENTS)
from .task4_fit_state import track_fit_state

CORE=("x","y","theta","phi","s","t0")


def accepted_plane_inputs(frame,pos,pre, *, track_only=False):
    """Boundary materializes constituent values; event PRE remains authoritative."""
    active=plane_support(pos,len(frame))
    if pre.dtype!=np.uint8 or pre.shape!=(len(frame),) or not np.array_equal(pre,active.any(axis=1).astype(np.uint8)):
        raise ValueError("Event PRE disagrees with accepted planes")
    names=(tuple(f"p{p}_{k}" for p in range(1,5) for k in ("qsum","tsum","xpos","ypos"))
           if track_only else PLANE_COLUMNS)
    values=frame[list(names)].to_numpy(dtype=float).reshape(len(frame),4,4 if track_only else 6)
    if not np.isfinite(values[active]).all() or np.any(values[...,0][active]<=0):
        raise ValueError("Invalid accepted plane magnitudes")
    return np.where(active[...,None],values,np.nan),active


def event_charge(values,active,pre):
    q=np.where(active,values[...,0],0.).sum(axis=1)
    return np.where(pre!=0,q,np.nan)


def event_and_fit_conditions(pre,charge,fits,eligible,detached_attempted,iterations,bounds):
    """Detector presence is independent of track success and kinematic cuts.

    The legacy Task 4 POS mask is the charge condition; successful fits
    additionally satisfy configured kinematic ranges and nonzero slowness.
    Preserve signed slowness and valid zero position/angles.
    """
    if pre.dtype!=np.uint8 or np.any(pre>1):
        raise ValueError("Expected one-bit event PRE")
    fit_values=fits[list(CORE)].to_numpy(dtype=float)
    attempted,successful=track_fit_state(eligible,detached_attempted,iterations,fit_values)
    condition=np.isfinite(charge)&(charge>0)
    if "event_charge" in bounds:
        lo,hi=bounds["event_charge"]
        condition&=(charge>=lo)&(charge<=hi)
    # Inactive events carry a neutral local condition; POS still zero.
    condition|=pre==0
    pos=pre&condition.astype(np.uint8)
    accepted=successful&(pos!=0)&(fit_values[:,4]!=0)
    for k in ("x","y","theta","phi","s"):
        if k in bounds:
            lo,hi=bounds[k]
            v=fits[k].to_numpy(dtype=float)
            accepted&=(v>=lo)&(v<=hi)
    return {"passes_task_4":condition.astype(np.uint8),"pos_event_activity":pos,
            "track_fit_eligible":eligible,"track_fit_attempted":attempted,
            "track_fit_successful":successful,"track_fit_accepted":accepted}
