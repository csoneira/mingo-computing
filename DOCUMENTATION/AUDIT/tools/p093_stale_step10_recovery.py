"""P093: regenerate only the stale STEP10 realization, preserve its historical cache."""
from contextlib import ExitStack
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import p089_scoped_recovery as p

RUN=p.WORK/"scratch/P093/run_001"
CRON=p.RUNTIME/"SETUP/cron-reconcile"
EXPECTED="SIM_RUN_003_011_003_001_001_001_001_001_002_001"
RECOVERY=p.INTER.resolve()/".recovery-P093"
OUT=RECOVERY/"STEP_10_TO_FINAL"
STEP10=p.DT/"MASTER_STEPS/STEP_10"
require=p.require

def run(label,args,record):
    log=RUN/(label+".log")
    with log.open("xb") as f:
        result=subprocess.run(args,cwd=p.PROD,env=p.ENV,stdout=f,stderr=subprocess.STDOUT)
    record(f"{label}: exit={result.returncode}")
    with log.open("rb") as f:
        f.seek(max(0,log.stat().st_size-32768))
        lines=f.read(32768).decode(errors="replace").splitlines()
    for line in lines[-22:]:
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
            record(" ".join(line.split())[:600])
    require(result.returncode==0,label+" failed; exact log retained")

