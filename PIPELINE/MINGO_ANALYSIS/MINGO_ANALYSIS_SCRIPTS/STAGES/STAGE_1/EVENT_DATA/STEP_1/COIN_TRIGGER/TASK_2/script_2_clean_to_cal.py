#!/usr/bin/env python3
"""Experimental essential coincidence Task 2. Explicit input and scratch output."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    activity_patterns, validate_activity_patterns,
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
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_simulation_config import simulation_geometry
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import PHYSICS_CONFIG,Z_COLUMNS,normalized_z
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import load_join_policy,ordered_join_members,configured_run_row,compatible_run_group
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import acquisition_name,external_output,read_coincidence,write_product
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import capture_event_population,validate_event_population

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import GENERATED, column_roles

# Explicit ownership and retention roles for this task's published schema.
GENERATED_COLUMNS=GENERATED[2]
COLUMN_ROLES=column_roles(2)

DEFAULT_CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2"
STEP1_CONFIG = DEFAULT_CONFIG.parent/"config_step_1.yaml"


def load_data(source,station):
    return read_coincidence(source,station,1)


def resolve_geometry(name,station,run_table,simulation_registry,constants,data=None):
    """Use only the configured run regime or explicit simulation parameters."""
    if station=="0":
        if simulation_registry is None or data is None:
            raise ValueError("Station 0 requires --simulation-registry and parameter identity")
        hashes=data["param_hash"].dropna().unique()
        if len(hashes)!=1 or not str(hashes[0]):
            raise ValueError("Expected one simulation parameter hash")
        z,identity=simulation_geometry(simulation_registry,name,param_hash=str(hashes[0]))
    else:
        if run_table is None:
            raise ValueError("Physical station requires --run-config")
        row=configured_run_row(run_table,name,station)
        z=[row[f"P{i}"] for i in range(1,5)]
        identity=str(row["conf"])
        if not identity or identity=="nan":
            raise ValueError("Missing run configuration identity")
    z=np.asarray(z,dtype=float)
    if z.shape!=(4,) or not np.isfinite(z).all():
        raise ValueError("Invalid configured detector z coordinates")
    return {**constants,"z_mm":normalized_z(z-z[0]).tolist()},identity


def save_data(data,output,source,calibration_path,record,*,keep_previous=False):
    write_product(data,output/f"calibrated_{source.stem.removeprefix('cleaned_')}.parquet",2,keep_previous=keep_previous)
    # Fresh destinations only; a write failure leaves the group interrupted.
    with calibration_path.open("x",encoding="utf-8") as stream:
        json.dump(record,stream,indent=2,allow_nan=False)
        stream.write("\n")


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


def calibrated_product(data,pre,projections,magnitudes,conditions,pos,population,source,geometry):
    """Preserve each acquisition's row order, identities, masks and attributes."""
    # SAVE AND EXIT: one stored calibrated magnitude per component on PRE.
    columns={**projections,"pre_strip_activity":pre,"passes_task_2":conditions,"pos_strip_activity":pos,
             **{key:np.full(len(data),value,dtype=np.float64) for key,value in zip(Z_COLUMNS,geometry["z_mm"])}}
    for bit,(plane,strip) in enumerate(STRIP_KEYS):
        for i,name in enumerate(STRIP_COMPONENTS):
            columns[f"p{plane}_s{strip}_{name}_cal"]=magnitudes[:,bit,i]
    if set(columns)&set(data.columns):
        raise ValueError("Unexpected Task 2 columns in Task 1 input")
    data=pd.concat([data,pd.DataFrame(columns,index=data.index)],axis=1)
    validate_activity_patterns(data,2,include_occupancy=False,start_task=2)
    validate_event_population(data,population,source=str(source))
    return data


