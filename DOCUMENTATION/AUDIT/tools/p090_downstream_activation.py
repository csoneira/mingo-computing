"""P090: restore only the successfully qualified Station 0 downstream schedule."""
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler
import p089_scoped_recovery as p

RUN=p.WORK/"scratch/P090/run_001"
PREV=p.WORK/"scratch/P089/run_001"
APP=Path("/home/mingo/.local/share/mingo-dashboard")
ACQ="mi0015272000000"
PIN="29c711da0832efc458a75e4deb9b8c4e0884322e"
OPS=p.PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION"
WRAPPER=OPS/"CRON_RUN_LOGGED/cron_run_logged.sh"
GATE=OPS/"RESOURCE_GATE/resource_gate.sh"
ING=p.AN/"STAGES/STAGE_0/SIMULATION/ingest_simulated_station_data.py"
GUIDE=p.AN/"STAGES/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh"
LOG=p.RUNTIME/"CRON_LOGS/MAIN_ANALYSIS"
LOCK=p.RUNTIME/"LOCKS/cron"
STATUS=p.RUNTIME/"CRON_STATUS/MAIN_ANALYSIS"
require=p.require

def snapshot(record):
    opener=build_opener(ProxyHandler({}))
    with opener.open("http://127.0.0.1:8765/api/index",timeout=10) as response:
        raw=response.read(16*1024*1024+1)
    require(len(raw)<=16*1024*1024,"Dashboard response exceeds bound")
    s=json.loads(raw)
    products=sorted({str(r.get("product")) for r in s.get("index",[]) if r.get("acquisition")==ACQ})
    tasks=sorted({r["task"] for r in s.get("execution",[]) if r.get("acquisition")==ACQ and r.get("completion")==1})
    updated=datetime.fromisoformat(s["updated"].replace("Z","+00:00"))
    age=(datetime.now(timezone.utc)-updated).total_seconds()
    record("Dashboard: "+json.dumps({"age_seconds":round(age,1),"acquisition":ACQ,
          "products":products,"completed_tasks":tasks,"errors":len(s.get("errors",[])),
          "station_coverage":s.get("station_coverage",[])},sort_keys=True))
    for line in s.get("errors",[])[:5]:
        text=str(line)
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",text,re.I):
            record("Dashboard error: "+text[:350])
    return age,products,tasks

def dashboard_refresh(original,record):
    # Reuse the installed cron worker, not a second application or modified pin.
    lines=[line.decode() for line in original.splitlines() if p.active(line) and b"# mingo-dashboard-refresh" in line]
    require(len(lines)==1,"Expected one installed dashboard refresh")
    fields=lines[0].split(None,5)
    require(len(fields)==6,"Invalid dashboard cron shape")
    argv=shlex.split(fields[5],comments=True)
    require(len(argv)>8 and argv[0]=="cd" and argv[2]=="&&","Unexpected dashboard command shape")
    target=APP/("worker-src-"+PIN)
    require(Path(argv[1])==target and target.is_dir() and not target.is_symlink(),"Dashboard pin changed")
    require(">>" in argv,"Dashboard log redirect absent")
    split=argv.index(">>")
    cmd=argv[3:split]
    require(argv[split+1:]==[str(APP/"refresh.log"),"2>&1"],"Unexpected dashboard redirect")
    mod="CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.live_worker"
    require(cmd[:3]==["/usr/bin/env","-u","PYTHONPATH"] and "-m" in cmd and "--config" in cmd,"Unexpected worker command")
    i=cmd.index("-m")
    require(cmd[i+1:]==[mod,"--config",str(target/"live-config.json")],"Unexpected dashboard module/config")
    # Existing worker's internal nonblocking lock protects concurrent refresh.
    run("dashboard-refresh",cmd,record,cwd=target)

def run(label,args,record,*,cwd=p.PROD):
    log=RUN/(label+".log")
    with log.open("xb") as f:
        rc=subprocess.run(args,cwd=cwd,env=p.ENV,stdout=f,stderr=subprocess.STDOUT).returncode
    record(f"{label}: exit={rc}")
    with log.open("rb") as f:
        f.seek(max(0,log.stat().st_size-8192))
        lines=f.read(8192).decode(errors="replace").splitlines()
    for line in lines[-12:]:
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
            record(" ".join(line.split())[:400])
    require(rc==0,label+" did not complete successfully")

