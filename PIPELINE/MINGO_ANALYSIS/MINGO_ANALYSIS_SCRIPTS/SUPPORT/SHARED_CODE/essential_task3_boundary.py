"""Strict input boundary for essential plane reconstruction."""
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.constants import c

from .essential_geometry import DIGITAL_TWIN_INTERSTRIP_GAP_MM, transverse_strip_geometry
from .essential_reconstruction import CONTRACT, reconstruction_input_activity, validate_task0
from .essential_strip import STRIP_KEYS, STRIP_COMPONENTS, strip_support
from .input_file_config import validate_detector_z
from .raw_activation import ACTIVITY_SCHEMA, validate_activity_patterns
from .empty_acquisition import ENVELOPE, acquisition_envelope
from .step1_shared import require_event_ids

STRIP_SCHEMA = "calibrated-strip-pre-support-v1"
PLANE_SCHEMA = "reconstructed-plane-pre-support-v1"


def validate_geometry(manifest):
    """Use the user-confirmed layout, and inherit the actual upstream Z and scale."""
    geometry=manifest["geometry"]
    centers,widths=transverse_strip_geometry(narrow_mm=63.,wide_mm=98.,
        gap_mm=DIGITAL_TWIN_INTERSTRIP_GAP_MM)
    if not np.array_equal(np.asarray(geometry["y_mm"],dtype=float),centers):
        raise ValueError("Task 2 geometry does not match the physical 1 mm layout")
    constants={k:geometry[k] for k in ("y_mm","c_mm_ns","tdiff_to_x")}
    if manifest["config"]["geometry_constants"]!=constants:
        raise ValueError("Task 2 geometry constants disagree with configuration")
    z=validate_detector_z(geometry["z_mm"],source="Task 2 geometry")
    if z[0]!=0 or not np.all(np.diff(z)>0):
        raise ValueError("Require normalized ordered detector z")
    scale=float(geometry["tdiff_to_x"])
    if not np.isfinite(scale) or scale<=0 or float(geometry["c_mm_ns"])!=c/1e6:
        raise ValueError("Invalid Task 2 propagation constants")
    source_hash=geometry.get("source_sha256","")
    if not isinstance(source_hash,str) or len(source_hash)!=64 or any(ch not in "0123456789abcdef" for ch in source_hash):
        raise ValueError("Missing or invalid geometry source hash")
    return {**geometry,"widths_mm":widths.tolist(),
        "interstrip_gap_mm":DIGITAL_TWIN_INTERSTRIP_GAP_MM,
        "transverse_geometry_policy":"digital-twin-1mm-v1"}


