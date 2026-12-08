"""Strict essential Task 3 artifact boundary for detector/track reconstruction."""
import hashlib
import json

import numpy as np
import pandas as pd

from .essential_reconstruction import CONTRACT,reconstruction_input_activity,validate_task0
from .essential_plane import PLANE_COMPONENTS,plane_support,accepted_strip_inputs
from .essential_task3_boundary import PLANE_SCHEMA,validate_geometry
from .raw_activation import ACTIVITY_SCHEMA,validate_activity_patterns
from .empty_acquisition import ENVELOPE,acquisition_envelope
from .step1_shared import require_event_ids

EVENT_SCHEMA="reconstructed-event-pre-support-v1"
PLANE_COLUMNS=tuple(f"p{p}_{k}" for p in range(1,5) for k in PLANE_COMPONENTS)


def validate_task3(data,manifest,basename,station):
    attrs=data.attrs
    if manifest.get("task")!=3 or manifest.get("output")!=f"listed_{basename}.parquet":
        raise ValueError("Require completed essential Task 3 artifact")
    if manifest.get("contract")!=CONTRACT or attrs.get("essential_reconstruction_contract")!=CONTRACT:
        raise ValueError("Incompatible reconstruction contract")
    if manifest.get("activity_schema")!=ACTIVITY_SCHEMA or attrs.get("activity_schema")!=ACTIVITY_SCHEMA:
        raise ValueError("Incompatible activity schema")
    if manifest.get("magnitude_schema")!=PLANE_SCHEMA or attrs.get("essential_task3_magnitude_schema")!=PLANE_SCHEMA:
        raise ValueError("Incompatible plane magnitude schema")
    if data.shape[1]!=188 or not data.columns.is_unique or manifest["rows"]["coincidence"]!=len(data):
        raise ValueError("Invalid Task 3 row/schema contract")
    stages=attrs.get("reconstruction_provenance",{})
    if set(stages)!={"0","1","2","3"} or any(not v.get("generation_id") for v in stages.values()):
        raise ValueError("Incomplete Task 3 provenance")
    if stages["3"]["generation_id"]!=manifest["generation_id"] or stages["2"]["generation_id"]!=manifest["upstream_generation_id"]:
        raise ValueError("Task 3 generation mismatch")
    if not basename.startswith(f"mi0{station}") or attrs["task0_mapping"]["station"]!=station or manifest["config"]["station"]!=station:
        raise ValueError("Acquisition station mismatch")
    if attrs.get(ENVELOPE)!=acquisition_envelope(basename,"coincidence",data) or not attrs.get("acquisition_intervals_utc") or not data.acquisition_type.eq(1).all():
        raise ValueError("Invalid acquisition envelope or exposure")
    require_event_ids(data,source=basename)
    geometry=manifest["geometry"]
    if attrs["task3_geometry"]!=geometry or attrs["essential_task3_config"]!=manifest["config"]:
        raise ValueError("Task 3 config/geometry provenance mismatch")
    config_hash=hashlib.sha256(json.dumps({**manifest["config"],"geometry":geometry},sort_keys=True,default=str).encode()).hexdigest()
    if config_hash!=stages["3"]["effective_config_sha256"]:
        raise ValueError("Task 3 effective configuration hash mismatch")
    upstream=attrs["task2_geometry"]
    # Revalidate physical geometry rather than using a historical default Z.
    expected=validate_geometry({"geometry":upstream,"config":{"geometry_constants":{
        k:upstream[k] for k in ("y_mm","c_mm_ns","tdiff_to_x")}}})
    if geometry!=expected:
        raise ValueError("Task 3 geometry inconsistent with Task 2")
    if station=="0" and (upstream.get("source")!="simulation_param_hash" or not data.param_hash.eq(upstream["param_hash"]).all()):
        raise ValueError("Simulation geometry identity mismatch")
    validate_task0(data,attrs["task0_measurement_bounds"])
    for task,level,previous,dtype in ((1,"channel","column",np.uint32),(2,"strip","channel",np.uint16),(3,"plane","strip",np.uint8)):
        names=(f"pre_{level}_activity",f"passes_task_{task}",f"pos_{level}_activity")
        if any(n not in data or data[n].dtype!=dtype for n in names):
            raise ValueError(f"Invalid Task {task} masks")
        pre,conditions,pos=(data[n].to_numpy() for n in names)
        if task==3:
            for a in (pre,conditions,pos):
                plane_support(a,len(data))
        if not np.array_equal(pre,reconstruction_input_activity(data[f"pos_{previous}_activity"].to_numpy(),task)):
            raise ValueError(f"Task {task} PRE projection mismatch")
        if not np.array_equal(pos,pre&conditions):
            raise ValueError(f"Task {task} acceptance mismatch")
    validate_activity_patterns(data,3)
    accepted_strip_inputs(data,data.pos_strip_activity.to_numpy())
    if any(n not in data or data[n].dtype!=np.float64 for n in PLANE_COLUMNS):
        raise ValueError("Expected float64 plane magnitudes")
    values=data[list(PLANE_COLUMNS)].to_numpy().reshape(len(data),4,6)
    pre=plane_support(data.pre_plane_activity.to_numpy(),len(data))
    pos=plane_support(data.pos_plane_activity.to_numpy(),len(data))
    if not np.isnan(values[~pre]).all() or not np.isfinite(values[pos]).all() or np.any(values[...,0][pos]<=0):
        raise ValueError("Invalid plane magnitude support")
    return geometry


def load_data(source,station):
    if not source.name.startswith("listed_") or source.suffix!=".parquet":
        raise ValueError("Require essential listed_<acquisition>.parquet")
    basename=source.stem.removeprefix("listed_")
    manifest=json.loads((source.parent/"complete.json").read_text(encoding="utf-8"))
    data=pd.read_parquet(source)
    return data,validate_task3(data,manifest,basename,station)
