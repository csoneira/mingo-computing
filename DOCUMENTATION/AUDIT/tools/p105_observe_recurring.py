"""P105: read-only observation of recurring processing, not a second manual run."""
import csv
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.request import build_opener,ProxyHandler
import p095_physical_recovery as m
p=m.p;q=m.q;r=m.r
RUN=p.WORK/"scratch/P105/run_001"
CUTOFF=datetime.fromisoformat("2026-12-17T11:19:21+00:00")
BASELINE={"0":"mi0015274000000","1":"mi0126350235321","2":"mi0226201212547","4":"mi0425153012504"}
LOGS={
    "simulation":p.RUNTIME/"CRON_LOGS/SIMULATION/RUN/bounded_native_cycle.log",
    "ingest0":q.LOG/"STAGE_0/SIMULATION/ingest_simulated_station_data.log",
    "reconstruct0":q.LOG/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_0.log",
    "archive1":q.LOG/"STAGE_0/NEW_FILES/physical_archive_mingo01.log",
    "reconstruct1":q.LOG/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_1.log",
    "database2":q.LOG/"STAGE_0/REPROCESSING/database_delivery_2.log",
    "database4":q.LOG/"STAGE_0/REPROCESSING/database_delivery_4.log",
    "inventory":q.LOG/"STAGE_0/REPROCESSING/database_inventory.log",
}
def safe(line):
    return not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I)
def tail(path,cap=512*1024):
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-cap))
        return f.read(cap).decode(errors="replace").splitlines()
def log_report(label,path,record):
    if not p.ordinary(path):
        record(label+": log unavailable");return
    lines=tail(path)
    outcomes=[x.split(" command=",1)[0] for x in lines if "[CRON_RUN] status=" in x]
    record(label+" recent terminal statuses: "+json.dumps([x[:250] for x in outcomes[-5:]]))
    interesting=[x for x in lines if re.search(r"Traceback|Error:|Exception:|failed|blocked|skip|defer|COMPLETED |NO_ELIGIBLE|backpressure|reserve|no.pending|no.work|pending.*rows|sealed|delivered|filtered|snapshot",x,re.I)
                 and "[CRON_RUN] command=" not in x and "[CRON_RUN] status=" not in x and safe(x)]
    for x in interesting[-8:]:record(label+": "+" ".join(x.split())[:350])
def observe_station(station,record):
    root=m.BASE/f"MINGO0{station}"
    if not root.is_dir():
        record("Station"+station+": root absent");return False
    meta=root/"metadata/task_4.csv"
    completed=root/"completed"
    results=[]
    if p.ordinary(meta):
        with meta.open(newline="") as f:
            for row in csv.DictReader(f):
                try:
                    if float(row["completion_fraction"])!=1:continue
                    ts=datetime.fromisoformat(row["execution_date"].replace("Z","+00:00"))
                    if ts.tzinfo is None:ts=ts.replace(tzinfo=timezone.utc)
                    name=row["acquisition"]
                    if not re.fullmatch(r"mi0[0-4I]\d{11}",name):continue
                    if not (completed/name).is_dir():continue
                    results.append((ts,name))
                except (KeyError,ValueError,TypeError):continue
    new=[(ts,n) for ts,n in results if ts>CUTOFF and n!=BASELINE.get(station)]
    latest=max(results,default=None)
    info={"station":station,"completed_task4_identities":len({n for _,n in results}),
          "latest":(latest[0].isoformat(),latest[1]) if latest else None,
          "after_P103":len({n for _,n in new}),
          "inbox":len(list((root/"inbox").iterdir())) if (root/"inbox").is_dir() else None,
          "working":len(list((root/"working").iterdir())) if (root/"working").is_dir() else None,
          "deferred":len(list((root/"deferred").iterdir())) if (root/"deferred").is_dir() else 0}
    record("Station "+json.dumps(info,sort_keys=True))
    return bool(new)
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=1
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            now=datetime.now(timezone.utc)
            record("Observation UTC "+now.isoformat())
            original=p.cron()
            consistent=original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED)
            markers=("mingo-station0-","mingo-bounded-native-cycle","mingo-physical-step1-1",
                "mingo-physical-archive-1","mingo-database-inventory","mingo-database-delivery-2",
                "mingo-database-delivery-4","mingo-dashboard-refresh","mingo-dashboard-watchdog")
            active=[l for l in original.splitlines() if p.active(l)]
            counts={key:sum(("# "+key).encode() in l for l in active) for key in markers}
            record("Schedule marker counts "+json.dumps(counts,sort_keys=True))
            record("Desired/applied/live cron match="+str(consistent))
            record("Maintenance hold="+str((m.CRON/"maintenance-hold").exists()))
            record("Free storage bytes="+str(shutil.disk_usage(m.BASE).free))
            snapshots=m.BASE/".database-inventory"
            for station in ("1","2","3","4"):
                path=snapshots/f"MINGO0{station}.json"
                if p.ordinary(path):
                    data=json.loads(path.read_text())
                    record(f"Inventory {station}: complete={data['complete']} files={data['file_count']} observed={data['observed_at_utc']}")
            for label,path in LOGS.items():log_report(label,path,record)
            advanced={station:observe_station(station,record) for station in ("0","1","2","3","4")}
            for station in ("2","4"):
                state=m.BASE/".database-delivery"/f"MINGO0{station}"
                if state.is_dir():
                    counts={"completed":0,"deferred":0,"unresolved":0}
                    for entry in state.iterdir():
                        if not entry.is_dir():continue
                        path=entry/"result.json"
                        if p.ordinary(path):
                            value=json.loads(path.read_text())
                            state_key=value.get("status")
                            counts[state_key if state_key in ("completed","deferred") else "unresolved"]+=1
                        else:counts["unresolved"]+=1
                    record(f"Database {station} disposition counts "+json.dumps(counts))
            # Existing Error Finder summaries only; no scan/refresh.
            compact=p.PROD/p.ERR/"ERROR_SUMMARIES/operational_summary.txt"
            if p.ordinary(compact):
                record("Existing compact Error Finder summary mtime UTC "+datetime.fromtimestamp(compact.stat().st_mtime,timezone.utc).isoformat())
                for line in tail(compact,16384)[-35:]:
                    if safe(line):record("ErrorFinder: "+line[:300])
            opener=build_opener(ProxyHandler({}))
            with opener.open("http://127.0.0.1:8765/api/index",timeout=10) as response:
                raw=response.read(16*1024*1024+1)
            p.require(len(raw)<=16*1024*1024,"Oversized dashboard")
            data=json.loads(raw)
            age=(datetime.now(timezone.utc)-datetime.fromisoformat(data["updated"].replace("Z","+00:00"))).total_seconds()
            record("Dashboard "+json.dumps({"age_seconds":round(age,1),"errors":len(data.get("errors",[])),
                "coverage":data.get("station_coverage",[])},sort_keys=True))
            record("Advanced after P103 "+json.dumps(advanced,sort_keys=True))
            if consistent and all(advanced[s] for s in ("0","1","2","4")) and 0<=age<=180 and not data.get("errors"):status=0
        except Exception as exc:
            record("Observation blocked: "+type(exc).__name__+": "+str(exc)[:300])
        record("Read-only observation; no jobs invoked, no cron/data changes, no station SSH or hardware commands.")
    return status
if __name__=="__main__":raise SystemExit(main())
