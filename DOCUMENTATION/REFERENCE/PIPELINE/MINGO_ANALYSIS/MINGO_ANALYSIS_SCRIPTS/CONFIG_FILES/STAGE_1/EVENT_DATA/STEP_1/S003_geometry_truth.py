#!/usr/bin/env python3
"""S-003: one corrected reconstruction per arm, historical Task 2 in memory.

Use only the completed, paired simulated acquisitions. No truth is passed to
the reconstruction, no historical-geometry product is published, no main or
production paths are touched. The signed truth is +1/c along increasing z.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

from E006_y_geometry_compare import OLD_Y,NEW_Y,read_product,matrix
from E009_slowness_compare import load_entry,summary
from timing_channel_truth import compare_offsets,compare_slewing_and_reference_offsets
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    validate_fitted_product,publish_scratch_fitted_lake,sha256_file,
)

GEN=Path("/home/mingo/s003-two-arm-20261208")
OUTPUT=Path("/home/mingo/s003-geometry-truth-20261208")
C=299.792458
NAMES=("script_0_acq_to_raw","script_1_raw_to_clean","script_2_clean_to_cal",
       "script_3_cal_to_list","script_4_list_to_fit")
PREFIX=("raw","cleaned","calibrated","listed","fitted")
CORE=("x","y","theta","phi","s","t0")


def method_support(frame):
    det=np.isfinite(frame[[f"det_{k}" for k in CORE]].to_numpy(dtype=float)).all(axis=1)
    tim=np.isfinite(frame[[f"tim_{k}" for k in CORE]].to_numpy(dtype=float)).all(axis=1)
    tim &= (frame.timtrack_iterations.to_numpy()>0)&(frame.timtrack_converged.to_numpy()==1)
    # The detached method is executed in the fresh frame, not reused from disk.
    det &= frame.track_fit_attempted.to_numpy(dtype=bool)
    return det,tim


def compare_tracks(old,new,theta,truth_ns_mm):
    """Report signed error, not just pooled deviation, on matched tracks."""
    np.testing.assert_array_equal(old.event_id,new.event_id)
    theta=np.asarray(theta,dtype=float)
    if len(theta)!=len(new) or not np.isfinite(theta).all() or np.any((theta<0)|(theta>=np.pi/2)):
        raise ValueError("Invalid generated zenith for positive-z truth")
    if not np.isfinite(truth_ns_mm) or truth_ns_mm<=0:
        raise ValueError("Require positive signed generated slowness")
    truth=1000*truth_ns_mm
    a,b=(f.track_fit_accepted.to_numpy(dtype=bool) for f in (old,new))
    same_plane=old.pos_plane_activity.to_numpy()==new.pos_plane_activity.to_numpy()
    same_strip=old.pos_strip_activity.to_numpy()==new.pos_strip_activity.to_numpy()
    od,ot=method_support(old); nd,nt=method_support(new)
    same_method=(od==nd)&(ot==nt)
    out={"rows":len(new),"truth_ns_per_m":truth,"old_accepted":int(a.sum()),"new_accepted":int(b.sum()),
        "lost_track_acceptance":int((a&~b).sum()),"added_track_acceptance":int((b&~a).sum()),
        "changed_plane_mask_events":int((~same_plane).sum()),"changed_strip_mask_events":int((~same_strip).sum()),
        "changed_method_support_events":int((~same_method).sum()),"methods":{}}
    theta_deg=np.rad2deg(theta)
    for prefix,valid0,valid1 in (("",od|ot,nd|nt),("det_",od,nd),("tim_",ot,nt)):
        u,v=(1000*f[prefix+"s"].to_numpy(dtype=float) for f in (old,new))
        valid0=valid0&np.isfinite(u);valid1=valid1&np.isfinite(v)
        support=a&b&same_plane&valid0&valid1
        if not prefix:
            support &= same_method
        def compare(mask):
            return {"old_ns_per_m":summary(u[mask]),"new_ns_per_m":summary(v[mask]),
                "old_error_ns_per_m":summary(u[mask]-truth),"new_error_ns_per_m":summary(v[mask]-truth),
                "paired_delta_ns_per_m":summary(v[mask]-u[mask])}
        out["methods"][prefix or "combined"]={
            "matched":compare(support),
            "matched_same_strips":compare(support&same_strip),
            "matched_positive_both":compare(support&(u>0)&(v>0)),
            "old_all_accepted_error_ns_per_m":summary(u[a&valid0]-truth),
            "new_all_accepted_error_ns_per_m":summary(v[b&valid1]-truth),
            "zenith_bins_deg":{f"{lo}-{hi}":compare(support&(theta_deg>=lo)&(theta_deg<hi))
                for lo,hi in zip((0,10,20,30,45,60),(10,20,30,45,60,90))},
            "accepted_plane_masks":{str(k):compare(support&(new.pos_plane_activity.to_numpy()==k))
                for k in sorted(set(new.pos_plane_activity.to_numpy()[support].tolist()))}}
    return out


def calibration_truth(calibration,physics,config):
    stage=physics["STEP_7"]
    report={"raw_offsets":compare_offsets(stage["tfront_offsets"],stage["tback_offsets"],calibration),
        "common_charge":compare_slewing_and_reference_offsets(stage["tfront_offsets"],stage["tback_offsets"],
            calibration,physics["STEP_8"],config["outside_domain_mode"])}
    for label,key in (("front","qfront_offsets"),("back","qback_offsets")):
        est=np.asarray(calibration["qf_pedestal" if label=="front" else "qb_pedestal"],dtype=float)
        inj=np.asarray(physics["STEP_8"][key],dtype=float)
        report[f"{label}_charge_pedestal_error_ns"]=(est-inj).tolist()
    report["coordinate_limitation"]="Fitted Qsum uses estimated pedestals; comparison at equal numerical ToT is not proof of identical true-charge coordinates."
    return report


def write_json(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write("\n")


def run_arm(root,arm,info,repo):
    arm_root=root/arm
    arm_root.mkdir()
    dat=Path(info["dat"]); side=Path(info["sidecar"]); registry=Path(info["index"])
    expected_paths=(dat,side,registry)
    for p in expected_paths:
        if GEN/arm not in p.resolve().parents or sha256_file(p)!=info["hashes"][str(p)]:
            raise ValueError(f"Unmatched simulation artifact: {p}")
    basename=dat.stem
    truth=pd.read_parquet(side)
    if len(truth)!=49700 or not truth.event_id.is_unique or not truth.sim_event_id.is_unique:
        raise ValueError("Unexpected truth identities")
    if not truth.file_name.eq(dat.name).all() or not truth.param_hash.eq(info["param_hash"]).all():
        raise ValueError("Truth acquisition mismatch")
    physics=truth.attrs["effective_upstream_physics"]
    speed=float(physics["STEP_2"].get("c_mm_per_ns",physics["STEP_1"].get("c_mm_per_ns",C)))
    if speed!=C:
        raise ValueError("Unexpected simulated propagation speed")
    # Canonical stages run once, with explicit scratch outputs. Truth is not
    # provided to these commands; registry supplies only recorded provenance.
    commands=[]
    stages=[]
    source=dat
    for task,(name,prefix) in enumerate(zip(NAMES,PREFIX)):
        script=repo/f"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_{task}/{name}.py"
        output=arm_root/f"task{task}"
        argv=[sys.executable,str(script),"0","--input-file",str(source),"--output-dir",str(output)]
        if task in (0,2):
            argv.extend(["--simulation-registry",str(registry)])
        log=arm_root/f"task{task}.log"
        print(arm,task,argv,flush=True)
        with log.open("x") as f:
            p=subprocess.run(argv,cwd=repo,stdout=f,stderr=subprocess.STDOUT,check=False)
        commands.append({"argv":argv,"exit_code":p.returncode,"log":str(log)})
        if p.returncode:
            raise RuntimeError(f"{arm} Task {task} exited {p.returncode}; see {log}")
        source=output/f"{prefix}_{basename}.parquet"
        if not source.is_file() or not (output/"complete.json").is_file():
            raise ValueError(f"Missing completed Task {task} output")
        stages.append(source)
    t2=load_entry(repo,2,NAMES[2])
    t3=load_entry(repo,3,NAMES[3])
    t4=load_entry(repo,4,NAMES[4])
    cleaned=t2.load_data(stages[1],"0")
    calibrated,m2=read_product(stages[2])
    listed,geometry=t4.load_data(stages[3],"0")
    fitted,m4=validate_fitted_product(stages[4])
    m3=json.loads(stages[3].with_name("complete.json").read_text())
    for i,frame in enumerate((cleaned,calibrated,listed,fitted)):
        if len(frame)!=len(truth) or not frame.param_hash.eq(info["param_hash"]).all():
            raise ValueError(f"{arm}: event population or hash mismatch at task {i+1}")
        np.testing.assert_array_equal(frame.event_id,truth.event_id)
    for before,after in ((cleaned,calibrated),(calibrated,listed),(listed,fitted)):
        pd.testing.assert_frame_equal(before,after.iloc[:,:before.shape[1]],check_exact=True)
    if m4["geometry"]!=geometry or m3["geometry"]!=geometry or m4["config"]["fixed_speed"]:
        raise ValueError("Require consistent physical geometry and free slowness")
    np.testing.assert_array_equal(geometry["y_mm"],NEW_Y)
    config=m2["config"]
    # Refit only Task 2 with the historic, incorrect transverse centers.
    historic_geometry={**config["geometry_constants"],"z_mm":m2["geometry"]["z_mm"],"y_mm":OLD_Y.tolist()}
    pre=t2.reconstruction_input_activity(cleaned.pos_channel_activity.to_numpy(),2)
    raw=t2.strip_magnitudes(cleaned,pre)
    values,old_calibration,conditions,pos=t2.reconstruct_strips(raw,t2.endpoints(cleaned,pre),pre,config,historic_geometry)
    np.testing.assert_array_equal(pre,calibrated.pre_strip_activity)
    for i,k in enumerate(t2.STRIP_COMPONENTS):
        if k!="tsum":
            np.testing.assert_array_equal(values[:,:,i],matrix(calibrated,k))
    # No false historical geometry manifest or production product. Drop attrs
    # from this private counterfactual and reuse actual corrected Task 3/4 kernels.
    historic=calibrated.copy()
    historic.attrs={}
    historic["passes_task_2"]=conditions
    historic["pos_strip_activity"]=pos
    for j,(p,s) in enumerate(t2.STRIP_KEYS):
        historic[f"p{p}_s{s}_tsum_cal"]=values[:,j,2]
    historic_list=t3.reconstruct_planes(historic,m3["config"],geometry,basename)
    historic_fit=t4.reconstruct_events(historic_list,m4["config"],geometry)
    report=compare_tracks(historic_fit,fitted,truth.Theta_gen.to_numpy(dtype=float),1/speed)
    if report["methods"]["combined"]["matched"]["old_ns_per_m"]["n"]==0:
        raise ValueError("No common accepted tracks")
    report.update(arm=arm,acquisition=basename,param_hash=info["param_hash"],commands=commands,
        historical_task2_y_mm=OLD_Y.tolist(),corrected_task2_y_mm=NEW_Y.tolist(),
        historical_calibration=calibration_truth(old_calibration,physics,config),
        corrected_calibration=calibration_truth(m2["calibration"],physics,config),
        truth_convention="STEP 2 dz/(c*cos(theta)) and increasing-z path-length fit; +1/c",
        stage_products=[{"path":str(p),"sha256":sha256_file(p),"manifest_sha256":sha256_file(p.with_name("complete.json"))} for p in stages])
    # Publish only the validated corrected product in its arm-local scratch lake.
    lake=publish_scratch_fitted_lake(stages[4],arm_root/"lake")
    report["lake"]={"path":str(lake),"sha256":sha256_file(lake)}
    for p in expected_paths:
        if sha256_file(p)!=info["hashes"][str(p)]:
            raise RuntimeError(f"Simulation source changed: {p}")
    write_json(arm_root/"geometry_truth.json",report)
    return report,fitted,truth


def main():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
    repo=Path.cwd().resolve()
    if get_repo_root().resolve()!=repo or OUTPUT.resolve()!=OUTPUT or GEN.resolve()!=GEN:
        raise ValueError("Require authorized isolated checkout and scratch paths")
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    complete=GEN/"generation_completed.json"
    h=sha256_file(complete)
    generation=json.loads(complete.read_text())
    if generation["status"]!="generated" or generation["matched_serialized_sim_event_ids"]!=49700:
        raise ValueError("Incomplete paired generation")
    OUTPUT.mkdir()
    results={}
    for arm in ("no_slew","rounded_slew"):
        results[arm]=run_arm(OUTPUT,arm,generation["arms"][arm]["final"],repo)
    r0,f0,t0=results["no_slew"]
    r1,f1,t1=results["rounded_slew"]
    np.testing.assert_array_equal(t0.sim_event_id,t1.sim_event_id)
    np.testing.assert_array_equal(t0.Theta_gen,t1.Theta_gen)
    # Align using simulator identities, not coincident DAT filenames.
    f0=f0.assign(event_id=t0.sim_event_id.to_numpy())
    f1=f1.assign(event_id=t1.sim_event_id.to_numpy())
    cross=compare_tracks(f0,f1,t0.Theta_gen.to_numpy(dtype=float),1/C)
    if sha256_file(complete)!=h:
        raise RuntimeError("Completed generation record changed")
    write_json(OUTPUT/"comparison.json",{"generation_sha256":h,
        "geometry_only":{"no_slew":r0,"rounded_slew":r1},
        "slew_only_corrected_geometry":cross,
        "interpretation":"Paired historical versus corrected calibration per arm; cross-arm comparison includes calibration response to injected slew. No independent holdout; errors are conditional on reconstruction acceptance."})


if __name__=="__main__":
    main()
