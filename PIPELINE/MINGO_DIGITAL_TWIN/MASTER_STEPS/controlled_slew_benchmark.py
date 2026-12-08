#!/usr/bin/env python3
"""One controlled, isolated two-arm simulation, using the actual step CLIs.

This is a research benchmark, not an orchestration or deployment entry point.
No existing simulation output is reused. Each child invocation is recorded,
and any failure stops the sequence without retrying or deleting artifacts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import yaml

MASTER = Path(__file__).resolve().parent
REPO = MASTER.parents[2]
SEED = 20261208
N_TRACKS = 5_000_000
CHUNK_ROWS = 50_000
Z_MM = [0., 90., 190., 420.]
SCRIPTS = {
    0: "step_0_setup_to_blank.py", 1: "step_1_blank_to_generated.py",
    2: "step_2_generated_to_crossing.py", 3: "step_3_crossing_to_hit.py",
    4: "step_4_hit_to_measured.py", 5: "step_5_measured_to_triggered.py",
    6: "step_6_triggered_to_timing.py", 7: "step_7_timing_to_uncalibrated.py",
    8: "step_8_uncalibrated_to_threshold.py", 9: "step_9_threshold_to_trigger.py",
    10: "step_10_triggered_to_jitter.py", "FINAL": "step_final_daq_to_station_dat.py",
}
ROUNDED = {"model":"strip_common_log1p_tot_v1","slope_ns":-.5,
           "pivot_tot_ns":12.,"min_tot_ns":0.,"max_tot_ns":54.51674041353878}


def sha256(path):
    digest=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_config(step,kind):
    stem=str(step).lower()
    path=MASTER/f"STEP_{step}"/f"config_step_{stem}_{kind}.yaml"
    cfg=yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(cfg,dict):
        raise ValueError(f"Invalid config {path}")
    return cfg


def isolated_configs(step, output, mesh, *, previous=None, run_id=None, arm=None, target_rows=None):
    """Retain checked-in scientific settings except the explicit benchmark overrides."""
    physics=read_config(step,"physics")
    runtime=read_config(step,"runtime")
    output,mesh=Path(output).resolve(),Path(mesh).resolve()
    physics["seed"]=SEED
    runtime.pop("seed",None)
    runtime["output_dir"]=str(output)
    if step==0:
        physics.update(cos_n=[2.],flux_cm2_min=[1.5],efficiencies=[.95],
            efficiencies_identical=True,mode="uniform_random",repeat_samples=0,
            expand_z_positions=True,z_positions_override_mm=Z_MM,
            adapt_z_positions_for_station_date_range=False,
            adapt_trigger_combinations_for_station_date_range=False,
            event_limits_by_min_efficiency=None,event_limits_fallback_n_tracks=N_TRACKS)
        runtime["force"]=False
        runtime.pop("station_config_root",None)  # fixed geometry needs no real dictionary
    else:
        runtime.update(param_mesh_dir=str(mesh),param_mesh_sim_run="none",
            chunk_rows=CHUNK_ROWS,plot_sample_rows=False)
        if step==1:
            runtime["n_tracks"]=N_TRACKS
        else:
            if previous is None or not isinstance(run_id,str) or not run_id.startswith("SIM_RUN_"):
                raise ValueError("Require one explicit upstream run")
            runtime.update(input_dir=str(Path(previous).resolve()),input_sim_run=run_id)
        if step==8:
            if physics.get("slewing")!=ROUNDED or arm not in ("no_slew","rounded_slew"):
                raise ValueError("Unexpected STEP 8 model or arm")
            if arm=="no_slew":
                physics["slewing"]={"model":"none"}
        if step=="FINAL":
            if not isinstance(target_rows,int) or not 12000<=target_rows<=50000:
                raise ValueError("Require 12000–50000 verified common simulated rows")
            runtime.update(isolated_workspace=str(output.parent.parent),
                input_collect="baseline_only",param_mesh_mismatch_strategy="skip",
                write_sidecars=True,sidecar_output_dir=str(output/"FILES_SIDECARS"),
                registry_enabled=False,files_per_station_conf=1,
                payload_sampling="sequential_random_start",allow_reuse_when_short=False,
                target_rows=target_rows,subsample_rows=[])
    if set(physics)&set(runtime):
        raise ValueError(f"Conflicting physics/runtime keys: {set(physics)&set(runtime)}")
    return physics,runtime


def validate_manifest(output,step):
    output=Path(output).resolve()
    runs=sorted(p for p in output.glob("SIM_RUN_*") if p.is_dir())
    if len(runs)!=1:
        raise ValueError(f"STEP {step}: expected exactly one run, got {len(runs)}")
    pattern="muon_sample_*.chunks.json" if step==1 else f"step_{step}_chunks.chunks.json"
    manifests=list(runs[0].glob(pattern))
    if len(manifests)!=1:
        raise ValueError(f"STEP {step}: missing unique chunk manifest")
    manifest=manifests[0]
    meta=json.loads(manifest.read_text())
    if meta["metadata"]["step"]!=f"STEP_{step}" or meta["row_count"]<=0:
        raise ValueError("Invalid stage metadata or empty stage")
    chunks=[]
    for entry in meta["chunks"]:
        chunk=Path(entry)
        if not chunk.is_absolute() or runs[0].resolve() not in chunk.resolve().parents or not chunk.is_file():
            raise ValueError(f"Chunk outside expected run: {chunk}")
        chunks.append(chunk)
    if len(set(chunks))!=len(chunks) or not chunks:
        raise ValueError("Empty or duplicated chunk list")
    return {"run_id":runs[0].name,"manifest":str(manifest),
        "manifest_sha256":sha256(manifest),"row_count":int(meta["row_count"]),
        "chunks":[str(p) for p in chunks]}


def read_ids(stage):
    ids=[]
    for p in stage["chunks"]:
        frame=pd.read_pickle(p)
        values=frame["event_id"].to_numpy()
        if not np.issubdtype(values.dtype,np.integer):
            raise ValueError("Noninteger simulator event ID")
        ids.append(values)
    ids=np.concatenate(ids)
    if len(ids)!=stage["row_count"] or len(np.unique(ids))!=len(ids):
        raise ValueError("Simulator event identity or row count mismatch")
    return ids


def compare_step10_chunks(first,second):
    """Prove matched noise realization, charge, truth and injected time response."""
    if len(first["chunks"])!=len(second["chunks"]):
        raise ValueError("STEP 10 chunk counts differ")
    offsets=read_config(8,"physics")
    max_error=0.; active_count=0; row_count=0
    for p0,p1 in zip(first["chunks"],second["chunks"]):
        a,b=pd.read_pickle(p0),pd.read_pickle(p1)
        if list(a.columns)!=list(b.columns):
            raise ValueError("STEP 10 arm schemas differ")
        fixed=[name for name in a if not name.startswith(("T_front_","T_back_"))]
        pd.testing.assert_frame_equal(a[fixed],b[fixed],check_exact=True)
        for p in range(1,5):
            for strip in range(1,5):
                tf,tb,qf,qb=(f"{key}_{p}_s{strip}" for key in ("T_front","T_back","Q_front","Q_back"))
                f,g=a[qf].to_numpy(dtype=float),a[qb].to_numpy(dtype=float)
                f=np.where(f!=0,f-offsets["qfront_offsets"][p-1][strip-1],0.)
                g=np.where(g!=0,g-offsets["qback_offsets"][p-1][strip-1],0.)
                ftime,btime=a[tf].to_numpy(dtype=float),a[tb].to_numpy(dtype=float)
                active=np.isfinite(f)&np.isfinite(g)&(f>0)&(g>0)&np.isfinite(ftime)&np.isfinite(btime)
                expected=np.zeros(len(a))
                q=np.clip((f[active]+g[active])/2,0.,ROUNDED["max_tot_ns"])
                expected[active]=-.5*np.log((1+q)/13)
                active_count+=int(active.sum())
                for key in (tf,tb):
                    av,bv=a[key].to_numpy(dtype=float),b[key].to_numpy(dtype=float)
                    np.testing.assert_array_equal(np.isfinite(av),np.isfinite(bv))
                    finite=np.isfinite(av)
                    error=(bv[finite]-av[finite])-expected[finite]
                    if len(error):
                        max_error=max(max_error,float(np.max(np.abs(error))))
                        np.testing.assert_allclose(error,0,rtol=0,atol=1e-10)
        row_count+=len(a)
    if row_count!=first["row_count"] or row_count!=second["row_count"] or active_count==0:
        raise ValueError("Invalid common STEP 10 timing support")
    return {"rows":row_count,"complete_strip_instances":active_count,
            "non_timing_columns_exact":True,"max_abs_injected_response_error_ns":max_error}


def validate_final_product(output,arm,target):
    """Validate published FINAL artifacts using the actual public index schema."""
    output=Path(output)
    files=list((output/"FILES").glob("mi00*.dat"))
    if len(files)!=1:
        raise ValueError(f"{arm}: expected one mi00 acquisition")
    dat=files[0];sidecar=output/"FILES_SIDECARS"/f"sidecar_{dat.stem}.parquet"
    index=output/"step_final_simulation_params.csv"
    truth=pd.read_parquet(sidecar)
    table=pd.read_csv(index)
    if len(truth)!=target or len(table)!=1 or truth.event_id.duplicated().any() or truth.sim_event_id.duplicated().any():
        raise ValueError("Unexpected truth/index population")
    if not truth.file_name.eq(dat.name).all() or not truth.param_hash.eq(table.param_hash.iloc[0]).all():
        raise ValueError("Simulation file/parameter identity mismatch")
    if truth.attrs["effective_upstream_physics"]["STEP_8"]["slewing"]!=(ROUNDED if arm=="rounded_slew" else {"model":"none"}):
        raise ValueError("Unexpected acquisition-bound slew")
    physics=truth.attrs["effective_upstream_physics"]
    if physics["STEP_7"]["tfront_offsets"]!=read_config(7,"physics")["tfront_offsets"] or physics["STEP_7"]["tback_offsets"]!=read_config(7,"physics")["tback_offsets"]:
        raise ValueError("Unexpected injected channel offsets")
    np.testing.assert_array_equal(table[[f"z_plane_{k}" for k in range(1,5)]].iloc[0].to_numpy(dtype=float),Z_MM)
    for p in range(1,5):
        intervals=np.asarray(physics["STEP_4"]["readout_geometry_mm"]["planes"][str(p)]["strip_y_bounds_mm"],dtype=float)
        np.testing.assert_array_equal(intervals[:,1]-intervals[:,0],[63.,63.,63.,98.] if p%2 else [98.,63.,63.,63.])
        np.testing.assert_array_equal(intervals[1:,0]-intervals[:-1,1],[1.,1.,1.])
        np.testing.assert_array_equal(intervals.mean(axis=1),[-113.5,-49.5,14.5,96.] if p%2 else [-96.,-14.5,49.5,113.5])
    if not np.isfinite(truth[["X_gen","Y_gen","Theta_gen","Phi_gen"]].to_numpy(dtype=float)).all():
        raise ValueError("Missing or nonfinite generated trajectory truth")
    with dat.open() as stream:
        physical_ids=np.array([i for i,line in enumerate(stream,1) if line.strip() and not line.lstrip().startswith("#")])
    np.testing.assert_array_equal(truth.event_id.to_numpy(),physical_ids)
    return {"dat":str(dat),"sidecar":str(sidecar),"index":str(index),
        "hashes":{str(p):sha256(p) for p in (dat,sidecar,index)},"rows":len(truth),
        "param_hash":str(table.param_hash.iloc[0]),"truth_columns":truth.columns.tolist()}


def run(root):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
    if get_repo_root().resolve()!=REPO.resolve():
        raise ValueError("DATAFLOW_PATHS_CONFIG must identify the executing isolated checkout")
    root=Path(root)
    if root!=Path('/home/mingo/s003-two-arm-20261208') or root.resolve()!=root:
        raise ValueError("Require the authorized absolute benchmark workspace")
    root=root.resolve()
    if root==REPO or REPO in root.parents or root in REPO.parents:
        raise ValueError("Workspace must be separate from checkout")
    if root.exists():
        raise FileExistsError(root)
    # Check all entrypoints before creating outputs, including exact STEP 9 filename.
    for step,script in SCRIPTS.items():
        if not (MASTER/f"STEP_{step}"/script).is_file():
            raise FileNotFoundError(MASTER/f"STEP_{step}"/script)
    if shutil.disk_usage(root.parent).free<5*1024**3:
        raise ValueError("Require at least 5 GiB free scratch disk")
    root.mkdir()
    configs=root/"configs"; configs.mkdir()
    logs=root/"logs"; logs.mkdir()
    shared=root/"shared"; shared.mkdir()
    mesh=shared/"STEP_0_TO_1"
    result={"scope":"Controlled simulated acquisitions only; no reconstruction.",
        "seed":SEED,"requested_tracks":N_TRACKS,"z_mm":Z_MM,"shared":{},"arms":{}}
    def record():
        (root/"generation_progress.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    env=dict(os.environ)
    env.update(SIM_STRUCTURED_LOGS_ENABLED="0",OPENBLAS_NUM_THREADS="1",BLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",OMP_NUM_THREADS="1",MPLBACKEND="Agg",PYTHONPATH=str(REPO))
    def execute(step, output, mesh_dir, key, *, previous=None, run_id=None, arm=None, target_rows=None):
        physics,runtime=isolated_configs(step,output,mesh_dir,previous=previous,
            run_id=run_id,arm=arm,target_rows=target_rows)
        phys=configs/f"{key}_physics.yaml"; rt=configs/f"{key}_runtime.yaml"
        phys.write_text(yaml.safe_dump(physics,sort_keys=False))
        rt.write_text(yaml.safe_dump(runtime,sort_keys=False))
        argv=[sys.executable,str(MASTER/f"STEP_{step}"/SCRIPTS[step]),"--config",str(phys),"--runtime-config",str(rt)]
        if step!=0:
            argv.append("--no-plots")
        if step=="FINAL":
            argv.extend(["--ignore-backpressure","--backpressure-threshold","0"])
        log=logs/f"{key}.log"
        status={"argv":argv,"physics_sha256":sha256(phys),"runtime_sha256":sha256(rt),"log":str(log)}
        result.setdefault("commands",{})[key]=status
        record()
        with log.open("x") as stream:
            completed=subprocess.run(argv,cwd=REPO,env=env,stdout=stream,stderr=subprocess.STDOUT,check=False)
        status["exit_code"]=completed.returncode
        record()
        if completed.returncode:
            raise RuntimeError(f"{key} failed; see {log}")
        if step not in (0,"FINAL"):
            return validate_manifest(output,step)
    execute(0,mesh,mesh,"shared_0")
    mesh_file=mesh/"param_mesh.csv"
    m=pd.read_csv(mesh_file)
    if len(m)!=1 or int(m.n_tracks.iloc[0])!=N_TRACKS or int(m.done.iloc[0])!=0:
        raise ValueError("Expected one pending benchmark mesh row")
    np.testing.assert_array_equal(m[[f"z_p{k}" for k in range(1,5)]].iloc[0].to_numpy(dtype=float),Z_MM)
    np.testing.assert_allclose(m[[f"eff_p{k}" for k in range(1,5)]].iloc[0].to_numpy(dtype=float),.95)
    result["initial_mesh_sha256"]=sha256(mesh_file);record()
    previous=None;run_id=None
    for step in range(1,8):
        output=shared/f"STEP_{step}_TO_{step+1}"
        stage=execute(step,output,mesh,f"shared_{step}",previous=previous,run_id=run_id)
        result["shared"][str(step)]=stage;record()
        previous=output;run_id=stage["run_id"]
    common_output,common_run=previous,run_id
    shared_hashes={p:sha256(p) for p in result['shared']['7']['chunks']}
    result['shared_step7_chunk_hashes']=shared_hashes
    result["mesh_sha256"]=sha256(mesh_file);record()
    for arm in ("no_slew","rounded_slew"):
        arm_dir=root/arm;arm_dir.mkdir()
        arm_mesh=arm_dir/"STEP_0_TO_1"
        shutil.copytree(mesh,arm_mesh)
        previous,run_id=common_output,common_run
        result["arms"][arm]={}
        for step in (8,9,10):
            output=arm_dir/("STEP_10_TO_FINAL" if step==10 else f"STEP_{step}_TO_{step+1}")
            stage=execute(step,output,arm_mesh,f"{arm}_{step}",previous=previous,run_id=run_id,arm=arm)
            result["arms"][arm][str(step)]=stage;record()
            previous=output;run_id=stage["run_id"]
    if shared_hashes!={p:sha256(p) for p in shared_hashes} or sha256(mesh_file)!=result["mesh_sha256"]:
        raise ValueError("Shared simulation input or mesh changed across arms")
    first,second=(read_ids(result["arms"][arm]["10"]) for arm in ("no_slew","rounded_slew"))
    np.testing.assert_array_equal(first,second)
    result["matched_step10_response"]=compare_step10_chunks(result["arms"]["no_slew"]["10"],result["arms"]["rounded_slew"]["10"])
    target=min(len(first),50000)
    if target<12000:
        raise ValueError(f"Insufficient common STEP 10 rows: {target}; do not generate again")
    result["common_step10_rows"]=len(first);result["target_rows"]=target;record()
    for arm in ("no_slew","rounded_slew"):
        arm_dir=root/arm
        output=arm_dir/"FINAL"
        execute("FINAL",output,arm_dir/"STEP_0_TO_1",f"{arm}_final",
            previous=arm_dir/"STEP_10_TO_FINAL",run_id=result["arms"][arm]["10"]["run_id"],
            arm=arm,target_rows=target)
        result["arms"][arm]["final"]=validate_final_product(output,arm,target)
        record()
    final=[result["arms"][arm]["final"] for arm in ("no_slew","rounded_slew")]
    if final[0]["param_hash"]==final[1]["param_hash"]:
        raise ValueError("Distinct slew physics have identical parameter hash")
    a,b=(pd.read_parquet(f["sidecar"]) for f in final)
    np.testing.assert_array_equal(a.sim_event_id,b.sim_event_id)
    pd.testing.assert_frame_equal(a[["X_gen","Y_gen","Theta_gen","Phi_gen"]],b[["X_gen","Y_gen","Theta_gen","Phi_gen"]],check_exact=True)
    if shared_hashes!={p:sha256(p) for p in shared_hashes} or sha256(mesh_file)!=result["mesh_sha256"]:
        raise ValueError("Shared input changed during final publication")
    result["matched_serialized_sim_event_ids"]=len(a)
    result["status"]="generated"
    record()
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    args=parser.parse_args()
    run(args.root)
