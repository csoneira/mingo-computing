#!/usr/bin/env python3
"""Complete only the previously unexecuted FINAL arm of S-003-G-R2.

Bound to the retained, partially completed generation checkpoint. No earlier
simulation stage is rerun. Original progress and no-slew products stay immutable.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import yaml

import controlled_slew_benchmark as b

ROOT=Path("/home/mingo/s003-two-arm-20261208")
PROGRESS_SHA="cb57e9134ef20800d07f9a663cc5e5594591b0be5da146313b7608124dca129e"
NO_SLEW_HASHES={
    "FILES/mi0000001000000.dat":"ae31551539c8dc15ba24a233a80ac1ee0be4383f5090d4e8ef0fdf12599cbe0b",
    "FILES_SIDECARS/sidecar_mi0000001000000.parquet":"389ff0243136d34073ec7f6555183495ec6dce2413ecfedc1c602fcafe8d0a9b",
    "step_final_simulation_params.csv":"11467ccd687e3b5d6488e346b72325d33f74b7999a926c7f59750639d5c6a74d",
}


def run():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
    if get_repo_root().resolve()!=b.REPO.resolve() or ROOT.resolve()!=ROOT:
        raise ValueError("Require the original isolated checkout/workspace")
    progress=ROOT/"generation_progress.json"
    if b.sha256(progress)!=PROGRESS_SHA:
        raise ValueError("Unexpected generation checkpoint")
    result=json.loads(progress.read_text())
    target=result["target_rows"]
    if target!=49700 or result["common_step10_rows"]!=target or result["matched_step10_response"]["complete_strip_instances"]!=162767:
        raise ValueError("Unexpected previous paired population")
    if result["commands"]["no_slew_final"]["exit_code"]!=0 or "rounded_slew_final" in result["commands"]:
        raise ValueError("Unexpected publication history")
    def verify_sources():
        for path,h in result["shared_step7_chunk_hashes"].items():
            if b.sha256(path)!=h:
                raise ValueError(f"Shared STEP7 input changed: {path}")
        if b.sha256(ROOT/"shared/STEP_0_TO_1/param_mesh.csv")!=result["mesh_sha256"]:
            raise ValueError("Shared mesh changed")
        for path,h in NO_SLEW_HASHES.items():
            if b.sha256(ROOT/"no_slew/FINAL"/path)!=h:
                raise ValueError(f"No-slew output changed: {path}")
        if b.sha256(progress)!=PROGRESS_SHA:
            raise ValueError("Original progress changed")
    verify_sources()
    stages=[]
    for arm in ("no_slew","rounded_slew"):
        stage=b.validate_manifest(ROOT/arm/"STEP_10_TO_FINAL",10)
        if stage!=result["arms"][arm]["10"]:
            raise ValueError("STEP10 manifest changed")
        stages.append(stage)
    before={p:b.sha256(p) for stage in stages for p in stage["chunks"]}
    np.testing.assert_array_equal(b.read_ids(stages[0]),b.read_ids(stages[1]))
    match=b.compare_step10_chunks(*stages)
    if match!=result["matched_step10_response"]:
        raise ValueError("Paired response check changed")
    result["arms"]["no_slew"]["final"]=b.validate_final_product(ROOT/"no_slew/FINAL","no_slew",target)
    arm="rounded_slew"
    arm_dir=ROOT/arm
    output=arm_dir/"FINAL"
    phys=ROOT/"configs/rounded_slew_final_physics.yaml"
    rt=ROOT/"configs/rounded_slew_final_runtime.yaml"
    log=ROOT/"logs/rounded_slew_final.log"
    completed_path=ROOT/"generation_completed.json"
    if any(p.exists() or p.is_symlink() for p in (output,phys,rt,log,completed_path)):
        raise FileExistsError("Rounded-slew FINAL must not already have been attempted")
    physics,runtime=b.isolated_configs("FINAL",output,arm_dir/"STEP_0_TO_1",
        previous=arm_dir/"STEP_10_TO_FINAL",run_id=stages[1]["run_id"],arm=arm,target_rows=target)
    # The unconsumed arm must still be the original one-row mesh.
    if b.sha256(arm_dir/"STEP_0_TO_1/param_mesh.csv")!=result["mesh_sha256"]:
        raise ValueError("Rounded-slew mesh differs from saved common mesh")
    with phys.open("x") as f:
        yaml.safe_dump(physics,f,sort_keys=False)
    with rt.open("x") as f:
        yaml.safe_dump(runtime,f,sort_keys=False)
    argv=[sys.executable,str(b.MASTER/"STEP_FINAL"/b.SCRIPTS["FINAL"]),"--config",str(phys),
        "--runtime-config",str(rt),"--no-plots","--ignore-backpressure","--backpressure-threshold","0"]
    env=dict(os.environ,SIM_STRUCTURED_LOGS_ENABLED="0",OPENBLAS_NUM_THREADS="1",
        BLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1",MPLBACKEND="Agg",PYTHONPATH=str(b.REPO))
    print("Executing only:",argv,flush=True)
    with log.open("x") as f:
        completed=subprocess.run(argv,cwd=b.REPO,env=env,stdout=f,stderr=subprocess.STDOUT,check=False)
    if completed.returncode:
        raise RuntimeError(f"Rounded-slew FINAL exited {completed.returncode}; see {log}")
    result["commands"]["rounded_slew_final"]={"argv":argv,"exit_code":0,
        "physics_sha256":b.sha256(phys),"runtime_sha256":b.sha256(rt),"log":str(log)}
    result["arms"][arm]["final"]=b.validate_final_product(output,arm,target)
    finals=[result["arms"][arm]["final"] for arm in ("no_slew","rounded_slew")]
    if finals[0]["param_hash"]==finals[1]["param_hash"]:
        raise ValueError("Distinct slew physics have identical parameter hash")
    a,c=(pd.read_parquet(f["sidecar"]) for f in finals)
    np.testing.assert_array_equal(a.sim_event_id,c.sim_event_id)
    pd.testing.assert_frame_equal(a[["X_gen","Y_gen","Theta_gen","Phi_gen"]],c[["X_gen","Y_gen","Theta_gen","Phi_gen"]],check_exact=True)
    verify_sources()
    if before!={p:b.sha256(p) for p in before}:
        raise ValueError("STEP10 input changed")
    result["matched_serialized_sim_event_ids"]=len(a)
    result["status"]="generated"
    result["recovered_from_progress_sha256"]=PROGRESS_SHA
    result["step10_chunk_sha256"]=before
    with completed_path.open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print(completed_path)
    return result


if __name__=="__main__":
    run()
