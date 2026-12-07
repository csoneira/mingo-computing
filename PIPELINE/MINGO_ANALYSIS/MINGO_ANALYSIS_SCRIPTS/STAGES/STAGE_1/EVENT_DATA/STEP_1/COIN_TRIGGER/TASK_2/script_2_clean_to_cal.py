#!/usr/bin/env python3
"""Experimental essential coincidence Task 2. Explicit input and scratch output."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from uuid import uuid4

import numpy as np
import pandas as pd

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    CONTRACT, reconstruction_input_activity, validate_task0,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    ACTIVITY_SCHEMA, activity_patterns, validate_activity_patterns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import (
    STRIP_KEYS, STRIP_COMPONENTS, strip_magnitudes, strip_filter_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_calibration import endpoints
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task2_flow import calibrate_strips
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task2_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.input_file_config import (
    select_input_file_configuration,select_closest_valid_z_configuration,validate_detector_z,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.simulated_data_utils import (
    load_simulated_z_positions,load_simulated_z_positions_for_file,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import ENVELOPE,acquisition_envelope
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    atomic_write_parquet,capture_event_population,reconstruction_input_metadata,
    stamp_reconstruction_artifact,validate_event_population,
)

DEFAULT_CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2"


def load_data(source,station):
    if not source.name.startswith("cleaned_") or source.suffix!=".parquet":
        raise ValueError("Require essential cleaned_<acquisition>.parquet")
    basename=source.stem.removeprefix("cleaned_")
    manifest=json.loads((source.parent/"complete.json").read_text(encoding="utf-8"))
    data=pd.read_parquet(source)
    attrs=data.attrs
    if manifest.get("task")!=1 or manifest.get("output")!=source.name:
        raise ValueError("Not a completed Task 1 artifact")
    if manifest.get("contract")!=CONTRACT or attrs.get("essential_reconstruction_contract")!=CONTRACT:
        raise ValueError("Incompatible essential reconstruction contract")
    if manifest.get("activity_schema")!=ACTIVITY_SCHEMA or attrs.get("activity_schema")!=ACTIVITY_SCHEMA:
        raise ValueError("Incompatible activity projection schema")
    stamps=attrs.get("reconstruction_provenance",{})
    if set(stamps)!={"0","1"}:
        raise ValueError("Expected exactly Task 0 and Task 1 provenance")
    for key,field in (("0","upstream_generation_id"),("1","generation_id")):
        if not manifest.get(field) or stamps[key].get("generation_id")!=manifest[field]:
            raise ValueError(f"Task {key} generation mismatch")
    if manifest.get("rows",{}).get("coincidence")!=len(data):
        raise ValueError("Task 1 row count mismatch")
    if (not basename.startswith(f"mi0{station}") or
        attrs.get("task0_mapping",{}).get("station")!=station or
        manifest["config"]["station"]!=station):
        raise ValueError("Acquisition station mismatch")
    if attrs.get(ENVELOPE)!=acquisition_envelope(basename,"coincidence",data):
        raise ValueError("Acquisition envelope mismatch")
    if not attrs.get("acquisition_intervals_utc") or not data["acquisition_type"].eq(1).all():
        raise ValueError("Missing exposure or noncoincidence events")
    if attrs.get("essential_task1_relation_limits")!=manifest["config"]["relation_limits"]:
        raise ValueError("Task 1 effective configuration mismatch")
    validate_task0(data,attrs["task0_measurement_bounds"])
    names=("pre_channel_activity","passes_task_1","pos_channel_activity")
    if any(n not in data or data[n].dtype!=np.uint32 for n in names):
        raise ValueError("Task 1 requires three uint32 masks")
    pre,conditions,pos=(data[n].to_numpy() for n in names)
    if not np.array_equal(pre,reconstruction_input_activity(data["pos_column_activity"].to_numpy(),1)):
        raise ValueError("Task 1 PRE disagrees with Task 0 POS")
    if not np.array_equal(pos,pre&conditions):
        raise ValueError("Task 1 POS disagrees with PRE AND filter")
    validate_activity_patterns(data,1)
    return data


def resolve_geometry(data,source,station,run_config,simulation_registry,constants):
    """No assumed z positions. Keep the actual source and its content hash."""
    if station=="0":
        if simulation_registry is None:
            raise ValueError("Station 0 requires --simulation-registry")
        hashes=data["param_hash"].dropna().unique()
        if len(hashes)!=1 or not str(hashes[0]):
            raise ValueError("Expected one recorded simulation parameter hash")
        param_hash=str(hashes[0])
        basename=source.stem.removeprefix("cleaned_")
        z,file_hash=load_simulated_z_positions_for_file(basename,simulation_registry)
        if file_hash is not None and file_hash!=param_hash:
            raise ValueError("Simulation registry file/hash conflict")
        if z is None:
            z=load_simulated_z_positions(param_hash,simulation_registry)
        provenance={"source":"simulation_param_hash","param_hash":param_hash,
                    "source_sha256":hashlib.sha256(simulation_registry.read_bytes()).hexdigest()}
    else:
        if run_config is None:
            raise ValueError("Physical station requires --run-config")
        times=pd.to_datetime(data["datetime"],errors="raise").dropna()
        if times.empty:
            raise ValueError("No acquisition times for run configuration")
        table=pd.read_csv(run_config,skiprows=1)
        selection=select_input_file_configuration(table,start_time=times.min(),end_time=times.max())
        row=selection.selected_conf
        reason=selection.reason
        if row is None:
            raise ValueError("No selectable run configuration")
        z=np.array([row.get(f"P{i}",np.nan) for i in range(1,5)],dtype=float)
        if not np.isfinite(z).all() or len(np.unique(z))!=4:
            row=select_closest_valid_z_configuration(table,reference_time=times.min())
            if row is None:
                raise ValueError("No valid run configuration geometry")
            z=[row[f"P{i}"] for i in range(1,5)]
            reason="closest_valid_z"
        provenance={"source":"run_configuration","configuration":str(row.get("conf")),
                    "selection_reason":reason,
                    "source_sha256":hashlib.sha256(run_config.read_bytes()).hexdigest()}
    z=validate_detector_z(z,source=str(source))
    geometry={**constants,"z_mm":(z-z[0]).tolist()}
    return geometry,{**provenance,**geometry}


def save_data(data,output,source,config,geometry_provenance,calibration):
    inherited=reconstruction_input_metadata(data)
    inherited["task2_geometry"]=geometry_provenance
    inherited["essential_task2_calibration"]=calibration
    inherited["essential_task2_magnitude_schema"]="calibrated-strip-pre-support-v1"
    generation=uuid4().hex
    data=stamp_reconstruction_artifact(data,inherited,task=2,source_path=__file__,
                                      config={**config,"geometry":geometry_provenance},generation_id=generation)
    target=output/f"calibrated_{source.stem.removeprefix('cleaned_')}.parquet"
    atomic_write_parquet(data,target,engine="pyarrow",compression="zstd",index=False)
    (output/"complete.json").write_text(json.dumps({
        "contract":CONTRACT,"activity_schema":ACTIVITY_SCHEMA,"task":2,
        "generation_id":generation,"upstream_generation_id":inherited["reconstruction_provenance"]["1"]["generation_id"],
        "input":str(source),"output":target.name,"rows":{"coincidence":len(data)},
        "config":config,"geometry":geometry_provenance,"calibration":calibration,
        "magnitude_schema":"calibrated-strip-pre-support-v1",
    },indent=2,allow_nan=False)+"\n",encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    parser.add_argument("--run-config",type=Path)
    parser.add_argument("--simulation-registry",type=Path)
    args=parser.parse_args()
    source=args.input_file.resolve(strict=True)
    output=args.output_dir.resolve()
    if get_repo_root().resolve()!=CHECKOUT.resolve():
        parser.error("Path configuration must identify this isolated checkout")
    if output==CHECKOUT.resolve() or CHECKOUT.resolve() in output.parents:
        parser.error("Experimental output must be outside repository")
    config=load_config(args.config_dir,args.station)
    output.mkdir(parents=True,exist_ok=False)

    # LOAD AND VALIDATE
    data=load_data(source,args.station)
    population=capture_event_population(data,source=str(source))

    # INCOMING PROJECTION: 32 -> 16. The Task 2 kernel owns only strip PRE.
    pre=reconstruction_input_activity(data["pos_channel_activity"].to_numpy(),2)
    projections=activity_patterns(pre,2)

    # MAGNITUDES AND CALIBRATION
    raw=strip_magnitudes(data,pre)
    geometry,geometry_provenance=resolve_geometry(data,source,args.station,args.run_config,
        args.simulation_registry,config["geometry_constants"])
    magnitudes,calibration=calibrate_strips(raw,endpoints(data,pre),pre,config,geometry)

    # FILTER AND ACCEPT
    conditions=strip_filter_mask(magnitudes,pre,gate_limits=config["gate_limits"],
                                 relation_limits=config["relation_limits"])
    pos=pre&conditions

    # SAVE AND EXIT: one stored calibrated magnitude per component on PRE.
    columns={**projections,"pre_strip_activity":pre,"passes_task_2":conditions,"pos_strip_activity":pos}
    for bit,(plane,strip) in enumerate(STRIP_KEYS):
        for i,name in enumerate(STRIP_COMPONENTS):
            columns[f"p{plane}_s{strip}_{name}_cal"]=magnitudes[:,bit,i]
    if set(columns)&set(data.columns):
        raise ValueError("Unexpected Task 2 columns in Task 1 input")
    inherited=dict(data.attrs)
    data=pd.concat([data,pd.DataFrame(columns,index=data.index)],axis=1)
    data.attrs.update(inherited)
    validate_activity_patterns(data,2)
    validate_event_population(data,population,source=str(source))
    save_data(data,output,source,config,geometry_provenance,calibration)
    print(f"Essential Task 2: {len(data)} events saved to {output}")


if __name__=="__main__":
    main()
