"""Resolve only the current essential Task 2 numerical configuration.

All five calibration families share make or file mode, including strip-local
slewing. Unsupported mixed modes fail explicitly, never fall back.
"""
from pathlib import Path
import numpy as np
import yaml

from .reconstruction_config import resolve_step1_effective_task_config
from .essential_geometry import PHYSICS_CONFIG, load_physics
from .task2_calibration_support import CALIBRATION_MODES, resolve_station_mode
from .essential_strip import STRIP_COMPONENTS, _relation_bounds, _range

STATION_KEYS = {"min","max","left","right","qsum_left","qsum_right","tsum_left","tsum_right"}


def _mapping(path):
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(f"{path}: expected YAML mapping")
    return value


def _resolve_station(value, station, key=None):
    if isinstance(value,dict):
        return {k:_resolve_station(v,station,k) for k,v in value.items()}
    if isinstance(value,list) and key in STATION_KEYS:
        return value[int(station)]
    return value


def _enabled(section):
    enabled=section["enabled"]
    if not isinstance(enabled,bool):
        raise ValueError("Calibration enabled flag must be Boolean")
    return enabled


def _window(section,lo,hi):
    return _range([section[lo],section[hi]],lo).tolist()


def _symmetric(section,key):
    limit=float(section[key])
    if not np.isfinite(limit) or limit<0:
        raise ValueError(f"Invalid absolute calibration threshold {key}")
    return [-limit,limit]


def _relation_limits(config):
    """Resolve relation-specific settings; archived configs may use legacy defaults."""
    strict = config.get("essential_require_explicit_relations", False)
    if type(strict) is not bool:
        raise ValueError("essential_require_explicit_relations must be Boolean")
    values={}
    if strict:
        keys = ("q_sum_sum_left", "q_sum_sum_right", "q_sum_dif_threshold", "q_dif_sum_threshold", "q_dif_dif_threshold", "t_sum_sum_left", "t_sum_sum_right", "t_sum_dif_threshold", "t_dif_sum_threshold", "t_dif_dif_threshold")
        for relation, alias in (("same_strip", "strip"), ("same_plane", "plane"), ("any", "detector")):
            row = {}
            for key in keys:
                name = f"strip_combination_{alias}_{key}"
                if name not in config or config[name] is None or config[name] == "":
                    raise ValueError(f"Missing explicit relation limit: {name}")
                row[key] = float(config[name])
            values[relation] = row
        _relation_bounds(values)
        return values
    for relation,alias in (("same_strip","strip"),("same_plane","plane"),("any","detector")):
        self_pair=relation=="same_strip"
        defaults={
            "q_sum_sum_left":config["Q_sum_left_cal"] if self_pair else config["Q_sum_semisum_left"],
            "q_sum_sum_right":config["Q_sum_right_cal"] if self_pair else config["Q_sum_semisum_right"],
            "q_sum_dif_threshold":0 if self_pair else config["Q_sum_semidiff_abs"],
            "q_dif_sum_threshold":config["Q_dif_cal_threshold"] if self_pair else config["q_dif_abs"],
            "q_dif_dif_threshold":0 if self_pair else config["q_dif_abs"],
            "t_sum_sum_left":config["T_sum_left_pre_cal"],
            "t_sum_sum_right":config["T_sum_right_pre_cal"],
            "t_sum_dif_threshold":0 if self_pair else config["T_sum_corrected_dif_abs"],
            "t_dif_sum_threshold":config["T_dif_cal_threshold"],
            "t_dif_dif_threshold":0 if self_pair else config["T_dif_cal_threshold"],
        }
        row={}
        for key,default in defaults.items():
            value=config.get(f"strip_combination_{alias}_{key}",default)
            if value is None or value=="":
                value=default
            row[key]=None if value is None else float(value)
        values[relation]=row
    _relation_bounds(values)
    return values


