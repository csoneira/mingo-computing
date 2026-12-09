"""Effective Task 4 scientific configuration; no runtime/plot state."""
import hashlib
from pathlib import Path

import numpy as np
import yaml

from .reconstruction_config import resolve_step1_effective_task_config


def load_config(directory,station,geometry):
    directory=Path(directory)
    source=directory/"config_task_4.yaml"
    params=directory/"config_parameters_task_4.csv"
    filters=directory/"config_filter_parameters_task_4.csv"
    plots=directory/"config_plot_parameters_task_4.csv"
    cfg=yaml.safe_load(source.read_text())
    if not isinstance(cfg,dict):
        raise ValueError("Require Task 4 configuration")
    required=[source,params,filters]
    for p in required:
        if not p.is_file():
            raise FileNotFoundError(p)
    cfg=resolve_step1_effective_task_config(cfg,station_id=station,task_number=4,
        config_root=directory.parents[3],parameter_config_file_path=params,
        fallback_parameter_config_file_path=directory.parent/"config_parameters.csv",
        plot_parameter_config_file_path=plots,filter_parameter_config_file_path=filters,
        use_filter_parameter_config=cfg.get("use_filter_parameter_config",True))
    # The guide owns grouping. This loader resolves numerical settings only.
    if int(cfg["n_planes_timtrack"])!=4:
        raise ValueError("Require four-plane detector")
    if cfg["fit_method"] not in ("detached","timtrack","both") or not isinstance(cfg["fixed_speed"],bool):
        raise ValueError("Invalid fit method/speed policy")
    def positive(key):
        v=float(cfg[key])
        if not np.isfinite(v) or v<=0:
            raise ValueError(f"Invalid Task 4 parameter {key}")
        return v
    def integer(key):
        v=positive(key)
        if int(v)!=v:
            raise ValueError(f"Expected integer {key}")
        return int(v)
    scale=positive("strip_speed_factor_of_c")*geometry["c_mm_ns"]
    if not np.isclose(scale,geometry["tdiff_to_x"],rtol=1e-12,atol=0):
        raise ValueError("Task 4 propagation scale differs from Task 2/3")
    # Match the actual legacy event filter: only explicit detector ranges
    # activate a range; the generic old keys supply a missing endpoint.
    defaults={"event_charge":(cfg.get("charge_plot_limit_left",0.),cfg.get("charge_plot_event_limit_right",cfg.get("charge_plot_limit_right",400.))),
        "x":(-abs(float(cfg.get("det_pos_filter",200.))),abs(float(cfg.get("det_pos_filter",200.)))),
        "y":(-abs(float(cfg.get("det_pos_filter",200.))),abs(float(cfg.get("det_pos_filter",200.)))),
        "s":(cfg.get("det_slowness_filter_left",-.02),cfg.get("det_slowness_filter_right",.03)),
        "theta":(cfg.get("det_theta_left_filter",0.),cfg.get("det_theta_right_filter",1.5708)),
        "phi":(-abs(float(cfg.get("det_phi_filter_abs",3.141592))),abs(float(cfg.get("det_phi_filter_abs",3.141592))))}
    bounds={}
    for key,(default_lo,default_hi) in defaults.items():
        lo=cfg.get(f"event_combination_detector_{key}_left")
        hi=cfg.get(f"event_combination_detector_{key}_right")
        if lo is None and hi is None:
            continue
        limits=[float(default_lo if lo is None else lo),float(default_hi if hi is None else hi)]
        if not np.isfinite(limits).all() or limits[0]>limits[1]:
            raise ValueError(f"Invalid detector filter {key}")
        bounds[key]=limits
    d0,cut=positive("d0"),positive("cocut")
    if d0<=cut:
        raise ValueError("TimTrack initial distance must exceed convergence cut")
    loo=cfg['res_ana_removing_planes']
    if not isinstance(loo,bool) or cfg['tt_loo_mode'] not in ('single_step','iterative'):
        raise ValueError('Invalid TimTrack LOO policy')
    for key,default in (('tt_loo_iter_max',cfg['iter_max']),('tt_loo_cocut',cfg['cocut'])):
        if cfg.get(key) is None:
            cfg[key]=default
    if not np.isfinite(float(cfg['tt_loo_cocut'])) or float(cfg['tt_loo_cocut'])<0:
        raise ValueError('Invalid LOO convergence cut')
    cfg.setdefault('tt_seed_slope_abs_max',5.)
    # Retain scientific residuals, not runtime plots or profiling products.
    sources=required+[plots]+[directory.parent/f"TASK_{k}"/f"config_parameters_task_{k}.csv" for k in (1,2,3)]
    hashes={str(p.relative_to(directory.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources if p.is_file()}
    return {"station":station,"source_sha256":hashes,"fit_method":cfg["fit_method"],"fixed_speed":cfg["fixed_speed"],
        "sc":1/(positive("beta")*geometry["c_mm_ns"]),"ss":1/scale,"lenx":positive("strip_length"),
        "anc_sx":scale*positive("anc_std"),"anc_sy":positive("anc_sy"),"anc_sz":positive("anc_sz"),"anc_sts":positive("anc_sts"),
        "d0":d0,"cocut":cut,"iter_max":integer("iter_max"),
        "det_executions":integer("number_of_det_executions"),"tim_executions":integer("number_of_tt_executions"),
        "seed_slope_abs_max":positive("tt_seed_slope_abs_max"),
        "loo":loo,"loo_mode":cfg["tt_loo_mode"],"loo_every_n":integer("tt_loo_every_n"),
        "loo_iter_max":integer("tt_loo_iter_max"),"loo_cocut":float(cfg["tt_loo_cocut"]),
        "bounds":bounds}
