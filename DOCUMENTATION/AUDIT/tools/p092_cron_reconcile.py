"""Qualify and bootstrap the automatic rendered crontab reconciler, P092."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import p090_downstream_activation as q
p=q.p
RUN=p.WORK/"scratch/P092/run_001"
PREV=p.WORK/"scratch/P091/run_001"
STATE=p.RUNTIME/"SETUP/cron-reconcile"
SOURCE=p.ROOT/"CONTEXTUAL/CONFIG/SETUP/reconcile_cron.py"
sys.path.insert(0,str(SOURCE.parent))
import reconcile_cron as r

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    original=None
    candidate=None
    installed=False
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s): print(s,file=out,flush=True)
        try:
            test=subprocess.run([sys.executable,"-B",str(SOURCE.parent/"tests/test_reconcile_cron.py")],
                                capture_output=True,text=True,timeout=30)
            record("Reconciliation regressions: "+test.stderr[-1200:])
            p.require(test.returncode==0,"Reconciliation regression failed")
            p.require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal revision changed")
            original=p.cron()
            p.require(original==(PREV/"crontab.candidate").read_bytes(),"Cron changed since P091")
            for path in (q.STATUS/"STAGE_0/SIMULATION/ingest_simulated_station_data.csv",
                         q.STATUS/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_0.csv"):
                with path.open(newline="") as f: rows=list(csv.DictReader(f))
                p.require(len(rows)==1,"Invalid downstream status")
                record(path.name+": "+json.dumps(rows[0]))
            p.require(not STATE.exists() and not STATE.is_symlink(),"Existing reconciler state requires review")
            p.require(STATE.parent.resolve(strict=True)==STATE.parent,"Invalid setup state parent")
            STATE.mkdir(mode=0o700)
            target=STATE/"reconcile_cron.py"
            raw=SOURCE.read_bytes()
            r.atomic_write(target,raw)
            p.require(target.read_bytes()==raw,"Reconciler source copy mismatch")
            record("Installed reconciler source SHA256="+hashlib.sha256(raw).hexdigest())
            hook=("* * * * * /usr/bin/python3 -B "+str(target)+" --state "+str(STATE)).encode()+r.MARKER+b"\n"
            candidate=r.validate(original+hook)
            r.atomic_write(STATE/r.DESIRED,candidate)
            r.atomic_write(STATE/r.APPLIED,candidate)
            (RUN/"crontab.original").write_bytes(original)
            (RUN/"crontab.candidate").write_bytes(candidate)
            p.require(p.cron()==original,"Concurrent cron change")
            ok,stderr=r.install_cron(candidate)
            (RUN/"install.stderr").write_bytes(stderr)
            p.require(ok,"Cron rejected short reconciliation hook; stderr retained")
            p.require(p.cron()==candidate,"Reconciler cron verification failed")
            installed=True
            status=0
            result=subprocess.run(["/usr/bin/python3","-B",str(target),"--state",str(STATE)],
                                  capture_output=True,timeout=30)
            p.require(result.returncode==0 and (STATE/"status.txt").read_text().strip()=="unchanged",
                      "Reconciler manual idempotence check failed")
            record("Reconciler installed; manual run unchanged; all prior cron bytes preserved")
            record("Authoritative rendered local file: "+str(STATE/r.DESIRED))
        except Exception as exc:
            if installed: status=1
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if candidate is not None and not installed:
                try:
                    current=p.cron()
                    if current==candidate:
                        ok,_=r.install_cron(original)
                        p.require(ok,"Rollback rejected")
                    p.require(p.cron()==original,"Concurrent cron change; not overwritten")
                    record("Original schedule verified")
                except Exception:
                    status=1
                    record("Rollback unresolved; private evidence retained")
        try: q.snapshot(record)
        except Exception as exc: record("Dashboard observation unavailable: "+type(exc).__name__)
        record(f"Reconciler installed={installed}; elapsed={time.monotonic()-started:.3f}s; no generator or station schedule changes")
    return status

if __name__=="__main__": raise SystemExit(main())
