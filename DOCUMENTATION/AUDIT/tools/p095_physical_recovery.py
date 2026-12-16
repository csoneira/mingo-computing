"""P095: actual physical-station Tasks0–4 replays and dashboard coverage."""
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

import p090_downstream_activation as q
p=q.p
RUN=p.WORK/"scratch/P095/run_001"
CRON=p.RUNTIME/"SETUP/cron-reconcile"
LAUNCH=p.RUNTIME/"SETUP/physical-step1"
BASE=p.S0.parent
REPLAY=BASE/".physical-replay-P095"
LEGACY=p.PROD/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
PROBE=p.ROOT/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/station_probe.py"
require=p.require
sys.path.insert(0,str(p.ROOT/"CONTEXTUAL/CONFIG/SETUP"))
import reconcile_cron as r
sys.path.insert(0,str(p.PROD))
import pandas as pd
import yaml
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as g

MAX_BYTES=2*1024**3

def run(label,args,record,*,cwd=p.PROD):
    log=RUN/(label+".log")
    with log.open("xb") as f:
        result=subprocess.run(args,cwd=cwd,env=p.ENV,stdout=f,stderr=subprocess.STDOUT)
    record(f"{label}: exit={result.returncode}")
    with log.open("rb") as f:
        f.seek(max(0,log.stat().st_size-32768))
        lines=f.read(32768).decode(errors="replace").splitlines()
    decisive=[l for l in lines if re.search(r"Traceback|Error:|Exception:|failed|skipp|blocked|Essential Task|saved|complete",l,re.I)]
    for line in (decisive[-18:] if decisive else lines[-8:]):
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
            record(" ".join(line.split())[:450])
    require(result.returncode==0,label+" failed; exact log retained")

def signature(s):
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns

def digest_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def select(station,archive,config,record):
    require(archive.is_dir(),"Legacy Task0 COMPLETED_DIRECTORY unavailable")
    require(p.ordinary(config),"Exact physical run dictionary missing")
    table=pd.read_csv(config,skiprows=1)
    candidates=[]
    valid=0
    oversized=0
    for path in archive.iterdir():
        if path.suffix.lower()!=".dat" or path.is_symlink() or not path.is_file():
            continue
        try: stamp=g.acquisition_timestamp(path.stem,station)
        except ValueError: continue
        valid+=1
        size=path.stat().st_size
        if not 0<size<=MAX_BYTES:
            oversized+=1
            continue
        candidates.append((stamp,path))
    record(f"MINGO0{station} archived DAT inventory: valid_names={valid}; oversized_or_empty={oversized}; bounded_candidates={len(candidates)}")
    for _,path in sorted(candidates,key=lambda x:(x[0],x[1].name),reverse=True)[:100]:
        try:
            if g.compatible_run_group(table,[path.stem],station):
                return path
        except (ValueError,KeyError,TypeError):
            continue
    raise RuntimeError("No compatible archived DAT within bounded latest 100 candidates")

def copy_archive(source,dest):
    fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as src:
        initial=os.fstat(src.fileno())
        require(stat.S_ISREG(initial.st_mode) and 0<initial.st_size<=MAX_BYTES,"Invalid archived DAT")
        require(signature(source.lstat())==signature(initial),"Archive identity changed")
        g.require_free_space(dest.parent,p.RESERVE,initial.st_size*4)
        sha=hashlib.sha256()
        with dest.open("xb") as out:
            while True:
                block=src.read(1024*1024)
                if not block: break
                out.write(block)
                sha.update(block)
            out.flush()
            os.fsync(out.fileno())
        require(signature(os.fstat(src.fileno()))==signature(initial)
                and signature(source.lstat())==signature(initial),"Archived source changed during copy")
        require(dest.stat().st_size==initial.st_size and digest_file(dest)==sha.hexdigest(),"Replay copy mismatch")
    g.sync_directory(dest.parent)
    return initial,sha.hexdigest()

def verify(root,station,name):
    g.validate_completed_lake(root,station)
    archive=root/"completed"/name
    links=list(g.task_lake_products(root,name))
    require(len(links)==8,"Expected eight scientific products")
    for relative,target in links:
        require(p.ordinary(archive/relative) and p.ordinary(target)
                and target.samefile(archive/relative),"Archive/lake product mismatch")
    require(p.ordinary(root/"metadata"/f"calibration_{name}.json"),"Missing calibration metadata")
    for task in range(5):
        with (root/"metadata"/f"task_{task}.csv").open(newline="") as f:
            rows=[row for row in csv.DictReader(f) if row.get("acquisition")==name]
        require(any(float(row["completion_fraction"])==1 for row in rows),f"Task {task} completion not recorded")
    require(not any((root/"working").iterdir()) and not any((root/"inbox").iterdir()),"Incomplete station transaction")

