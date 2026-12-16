"""P089: direct STEP_FINAL, ingress and reconstruction from one validated pending STEP10."""
from contextlib import ExitStack
import csv
import fcntl
import json
import importlib.util
import hashlib
import re
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

WORK = Path("/home/mingo/mingo-workspace/development")
ROOT = WORK / "repository"
PROD = Path("/home/mingo/mingo-computing")
INSTALLED = "4663655fe618ccc4a6bfd42ccaab60e7e9ce538c"
RUN = WORK / "scratch/P089/run_001"
DT = PROD / "PIPELINE/MINGO_DIGITAL_TWIN"
AN = PROD / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS"
SIM = DT / "SIMULATION_OUTPUTS/SIMULATED_DATA"
FILES = SIM / "FILES"
INTER = DT / "SIMULATION_OUTPUTS/INTERSTEPS"
MESH = INTER / "STEP_0_TO_1/param_mesh.csv"
REG = SIM / "step_final_simulation_params.csv"
S0 = Path("/home/data/mingo/ESSENTIAL_STEP1_V3/MINGO00")
PROFILE = S0.parent / "station0-operations.yaml"
STATE = PROD / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00/STAGE_0/SIMULATION"
DELIVERY = STATE / "canonical_delivery"
OWNER = STATE / ".canonical-step1-owner.json"
RUNTIME = PROD / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"
STEP1 = AN / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml"
FINAL = DT / "MASTER_STEPS/STEP_FINAL"
PY = PROD / ".venv/bin/python3"
RESERVE = 5 * 1024**3
ERR = Path("CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/SEARCH_FOR_ERRORS")
MAINT = ("clean_dataflow.sh", "file_flow_tracker.py --apply", "stop_execution.sh", "watchdog_process_counts.sh",
         "sim_maintenance.py", "prune_step_final_params.py")
SCI = ("run_main_simulation_cycle.sh", "run_step.sh", "run_step_final_cron.sh",
       "step_final_daq_to_station_dat.py", "ingest_simulated_station_data.py",
       "guide_raw_to_corrected.sh", "guide_step1.py", "step_0_setup_to_blank.py",
       "step_1_blank_to_particle.py")
ENV = dict(os.environ, DATAFLOW_ROOT=str(PROD), PYTHON_BIN=str(PY),
           PATH=str(PY.parent)+":/usr/local/bin:/usr/bin:/bin",
           PYTHONPATH=str(PROD), PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg",
           RUN_STEP_AUTOCLEAN_CONFLICTS="0", RUN_STEP_OBLITERATE_UNINTERESTING_STEP1_LINES="0",
           RUN_STEP_MAX_COMPLETED_LINES="1", RUN_STEP_INCLUDE_FINAL_IN_ALL="0",
           RUN_STEP_STUCK_ALERTS_ENABLED="0")
ENV.pop("SIM_MAX_UNPROCESSED_FILES", None)

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def capture(args, *, cwd=PROD):
    return subprocess.check_output(args, cwd=cwd, env=ENV, timeout=30)

def run(label, args, record, *, cwd=PROD, env=ENV):
    # Scientific execution is synchronous; no timeout or forced termination.
    with (RUN / (label + ".log")).open("xb") as log:
        rc = subprocess.run(args,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT).returncode
    record(f"{label}: exit={rc}")
    # Publish useful recent execution evidence even on a nominal zero exit.
    with (RUN / (label + ".log")).open("rb") as log:
        log.seek(max(0, (RUN / (label + ".log")).stat().st_size - 65536))
        lines = log.read(65536).decode(errors="replace").splitlines()
    decisive = [line for line in lines if re.search(r"Traceback|Error:|Exception:|failed|skipp|blocked|Saved|complete|published|delivered|passed", line, re.I)]
    for line in (decisive[-16:] if decisive else lines[-12:]):
        if re.search(r"password|passwd|secret|credential|bearer|authorization|api[_ -]?key|token|private.key|cookie|https?://|@",line,re.I):
            record("[sensitive text omitted]")
        else:
            record(" ".join(line.split())[:450])
    require(rc == 0, label + " failed; private log retained")

