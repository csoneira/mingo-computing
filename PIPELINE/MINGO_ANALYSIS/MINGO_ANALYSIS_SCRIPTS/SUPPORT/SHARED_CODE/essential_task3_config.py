"""Resolve only essential Task 3 reconstruction settings and actual legacy limits."""
import hashlib
from pathlib import Path

import numpy as np
import yaml

from .reconstruction_config import resolve_step1_effective_task_config


def _number(config, keys, default):
    for key in keys:
        value = config.get(key)
        if value is not None and value != "":
            result = float(value)
            if not np.isfinite(result):
                raise ValueError(f"Nonfinite Task 3 parameter: {key}")
            return result
    return float(default)


def _legacy_limit(config, key, suffix, default, aliases=()):
    return _number(config, (key, *aliases,
        *(f"plane_combination_{relation}_{suffix}" for relation in ("plane", "same_plane", "self"))),
        default)


def relation_limits(config):
    """Match the consumed relation-specific bounds, not unused generic CSV keys."""
    qlo = _legacy_limit(config,"Q_RPC_left","q_sum_sum_left",0.)
    qhi = _legacy_limit(config,"Q_RPC_right","q_sum_sum_right",800.)
    qdif = abs(_legacy_limit(config,"Q_dif_RPC_abs","q_dif_sum_threshold",4.,("Q_dif_RPC_right",)))
    tlo = _legacy_limit(config,"T_sum_RPC_left","t_sum_sum_left",-25.)
    thi = _legacy_limit(config,"T_sum_RPC_right","t_sum_sum_right",25.)
    tdif = abs(_legacy_limit(config,"T_dif_RPC_abs","t_dif_sum_threshold",.8,("T_dif_RPC_right",)))
    y = abs(_legacy_limit(config,"Y_RPC_abs","y_sum_right",200.,("Y_RPC_right",)))
    def relation(prefix):
        def f(suffix, default):
            return _number(config,(f"plane_combination_{prefix}_{suffix}",),default)
        q,t = abs(f("q_dif_sum_threshold",qdif)),abs(f("t_dif_sum_threshold",tdif))
        return {
            "qsum":[f("q_sum_sum_left",qlo),f("q_sum_sum_right",qhi)],
            "qdif":[-q,q],
            "tsum":[f("t_sum_sum_left",tlo),f("t_sum_sum_right",thi)],
            "tdif":[-t,t],
            "ypos":[f("y_sum_left",-y),f("y_sum_right",y)],
        }
    def detector(suffix,default):
        return abs(_number(config,(f"plane_combination_detector_{suffix}",),default))
    own=relation("plane")
    means=relation("detector")
    differences={"qsum":detector("q_sum_dif_threshold",qhi),
                 "qdif":detector("q_dif_dif_threshold",qdif),
                 "tsum":detector("t_sum_dif_threshold",max(abs(tlo),abs(thi))),
                 "tdif":detector("t_dif_dif_threshold",tdif),
                 "ypos":detector("y_dif_threshold",y)}
    for bounds in (own,means):
        if any(lo>hi for lo,hi in bounds.values()):
            raise ValueError("Reversed Task 3 relation interval")
    return {"self_bounds":own,"pair_mean_bounds":means,"pair_abs_differences":differences}


def load_config(directory,station):
    directory=Path(directory)
    source=directory/"config_task_3.yaml"
    config=yaml.safe_load(source.read_text(encoding="utf-8"))
    if not isinstance(config,dict):
        raise ValueError("Require Task 3 YAML mapping")
    parameters=directory/"config_parameters_task_3.csv"
    filters=directory/config["filter_parameter_config_csv"]
    plot_params=directory/config.get("plot_parameter_config_csv","config_plot_parameters_task_3.csv")
    required=[source,parameters,filters]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    config=resolve_step1_effective_task_config(config,station_id=station,task_number=3,
        config_root=directory.parents[3],parameter_config_file_path=parameters,
        fallback_parameter_config_file_path=directory.parent/"config_parameters.csv",
        plot_parameter_config_file_path=plot_params,filter_parameter_config_file_path=filters)
    if int(config["joined_analysis_files"])!=1:
        raise ValueError("Essential Task 3 accepts one acquisition")
    weighted=config["weighted_by_charge_for_plane_tsum_and_tdif"]
    charge_weighted=config["y_new_method"]
    if not isinstance(weighted,bool) or not isinstance(charge_weighted,bool):
        raise ValueError("Require explicit Boolean plane estimator settings")
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in required+[plot_params] if p.is_file()}
    return {"station":station,"source_sha256":hashes,"weighted":weighted,
            "charge_weighted_y":charge_weighted,"filter":relation_limits(config)}