def commands():
    env=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),
         "PYTHON_BIN="+str(p.PY),"PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin",
         "MPLBACKEND=Agg","PYTHONDONTWRITEBYTECODE=1"]
    def wrap(log,lock,tag,cmd):
        return env+["/bin/bash",str(WRAPPER),str(log),"--","/usr/bin/flock","-n",str(lock),
                    "/bin/bash",str(GATE),"--tag",tag,"--skip-exit-code","75","--",*cmd]
    return [
        ("canonical-ingest",wrap(LOG/"STAGE_0/SIMULATION/ingest_simulated_station_data.log",
         LOCK/"sim_ingest_station_data.lock","sim_ingest_canonical",
         [str(p.PY),"-B",str(ING),"--source-dir",str(p.FILES),"--canonical-repo-root",str(p.PROD),
          "--canonical-profile",str(p.PROFILE),"--canonical-next","--canonical-max-files","1"])),
        ("canonical-reconstruction",wrap(LOG/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_0.log",
         LOCK/"guide_raw_to_corrected_s0.lock","step1_v3_s0",
         ["/bin/bash",str(GUIDE),"-s","0","--operations-config",str(p.PROFILE)])),
    ]

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    original=None
    candidate=None
    installed=False
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as report:
        def record(s):
            print(s,file=report,flush=True)
            print(s,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal revision changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked principal changes")
            original=p.cron()
            require(original==(PREV/"crontab.original").read_bytes(),"Cron changed since P089; stop")
            require(not any(p.active(l) and p.contains(l,p.SCI) for l in original.splitlines()),"Scientific job already scheduled")
            p.no_workers()
            require(p.ordinary(p.OWNER) and p.ordinary(p.PROFILE),"Missing qualified canonical route")
            owner=json.loads(p.OWNER.read_text())
            require(owner.get("mode")=="canonical-step1" and owner.get("profile")==str(p.PROFILE)
                    and owner.get("root")==str(p.S0) and owner.get("source_dir")==str(p.FILES)
                    and owner.get("registry")==str(p.REG) and owner.get("repository_root")==str(p.PROD)
                    and isinstance(owner.get("baseline_files"),dict),"Canonical owner changed")
            require(p.ordinary(p.DELIVERY/(ACQ+".receipt.json")),"P089 delivery receipt missing")
            require(not any((p.S0/"working").iterdir()) and not any((p.S0/"inbox").iterdir())
                    and not list(p.DELIVERY.glob("*.intent.json"))
                    and not (p.SIM/".step-final-publication.json").exists(),"Unresolved work; stop")
            require(p.dat_names()<=set(owner["baseline_files"]),"Unexpected post-baseline producer files; stop")
            record(p.verify_products(ACQ))
            for path in (WRAPPER,GATE,ING,GUIDE,p.PY):
                require(path.is_file(),"Missing qualified executable")
            # Verify the exact recurring commands manually before installing them.
            for label,cmd in commands():
                run(label,cmd,record)
            for path in (STATUS/"STAGE_0/SIMULATION/ingest_simulated_station_data.csv",
                         STATUS/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_0.csv"):
                with path.open(newline="") as f:
                    rows=list(csv.DictReader(f))
                require(len(rows)==1 and rows[0]["status"]=="ok" and rows[0]["exit_code"]=="0","Latest manual cron status not OK")
                record(path.name+": "+json.dumps(rows[0]))
            require(p.cron()==original,"Cron changed during manual qualification")
            (RUN/"crontab.original").write_bytes(original)
            new_lines=[]
            for label,cmd in commands():
                command=shlex.join(cmd)
                require("%" not in command and "\n" not in command,"Unsafe cron command")
                new_lines.append("* * * * * "+command+" # mingo-station0-"+label+"\n")
            candidate=original+(b"" if original.endswith(b"\n") else b"\n")+"".join(new_lines).encode()
            (RUN/"crontab.candidate").write_bytes(candidate)
            subprocess.run(["crontab","-"],input=candidate,check=True)
            require(p.cron()==candidate,"Installed schedule verification failed")
            installed=True
            record("Installed two Station 0 downstream cron jobs; all prior cron bytes preserved")
            status=0
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            # Roll back only our own exact candidate; never overwrite another writer.
            if candidate is not None and not installed:
                try:
                    current=p.cron()
                    if current==candidate:
                        subprocess.run(["crontab","-"],input=original,check=True)
                    require(p.cron()==original,"Cron changed externally; not overwritten")
                    record("Original schedule verified")
                except Exception:
                    record("Cron rollback unresolved; private evidence retained")
                    status=1
        # Dashboard verification is independent of cron activation.
        try:
            age,products,tasks=snapshot(record)
            if not products or tasks!=list(range(5)) or age>180:
                dashboard_refresh(p.cron(),record)
                age,products,tasks=snapshot(record)
            if not products or tasks!=list(range(5)) or not 0<=age<=180:
                record("Dashboard acquisition not fully visible; inspect exact refresh evidence")
                if status==0: status=1
            else:
                record("P089 acquisition visible in fresh served dashboard")
        except Exception as exc:
            record("Dashboard verification: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if status==0: status=1
        record(f"Downstream cron installed={installed}; generator remains held; elapsed={time.monotonic()-started:.3f}s")
    return status

if __name__=="__main__":
    raise SystemExit(main())
