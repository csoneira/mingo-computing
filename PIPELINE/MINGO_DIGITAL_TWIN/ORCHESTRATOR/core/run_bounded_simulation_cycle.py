#!/usr/bin/env python3
"""Bounded native simulation processing: one pending mesh realization, no purge.

Use the installed scientific executables and their original physical settings.
Enqueue is deliberately separate; this processor never alters mesh identities.
"""
import argparse
from contextlib import ExitStack
import csv
import fcntl
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time

import yaml
import lineage_guard as g

SLUGS=("blank_to_generated","generated_to_crossing","crossing_to_hit","hit_to_measured",
       "measured_to_triggered","triggered_to_timing","timing_to_uncalibrated",
       "uncalibrated_to_threshold","threshold_to_trigger","triggered_to_jitter")
INSTALLED="4663655fe618ccc4a6bfd42ccaab60e7e9ce538c"
RESERVE=5*1024**3

class Deferred(RuntimeError): pass

def require(cond,msg):
    if not cond: raise RuntimeError(msg)

def lock(stack,path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    stack.callback(os.close,fd)
    require(stat.S_ISREG(os.fstat(fd).st_mode),"Invalid lock")
    try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: raise Deferred("Simulation or station lock busy") from None

def unassigned(row):
    return g.pending(row) and all(str(row.get(k,"")).strip() in ("","None","nan","<NA>") for k in ("param_set_id","param_date"))

def validate_prefix(root,ids,row,parent=None):
    folder=g.stage(root,len(ids))/g.name(ids)
    meta=g.read_meta(folder)
    errors,notes,lineage=g.inspect_meta(meta,ids,row)
    require(not errors,"Invalid realization "+g.name(ids)+": "+json.dumps(errors))
    require(parent is None or meta.get("upstream")==parent,"Parent realization mismatch: "+g.name(ids))
    require(not any(m.get("param_set_id") not in (None,"","nan","<NA>") for m in lineage.values()),
            "Historical parameter-set identity: "+g.name(ids))
    return meta

def select_rows(rows,audit):
    excluded={i for issue in audit["issues"] for i in issue["rows"]}
    counts={}
    for row in rows:
        if g.pending(row):
            ids=g.chain(row); counts[ids]=counts.get(ids,0)+1
    return [(g.chain(row),row) for i,row in enumerate(rows)
            if i not in excluded and unassigned(row) and counts[g.chain(row)]==1]

def choose_prefix(root,eligible):
    choices=[]
    for ids,row in eligible:
        depth=0; parent=None
        for n in range(1,11):
            folder=g.stage(root,n)/g.name(ids[:n])
            if not folder.exists() and not folder.is_symlink(): break
            parent=validate_prefix(root,ids[:n],row,parent)
            depth=n
        choices.append((depth,ids))
    require(bool(choices),"No eligible pending realization")
    depth,ids=sorted(choices,key=lambda v:(-v[0],v[1]))[0]
    return ids[:depth]

def run(args,env,cwd):
    start=time.monotonic()
    print("Execute "+Path(args[2]).name,flush=True)
    subprocess.run(args,cwd=cwd,env=env,check=True)
    print(f"Completed in {time.monotonic()-start:.3f}s",flush=True)

def backpressure(root,env,sim):
    code=("import json; from pathlib import Path; "
          "from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_FINAL import step_final_daq_to_station_dat as m; "
          "p=Path("+repr(str(sim))+"); r,b=m._canonical_backpressure_owner(p); assert r is not None; "
          "s=m.build_pending_backpressure_snapshot(p,p/'FILES',m.STATIONS_STEP1_DIR_DEFAULT,canonical_root=r,baseline_files=b); "
          "t,_=m.resolve_backpressure_threshold(None,m.BACKPRESSURE_CONFIG_DEFAULT); print(json.dumps(dict(s,threshold=t)))")
    q=json.loads(subprocess.check_output([sys.executable,"-B","-c",code],cwd=root,env=env,timeout=30))
    require(q["threshold"]>0,"Backpressure disabled")
    print("Backpressure "+json.dumps({k:q[k] for k in ("pending_total","threshold","processing","canonical_inbox")}),flush=True)
    if q["pending_total"]>=q["threshold"] or q["processing"] or q["canonical_inbox"]:
        raise Deferred("No free publication slot or canonical inbox awaiting processing")
    return q

def cycle(repo,state):
    require(repo.resolve()==repo and state.resolve()==state,"Noncanonical root/state")
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()==INSTALLED,
            "Installed source changed; requalify processor")
    require(not subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=repo),
            "Tracked principal changes")
    dt=repo/"PIPELINE/MINGO_DIGITAL_TWIN"
    inter=dt/"SIMULATION_OUTPUTS/INTERSTEPS"
    sim=dt/"SIMULATION_OUTPUTS/SIMULATED_DATA"
    mesh=inter/"STEP_0_TO_1/param_mesh.csv"
    runtime=repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"
    locks=runtime/"LOCKS/cron"
    require((runtime/"SETUP/production-enabled").is_file(),"Production gate closed")
    if (runtime/"SETUP/cron-reconcile/maintenance-hold").exists(): raise Deferred("Maintenance hold")
    require(not (runtime/"STATE/sim_intersteps_reset_needed.flag").exists(),"Interstep reset pending; preserve data")
    env=dict(os.environ,DATAFLOW_ROOT=str(repo),PYTHONPATH=str(repo),
             PATH=str(Path(sys.executable).parent)+":/usr/local/bin:/usr/bin:/bin",
             PYTHON_BIN=sys.executable,PYTHONDONTWRITEBYTECODE="1",MPLBACKEND="Agg")
    env.pop("SIM_MAX_UNPROCESSED_FILES",None)
    env.pop("DATAFLOW_PATHS_CONFIG",None)
    with ExitStack() as stack:
        for name in ("sim_enqueue.lock","sim_processing.lock","sim_final.lock"):
            lock(stack,locks/name)
        require(not (sim/".step-final-publication.json").exists(),"Unresolved publication journal")
        require(not any(sim.glob("mi0*.dat")),"Unexpected root-level DAT")
        if min(shutil.disk_usage(p).free for p in (inter,sim))<RESERVE:
            raise Deferred("Insufficient disk reserve; no purge")
        # Canonical station lock may briefly be held by its own cron. Defer safely.
        with ExitStack() as downstream:
            for name in ("sim_ingest_station_data.lock","guide_raw_to_corrected_s0.lock"):
                lock(downstream,locks/name)
            backpressure(repo,env,sim)
        raw=mesh.read_bytes()
        rows=list(csv.DictReader(raw.decode("utf-8").splitlines()))
        if not any(g.pending(r) for r in rows):
            print("No pending mesh rows; enqueue is separately held",flush=True)
            return
        audit=g.audit(inter,rows)
        for issue in audit["issues"][:10]: print("Excluded lineage issue "+json.dumps(issue),flush=True)
        eligible=select_rows(rows,audit)
        prefix=choose_prefix(inter,eligible)
        # Unique private runtime configuration per attempt; no modifications to native YAML.
        with tempfile.TemporaryDirectory(prefix="native-cycle-",dir=state) as work:
            work=Path(work)
            for n in range(len(prefix)+1,11):
                require(mesh.read_bytes()==raw,"Mesh changed during processing")
                if shutil.disk_usage(inter).free<RESERVE: raise Deferred("Disk reserve reached")
                folder=g.stage(inter,n)
                folder.mkdir(exist_ok=True)
                wanted={ids[:n] for ids,row in eligible if ids[:n-1]==prefix}
                require(bool(wanted),"No eligible child for "+g.name(prefix))
                # Native selectors 4–10 may inspect completed rows as well. Prevent
                # generation into a historical missing directory, or overwriting partial data.
                possible={g.chain(r)[:n] for r in rows if g.chain(r)[:n-1]==prefix and (n>=4 or g.pending(r))}
                missing=set()
                for ids in possible:
                    dest=folder/g.name(ids)
                    if dest.exists() or dest.is_symlink():
                        g.read_meta(dest)  # Existing partial output is never reset.
                    else: missing.add(ids)
                require(bool(missing) and missing<=wanted,"Native selection could target historical or ineligible work")
                before={p.name for p in folder.glob("SIM_RUN_*")}
                stage=dt/"MASTER_STEPS"/f"STEP_{n}"
                config=yaml.safe_load((stage/f"config_step_{n}_runtime.yaml").read_text())
                config.update(output_dir=str(folder),param_mesh_dir=str(mesh.parent),param_mesh_sim_run="none")
                if n>1:
                    config.update(input_dir=str(g.stage(inter,n-1)),input_sim_run=g.name(prefix))
                override=work/f"step{n}.yaml"
                override.write_text(yaml.safe_dump(config,sort_keys=False))
                run([sys.executable,"-B",str(stage/f"step_{n}_{SLUGS[n-1]}.py"),
                     "--config",str(stage/f"config_step_{n}_physics.yaml"),
                     "--runtime-config",str(override),"--no-plots"],env,repo)
                new={p.name for p in folder.glob("SIM_RUN_*")}-before
                require(len(new)==1,f"STEP {n}: expected one new realization, got {len(new)}")
                prefix=g.path_ids(Path(next(iter(new))))
                require(prefix in missing,"Native output not in eligible prefix set")
                eligible=[(ids,row) for ids,row in eligible if ids[:n]==prefix]
                require(bool(eligible),"Produced prefix lacks pending row")
                parent=g.read_meta(g.stage(inter,n-1)/g.name(prefix[:-1])) if n>1 else None
                for ids,row in eligible: validate_prefix(inter,prefix,row,parent)
                print("Verified "+g.name(prefix),flush=True)
            eligible=[(ids,row) for ids,row in eligible if ids==prefix]
            require(len(eligible)==1,"Ambiguous final parameter row")
            ids,row=eligible[0]
            meta=validate_prefix(inter,ids,row,g.read_meta(g.stage(inter,9)/g.name(ids[:-1])))
            errors,notes,_=g.inspect_meta(meta,ids,row)
            for note in notes: print("Lineage limitation: "+note,flush=True)
            with ExitStack() as downstream:
                for name in ("sim_ingest_station_data.lock","guide_raw_to_corrected_s0.lock"):
                    lock(downstream,locks/name)
                q=backpressure(repo,env,sim)
                require(mesh.read_bytes()==raw,"Mesh changed before STEP_FINAL")
                final=dt/"MASTER_STEPS/STEP_FINAL"
                cfg=yaml.safe_load((final/"config_step_final_runtime.yaml").read_text())
                cfg.update(input_dir=str(g.stage(inter,10)),input_sim_run=g.name(ids),
                           input_glob="step_10_chunks.chunks.json",input_collect="baseline_only",
                           param_mesh_dir=str(mesh.parent),output_dir=str(sim),sidecar_output_dir=str(sim/"FILES_SIDECARS"))
                config=work/"final.yaml"
                config.write_text(yaml.safe_dump(cfg,sort_keys=False))
                files=sim/"FILES"
                before={p.name for p in files.glob("*.dat")}
                run([sys.executable,"-B",str(final/"step_final_daq_to_station_dat.py"),
                     "--config",str(final/"config_step_final_physics.yaml"),"--runtime-config",str(config),
                     "--backpressure-threshold",str(min(q["threshold"],q["pending_total"]+1))],env,repo)
                after={p.name for p in files.glob("*.dat")}
                new=after-before
                require(len(new)==1 and before<=after and not (sim/".step-final-publication.json").exists(),"Expected one sealed DAT")
                dat=files/next(iter(new))
                require(dat.is_file() and not dat.is_symlink(),"Invalid new DAT")
                print("PUBLISHED "+dat.name,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--state",type=Path,required=True)
    a=parser.parse_args()
    try: cycle(a.repo_root,a.state)
    except Deferred as exc:
        print("DEFERRED "+str(exc),flush=True)
    return 0

if __name__=="__main__": raise SystemExit(main())
