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


def final_track_quality(x,y,t,z,active,parameters,successful,detached_valid,*,
                        fixed_speed,sigma_x,sigma_y,sigma_t,time_offset):
    """Weighted residual sum for the actual published (possibly combined) track.

    NDF is nominal: 3 observations per accepted plane minus 5 for a
    fixed-speed TimTrack-only solution, otherwise minus 6 (detached fits
    estimate slowness). A combined estimate is not necessarily a least-squares
    minimizer; do not interpret this as a calibrated p-value. Missing fits
    have NaN statistic and NDF; two-plane free fits have NDF=0.
    """
    x,y,t,z,active,parameters,successful,detached_valid=map(
        np.asarray,(x,y,t,z,active,parameters,successful,detached_valid))
    n=len(active)
    if (active.shape!=(n,4) or any(v.shape!=(n,4) for v in (x,y,t))
            or z.shape!=(4,) or parameters.shape!=(n,6)
            or successful.shape!=(n,) or detached_valid.shape!=(n,)
            or any(v.dtype!=bool for v in (active,successful,detached_valid))):
        raise ValueError("Invalid final track quality support")
    if (not np.isfinite([sigma_x,sigma_y,sigma_t,time_offset]).all()
            or min(sigma_x,sigma_y,sigma_t)<=0):
        raise ValueError("Invalid final track quality weights")
    chi=np.full(n,np.nan,dtype=float)
    ndf=np.full(n,np.nan,dtype=float)
    rows=np.flatnonzero(successful)
    if len(rows):
        x0,y0,t0,s,xp,yp=parameters[rows].T
        a=active[rows]
        if (np.any(a.sum(axis=1)<2) or not np.isfinite(parameters[rows]).all()
                or not all(np.isfinite(v[rows][a]).all() for v in (x,y,t))):
            raise ValueError("Invalid successful track measurements")
        kz=np.sqrt(1+xp*xp+yp*yp)
        rx=(x[rows]-(x0[:,None]+xp[:,None]*z))/sigma_x
        ry=(y[rows]-(y0[:,None]+yp[:,None]*z))/sigma_y
        rt=(t[rows]-(t0[:,None]+time_offset+s[:,None]*kz[:,None]*z))/sigma_t
        chi[rows]=np.where(a,rx*rx+ry*ry+rt*rt,0.).sum(axis=1)
        ndf[rows]=3*a.sum(axis=1)-np.where(detached_valid[rows] | (not fixed_speed),6,5)
        if not np.isfinite(chi[rows]).all() or np.any(ndf[rows]<0):
            raise ValueError("Invalid final track statistic")
    return chi,ndf