def ordinary(path):
    return path.is_file() and not path.is_symlink()

def cron():
    return capture(["crontab","-l"])

def active(line):
    return line.strip() and not line.lstrip().startswith(b"#")

def contains(line, patterns):
    return any(pattern.encode() in line for pattern in patterns)

def no_workers():
    # Ignore our own process; match actual relevant script names, not generic Python.
    raw = capture(["ps","-eo","pid=,args="])
    names = SCI + MAINT
    matches = [line for line in raw.splitlines() if contains(line,names)]
    require(not matches, f"{len(matches)} affected processes remain; no writer interrupted")

def lock_existing(stack, path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    stack.callback(os.close, fd)
    require(stat.S_ISREG(os.fstat(fd).st_mode), "Invalid existing orchestrator lock")
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

def pending():
    code = (
      "import json; from pathlib import Path; "
      "from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_FINAL import step_final_daq_to_station_dat as m; "
      "p=Path("+repr(str(SIM))+"); "
      "r=m.build_pending_backpressure_snapshot(p,p/'FILES',m.STATIONS_STEP1_DIR_DEFAULT); "
      "t,_=m.resolve_backpressure_threshold(None,m.BACKPRESSURE_CONFIG_DEFAULT); "
      "print(json.dumps({'pending':r['pending_total'],'threshold':t,'processing':r['processing']}))"
    )
    return json.loads(capture([str(PY),"-B","-c",code]))

def dat_names():
    return {p.name for p in FILES.glob("*.dat")}

def manifests():
    return {p.relative_to(INTER/"STEP_10_TO_FINAL") for p in
            (INTER/"STEP_10_TO_FINAL").glob("SIM_RUN_*/**/step_10_chunks.chunks.json") if ordinary(p)}

def audit_pending(record):
    # A conflict in another mesh row does not authorize or disqualify this
    # acquisition. Retain the full audit; exclude every row linked to any issue.
    path = ROOT / "DOCUMENTATION/AUDIT/LINEAGE/lineage_guard.py"
    spec = importlib.util.spec_from_file_location("lineage_guard", path)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    raw = MESH.read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    audit = guard.audit(INTER, rows)
    digest = hashlib.sha256(raw).hexdigest()
    audit["mesh_sha256"] = digest
    (RUN / "lineage.json").write_text(json.dumps(audit, indent=2))
    excluded = set()
    for issue in audit["issues"]:
        indexes = issue.get("rows")
        require(isinstance(indexes, list) and bool(indexes)
                and all(type(i) is int and 0 <= i < len(rows) for i in indexes),
                "Unscoped lineage issue; stop")
        excluded.update(indexes)
        record("Lineage exclusion: " + json.dumps(issue)[:900])
    record("Excluded mesh rows: " + json.dumps(sorted(excluded)))
    require(MESH.read_bytes() == raw, "Mesh changed during lineage audit")
    return guard, rows, excluded, digest, audit["warnings"]

def select_pending_manifest(record, guard, audited_rows, excluded, digest, warnings):
    # Reuse the scheduler's exact physical-lineage and chunk completeness checks.
    # This is read-only, no generation, no rewriting existing realization data.
    import pandas as pd
    helper_path = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/ORCHESTRATOR/helpers/refresh_step_work_cache.py"
    spec = importlib.util.spec_from_file_location("work_cache", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    mesh = pd.read_csv(MESH)
    require({"done", "param_set_id", *(f"step_{i}_id" for i in range(1,11))} <= set(mesh.columns),
            "Required mesh columns absent")
    require(hashlib.sha256(MESH.read_bytes()).hexdigest() == digest and len(mesh) == len(audited_rows),
            "Mesh changed after audit")
    pending_rows = {}
    for idx, row in mesh.iterrows():
        if int(row.get("done",0)) == 1:
            continue
        ids = [helper.normalize_id(row[f"step_{i}_id"]) for i in range(1,11)]
        if all(ids):
            pending_rows.setdefault("SIM_RUN_"+"_".join(ids), []).append({**row.to_dict(), "_audit_index": int(idx)})
    eligible = []
    for path in sorted(manifests()):
        if len(path.parts) != 2:
            continue
        name = path.parts[0]
        rows = pending_rows.get(name, [])
        if len(rows) != 1 or rows[0]["_audit_index"] in excluded:
            continue
        folder = INTER/"STEP_10_TO_FINAL"/name
        if folder.is_symlink() or not helper.has_expected_output(10,folder)[0]:
            continue
        if not helper.step10_matches_current_mesh(folder,pending_rows):
            continue
        payload = json.loads((folder/path.parts[1]).read_text())
        if not isinstance(payload.get("chunks"),list) or not payload["chunks"]:
            continue
        meta = payload.get("metadata",{})
        if meta.get("sim_run") != name or meta.get("step") != "STEP_10":
            continue
        # Prefer an unassigned pending row; a partially published assigned row
        # requires separate reconciliation instead of silent duplication.
        if not pd.isna(rows[0].get("param_set_id")):
            continue
        idx = rows[0]["_audit_index"]
        row = audited_rows[idx]
        ids = guard.chain(row)
        try:
            authoritative = guard.read_meta(folder)
            problems, notes, lineage = guard.inspect_meta(authoritative, ids, row)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            record(f"Rejected row {idx}: {type(exc).__name__}")
            continue
        if problems:
            record(f"Rejected row {idx}: {json.dumps(problems)[:600]}")
            continue
        # The source mesh has no assigned set ID. A historical assigned ID in
        # nested metadata cannot be silently reinterpreted as this pending row.
        if any(m.get("param_set_id") not in (None, "", "nan", "<NA>")
               for m in lineage.values()):
            record(f"Rejected row {idx}: upstream assigned parameter identity")
            continue
        eligible.append((path, idx, notes))
    record(f"Exact pending unassigned STEP10 realizations eligible for direct publication: {len(eligible)}")
    require(bool(eligible),"No uniquely matched unassigned STEP10 realization; do not generate or adopt stale data")
    selected, idx, notes = eligible[0]
    record("Selected existing validated realization: "+selected.parts[0]+f"; row={idx}")
    for note in notes:
        record("Selected lineage limitation: "+note)
    for warning in warnings:
        if idx in warning.get("rows", []):
            record("Selected audit warning: "+json.dumps(warning)[:600])
    return selected

def preflight(record):
    require(capture(["git","rev-parse","HEAD"]).decode().strip()==INSTALLED,"Installed principal revision changed")
    require(not capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked principal changes")
    require(PY.is_file() and S0.is_dir() and not S0.is_symlink(),"Missing principal runtime or station root")
    require(ordinary(S0/".essential-step1-v3-station-0"),"Canonical station marker absent")
    for p in (S0/"inbox",S0/"working"):
        require(p.is_dir() and not p.is_symlink() and not any(p.iterdir()),"Station inbox or working area not empty")
    require(not OWNER.exists() and not OWNER.is_symlink(),"Existing canonical owner requires review")
    require(not PROFILE.exists() and not PROFILE.is_symlink(),"Existing operational profile requires review")
    require(STATE.is_dir() and not STATE.is_symlink(),"Missing existing simulation state directory")
    require(not DELIVERY.is_symlink() and (not DELIVERY.exists() or DELIVERY.is_dir()),"Invalid delivery directory")
    require(not list(DELIVERY.glob("*.intent.json")),"Unresolved delivery intent")
    for p in (REG,MESH,STEP1,STATE/"imported_basenames.csv",STATE/"imported_basenames_history.csv",
              SIM/".step-final-publication.lock"):
        require(ordinary(p),"Missing required regular file: "+p.name)
    for p in (STATE/"imported_basenames.csv",STATE/"imported_basenames_history.csv"):
        with p.open(newline="") as stream:
            require({"basename","execution_timestamp"} <= set(next(csv.reader(stream),[])),
                    "Invalid historical ingestion registry")
    require(not (SIM/".step-final-publication.json").exists(),"Publication journal pending")
    require(not any(SIM.glob("mi0*.dat")),"Unexpected root-level DAT; do not auto-relocate")
    require(min(shutil.disk_usage(p).free for p in (S0,SIM,INTER))>=RESERVE,"Insufficient disk reserve")
    q=pending()
    record("Backpressure before work: "+json.dumps(q))
    require(q["threshold"]>0 and q["pending"]<q["threshold"] and q["processing"]==0,
            "No safe backpressure slot")
    return q

def verify_products(stem):
    code = (
      "from pathlib import Path; from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as g; "
      "r=Path("+repr(str(S0))+"); n="+repr(stem)+"; "
      "pairs=list(g.task_lake_products(r,n)); assert len(pairs)==8; "
      "assert all((r/'completed'/n/a).is_file() and b.is_file() and (r/'completed'/n/a).samefile(b) for a,b in pairs); "
      "assert (r/'metadata'/('calibration_'+n+'.json')).is_file(); "
      "assert all((r/'metadata'/('task_'+str(i)+'.csv')).is_file() for i in range(5)); "
      "assert not any((r/'working').iterdir()); print('8/8 archived lake hardlinks and metadata verified')"
    )
    return capture([str(PY),"-B","-c",code]).decode().strip()

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    changed=False
    paused=None
    original=None
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as report:
        def record(text):
            print(text,file=report,flush=True)
            print(text,flush=True)
        try:
            original=cron()
            require(not any(active(l) and contains(l,SCI) for l in original.splitlines()),"Scientific cron unexpectedly active")
            paused=b"".join((b"# P089 temporary maintenance hold: "+line if active(line) and contains(line,MAINT) else line)
                            for line in original.splitlines(keepends=True))
            (RUN/"crontab.original").write_bytes(original)
            if paused!=original:
                require(cron()==original,"Crontab changed before maintenance hold")
                subprocess.run(["crontab","-"],input=paused,check=True)
                require(cron()==paused,"Maintenance hold not verified")
            record("Affected maintenance temporarily held; independent retrieval and dashboard unchanged")
            no_workers()
            with ExitStack() as stack:
                for n in ("sim_enqueue.lock","sim_processing.lock","sim_final.lock"):
                    lock_existing(stack,RUNTIME/"LOCKS/cron"/n)
                q=preflight(record)
                guard, rows, excluded, digest, warnings = audit_pending(record)
                selected=select_pending_manifest(record, guard, rows, excluded, digest, warnings)
                old_dat=dat_names()
                import yaml
                runtime=yaml.safe_load((FINAL/"config_step_final_runtime.yaml").read_text())
                runtime.update(input_dir=str(INTER/"STEP_10_TO_FINAL"),input_sim_run=selected.parts[0],
                               input_glob=str(Path(*selected.parts[1:])),input_collect="baseline_only",
                               param_mesh_dir=str(MESH.parent),output_dir=str(SIM),
                               sidecar_output_dir=str(SIM/"FILES_SIDECARS"))
                config=RUN/"step_final_runtime.yaml"
                config.write_text(yaml.safe_dump(runtime,sort_keys=False))
                q2=pending()
                require(q2["threshold"]==q["threshold"] and q2["pending"]<q2["threshold"] and q2["processing"]==0,
                        "Backpressure changed before final publication")
                # One additional file maximum, never exceed installed gate.
                cap=min(q2["pending"]+1,q2["threshold"])
                require(hashlib.sha256(MESH.read_bytes()).hexdigest() == digest,
                        "Mesh changed before STEP_FINAL")
                changed=True
                run("step-final",[str(PY),"-B",str(FINAL/"step_final_daq_to_station_dat.py"),
                    "--config",str(FINAL/"config_step_final_physics.yaml"),"--runtime-config",str(config),
                    "--backpressure-threshold",str(cap)],record)
                new=dat_names()-old_dat
                require(len(new)==1,f"Expected one new published DAT; observed {len(new)}")
                require(old_dat <= dat_names(),"Existing producer DAT disappeared")
                dat=FILES/next(iter(new))
                require(ordinary(dat) and not (SIM/".step-final-publication.json").exists(),"Final publication not sealed")
                profile={"activation_enabled":True,"stations":{str(i):{"enabled":False} for i in range(5)}}
                profile["stations"]["0"]={"enabled":True,"root":str(S0),"simulation_registry":str(REG),
                    "step1_config":str(STEP1),"minimum_free_bytes":RESERVE,"max_files":1}
                with PROFILE.open("x",encoding="utf-8") as f:
                    yaml.safe_dump(profile,f,sort_keys=False)
                    f.flush()
                    os.fsync(f.fileno())
                DELIVERY.mkdir(exist_ok=True)
                run("canonical-ingress",[str(PY),"-B",str(AN/"STAGES/STAGE_0/SIMULATION/ingest_simulated_station_data.py"),
                    "--source-dir",str(FILES),"--canonical-repo-root",str(PROD),"--canonical-profile",str(PROFILE),
                    "--canonical-dat",str(dat)],record)
                require((S0/"inbox"/dat.name).is_file() and ordinary(DELIVERY/(dat.stem+".receipt.json")),
                        "Canonical delivery not verified")
                run("reconstruction",["/bin/bash",str(AN/"STAGES/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh"),
                    "-s","0","--operations-config",str(PROFILE)],record)
                record(verify_products(dat.stem))
                record("Fresh acquisition: "+dat.stem)
                status=0
            # Verify actual served index; no forced refresh or interruption.
            try:
                opener=build_opener(ProxyHandler({}))
                with opener.open("http://127.0.0.1:8765/api/index",timeout=5) as response:
                    snapshot=json.loads(response.read(16*1024*1024))
                visible=any(row.get("acquisition")==dat.stem for row in snapshot.get("index",[]))
                record("Dashboard: served; fresh acquisition visible="+str(visible))
            except Exception:
                record("Dashboard: served evidence unavailable")
        except Exception as exc:
            status=1 if changed else 2
            # Private child logs retain exact errors; report only controlled message.
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        finally:
            if original is not None and paused is not None and paused!=original:
                try:
                    current=cron()
                    if current==paused:
                        subprocess.run(["crontab","-"],input=original,check=True)
                        require(cron()==original,"Original schedule not restored")
                    else:
                        require(current==original,"Crontab externally changed; not overwritten")
                    record("Original schedule verified; periodic scientific jobs remain held")
                except Exception:
                    status=1
                    record("Schedule restoration unresolved; private original retained")
            if original is not None and paused == original:
                try:
                    record("Original schedule unchanged="+str(cron()==original))
                    if cron()!=original: status=1
                except Exception:
                    status=1
                    record("Original schedule verification unavailable")
            if changed:
                record("Publication journal present="+str((SIM/".step-final-publication.json").exists()))
                record("Canonical delivery intents="+str(len(list(DELIVERY.glob("*.intent.json")))))
                record("Canonical working entries="+str(len(list((S0/"working").iterdir()))))
            record(f"Elapsed seconds={time.monotonic()-started:.3f}; no automatic retry, data deletion or periodic activation")
    return status

if __name__=="__main__":
    raise SystemExit(main())