def physical(station,record):
    root=BASE/f"MINGO0{station}"
    archive=LEGACY/f"MINGO0{station}/STAGE_1/EVENT_DATA/STEP_1/TASK_0/INPUT_FILES/COMPLETED_DIRECTORY"
    config=p.AN/f"SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_{station}/input_file_mingo0{station}.csv"
    require(not root.exists() and not root.is_symlink(),"Station root already exists; preserve and inspect")
    source=select(station,archive,config,record)
    source=source.parent.resolve(strict=True)/source.name
    require(p.ordinary(source),"Archived DAT changed")
    staging=REPLAY/f"MINGO0{station}"
    staging.mkdir(mode=0o700)
    dest=staging/source.name
    config_sha=digest_file(config)
    initial,sha=copy_archive(source,dest)
    record(f"MINGO0{station} selected real historical DAT {source.name}; bytes={initial.st_size}; SHA256={sha}")
    (staging/"replay-provenance.json").write_text(json.dumps({"station":station,"source":str(source),
        "sha256":sha,"bytes":initial.st_size,"run_config":str(config),"run_config_sha256":config_sha,
        "purpose":"historical physical acquisition replay; original retained"},indent=2))
    args=["/bin/bash",str(q.GUIDE),"--station",station,"--root",str(root),"--run-config",str(config),
          "--minimum-free-bytes",str(p.RESERVE)]
    run("initialize-s"+station,args+["--initialize"],record)
    require(digest_file(config)==config_sha,"Run dictionary changed before replay")
    # Exclusive ownership applies only to our private verified replay copy.
    # No original historical or current producer queue file is moved.
    run("reconstruct-s"+station,["/bin/bash",str(q.GATE),"--tag","step1_physical_canary_s"+station,
        "--skip-exit-code","75","--",*args,"--step1-config",str(p.STEP1),"--max-files","1",
        "--sealed-dat",str(dest),"--confirm-exclusive-source"],record)
    require(signature(source.lstat())==signature(initial) and digest_file(source)==sha,"Original archive changed")
    require(digest_file(config)==config_sha,"Run dictionary changed during replay")
    require(digest_file(root/"completed"/source.stem/source.name)==sha,"Completed input bytes differ")
    verify(root,station,source.stem)
    record(f"MINGO0{station}: Tasks 0–4 complete, 8/8 archive/lake links, original DAT unchanged")
    return source.stem,root,config