def snapshot():
    code=(
      "import json; from pathlib import Path; "
      "from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_FINAL import step_final_daq_to_station_dat as m; "
      "p=Path("+repr(str(p.SIM))+"); "
      "root,baseline=m._canonical_backpressure_owner(p); assert root is not None; "
      "r=m.build_pending_backpressure_snapshot(p,p/'FILES',m.STATIONS_STEP1_DIR_DEFAULT,canonical_root=root,baseline_files=baseline); "
      "t,_=m.resolve_backpressure_threshold(None,m.BACKPRESSURE_CONFIG_DEFAULT); "
      "print(json.dumps(dict(r,threshold=t)))"
    )
    return json.loads(p.capture([str(p.PY),"-B","-c",code]))

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    changed=False
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s): print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal revision changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked principal changes")
            original=p.cron()
            require(original==(CRON/"add_to_crontab.info").read_bytes()==(CRON/"last-applied.crontab").read_bytes(),"Cron desired/applied/live differ")
            require(not (CRON/"maintenance-hold").exists(),"Operator maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(not any(p.contains(l,p.SCI+p.MAINT) for l in active),"Unexpected directly scheduled science or maintenance command")
            require(sum(b"# mingo-station0-" in l for l in active)==2,"Expected both downstream launchers")
            require(p.ordinary(p.OWNER) and p.ordinary(p.PROFILE),"Canonical route missing")
            require(not (p.SIM/".step-final-publication.json").exists() and not list(p.DELIVERY.glob("*.intent.json")),"Unresolved transaction")
            require(not any((p.S0/"working").iterdir()) and not any((p.S0/"inbox").iterdir()),"Existing station work must finish first")
            with ExitStack() as stack:
                for n in ("sim_enqueue.lock","sim_processing.lock","sim_final.lock","sim_ingest_station_data.lock","guide_raw_to_corrected_s0.lock"):
                    p.lock_existing(stack,p.RUNTIME/"LOCKS/cron"/n)
                p.lock_existing(stack,CRON/"reconcile.lock")
                require(p.cron()==original,"Cron changed during lock acquisition")
                # No scheduled generator, no destructive maintenance, no competing downstream worker.
                p.no_workers()
                require(shutil.disk_usage(p.INTER).free>=p.RESERVE,"Insufficient recovery disk reserve")
                spec=importlib.util.spec_from_file_location("lineage_guard",p.ROOT/"DOCUMENTATION/AUDIT/LINEAGE/lineage_guard.py")
                guard=importlib.util.module_from_spec(spec)
                spec.loader.exec_module(guard)
                raw=p.MESH.read_bytes()
                rows=list(csv.DictReader(raw.decode("utf-8").splitlines()))
                matches=[i for i,row in enumerate(rows) if guard.pending(row) and guard.name(guard.chain(row))==EXPECTED]
                require(len(matches)==1,"Expected one pending stale realization")
                idx=matches[0]
                row=rows[idx]
                require(all(str(row.get(k,"")).strip() in ("","None","nan","<NA>") for k in ("param_set_id","param_date")),"Row already assigned")
                audit=guard.audit(p.INTER,rows)
                (RUN/"lineage.json").write_text(json.dumps(audit,indent=2))
                issues=[i for i in audit["issues"] if idx in i["rows"]]
                require(len(issues)==1 and issues[0]["kind"]=="parent_realization_mismatch" and issues[0]["run"]==EXPECTED,"Unexpected selected-row audit issue")
                record("Confirmed isolated stale STEP10: "+json.dumps(issues[0]))
                ids=guard.chain(row)
                parent=p.INTER/"STEP_9_TO_10"/guard.name(ids[:-1])
                old=p.INTER/"STEP_10_TO_FINAL"/EXPECTED
                require(p.ordinary(parent/"step_9_chunks.chunks.json") and p.ordinary(old/"step_10_chunks.chunks.json"),"Expected authoritative manifests missing")
                old_manifest=(old/"step_10_chunks.chunks.json").read_bytes()
                old_digest=hashlib.sha256(old_manifest).hexdigest()
                parent_meta=guard.read_meta(parent)
                problems,notes,lineage=guard.inspect_meta(parent_meta,ids[:-1],row)
                require(not problems,"STEP9 lineage invalid: "+json.dumps(problems))
                require(not any(m.get("param_set_id") not in (None,"","nan","<NA>") for m in lineage.values()),"Historical assigned upstream identity")
                for note in notes: record("Lineage limitation: "+note)
                record("Canonical backpressure before generation: "+json.dumps(snapshot(),sort_keys=True))
                require(not RECOVERY.exists() and not RECOVERY.is_symlink(),"Recovery output already exists; preserve")
                require(p.MESH.read_bytes()==raw,"Mesh changed during selection")
                RECOVERY.mkdir(mode=0o700)
                changed=True
                import yaml
                runtime=yaml.safe_load((STEP10/"config_step_10_runtime.yaml").read_text())
                runtime.update(input_dir=str(parent.parent),input_sim_run=parent.name,input_glob="step_9_chunks.chunks.json",
                               output_dir=str(OUT),param_mesh_dir=str(p.MESH.parent),param_mesh_sim_run="none")
                config=RUN/"step10_runtime.yaml"
                config.write_text(yaml.safe_dump(runtime,sort_keys=False))
                # Ensure the upstream prefix has only the required pending step10 ID.
                require({guard.chain(r)[-1] for r in rows if guard.chain(r)[:-1]==ids[:-1]}=={ids[-1]},
                        "STEP10 ID ambiguous for selected prefix")
                run("step10",[str(p.PY),"-B",str(STEP10/"step_10_triggered_to_jitter.py"),
                    "--config",str(STEP10/"config_step_10_physics.yaml"),"--runtime-config",str(config),"--no-plots"],record)
                folder=OUT/EXPECTED
                require(p.ordinary(folder/"step_10_chunks.chunks.json"),"New STEP10 manifest absent")
                meta=guard.read_meta(folder)
                problems,notes,_=guard.inspect_meta(meta,ids,row)
                require(not problems and meta.get("upstream")==parent_meta,"New realization failed exact lineage validation")
                require(hashlib.sha256((old/"step_10_chunks.chunks.json").read_bytes()).hexdigest()==old_digest,"Historical manifest changed")
                record("New independent STEP10 verified; historical manifest unchanged: "+old_digest)
                q=snapshot()
                record("Canonical backpressure before publication: "+json.dumps(q,sort_keys=True))
                require(q["threshold"]>0 and q["pending_total"]<q["threshold"] and q["processing"]==0,"Backpressure full; regenerated realization retained, no bypass")
                runtime=yaml.safe_load((p.FINAL/"config_step_final_runtime.yaml").read_text())
                runtime.update(input_dir=str(OUT),input_sim_run=EXPECTED,input_glob="step_10_chunks.chunks.json",
                               input_collect="baseline_only",param_mesh_dir=str(p.MESH.parent),
                               output_dir=str(p.SIM),sidecar_output_dir=str(p.SIM/"FILES_SIDECARS"))
                config=RUN/"stepfinal_runtime.yaml"
                config.write_text(yaml.safe_dump(runtime,sort_keys=False))
                old_dat=p.dat_names()
                require(p.MESH.read_bytes()==raw,"Mesh changed before STEP_FINAL")
                run("step-final",[str(p.PY),"-B",str(p.FINAL/"step_final_daq_to_station_dat.py"),
                    "--config",str(p.FINAL/"config_step_final_physics.yaml"),"--runtime-config",str(config),
                    "--backpressure-threshold",str(min(q["threshold"],q["pending_total"]+1))],record)
                new=p.dat_names()-old_dat
                require(len(new)==1 and old_dat<=p.dat_names(),"Expected one additional sealed DAT")
                dat=p.FILES/next(iter(new))
                require(p.ordinary(dat) and not (p.SIM/".step-final-publication.json").exists(),"Publication not sealed")
                run("canonical-ingress",[str(p.PY),"-B",str(p.AN/"STAGES/STAGE_0/SIMULATION/ingest_simulated_station_data.py"),
                    "--source-dir",str(p.FILES),"--canonical-repo-root",str(p.PROD),"--canonical-profile",str(p.PROFILE),
                    "--canonical-dat",str(dat)],record)
                require((p.S0/"inbox"/dat.name).is_file() and p.ordinary(p.DELIVERY/(dat.stem+".receipt.json")),"Delivery incomplete")
                run("reconstruction",["/bin/bash",str(p.AN/"STAGES/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh"),
                    "-s","0","--operations-config",str(p.PROFILE)],record)
                record(p.verify_products(dat.stem))
                record("New acquisition: "+dat.stem)
                status=0
        except Exception as exc:
            status=1 if changed else 2
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record("Publication journal present="+str((p.SIM/".step-final-publication.json").exists()))
        record("Canonical delivery intents="+str(len(list(p.DELIVERY.glob("*.intent.json")))))
        record("Canonical working entries="+str(len(list((p.S0/"working").iterdir()))))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no cache deletion, mesh identity reissue, source deployment or new cron activation.")
    return status

if __name__=="__main__": raise SystemExit(main())