def load_config(directory,station,physics_path=PHYSICS_CONFIG):
    directory=Path(directory)
    source=directory/"config_task_2.yaml"
    config=_mapping(source)
    parameters=directory/"config_parameters_task_2.csv"
    filters=directory/config["filter_parameter_config_csv"]
    plot_params=directory/config.get("plot_parameter_config_csv","config_plot_parameters_task_2.csv")
    river_path=directory/config["essential_calibration_subsample_config_yaml"]
    required=[source,parameters,filters,river_path]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    config=resolve_step1_effective_task_config(
        config,station_id=station,task_number=2,config_root=directory.parent,
        parameter_config_file_path=parameters,
        fallback_parameter_config_file_path=directory.parent/"config_parameters.csv",
        plot_parameter_config_file_path=plot_params,
        filter_parameter_config_file_path=filters,
        use_filter_parameter_config=config["use_filter_parameter_config"],
    )
    modes={k:resolve_station_mode(config[k],station) for k in CALIBRATION_MODES}
    if set(modes.values()) not in ({"make"},{"file"}):
        raise ValueError("Essential Task 2 requires all calibration families make or all file")
    calibration_file=None
    if set(modes.values())=={"file"}:
        path=config.get("essential_calibration_file")
        if not isinstance(path,str) or not path:
            raise ValueError("File mode requires explicit essential_calibration_file")
        calibration_file=str((directory/path).resolve())
    if not config["slewing_correction"] or not config["apply_slewing_correction_from_pair_fit"]:
        raise ValueError("Experimental Task 2 requires active strip-local slewing")
    # The guide owns grouping. This loader resolves numerical settings only.
    river=_resolve_station(_mapping(river_path),station)
    if river["version"]!=3:
        raise ValueError("Expected calibration river version 3")
    main=river["main_subsample"]
    flow=river["calibration_flow"]
    for name in ("charge_pedestal","t_dif","qfb","q_tdif","t_sum","slewing"):
        stage=flow[name]
        if not _enabled(stage) or stage["application_mask"]!={"active_strip":True}:
            raise ValueError(f"Unsupported calibration stage/application policy: {name}")
    pedestal=flow["charge_pedestal"]
    if pedestal["production_offset_method"]!="three_strip_crosstalk_sigmoid":
        raise ValueError("Only production three-strip sigmoid pedestal supported")
    candidate=pedestal["crosstalk_center_diagnostic"]
    if not _enabled(candidate) or candidate["offset_candidate_strip_count"]!=3:
        raise ValueError("Expected enabled three-strip pedestal fit")
    if _enabled(flow["qfb"]["post_application_filter"]):
        raise ValueError("Unexpected QFB post-application filter")
    charge=main["preprocessing"]["charge_zeroing"]
    row_topology=main["row_filters"]["topology"]
    raw_tsum=main["row_filters"]["raw_tsum"]
    def post(stage,lo,hi=None):
        f=flow[stage]["post_application_filter"]
        if not _enabled(f):
            return None
        return _symmetric(f,lo) if hi is None else _window(f,lo,hi)
    qfb=flow["qfb"]
    qtdif=flow["q_tdif"]
    tfit=flow["t_sum"]["fit_mask"]
    gate=river["working_sample"]["final_calibrated_strip_gate"]
    physics=load_physics(physics_path)
    return {
        "station":station,"calibration_modes":modes,"calibration_file":calibration_file,
        "charge_bounds":{k:_window(charge[k],"min","max") for k in ("channel","strip","plane","detector")} if _enabled(charge) else None,
        "topology":{k:row_topology[k] for k in ("plane_combination","strip_topology")} if _enabled(row_topology) else None,
        "raw_tsum_bounds":_window(raw_tsum,"left","right") if _enabled(raw_tsum) else None,
        "pedestal":{"charge_range":_range(candidate["charge_range_adc"],"pedestal range").tolist(),
                    "historical_medians":pedestal["fallback_medians_by_station"][station]},
        "tdif":{"fit_topology":flow["t_dif"]["fit_mask"],
                "relative_threshold":float(config["calibrate_strip_T_dif_T_rel_th"]),
                "absolute_threshold":float(config["calibrate_strip_T_dif_T_abs_th"])},
        "qfb":{"predictor":"qsum","fit_config":qfb["fit_mask"],"degree":int(qfb["polynomial_degree"]),
               "x_bounds":_window(qfb["fit_mask"],"qsum_left","qsum_right"),
               "y_bounds":_window(qfb["fit_mask"],"qdif_left","qdif_right"),
               "residual_abs_max":float(qfb["fit_mask"]["residual_abs_max"])},
        "qtdif":{"predictor":"tdif","fit_config":qtdif["fit_mask"],"degree":int(qtdif["polynomial_degree"]),
                 "x_bounds":_window(qtdif["fit_mask"],"tdif_left","tdif_right"),
                 "y_bounds":_symmetric(qtdif["fit_mask"],"qdif_abs_max"),
                 "residual_abs_max":float(qtdif["fit_mask"]["residual_abs_max"])},
        "tsum_topology":{k:tfit[k] for k in ("plane_combination","strip_topology")},
        "tsum":{"use_high_common_charge_cut":tfit["use_high_common_charge_cut"],
                "q_cut_quantiles":tfit["high_common_charge_quantiles"],
                "min_events_per_pair":int(tfit["minimum_events_per_pair"]),
                "min_events_per_q_cut":int(tfit["minimum_events_per_charge_cut"]),
                "gaussian_tail_probability":float(config["CRT_gaussian_fit_quantile"])},
        "slewing_topology":flow["slewing"]["fit_mask"],
        "slewing":{"degree":int(config["slewing_per_channel_poly_degree"]),
                   "use_log_qsum":config["slewing_use_log_qsum"]},
        "outside_domain_mode":config["slewing_per_channel_outside_domain"],
        "post_pedestal":post("charge_pedestal","qsum_left","qsum_right"),
        "post_tdif":post("t_dif","tdif_abs_max"),
        "post_qtdif":post("q_tdif","qdif_abs_max"),
        "post_tsum":post("t_sum","tsum_left","tsum_right"),
        "geometry_constants":{k:physics[k] for k in ("y_mm","c_mm_ns","tdiff_to_x")},
        "gate_limits":{k:_window(gate["limits"][k],"min","max") for k in STRIP_COMPONENTS} if _enabled(gate) else None,
        "relation_limits":_relation_limits(config),
    }