def load_calibration(path,station,geometry,configuration,config):
    """The sole scientific metadata read, only in explicitly selected file mode."""
    record=json.loads(Path(path).read_text(encoding="utf-8"))
    if (record.get("station")!=station or record.get("configuration")!=configuration
            or record.get("geometry")!=geometry
            or record.get("outside_domain_mode")!=config["outside_domain_mode"]):
        raise ValueError("Saved calibration incompatible with station/configuration/geometry/application policy")
    calibration=record["calibration"]
    if (calibration["charge_difference_convention"]!="back_minus_front"
            or calibration["arithmetic"]!="float64_calibration"
            or calibration["fit_support_policy"]!="complete_strip_mask"
            or calibration["missing_polynomial_policy"]!="explicit_reference_skip"):
        raise ValueError("Incompatible saved calibration convention")
    if calibration["tsum_fit"]["connected_components"]!=1:
        raise ValueError("Disconnected saved timing calibration")
    for coeff_key,fit_key in (("qfb_coefficients","qfb_fit"),("qtdif_coefficients","qtdif_fit")):
        fits=calibration[fit_key]
        expected={f"P{p}_s{s}" for p,s in STRIP_KEYS}
        if set(fits)!=expected or any(v["status"] not in ("fit_succeeded","unavailable_no_correction") for v in fits.values()):
            raise ValueError("Missing or invalid saved polynomial fit status")
        successful={key.replace("_","") for key,value in fits.items() if value["status"]=="fit_succeeded"}
        if set(calibration[coeff_key])!=successful:
            raise ValueError("Saved polynomial coefficients disagree with fit status")
    model=calibration["slewing_model"]
    if model:
        # JSON serializes integer polynomial power keys as strings.
        model["basis_means"]={key:{int(power):value for power,value in means.items()}
                              for key,means in model["basis_means"].items()}
    elif calibration["slewing_fit"]["status"]=="fit_succeeded":
        raise ValueError("Missing saved slewing coefficients")
    return calibration


def apply_saved_calibration(raw,pre,config,calibration):
    """Exact application order of the fitted calibration, no estimators."""
    def matrix(key):
        value=np.asarray(calibration[key],dtype=float)
        if value.shape!=(4,4) or not np.isfinite(value).all():
            raise ValueError(f"Invalid saved calibration matrix: {key}")
        return value
    def coefficients(key):
        values=calibration[key]
        allowed={f"P{p}s{s}":(p,s) for p,s in STRIP_KEYS}
        if set(values)-set(allowed):
            raise ValueError(f"Unknown saved coefficient label: {key}")
        return {allowed[label]:np.asarray(value,dtype=float) for label,value in values.items()}
    active=_validate_values(raw,pre)
    pending=np.zeros((4,4))
    values=apply_strip_offsets(raw.astype(float),pre,qf_pedestal=matrix("qf_pedestal"),
        qb_pedestal=matrix("qb_pedestal"),tdif_offset=pending,tsum_offset=pending)
    values[:,:,3]=np.where(active,values[:,:,3]-matrix("tdif_offset_ns").reshape(16),np.nan)
    values=apply_qdif_polynomials(values,pre,coefficients("qfb_coefficients"),predictor="qsum")
    values=apply_qdif_polynomials(values,pre,coefficients("qtdif_coefficients"),predictor="tdif")
    values[:,:,2]=np.where(active,values[:,:,2]+matrix("tsum_offset_ns").reshape(16),np.nan)
    values=apply_slewing(values,pre,calibration["slewing_model"],outside_domain_mode=config["outside_domain_mode"])
    conditions=strip_filter_mask(values,pre,gate_limits=config["gate_limits"],
                                 relation_limits=config["relation_limits"])
    return values,conditions,pre&conditions