def validate_task2(data,manifest,basename,station):
    """Validate metadata and numerical support, without re-estimating calibration."""
    attrs=data.attrs
    if manifest.get("task")!=2 or manifest.get("output")!=f"calibrated_{basename}.parquet":
        raise ValueError("Not a completed Task 2 artifact")
    if manifest.get("contract")!=CONTRACT or attrs.get("essential_reconstruction_contract")!=CONTRACT:
        raise ValueError("Incompatible essential reconstruction contract")
    if manifest.get("activity_schema")!=ACTIVITY_SCHEMA or attrs.get("activity_schema")!=ACTIVITY_SCHEMA:
        raise ValueError("Incompatible activity schema")
    if manifest.get("magnitude_schema")!=STRIP_SCHEMA or attrs.get("essential_task2_magnitude_schema")!=STRIP_SCHEMA:
        raise ValueError("Incompatible strip magnitude schema")
    if not data.columns.is_unique or data.shape[1]!=160:
        raise ValueError("Expected the essential 160-column Task 2 schema")
    stamps=attrs.get("reconstruction_provenance",{})
    if set(stamps)!={"0","1","2"} or any(not v.get("generation_id") for v in stamps.values()):
        raise ValueError("Incomplete Task 2 provenance")
    for key,field in (("1","upstream_generation_id"),("2","generation_id")):
        if stamps[key]["generation_id"]!=manifest.get(field):
            raise ValueError(f"Task {key} generation mismatch")
    if manifest.get("rows",{}).get("coincidence")!=len(data):
        raise ValueError("Task 2 row count mismatch")
    if (not basename.startswith(f"mi0{station}") or
        attrs.get("task0_mapping",{}).get("station")!=station or
        manifest["config"]["station"]!=station):
        raise ValueError("Acquisition station mismatch")
    if attrs.get(ENVELOPE)!=acquisition_envelope(basename,"coincidence",data):
        raise ValueError("Acquisition envelope mismatch")
    if not attrs.get("acquisition_intervals_utc") or not data["acquisition_type"].eq(1).all():
        raise ValueError("Missing exposure or noncoincidence events")
    require_event_ids(data,source=basename)
    if (attrs.get("task2_geometry")!=manifest["geometry"] or
        attrs.get("essential_task2_calibration")!=manifest["calibration"]):
        raise ValueError("Task 2 calibration or geometry provenance mismatch")
    digest=hashlib.sha256(json.dumps({**manifest["config"],"geometry":manifest["geometry"]},
                                  sort_keys=True,default=str).encode()).hexdigest()
    if digest!=stamps["2"].get("effective_config_sha256"):
        raise ValueError("Task 2 effective config hash mismatch")
    geometry=validate_geometry(manifest)
    if station=="0":
        if geometry.get("source")!="simulation_param_hash":
            raise ValueError("Missing simulation geometry provenance")
        hashes=data["param_hash"].dropna().unique()
        if len(hashes)!=1 or str(hashes[0])!=geometry.get("param_hash"):
            raise ValueError("Simulation parameter identity mismatch")
    elif geometry.get("source")!="run_configuration" or not geometry.get("configuration"):
        raise ValueError("Missing physical run geometry provenance")
    calibration=manifest["calibration"]
    for key in ("qf_pedestal","qb_pedestal","tdif_offset_ns","tsum_offset_ns"):
        values=np.asarray(calibration[key],dtype=float)
        if values.shape!=(4,4) or not np.isfinite(values).all():
            raise ValueError(f"Invalid Task 2 calibration matrix: {key}")
    if calibration["tsum_fit"]["connected_components"]!=1:
        raise ValueError("Disconnected timing calibration")
    validate_task0(data,attrs["task0_measurement_bounds"])
    for task,level,previous,dtype in ((1,"channel","column",np.uint32),(2,"strip","channel",np.uint16)):
        names=(f"pre_{level}_activity",f"passes_task_{task}",f"pos_{level}_activity")
        if any(n not in data or data[n].dtype!=dtype for n in names):
            raise ValueError(f"Invalid Task {task} masks")
        pre,conditions,pos=(data[n].to_numpy() for n in names)
        if not np.array_equal(pre,reconstruction_input_activity(data[f"pos_{previous}_activity"].to_numpy(),task)):
            raise ValueError(f"Task {task} PRE projection mismatch")
        if not np.array_equal(pos,pre&conditions):
            raise ValueError(f"Task {task} acceptance mismatch")
    validate_activity_patterns(data,2)
    names=[f"p{p}_s{s}_{name}_cal" for p,s in STRIP_KEYS for name in STRIP_COMPONENTS]
    if any(n not in data or data[n].dtype!=np.float64 for n in names):
        raise ValueError("Expected float64 calibrated strip magnitudes")
    values=data[names].to_numpy().reshape(len(data),16,4)
    pre=strip_support(data.pre_strip_activity.to_numpy(),len(data))
    pos=strip_support(data.pos_strip_activity.to_numpy(),len(data))
    if not np.isnan(values[~pre]).all():
        raise ValueError("Inactive strip PRE values must be NaN")
    if not np.isfinite(values[pos]).all() or np.any(values[...,0][pos]<=0):
        raise ValueError("Invalid accepted strip magnitudes")
    return geometry


def load_data(source,station):
    if not source.name.startswith("calibrated_") or source.suffix!=".parquet":
        raise ValueError("Require essential calibrated_<acquisition>.parquet")
    basename=source.stem.removeprefix("calibrated_")
    manifest=json.loads((source.parent/"complete.json").read_text(encoding="utf-8"))
    data=pd.read_parquet(source)
    geometry=validate_task2(data,manifest,basename,station)
    return data,geometry
