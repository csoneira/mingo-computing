"""P109: identify actual central-host lock owners; never change locks or processes."""
from datetime import datetime,timezone
import fcntl
import json
import os
from pathlib import Path
import stat
import time
import p105_observe_recurring as observation

p=observation.p
m=observation.m
RUN=p.WORK/"scratch/P109/run_001"
LOCKS=p.RUNTIME/"LOCKS/cron"
TARGETS={
    "simulation": [LOCKS/x for x in ("sim_enqueue.lock","sim_processing.lock","sim_final.lock","sim_ingest_station_data.lock","guide_raw_to_corrected_s0.lock")],
    "station1":[LOCKS/"bring_data_and_config_files_mingo01.lock",LOCKS/"guide_raw_to_corrected_s1.lock",m.BASE/".physical-archive-delivery/MINGO01/archive-delivery.lock"],
    "station2":[LOCKS/"guide_raw_to_corrected_s2.lock",m.BASE/".database-delivery/MINGO02/database-cycle.lock"],
    "station4":[LOCKS/"guide_raw_to_corrected_s4.lock",m.BASE/".database-delivery/MINGO04/database-cycle.lock"],
}
# Only publish recognized script names, never arbitrary command-line arguments.
KNOWN=("flock","cron_run_logged.sh","resource_gate.sh","guide_raw_to_corrected.sh",
       "guide_step1.py","run_bounded_simulation_cycle.py","run_main_simulation_cycle.sh",
       "run_step.sh","run_step_final_cron.sh","step_final_daq_to_station_dat.py",
       "ingest_simulated_station_data.py","retrieve_physical_archive.py","database_delivery.py",
       "physical_step1_support_adapter.py","bring_data_and_config_files.sh","bring_data_and_config_files.py",
       "reconstruct-s1.sh","reconstruct-s2.sh","run.sh","canonical-reconstruction.sh",
       "canonical-ingest.sh","deliver-s2.sh","deliver-s4.sh","retrieve-s1.sh",
       "step_0_setup_to_blank.py","step_1_blank_to_particle.py","reconcile_cron.py",
       "ssh","rsync","sleep","octave","python3","bash","sh","tmux","systemd")
def proc_info(proc):
    raw=(proc/"stat").read_text()
    fields=raw[raw.rindex(")")+2:].split()
    args=(proc/"cmdline").read_bytes().split(b"\0")
    labels=sorted({Path(os.fsdecode(a)).name for a in args if a and Path(os.fsdecode(a)).name in KNOWN})
    return {"pid":int(proc.name),"comm":(proc/"comm").read_text().strip()[:80],
            "state":fields[0],"ppid":int(fields[1]),"start_ticks":int(fields[19]),
            "known_commands":labels}
def probe(path):
    if not path.exists() and not path.is_symlink():return {"path":str(path),"state":"missing"},None
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):raise RuntimeError("Not a regular lock: "+str(path))
        inode=(info.st_dev,info.st_ino)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            state="free"
            fcntl.flock(fd,fcntl.LOCK_UN)
        except BlockingIOError:state="busy"
        return {"path":str(path),"state":state,"device_inode":inode},inode
    finally:os.close(fd)
def snapshot(record):
    rows={}
    for group,paths in TARGETS.items():
        for path in paths:
            row,inode=probe(path)
            row["group"]=group
            row["open_descriptors"]=[]
            rows[str(path)]=row
    by_inode={tuple(r["device_inode"]):r for r in rows.values() if "device_inode" in r}
    processes={}
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit() or int(proc.name)==os.getpid():continue
        try:
            if proc.stat().st_uid!=os.getuid():continue
            info=proc_info(proc)
            processes[info["pid"]]=info
            for fd in (proc/"fd").iterdir():
                try:
                    s=fd.stat()
                    row=by_inode.get((s.st_dev,s.st_ino))
                    if row is None:continue
                    # An open FD is not necessarily an owner. fdinfo's lock
                    # record identifies actual FLOCK ownership/inheritance.
                    lines=(proc/"fdinfo"/fd.name).read_text().splitlines()
                    locks=[l.strip() for l in lines if l.startswith("lock:")]
                    row["open_descriptors"].append({"pid":info["pid"],"fd":fd.name,"fdinfo_locks":locks})
                except (FileNotFoundError,PermissionError,ProcessLookupError):continue
        except (FileNotFoundError,PermissionError,ProcessLookupError,ValueError):continue
    for row in rows.values():
        inode=row.get("device_inode")
        if inode:
            try:
                current=Path(row["path"]).stat()
                row["same_inode"]=(current.st_dev,current.st_ino)==tuple(inode)
            except FileNotFoundError:row["same_inode"]=False
        row["open_descriptors"].sort(key=lambda x:(x["pid"],x["fd"]))
        record("LOCK "+json.dumps(row,sort_keys=True))
    relevant={x["pid"] for row in rows.values() for x in row["open_descriptors"]}
    # Include bounded ancestry to distinguish long-lived detached children from
    # actual active workers. Never read or publish environment variables.
    for pid in list(relevant):
        for _ in range(5):
            item=processes.get(pid)
            if not item:break
            parent=item["ppid"]
            if parent<=1 or parent not in processes or parent in relevant:break
            relevant.add(parent);pid=parent
    for pid in sorted(relevant):
        if pid in processes:record("PROCESS "+json.dumps(processes[pid],sort_keys=True))
    return rows
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=1
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            for n in (1,2):
                record("Snapshot "+str(n)+" UTC "+datetime.now(timezone.utc).isoformat())
                snapshot(record)
                if n==1:time.sleep(3)
            for label,path in observation.LOGS.items():
                observation.log_report(label,path,record)
            for station in ("0","1","2","3","4"):
                observation.observe_station(station,record)
            record("No lock file deletion/replacement, signal, cron edit, job invocation, station SSH or hardware command.")
            status=0
        except Exception as exc:
            record("Stop: "+type(exc).__name__+": "+str(exc)[:300])
    return status
if __name__=="__main__":raise SystemExit(main())
