"""P068: bounded read-only diagnosis of sparse installed dashboard history."""
import csv
from collections import Counter
from datetime import datetime, timezone, timedelta
from itertools import islice
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from urllib.request import build_opener, ProxyHandler
from p059_physical_replay import REPO, WORKSPACE
from workspace_guard import assert_clean_workspace

RUN=WORKSPACE/"development/scratch/P068/run_001"
APP=Path("/home/mingo/.local/share/mingo-dashboard")
PROD=Path("/home/mingo/mingo-computing")
ROOT=Path("/home/data/mingo/ESSENTIAL_STEP1_V3/MINGO00")
LEGACY=PROD/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00"
SOURCE=PROD/"PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
D=REPO/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/"
MAX=16*1024*1024


def file_info(path):
    if path.is_symlink():
        return {"state":"symlink"}
    if not path.is_file():
        return {"state":"missing"}
    s=path.stat()
    return dict(state="regular",bytes=s.st_size,
        mtime=datetime.fromtimestamp(s.st_mtime,timezone.utc).isoformat())


def csv_info(path):
    out=file_info(path)
    if out["state"]!="regular" or out["bytes"]>MAX:
        return out
    before=path.stat()
    with path.open(newline="",encoding="utf-8") as stream:
        reader=csv.DictReader(stream)
        columns=reader.fieldnames or []
        name=next((k for k in ("acquisition","filename_base","basename","dat_name","hld_name") if k in columns),None)
        date=next((k for k in ("execution_date","execution_timestamp","timestamp") if k in columns),None)
        ids=set()
        earliest=latest=None
        n=0
        for row in islice(reader,100001):
            n+=1
            if name and row.get(name):
                ids.add(row[name])
            if date and row.get(date):
                value=row[date]
                earliest=value if earliest is None else min(earliest,value)
                latest=value if latest is None else max(latest,value)
        out.update(columns=columns,rows=n,distinct_acquisitions=len(ids) if name else None,
                   earliest_recorded=earliest,latest_recorded=latest,capped=n>100000)
    after=path.stat()
    out["stable"]=(before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
    return out


def directory_info(path,pattern):
    if path.is_symlink() or not path.is_dir():
        return dict(state="unavailable")
    count=0
    latest=None
    scanned=0
    with os.scandir(path) as entries:
        for entry in islice(entries,2001):
            scanned+=1
            if pattern(entry.name) and entry.is_file(follow_symlinks=False):
                count+=1
                stamp=entry.stat(follow_symlinks=False).st_mtime
                latest=stamp if latest is None else max(latest,stamp)
    return dict(state="present",matched=count,entries_examined=scanned,capped=scanned>2000,
        latest_mtime=None if latest is None else datetime.fromtimestamp(latest,timezone.utc).isoformat())


def snapshot_summary(snap):
    now=datetime.now(timezone.utc)
    rows=[r for r in snap.get("execution",[]) if r.get("station")==0]
    cal=[r for r in snap.get("calibration",[]) if r.get("station")==0]
    out={"updated":snap.get("updated"),"coverage":snap.get("station_coverage"),
         "unavailable":snap.get("unavailable"),"error_count":len(snap.get("errors",[])),
         "execution":[],"calibration":[],"simulation_steps":dict(Counter(r.get("step") for r in snap.get("simulation",[]))),
         "parameters":[{k:p.get(k) for k in ("source","total","selected","shown")} for p in snap.get("parameters",[])],
         "products":dict(Counter(r["product"] for r in snap.get("index",[]) if r.get("station")==0))}
    for task in range(5):
        values=[r for r in rows if r.get("task")==task]
        timestamps=[datetime.fromisoformat(r["time"].replace("Z","+00:00")) for r in values]
        out["execution"].append(dict(task=task,rows=len(values),acquisitions=len({r["acquisition"] for r in values}),
            in_last_24h=sum(now-timedelta(hours=24)<=t<=now for t in timestamps),
            earliest=min(timestamps).isoformat() if timestamps else None,
            latest=max(timestamps).isoformat() if timestamps else None,
            retention_rows=sum(r.get("retention") is not None for r in values)))
    out["calibration_acquisitions"]=len({r["acquisition"] for r in cal})
    out["calibration_groups"]=len({r["group"] for r in cal})
    for family in sorted({r["family"] for r in cal}):
        rr=[r for r in cal if r["family"]==family]
        out["calibration"].append(dict(family=family,rows=len(rr),finite=sum(isinstance(r.get("value"),(int,float)) for r in rr),
            acquisitions=len({r["acquisition"] for r in rr}),elements=len({r["element"] for r in rr}),
            earliest=min(r["time"] for r in rr),latest=max(r["time"] for r in rr)))
    return out


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(key,value):
            line=key+": "+json.dumps(value,sort_keys=True,default=str)
            print(line,flush=True)
            print(line,file=report,flush=True)
        def observe(key,fn):
            try:
                record(key,fn())
            except Exception as exc:
                record(key,{"unavailable":type(exc).__name__})
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard","PASS")
            record("revision",rev)
            # Check consolidated Error Finder freshness first; no raw log scans.
            error_root=PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/SEARCH_FOR_ERRORS/ERROR_SUMMARIES"
            for name in ("issue_catalog.json","traceback_catalog.json","cron_issue_typologies.log","cron_tracebacks.log"):
                observe("Error Finder "+name,lambda:file_info(error_root/name))
            opener=build_opener(ProxyHandler({}))
            with opener.open("http://127.0.0.1:8765/api/index",timeout=5) as response:
                raw=response.read(MAX+1)
            if len(raw)>MAX:
                raise RuntimeError("Snapshot exceeds bounded read")
            snap=json.loads(raw)
            record("served snapshot",snapshot_summary(snap))
            for task in range(5):
                observe(f"canonical task {task}",lambda:csv_info(ROOT/"metadata"/f"task_{task}.csv"))
            observe("canonical calibration files",lambda:directory_info(ROOT/"metadata",lambda n:n.startswith("calibration_") and n.endswith(".json")))
            for name in ("inbox","working","completed","deferred"):
                observe("canonical "+name,lambda:directory_info(ROOT/name,lambda n:True))
            for task in range(1,6):
                path=LEGACY/"STAGE_1/EVENT_DATA/STEP_1"/f"TASK_{task}"/"METADATA"/f"task_{task}_metadata_execution.csv"
                observe(f"historical task {task} (legacy contract)",lambda:csv_info(path))
            state=LEGACY/"STAGE_0/SIMULATION"
            for name in ("imported_basenames.csv","imported_basenames_history.csv"):
                observe("legacy simulation "+name,lambda:csv_info(state/name))
            observe("canonical owner marker",lambda:file_info(state/".canonical-step1-owner.json"))
            observe("producer geometry registry",lambda:csv_info(SOURCE/"step_final_simulation_params.csv"))
            observe("producer FILES bounded inventory",lambda:directory_info(SOURCE/"FILES",lambda n:n.endswith(".dat")))
            def cron():
                result=subprocess.run(["crontab","-l"],capture_output=True,timeout=5,check=True)
                lines=[x for x in result.stdout.splitlines() if x.strip() and not x.lstrip().startswith(b"#")]
                return dict(refresh=sum(b"mingo-dashboard-refresh" in x for x in lines),
                    simulation_ingress=sum(b"ingest_simulated_station_data" in x for x in lines),
                    canonical_simulation_ingress=sum(b"ingest_simulated_station_data" in x and b"--canonical-" in x for x in lines),
                    reconstruction=sum(b"guide_raw_to_corrected" in x or b"guide_step1.py" in x for x in lines),
                    note="current user's literal active cron lines only")
            observe("scheduler",cron)
            node=subprocess.run(["node",str(D/"tests/test_execution_ui.cjs"),str(D/"index.html")],
                                text=True,capture_output=True,timeout=15,check=True)
            record("history display model",node.stdout.strip())
            status=0
        except Exception:
            record("error",traceback.format_exc(limit=5))
        finally:
            try:
                assert_clean_workspace(WORKSPACE,"develop",rev)
                record("Postflight guard","PASS")
            except Exception:
                record("guard error",traceback.format_exc(limit=5))
                status=1
            record("elapsed_seconds",round(time.monotonic()-start,3))
            record("scope","read-only central metadata/status; no source payload, migration, activation, deployment or browser rendering")
    return status


if __name__=="__main__":
    raise SystemExit(main())