def run_acquisitions(sources,outputs,station,config,run_config,simulation_registry,
                     policy_path,calibration_dir=None,*,keep_previous=False):
    """Select by filenames/config only; one numerical fit, separate products."""
    names=[acquisition_name(source,station,1) for source in sources]
    if not sources or len(outputs)!=len(sources) or len(set(outputs))!=len(outputs):
        raise ValueError("Require one distinct output per input")
    if any(output in source.parents for output in outputs for source in sources):
        raise ValueError("Output directory contains an input")
    if any(a in b.parents for a in outputs for b in outputs if a!=b):
        raise ValueError("Output directories must be disjoint")
    if len(sources)>1:
        if station=="0":
            raise ValueError("Joined simulation calibration not yet validated")
        count,hours=load_join_policy(policy_path)
        order=ordered_join_members(names,station,count,hours)
    else:
        order=[0]
    sources=[sources[i] for i in order]
    outputs=[outputs[i] for i in order]
    names=[names[i] for i in order]
    if station!="0" and run_config is None:
        raise ValueError("Physical station requires --run-config")
    run_table=pd.read_csv(run_config,skiprows=1) if station!="0" else None
    if len(names)>1 and not compatible_run_group(run_table,names,station):
        raise ValueError("Incompatible configured run regimes")
    calibration_paths=[(calibration_dir if calibration_dir is not None else output)/f"calibration_{name}.json"
                       for name,output in zip(names,outputs)]
    for output,path in zip(outputs,calibration_paths):
        if output.exists() or path.exists() or path.is_symlink():
            raise FileExistsError(path if path.exists() or path.is_symlink() else output)

    # Read each selected scientific input exactly once, with no sidecars.
    data=[load_data(source,station) for source in sources]
    if any(frame.empty for frame in data):
        raise ValueError("Empty coincidence acquisition has no reconstructible calibration population")
    geometries=[resolve_geometry(name,station,run_table,simulation_registry,config["geometry_constants"],frame)
                for name,frame in zip(names,data)]
    geometry,configuration=geometries[0]
    if any(item!=geometries[0] for item in geometries[1:]):
        raise ValueError("Incompatible joined detector geometry or run configuration")
    pre=[reconstruction_input_activity(frame["pos_channel_activity"].to_numpy(),2) for frame in data]
    populations=[capture_event_population(frame,source=str(source)) for frame,source in zip(data,sources)]
    raw=[strip_magnitudes(frame,bits) for frame,bits in zip(data,pre)]
    def pool(arrays):
        return arrays[0] if len(arrays)==1 else np.concatenate(arrays)
    pooled_pre=pool(pre)
    pooled_raw=pool(raw)
    if config["calibration_file"] is None:
        ends=pool([endpoints(frame,bits) for frame,bits in zip(data,pre)])
        values,calibration,conditions,pos=reconstruct_strips(pooled_raw,ends,pooled_pre,config,geometry)
    else:
        calibration=load_calibration(config["calibration_file"],station,geometry,configuration,config)
        values,conditions,pos=apply_saved_calibration(pooled_raw,pooled_pre,config,calibration)

    record={"station":station,"acquisitions":names,"configuration":configuration,
            "mode":"make" if config["calibration_file"] is None else "file",
            "geometry":geometry,"outside_domain_mode":config["outside_domain_mode"],
            "calibration":calibration}
    products=[]
    offset=0
    for frame,bits,population,source in zip(data,pre,populations,sources):
        stop=offset+len(frame)
        products.append(calibrated_product(frame,bits,activity_patterns(bits,2),values[offset:stop],
                        conditions[offset:stop],pos[offset:stop],population,source,geometry))
        offset=stop
    for product,output,source,path in zip(products,outputs,sources,calibration_paths):
        output.mkdir(parents=True,exist_ok=False)
        save_data(product,output,source,path,record,keep_previous=keep_previous)
        print(f"Essential Task 2: {len(product)} events saved to {output}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,action="append",required=True)
    parser.add_argument("--output-dir",type=Path,action="append",required=True)
    parser.add_argument("--step1-config",type=Path,default=STEP1_CONFIG)
    parser.add_argument("--physics-config",type=Path,default=PHYSICS_CONFIG)
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    parser.add_argument("--run-config",type=Path)
    parser.add_argument("--simulation-registry",type=Path)
    parser.add_argument("--calibration-dir",type=Path)
    parser.add_argument("--keep-previous",action="store_true")
    args=parser.parse_args()
    sources=[path.resolve(strict=True) for path in args.input_file]
    outputs=[external_output(path,CHECKOUT) for path in args.output_dir]
    calibration_dir=args.calibration_dir
    if calibration_dir is not None:
        calibration_dir=calibration_dir.resolve(strict=True)
        if (not calibration_dir.is_dir() or calibration_dir==CHECKOUT
                or CHECKOUT in calibration_dir.parents or calibration_dir in CHECKOUT.parents):
            parser.error("Calibration output directory must be external")
    config=load_config(args.config_dir,args.station,args.physics_config)
    run_acquisitions(sources,outputs,args.station,config,args.run_config,args.simulation_registry,
                     args.step1_config,calibration_dir,keep_previous=args.keep_previous)


if __name__=="__main__":
    main()
