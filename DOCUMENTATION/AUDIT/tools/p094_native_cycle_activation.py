"""P094: manual bounded native generation, then approved automatic scheduling."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import p089_scoped_recovery as p

RUN=p.WORK/"scratch/P094/run_001"
CRON=p.RUNTIME/"SETUP/cron-reconcile"
STATE=p.RUNTIME/"SETUP/bounded-simulation"
SRC=p.ROOT/"PIPELINE/MINGO_DIGITAL_TWIN/ORCHESTRATOR/core/run_bounded_simulation_cycle.py"
GUARD=p.ROOT/"DOCUMENTATION/AUDIT/LINEAGE/lineage_guard.py"
require=p.require
sys.path.insert(0,str(p.ROOT/"CONTEXTUAL/CONFIG/SETUP"))
import reconcile_cron as r

def log_tail(path,record):
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-32768))
        lines=f.read(32768).decode(errors="replace").splitlines()
    for line in lines[-30:]:
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
            record(" ".join(line.split())[:600])
    return lines

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    changed=False
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s): print(s,file=out,flush=True)
        try:
            original=p.cron()
            require(original==r.private_read(CRON/r.DESIRED)==r.private_read(CRON/r.APPLIED),"Cron desired/applied/live differ")
            require(not (CRON/"maintenance-hold").exists(),"Maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(sum(b"# mingo-station0-" in l for l in active)==2,"Downstream schedule not present")
            require(not any(p.contains(l,p.SCI+p.MAINT) for l in active),"Unexpected scientific or maintenance schedule")
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            require(not STATE.exists() and not STATE.is_symlink(),"Existing bounded processor state")
            STATE.mkdir(mode=0o700)
            for source in (SRC,GUARD):
                payload=source.read_bytes()
                compile(payload,str(source),"exec")
                r.atomic_write(STATE/source.name,payload)
                record(source.name+" SHA256="+hashlib.sha256(payload).hexdigest())
            launch=STATE/"run.sh"
            wrapper=p.PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh"
            gate=p.PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION/RESOURCE_GATE/resource_gate.sh"
            log=p.RUNTIME/"CRON_LOGS/SIMULATION/RUN/bounded_native_cycle.log"
            cmd=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),
                 "PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin",
                 "/bin/bash",str(wrapper),str(log),"--","/bin/bash",str(gate),
                 "--tag","sim_cycle_bounded","--max-mem-pct","70","--max-swap-pct","95",
                 "--max-swap-kb","471859","--max-cpu-pct","0","--max-io-pressure-pct","45",
                 "--skip-exit-code","75","--",str(p.PY),"-B",str(STATE/SRC.name),
                 "--repo-root",str(p.PROD),"--state",str(STATE)]
            r.atomic_write(launch,("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode())
            subprocess.run(["/bin/bash","-n",str(launch)],check=True)
            # Execute exactly the recurring science command with its existing gate.
            changed=True
            before=log.stat().st_size if log.exists() else 0
            result=subprocess.run(["/bin/bash",str(launch)],cwd=p.PROD,env=p.ENV,capture_output=True)
            record(f"Manual bounded native cycle: exit={result.returncode}")
            require(log.is_file() and log.stat().st_size>before,"No new cycle log")
            lines=log_tail(log,record)
            published=[re.search(r"PUBLISHED (mi0\d{12}\.dat)",l) for l in lines]
            published=[m.group(1) for m in published if m]
            require(result.returncode==0 and len(published)==1,"No verified new publication; do not activate cron")
            dat=published[0]
            require((p.FILES/dat).is_file() or (p.DELIVERY/(Path(dat).stem+".receipt.json")).is_file(),"New DAT or receipt missing")
            record("Manual production acquisition: "+dat)
            # Update authoritative file only; existing cron reconciliation does the installation.
            require(p.cron()==original==r.private_read(CRON/r.DESIRED)==r.private_read(CRON/r.APPLIED),"Concurrent cron change")
            hook=("* * * * * /bin/bash "+shlex.quote(str(launch))+" # mingo-bounded-native-cycle\n").encode()
            candidate=r.validate(original+hook)
            (RUN/"crontab.original").write_bytes(original)
            (RUN/"crontab.candidate").write_bytes(candidate)
            r.atomic_write(CRON/r.DESIRED,candidate)
            result=subprocess.run(["/usr/bin/python3","-B",str(CRON/"reconcile_cron.py"),"--state",str(CRON)],capture_output=True,timeout=30)
            record(f"Automatic reconciler invocation: exit={result.returncode}")
            require(result.returncode==0 and p.cron()==candidate==r.private_read(CRON/r.APPLIED),"Reconciliation not verified; desired file retained")
            record("Recurring bounded native simulation installed through add_to_crontab.info")
            status=0
        except Exception as exc:
            status=1 if changed else 2
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no queue purge, STEP0 enqueue, full source deployment or cache deletion.")
    return status

if __name__=="__main__": raise SystemExit(main())
