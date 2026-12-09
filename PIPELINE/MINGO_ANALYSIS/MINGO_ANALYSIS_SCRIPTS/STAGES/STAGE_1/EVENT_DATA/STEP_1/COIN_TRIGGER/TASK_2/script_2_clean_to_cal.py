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
    apply_strip_offsets, _validate_values,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_calibration import (
    endpoints, main_calibration_support, restrict_calibration_support,
    estimate_pedestals, estimate_tdif, estimate_qdif_polynomials, apply_qdif_polynomials,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_timing import (
    timing_pairs, estimate_tsum_offsets, estimate_slewing, apply_slewing,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task2_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.input_file_config import (
    select_input_file_configuration,select_closest_valid_z_configuration,validate_detector_z,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.simulated_data_utils import (
    load_simulated_z_positions,load_simulated_z_positions_for_file,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import ENVELOPE,acquisition_envelope
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_artifact_identity import (
    sha256_file, checked_input_sha256,
)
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


def save_data(data,output,source,config,geometry_provenance,calibration, *, input_sha256):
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
        "input":str(source),"input_sha256":checked_input_sha256(source,input_sha256),"output":target.name,"rows":{"coincidence":len(data)},
        "config":config,"geometry":geometry_provenance,"calibration":calibration,
        "magnitude_schema":"calibrated-strip-pre-support-v1",
    },indent=2,allow_nan=False)+"\n",encoding="utf-8")


def _post(values,support,component,bounds):
    if bounds is None:
        return support
    return restrict_calibration_support(values,support,component,bounds)


def _coefficients(coeff):
    return {f"P{p}s{s}":np.asarray(v,dtype=float).tolist() for (p,s),v in coeff.items()}


def reconstruct_strips(raw, endpoints, pre, config, geometry):
    """Task 2 scientific sequence: estimate, apply, filter, accept.

    Every calibration is estimated on private support and applied on PRE.
    Individual estimators and numerical corrections live in small reusable
    modules. Their order and data dependencies belong here in Task 2.
    """
    _validate_values(raw,pre)
    # Use float64 for successive calibration arithmetic. Raw input semisums
    # retain their source precision; original input columns remain unchanged.
    raw=raw.astype(float)
    # CALIBRATION SAMPLE: private support, not reconstruction acceptance.
    support=main_calibration_support(raw,endpoints,pre,
        charge_bounds=config["charge_bounds"],topology=config["topology"],
        raw_tsum_bounds=config["raw_tsum_bounds"])
    if not np.any(support):
        raise ValueError("Empty main Task 2 calibration support; no fallback authorized")

    # 1. CHARGE PEDESTALS: estimate QF/QB, correct Qsum and Qdif.
    qf,qb,pedestal=estimate_pedestals(endpoints,pre,**config["pedestal"])
    # Zero increments for the timing stages not yet applied, not fitted offsets.
    pending=np.zeros((4,4))
    values=apply_strip_offsets(raw,pre,qf_pedestal=qf,qb_pedestal=qb,
                              tdif_offset=pending,tsum_offset=pending)
    support=_post(values,support,"qsum",config["post_pedestal"])

    # 2. TDIFF: estimate and subtract the strip timing-difference offset.
    tdif,tdif_provenance=estimate_tdif(endpoints,support,**config["tdif"])
    active=_validate_values(values,pre)
    values[:,:,3]=np.where(active,values[:,:,3]-tdif.reshape(16),np.nan)
    support=_post(values,support,"tdif",config["post_tdif"])

    # 3. QFB: fit and subtract Qdif(Qsum).
    qfb,qfb_provenance=estimate_qdif_polynomials(values,support,**config["qfb"])
    values=apply_qdif_polynomials(values,pre,qfb,predictor="qsum")

    # 4. Q-TDIFF: fit and subtract Qdif(Tdif).
    qtdif,qtdif_provenance=estimate_qdif_polynomials(values,support,**config["qtdif"])
    values=apply_qdif_polynomials(values,pre,qtdif,predictor="tdif")
    support=_post(values,support,"qdif",config["post_qtdif"])

    # 5. TSUM: geometry-corrected pair residuals and additive offset solve.
    pairs=timing_pairs(values,support,fit_topology=config["tsum_topology"],**geometry)
    tsum,tsum_provenance=estimate_tsum_offsets(pairs,**config["tsum"])
    # Add Tsum offsets without recalculating other calibrated magnitudes.
    active=_validate_values(values,pre)
    values[:,:,2]=np.where(active,values[:,:,2]+tsum.reshape(16),np.nan)
    support=_post(values,support,"tsum",config["post_tsum"])

    # 6. SLEWING: fit strip response and apply independently on PRE.
    pairs=timing_pairs(values,support,fit_topology=config["slewing_topology"],**geometry)
    slewing,slewing_provenance=estimate_slewing(pairs,**config["slewing"])
    values=apply_slewing(values,pre,slewing,outside_domain_mode=config["outside_domain_mode"])

    # No later estimator consumes the legacy post-slewing private fit cut.
    # Do not compute it merely for diagnostic statistics.
    provenance={
        "charge_difference_convention":"back_minus_front",
        "qf_pedestal":qf.tolist(),"qb_pedestal":qb.tolist(),"pedestal_fit":pedestal,
        "tdif_offset_ns":tdif.tolist(),"tdif_fit":tdif_provenance,
        "qfb_coefficients":_coefficients(qfb),"qfb_fit":qfb_provenance,
        "qtdif_coefficients":_coefficients(qtdif),"qtdif_fit":qtdif_provenance,
        "tsum_offset_ns":tsum.tolist(),"tsum_fit":tsum_provenance,
        "slewing_model":slewing,"slewing_fit":slewing_provenance,
        "arithmetic":"float64_calibration",
        "fit_support_policy":"complete_strip_mask",
        "missing_polynomial_policy":"explicit_reference_skip",
    }
    # LOCAL FILTER: one condition mask and one authoritative acceptance.
    conditions = strip_filter_mask(values, pre, gate_limits=config["gate_limits"],
                                   relation_limits=config["relation_limits"])
    pos = pre & conditions
    return values, provenance, conditions, pos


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
    input_sha256 = sha256_file(source)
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
    # The explicit scientific sequence above owns calibration and local acceptance.
    magnitudes, calibration, conditions, pos = reconstruct_strips(
        raw, endpoints(data, pre), pre, config, geometry,
    )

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
    save_data(data,output,source,config,geometry_provenance,calibration, input_sha256=input_sha256)
    print(f"Essential Task 2: {len(data)} events saved to {output}")


if __name__=="__main__":
    main()