def profile_and_launcher(station,root,config):
    profile=BASE/f"station{station}-operations.yaml"
    require(not profile.exists() and not profile.is_symlink(),"Existing physical profile; preserve")
    spec={"activation_enabled":True,"stations":{str(n):({"enabled":True,"root":str(root),
        "run_config":str(config),"step1_config":str(p.STEP1),"minimum_free_bytes":p.RESERVE,
        "max_files":1} if str(n)==station else {"enabled":False}) for n in range(5)}}
    with profile.open("x") as f:
        yaml.safe_dump(spec,f,sort_keys=False)
        f.flush()
        os.fsync(f.fileno())
    target=LAUNCH/f"reconstruct-s{station}.sh"
    lock=q.LOCK/f"guide_raw_to_corrected_s{station}.lock"
    require(not lock.is_symlink() and (not lock.exists() or lock.is_file()),"Invalid station cron lock")
    cmd=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),"PYTHON_BIN="+str(p.PY),
         "PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin","MPLBACKEND=Agg","PYTHONDONTWRITEBYTECODE=1",
         "/bin/bash",str(q.WRAPPER),str(q.LOG/f"STAGE_1/EVENT_DATA/guide_raw_to_corrected_{station}.log"),
         "--","/usr/bin/flock","-n",str(lock),"/bin/bash",str(q.GATE),"--tag",f"step1_v3_s{station}",
         "--skip-exit-code","75","--","/bin/bash",str(q.GUIDE),"-s",station,"--operations-config",str(profile)]
    r.atomic_write(target,("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode())
    subprocess.run(["/bin/bash","-n",str(target)],check=True)
    return target

def probe_stations(record):
    spec=importlib.util.spec_from_file_location("station_probe",PROBE)
    probe=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(probe.probe,(1,2,3,4)):
            record("Physical DAQ observation: "+json.dumps(row,sort_keys=True))

def dashboard(expected,record):
    opener=build_opener(ProxyHandler({}))
    with opener.open("http://127.0.0.1:8765/api/index",timeout=10) as response:
        raw=response.read(16*1024*1024+1)
    require(len(raw)<=16*1024*1024,"Dashboard response exceeds bound")
    s=json.loads(raw)
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(s["updated"].replace("Z","+00:00"))).total_seconds()
    seen={}
    for station,name in expected.items():
        seen[station]={"acquisition":name,
            "products":sorted({v["product"] for v in s.get("index",[]) if v.get("acquisition")==name}),
            "tasks":sorted({v["task"] for v in s.get("execution",[]) if v.get("acquisition")==name and v.get("completion")==1})}
    record("Dashboard: "+json.dumps({"age_seconds":round(age,1),"errors":len(s.get("errors",[])),
          "station_coverage":s.get("station_coverage",[]),"canaries":seen},sort_keys=True))
    for error in s.get("errors",[])[:5]:
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",str(error),re.I):
            record("Dashboard error: "+str(error)[:350])
    return 0<=age<=180 and not s.get("errors") and all(len(v["products"])==7 and v["tasks"]==list(range(5)) for v in seen.values())

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    successes={}
    launchers={}
    installed=False
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s): print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            original=p.cron()
            require(original==r.private_read(CRON/r.DESIRED)==r.private_read(CRON/r.APPLIED),"Cron desired/applied/live differ")
            require(not (CRON/"maintenance-hold").exists(),"Maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(sum(b"# mingo-station0-" in l for l in active)==2
                    and sum(b"# mingo-bounded-native-cycle" in l for l in active)==1,"Expected recovered MINGO00 schedule")
            require(not any(p.contains(l,p.SCI+p.MAINT) for l in active),"Unexpected direct scientific or maintenance route")
            require(not any(b"# mingo-physical-step1-" in l for l in active),"Physical route already scheduled")
            require(BASE.resolve(strict=True)==BASE and not BASE.is_symlink(),"Invalid dashboard station base")
            # Leave generator and existing downstream jobs running. Exclude old legacy Task0 writers.
            ps=p.capture(["ps","-eo","pid=,args="])
            require(not any(b"/legacy/COIN_TRIGGER/TASK_0/" in l for l in ps.splitlines()),"Legacy Task0 writer active")
            require(not REPLAY.exists() and not REPLAY.is_symlink() and not LAUNCH.exists() and not LAUNCH.is_symlink(),"Existing recovery state")
            probe_stations(record)
            REPLAY.mkdir(mode=0o700)
            LAUNCH.mkdir(mode=0o700)
            status=1
            for n in range(1,5):
                station=str(n)
                try:
                    name,root,config=physical(station,record)
                    successes[station]=name
                    launchers[station]=profile_and_launcher(station,root,config)
                    run("qualified-cron-s"+station,["/bin/bash",str(launchers[station])],record)
                except Exception as exc:
                    launchers.pop(station,None)
                    record(f"MINGO0{station} blocked: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if launchers:
                require(p.cron()==original==r.private_read(CRON/r.DESIRED)==r.private_read(CRON/r.APPLIED),"Concurrent cron change")
                hooks="".join("* * * * * /bin/bash "+shlex.quote(str(path))+f" # mingo-physical-step1-{s}\n"
                              for s,path in sorted(launchers.items())).encode()
                candidate=r.validate(original+hooks)
                (RUN/"crontab.original").write_bytes(original)
                (RUN/"crontab.candidate").write_bytes(candidate)
                r.atomic_write(CRON/r.DESIRED,candidate)
                rc=subprocess.run(["/usr/bin/python3","-B",str(CRON/"reconcile_cron.py"),"--state",str(CRON)],
                                  capture_output=True,timeout=30).returncode
                require(rc==0 and p.cron()==candidate==r.private_read(CRON/r.APPLIED),"Reconciler installation not verified")
                installed=True
                record("Qualified physical reconstruction schedules installed: "+json.dumps(sorted(launchers)))
            expected={"0":"mi0015274000000",**successes}
            fresh=dashboard(expected,record)
            if not fresh:
                q.RUN=RUN
                q.dashboard_refresh(p.cron(),record)
                fresh=dashboard(expected,record)
            if len(successes)==4 and len(launchers)==4 and installed and fresh:
                status=0
            record("Live physical producer closure is NOT qualified; historical replay only. No raw retrieval or legacy ownership change.")
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record("Physical verified replays: "+json.dumps(successes,sort_keys=True))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no historical source removal, remote mutation or public dashboard exposure.")
    return status

if __name__=="__main__":
    raise SystemExit(main())
