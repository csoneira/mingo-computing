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
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import (
    ENVELOPE,
    acquisition_envelope,
    atomic_write_parquet,
    capture_event_population,
    reconstruction_input_metadata,
    stamp_reconstruction_artifact,
    validate_event_population,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import load_join_policy, ordered_join_members
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_artifact_identity import (
    sha256_file, checked_input_sha256,
)

DEFAULT_CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2"
STEP1_CONFIG = DEFAULT_CONFIG.parent/"config_step_1.yaml"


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


def calibrated_product(data,pre,projections,magnitudes,conditions,pos,population,source):
    """Preserve each acquisition's row order, identities, masks and attributes."""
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
    return data


def joined_member(source,data,input_sha256):
    """Bind the cleaned artifact to its original guide-layout source and span."""
    name=source.stem.removeprefix("cleaned_")
    archive=source.parent.parent
    if source.parent.name!="task1" or archive.name!=name:
        raise ValueError("Joined Task 2 requires guide-layout acquisition artifacts")
    original=archive/(name+".dat")
    raw=archive/"task0"/f"raw_{name}.parquet"
    marker0=archive/"task0"/"complete.json"
    marker1=source.parent/"complete.json"
    for path in (original,raw,marker0,marker1,source):
        if path.resolve(strict=True)!=path:
            raise ValueError("Symlink in joined acquisition lineage")
    m0=json.loads(marker0.read_text(encoding="utf-8"))
    m1=json.loads(marker1.read_text(encoding="utf-8"))
    stamps=data.attrs["reconstruction_provenance"]
    if (m0["contract"]!=CONTRACT or m0["generation_id"]!=stamps["0"]["generation_id"]
            or m0["rows"]["coincidence"]!=len(data)
            or m0["mapping"]!=data.attrs["task0_mapping"]
            or m1["generation_id"]!=stamps["1"]["generation_id"]
            or m1["upstream_generation_id"]!=m0["generation_id"]):
        raise ValueError("Invalid joined Task 0 lineage")
    checked_input_sha256(original,m0["input_sha256"])
    checked_input_sha256(raw,m1["input_sha256"])
    checked_input_sha256(source,input_sha256)
    # The full recorded acquisition span precedes trigger partitioning.
    intervals=data.attrs["acquisition_intervals_utc"]
    if len(intervals)!=1 or len(data)==0:
        raise ValueError("Joint calibration requires one nonempty recorded acquisition span")
    start,end=map(pd.Timestamp,intervals[0])
    if (pd.isna(start) or pd.isna(end) or start.tzinfo is None or end.tzinfo is None
            or end<start):
        raise ValueError("Invalid recorded acquisition span")
    start,end=start.tz_convert("UTC"),end.tz_convert("UTC")
    times=pd.to_datetime(data["datetime"],utc=True,errors="raise")
    if times.isna().any() or (times<start).any() or (times>end).any():
        raise ValueError("Event timestamp outside recorded acquisition span")
    for col,expected in (("acquisition_start_utc",start),("acquisition_end_utc",end)):
        if not pd.to_datetime(data[col],utc=True,errors="raise").eq(expected).all():
            raise ValueError("Acquisition exposure disagrees with recorded span")
    if not data["acquisition_exposure_basis"].eq("task0_parsed_acquisition_span").all():
        raise ValueError("Unknown acquisition exposure basis")
    record={"acquisition":name,"source_sha256":m0["input_sha256"],"cleaned_sha256":input_sha256,
            "task0_generation_id":stamps["0"]["generation_id"],
            "task1_generation_id":stamps["1"]["generation_id"],
            "start_utc":start.isoformat(),"end_utc":end.isoformat(),"coincidence_rows":len(data)}
    return record


def require_distinct_boundary_records(left,right,boundary):
    """Same recorded second may contain distinct events; reject exact duplicates."""
    fields=["datetime","acquisition_type",*MEASUREMENT_COLUMNS]
    def measured(frame):
        times=pd.to_datetime(frame["datetime"],utc=True,errors="raise")
        subset=frame.loc[times.eq(boundary),fields].copy()
        subset["datetime"]=times[times.eq(boundary)]
        return subset.drop_duplicates()
    a,b=measured(left),measured(right)
    if not a.empty and not b.empty and not a.merge(b,on=fields,how="inner").empty:
        raise ValueError("Duplicate measured coincidence record at shared acquisition boundary")


def require_group_run_configuration(members,run_config,geometry_records):
    """Use actual recorded spans and the existing day-resolution run dictionary."""
    table=pd.read_csv(run_config,skiprows=1)
    start=pd.Timestamp(members[0]["start_utc"]).tz_convert(None)
    end=pd.Timestamp(members[-1]["end_utc"]).tz_convert(None)
    selection=select_input_file_configuration(table,start_time=start,end_time=end)
    row=selection.selected_conf
    if row is None or selection.reason not in ("exact","exact_overlap_latest_start"):
        raise ValueError("Joined group lacks an exact covering run configuration")
    # Check every dictionary transition within the span, including the day
    # after each recorded end, so an intermediate regime cannot be skipped.
    days={start.normalize(),end.normalize()}
    for col,delta in (("start",0),("end",1)):
        boundaries=pd.to_datetime(table[col],format="%Y-%m-%d",errors="coerce")
        for day in boundaries.dropna()+pd.Timedelta(days=delta):
            if start.normalize()<=day<=end.normalize():
                days.add(day)
    for day in sorted(days):
        current=select_input_file_configuration(table,start_time=day,end_time=day)
        if current.selected_conf is None or current.selected_conf.name!=row.name or current.reason not in ("exact","exact_overlap_latest_start"):
            raise ValueError("Run configuration changes within joined acquisition span")
    z=validate_detector_z([row[f"P{i}"] for i in range(1,5)],source=str(run_config))
    for geo in geometry_records:
        if (geo["source"]!="run_configuration" or geo["selection_reason"] not in ("exact","exact_overlap_latest_start")
                or geo["configuration"]!=str(row["conf"]) or geo["z_mm"]!=(z-z[0]).tolist()):
            raise ValueError("Joined acquisition geometry or run configuration mismatch")


def run_joined(sources,outputs,station,config,run_config,policy_path):
    """Explicit experimental joint Task 2: one fit, separate original products.

    Only row-aligned numerical arrays are pooled; event tables and acquisition
    identities are never concatenated. Fail before any output for incompatible
    inputs. Guide scheduling and group-level restart are separate work.
    """
    policy_hash=sha256_file(policy_path)
    count,hours=load_join_policy(policy_path)
    checked_input_sha256(policy_path,policy_hash)
    if station=="0":
        raise ValueError("Joined simulation calibration not yet validated")
    if run_config is None:
        raise ValueError("Joined physical acquisitions require --run-config")
    if not 2<=len(sources)<=count or len(outputs)!=len(sources):
        raise ValueError("Joint input/output count exceeds centralized join policy or is mismatched")
    if len(set(sources))!=len(sources) or len(set(outputs))!=len(outputs):
        raise ValueError("Duplicate joined input or output path")
    for output in outputs:
        if output.exists() or any(output==source or output in source.parents for source in sources):
            raise ValueError("Joined outputs must be fresh and separate from inputs")
        if any(output in other.parents or other in output.parents for other in outputs if other!=output):
            raise ValueError("Joined outputs must not contain one another")
    run_hash=sha256_file(run_config)
    data=[]; hashes=[]; members=[]; geometries=[]; contexts=[]
    for source in sources:
        digest=sha256_file(source)
        frame=load_data(source,station)
        member=joined_member(source,frame,digest)
        geometry,geo=resolve_geometry(frame,source,station,run_config,None,config["geometry_constants"])
        if geo["source_sha256"]!=run_hash:
            raise ValueError("Run dictionary changed during joined geometry resolution")
        stamps=frame.attrs["reconstruction_provenance"]
        context={"geometry":geometry,"run_configuration":geo["configuration"],
                 "run_config_sha256":geo["source_sha256"],"mapping":frame.attrs["task0_mapping"],
                 "upstream_configs":[stamps[k]["effective_config_sha256"] for k in ("0","1")]}
        data.append(frame); hashes.append(digest); members.append(member); geometries.append(geo); contexts.append(context)
    order=ordered_join_members(members,count,hours)
    if any(context!=contexts[0] for context in contexts[1:]):
        raise ValueError("Incompatible joined detector geometry, mapping or effective configuration")
    require_group_run_configuration([members[i] for i in order],run_config,geometries)
    for i,j in zip(order,order[1:]):
        if members[i]["end_utc"]==members[j]["start_utc"]:
            require_distinct_boundary_records(data[i],data[j],pd.Timestamp(members[i]["end_utc"]))
    # Fit the exact existing calibration river once, in chronological order.
    # No event-table concatenation, renumbering, cross-event logical OR or
    # alternative selection; every row retains its own 16-bit PRE.
    pre=[reconstruction_input_activity(frame["pos_channel_activity"].to_numpy(),2) for frame in data]
    populations=[capture_event_population(frame,source=str(source)) for frame,source in zip(data,sources)]
    raw=np.concatenate([strip_magnitudes(data[i],pre[i]) for i in order])
    ends=np.concatenate([endpoints(data[i],pre[i]) for i in order])
    pooled_pre=np.concatenate([pre[i] for i in order])
    values,calibration,conditions,pos=reconstruct_strips(raw,ends,pooled_pre,config,contexts[0]["geometry"])
    group={"policy":{"joined_analysis_files":count,"joined_analysis_time_tolerance_hours":hours,
                     "source_sha256":policy_hash},
           "members":[members[i] for i in order],
           "effective_config_sha256":hashlib.sha256(json.dumps(config,sort_keys=True,default=str).encode()).hexdigest(),
           "geometry":contexts[0]["geometry"],"run_config_sha256":run_hash}
    group["group_id"]=hashlib.sha256(json.dumps(group,sort_keys=True).encode()).hexdigest()
    calibration={**calibration,"joined_analysis":group}
    products={}
    offset=0
    for i in order:
        stop=offset+len(data[i])
        products[i]=calibrated_product(data[i],pre[i],activity_patterns(pre[i],2),
            values[offset:stop],conditions[offset:stop],pos[offset:stop],populations[i],sources[i])
        offset=stop
    # Recheck all inputs and configuration before publication. No group-level
    # transaction: scratch partial outputs remain for review on I/O failure.
    checked_input_sha256(run_config,run_hash)
    checked_input_sha256(policy_path,policy_hash)
    for i in order:
        if joined_member(sources[i],data[i],hashes[i])!=members[i]:
            raise ValueError("Joined input lineage changed")
    for i in order:
        outputs[i].mkdir(parents=True,exist_ok=False)
        save_data(products[i],outputs[i],sources[i],config,geometries[i],calibration,input_sha256=hashes[i])
        print(f"Essential joined Task 2: {len(products[i])} events saved to {outputs[i]}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,action="append",required=True)
    parser.add_argument("--output-dir",type=Path,action="append",required=True)
    parser.add_argument("--step1-config",type=Path,default=STEP1_CONFIG,
                        help="Central join policy for explicit experimental joint execution")
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    parser.add_argument("--run-config",type=Path)
    parser.add_argument("--simulation-registry",type=Path)
    args=parser.parse_args()
    sources=[path.resolve(strict=True) for path in args.input_file]
    outputs=[path.resolve() for path in args.output_dir]
    if len(sources)!=len(outputs):
        parser.error("Require one output directory per input file")
    if get_repo_root().resolve()!=CHECKOUT.resolve():
        parser.error("Path configuration must identify this isolated checkout")
    if any(output==CHECKOUT.resolve() or CHECKOUT.resolve() in output.parents or output in CHECKOUT.resolve().parents
           for output in outputs):
        parser.error("Experimental output must be outside repository")
    config=load_config(args.config_dir,args.station)
    if len(sources)>1:
        run_joined(sources,outputs,args.station,config,args.run_config,args.step1_config)
        return
    source,output=sources[0],outputs[0]
    input_sha256=sha256_file(source)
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

    data=calibrated_product(data,pre,projections,magnitudes,conditions,pos,population,source)
    save_data(data,output,source,config,geometry_provenance,calibration,input_sha256=input_sha256)
    print(f"Essential Task 2: {len(data)} events saved to {output}")


if __name__=="__main__":
    main()
