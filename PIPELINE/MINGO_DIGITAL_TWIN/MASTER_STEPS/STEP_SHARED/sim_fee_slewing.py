"""Explicit, reproducible strip-common FEE time walk in ns.

The argument is the mean of the two measured ToT widths before electronic
charge pedestals, on complete threshold-surviving strips. Equal endpoint
shifts isolate the Tsum response without injecting a Tdif response.
"""
import numpy as np


def resolve_slewing(config):
    if config is None:
        return {"model":"none"}
    if not isinstance(config,dict):
        raise ValueError("slewing must be a mapping")
    model=config.get("model")
    if model=="none" and set(config)=={"model"}:
        return {"model":"none"}
    keys={"model","slope_ns","pivot_tot_ns","min_tot_ns","max_tot_ns"}
    if model!="strip_common_log1p_tot_v1" or set(config)!=keys:
        raise ValueError("Unknown or incomplete slewing model")
    values={k:float(config[k]) for k in keys-{"model"}}
    lo,hi,pivot=(values[k] for k in ("min_tot_ns","max_tot_ns","pivot_tot_ns"))
    if not np.isfinite(list(values.values())).all() or not 0<=lo<=pivot<=hi or lo>=hi or values["slope_ns"]>0:
        raise ValueError("Invalid slewing parameters")
    return {"model":model,**values}


def slew_delay(qf,qb,tf,tb,config):
    qf,qb,tf,tb=map(lambda x:np.asarray(x,dtype=float),(qf,qb,tf,tb))
    if not qf.shape==qb.shape==tf.shape==tb.shape:
        raise ValueError("Mismatched endpoint arrays")
    delay=np.zeros(qf.shape,dtype=float)
    if config["model"]=="none":
        return delay
    active=np.isfinite(qf)&np.isfinite(qb)&np.isfinite(tf)&np.isfinite(tb)&(qf>0)&(qb>0)
    q=(qf[active]+qb[active])/2
    q=np.clip(q,config["min_tot_ns"],config["max_tot_ns"])
    delay[active]=config["slope_ns"]*(np.log1p(q)-np.log1p(config["pivot_tot_ns"]))
    return delay


def apply_slewing(frame,config):
    config=resolve_slewing(config)
    if config["model"]=="none":
        return frame
    out=frame.copy()
    for p in range(1,5):
        for s in range(1,5):
            tf,tb,qf,qb=(f"{key}_{p}_s{s}" for key in ("T_front","T_back","Q_front","Q_back"))
            names=(qf,qb,tf,tb)
            if not any(k in out for k in names):
                continue
            if not all(k in out for k in names):
                raise ValueError("Incomplete strip endpoint schema")
            delay=slew_delay(*(out[k].to_numpy(dtype=float) for k in names),config)
            for k in (tf,tb):
                out[k]=out[k].to_numpy(dtype=float)+delay
    return out
