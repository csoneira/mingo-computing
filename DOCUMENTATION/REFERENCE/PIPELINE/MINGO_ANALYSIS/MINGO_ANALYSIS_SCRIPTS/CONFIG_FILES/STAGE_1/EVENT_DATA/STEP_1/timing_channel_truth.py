#!/usr/bin/env python3
"""Read-only comparison of inferred Task 2 timing constants with STEP 7 truth.

All times are ns. A global endpoint offset is unidentifiable without an
external absolute time reference. This diagnostic never supplies truth to
the reconstruction, never recalibrates data, and never uses current YAML
as a substitute for an acquisition's effective simulation lineage.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from E006_y_geometry_compare import read_product
from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED.sim_fee_slewing import resolve_slewing


def _matrix(value,name):
    a=np.asarray(value,dtype=float)
    if a.shape!=(4,4) or not np.isfinite(a).all():
        raise ValueError(f"{name}: require finite plane-by-strip (4,4) matrix")
    return a


def expected_offsets(front,back):
    """Task 2 conventions: subtract Tdif offset and ADD Tsum correction."""
    f,b=_matrix(front,"front"),_matrix(back,"back")
    mean=(f+b)/2
    dif=(b-f)/2
    ref=float(mean[0,0])
    return {"tdif_offset_ns":dif,"tsum_offset_ns":ref-mean,
            "injected_tsum_offset_ns":mean,"reference_tsum_ns":ref,
            "front_relative_ns":f-ref,"back_relative_ns":b-ref}


def inferred_channels(tdif_offset,tsum_correction):
    """Infer signed injected channel offsets relative to the P1s1 mean."""
    d=_matrix(tdif_offset,"Tdif")
    a=_matrix(tsum_correction,"Tsum")
    if abs(a[0,0])>1e-12:
        raise ValueError("Expected P1s1=0 additive Tsum gauge")
    return -a-d,-a+d


def stats(a):
    a=np.asarray(a,dtype=float)
    return {"mean_ns":float(a.mean()),"rms_ns":float(np.sqrt(np.mean(a*a))),
            "max_abs_ns":float(abs(a).max())}


def compare_offsets(front,back,calibration):
    expected=expected_offsets(front,back)
    if calibration["tsum_fit"]["gauge"]!="P1s1=0" or calibration["tsum_fit"]["connected_components"]!=1:
        raise ValueError("Require one connected Tsum graph and reference gauge")
    d=_matrix(calibration["tdif_offset_ns"],"estimated Tdif")
    a=_matrix(calibration["tsum_offset_ns"],"estimated Tsum")
    f,b=inferred_channels(d,a)
    fit={"tdif_offset_ns":d,"tsum_offset_ns":a,"front_relative_ns":f,"back_relative_ns":b}
    errors={k:v-expected[k] for k,v in fit.items()}
    return {"expected":{k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in expected.items()},
            "estimated":{k:v.tolist() for k,v in fit.items()},
            "errors":{k:{"matrix_ns":v.tolist(),**stats(v)} for k,v in errors.items()},
            "all_32_channel_errors":stats(np.stack((errors["front_relative_ns"],errors["back_relative_ns"])))}


def compare_slewing_and_reference_offsets(front,back,calibration,step8_config,outside_domain_mode):
    """Compare applied response and effective constant at one common charge.

    The Task 2 fitted response is centered per strip, unlike the injected
    common fixed pivot. Remove that arbitrary reference difference before
    interpreting the calibrated constant as a channel-equivalent delay.
    """
    if not isinstance(step8_config,dict):
        raise ValueError("Missing acquisition-bound STEP 8 physics")
    injected=resolve_slewing(step8_config.get("slewing"))
    ref=float(injected.get("pivot_tot_ns",12.))
    grid=np.array(sorted(set((2.,5.,12.,20.,50.,ref))),dtype=float)
    coord=np.log1p(grid)
    target=np.zeros(len(grid))
    if injected["model"]!="none":
        target=injected["slope_ns"]*(np.log1p(np.clip(grid,injected["min_tot_ns"],injected["max_tot_ns"]))-np.log1p(ref))
    model=calibration.get("slewing_model") or {}
    if outside_domain_mode not in ("clip","skip"):
        raise ValueError("Unknown slew application policy")
    if model and (model["degree"]!=1 or model["charge_coordinate"]!="signed_log1p(Q_sum)"):
        raise ValueError("Require degree-one signed-log slew for this benchmark")
    coefficients=model.get("coefficients",{})
    means=model.get("basis_means",{})
    domains=model.get("domains",{})
    labels=[f"P{p}s{s}" for p in range(1,5) for s in range(1,5)]
    if set(coefficients)-set(labels) or set(means)!=set(coefficients) or set(domains)!=set(coefficients):
        raise ValueError("Invalid fitted slew labels")
    applied=np.zeros((16,len(grid)))
    support=np.zeros_like(applied,dtype=bool)
    slopes={}
    for i,label in enumerate(labels):
        if label not in coefficients:
            continue
        a=np.asarray(coefficients[label],dtype=float)
        m=float(means[label].get("1",means[label].get(1)))
        lo,hi=(float(domains[label][k]) for k in ("min","max"))
        if a.shape!=(1,) or not np.isfinite([a[0],m,lo,hi]).all() or lo>hi:
            raise ValueError("Invalid fitted slew model")
        slopes[label]=float(a[0])
        support[i]=(coord>=lo)&(coord<=hi)
        applied[i]=a[0]*(np.clip(coord,lo,hi)-m)
        if outside_domain_mode=="skip":
            applied[i,~support[i]]=0.
    pivot_index=int(np.flatnonzero(grid==ref)[0])
    normalized=applied-applied[:,pivot_index,None]
    effective=_matrix(calibration["tsum_offset_ns"],"Tsum")-applied[:,pivot_index].reshape(4,4)
    effective-=effective[0,0]
    corrected={**calibration,"tsum_offset_ns":effective.tolist()}
    report=compare_offsets(front,back,corrected)
    return {"injected_model":injected,"reference_tot_ns":ref,"fitted_model_status":calibration.get("slewing_fit",{}),
        "fitted_slopes_ns":slopes,"missing_fit_labels":[k for k in labels if k not in slopes],
        "slope_error_ns":{k:v-injected.get("slope_ns",0.) for k,v in slopes.items()},
        "curve":[{"q_ns":float(q),"injected_relative_ns":float(target[j]),
                  "applied_relative_ns":dict(zip(labels,normalized[:,j].tolist())),
                  "fitted_domain_labels":int(support[:,j].sum()),
                  "common_reference_domain_labels":int((support[:,j]&support[:,pivot_index]).sum()),
                  "applied_relative_error":stats(normalized[:,j]-target[j])}
                 for j,q in enumerate(grid)],
        "effective_offsets_at_common_charge":report,
        "interpretation":"Effective correction C - applied S at one common charge, regauged to P1s1. Missing fits mean zero applied correction, not a measured zero slope. Compare only supported charge and distinguish fitted/model discrepancies from calibration estimator bias."}


def compare_product(frame,manifest,sidecar,basename):
    if manifest["config"]["station"]!="0" or not basename.startswith("mi00"):
        raise ValueError("Require a simulated station-0 acquisition")
    if frame.attrs.get("essential_task2_calibration")!=manifest["calibration"]:
        raise ValueError("Calibration manifest and product disagree")
    geometry=manifest["geometry"]
    if geometry.get("source")!="simulation_param_hash":
        raise ValueError("Missing simulation geometry provenance")
    if frame.empty or frame["event_id"].isna().any() or not frame["event_id"].is_unique:
        raise ValueError("Require nonempty unique Task 2 event identities")
    if sidecar.empty or sidecar["event_id"].isna().any() or not sidecar["event_id"].is_unique:
        raise ValueError("Require nonempty unique simulation truth identities")
    if not sidecar["file_name"].eq(basename+".dat").all():
        raise ValueError("Simulation truth file identity mismatch")
    param_hash=geometry["param_hash"]
    if not isinstance(param_hash,str) or not param_hash or not frame["param_hash"].eq(param_hash).all() or not sidecar["param_hash"].eq(param_hash).all():
        raise ValueError("Simulation parameter identity mismatch")
    if not frame["event_id"].isin(sidecar["event_id"]).all():
        raise ValueError("Simulation truth lacks Task 2 event identities")
    physics=sidecar.attrs.get("effective_upstream_physics")
    if not isinstance(physics,dict) or not isinstance(physics.get("STEP_7"),dict):
        raise ValueError("Missing acquisition-bound STEP 7 physics; do not assume defaults")
    stage=physics["STEP_7"]
    result=compare_offsets(stage["tfront_offsets"],stage["tback_offsets"],manifest["calibration"])
    result["common_charge_comparison"]=compare_slewing_and_reference_offsets(
        stage["tfront_offsets"],stage["tback_offsets"],manifest["calibration"],
        physics.get("STEP_8"),manifest["config"]["outside_domain_mode"])
    result["raw_constant_interpretation"]="Raw Tsum constants may include sample-mean slew; use common_charge_comparison for cable-equivalent offsets."
    result.update(acquisition=basename,param_hash=param_hash,rows=len(frame),
        truth_rows=len(sidecar),geometry=geometry,
        injected_front_ns=stage["tfront_offsets"],injected_back_ns=stage["tback_offsets"],
        scope="Cable-equivalent constant offsets relative to a common time gauge. Statistical calibration may absorb spatial-model, charge-response or selection biases. No intrinsic timing-resolution claim.",
        tdif_fit=manifest["calibration"]["tdif_fit"],
        tsum_fit=manifest["calibration"]["tsum_fit"])
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibrated",type=Path,required=True)
    parser.add_argument("--truth",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    paths=(args.calibrated,args.calibrated.with_name("complete.json"),args.truth)
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    frame,manifest=read_product(args.calibrated)
    truth=pd.read_parquet(args.truth)
    result=compare_product(frame,manifest,truth,args.calibrated.stem.removeprefix("calibrated_"))
    if hashes!={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}:
        raise RuntimeError("Read-only input changed")
    result["input_sha256"]=hashes
    with args.output.open("x",encoding="utf-8") as file:
        json.dump(result,file,indent=2,allow_nan=False)
        file.write("\n")


if __name__=="__main__":
    main()
