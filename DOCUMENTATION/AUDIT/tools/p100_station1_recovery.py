"""P100: diagnose first real Station1 failure; preserve and continue only known support failures."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import p095_physical_recovery as m
import physical_step1_support_adapter as adapter
p=m.p;q=m.q;r=m.r;g=m.g
RUN=p.WORK/"scratch/P100/run_001"
ROOT=m.BASE/"MINGO01"
NAME="mi0126351001747"
STATE=m.BASE/".physical-archive-delivery/MINGO01"
LAUNCH=p.RUNTIME/"SETUP/physical-archive-delivery"
PROFILE=m.BASE/"station1-operations.yaml"
SOURCE=p.ROOT/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/NEW_FILES/retrieve_physical_archive.py"
LOG=q.LOG/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_1.log"
require=p.require

def tail(path,limit=262144,offset=None):
    if not path.is_file():return ""
    with path.open("rb") as f:
        f.seek(max(offset or 0,path.stat().st_size-limit))
        return f.read(limit).decode(errors="replace")

def report_lines(record,text):
    lines=[line for line in text.splitlines() if re.search(r"Traceback|Error:|Exception:|failed|DEFERRED|DELIVERED|COMPLETED|Essential Task|eligible=",line,re.I)]
    for line in lines[-30:]:
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
            record(" ".join(line.split())[:600])

def apply(expected,desired):
    require(p.cron()==expected==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Concurrent cron change")
    r.atomic_write(m.CRON/r.DESIRED,r.validate(desired))
    result=subprocess.run(["/usr/bin/python3","-B",str(m.CRON/"reconcile_cron.py"),"--state",str(m.CRON)],capture_output=True,timeout=30)
    require(result.returncode==0 and p.cron()==desired==r.private_read(m.CRON/r.APPLIED),"Cron reconciliation not verified")

def invoke(label,launcher,log,record):
    before=log.stat().st_size if log.exists() else 0
    with (RUN/(label+".log")).open("xb") as out:
        result=subprocess.run(["/bin/bash",str(launcher)],cwd=p.PROD,env=p.ENV,stdout=out,stderr=subprocess.STDOUT)
    record(f"{label}: exit={result.returncode}")
    text=tail(log,offset=before)
    report_lines(record,text)
    return result.returncode,text

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    m.RUN=RUN;q.RUN=RUN
    started=time.monotonic();status=2
    original=None;paused=None;final=None
    verified=[]
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            original=p.cron()
            require(original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron drift")
            require(not (m.CRON/"maintenance-hold").exists(),"Operator maintenance hold")
            active=[l for l in original.splitlines(keepends=True) if p.active(l)]
            selected=[l for l in active if l.rstrip().endswith(b"# mingo-physical-step1-1")]
            require(len(selected)==1 and not any(b"# mingo-physical-archive-" in l for l in active),"Unexpected physical schedule")
            require(not any(b"/legacy/COIN_TRIGGER/" in l or b"guide_raw_to_corrected.sh" in l for l in active),"Legacy reconstruction route")
            sys.path.insert(0,str(SOURCE.parent))
            import retrieve_physical_archive as archive_route
            record("Recognized raw-only schedules: "+json.dumps(archive_route.legacy_schedule(original,p.PROD)))
            try:
                inv=json.loads(archive_route.ssh("2","list"))
                record(f"MINGO02 connectivity restored; archive candidates={len(inv['archives'])}; qualification still required")
            except Exception as exc:
                record("MINGO02: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            # Recover exact original failure, not later interrupted-state symptoms.
            text=tail(LOG,limit=4*1024*1024)
            (RUN/"prior-reconstruction-tail.log").write_text(text)
            blocks=re.split(r"(?m)^[^\n]* \[CRON_RUN\] command=",text)
            matches=[b for b in blocks if NAME in b]
            record("P099 original reconstruction evidence:")
            for block in matches[-2:]:report_lines(record,block)
            reason=adapter.prior_failure(text,NAME)
            record("Recognized support failure: "+str(reason))
            require(reason is not None,"Original exception is not a recognized support failure; preserve work for targeted repair")
            tests=subprocess.run([sys.executable,"-B",str(p.ROOT/"DOCUMENTATION/AUDIT/tools/test_physical_step1_support_adapter.py")],
                                 capture_output=True,text=True,timeout=30)
            record("Support adapter tests: "+tests.stderr[-1200:]);require(tests.returncode==0,"Adapter tests failed")
            require(p.ordinary(LAUNCH/"retrieve-s1.sh") and p.ordinary(LAUNCH/SOURCE.name),"P099 installed delivery route missing")
            require(not (LAUNCH/"physical_step1_support_adapter.py").exists() and not (LAUNCH/"reconstruct-s1.sh").exists(),
                    "Existing P100 launchers; preserve")
            # Temporarily suspend only station1 reconstruction to avoid racing its
            # existing minute cron between acquisition delivery and manual test.
            paused=original.replace(selected[0],b"# P100 TEMPORARY "+selected[0],1)
            (RUN/"crontab.original").write_bytes(original)
            apply(original,paused)
            status=1
            with ExitStack() as stack:
                p.lock_existing(stack,q.LOCK/"guide_raw_to_corrected_s1.lock")
                with g.station_lock(ROOT) as acquired:
                    require(acquired,"Station1 reconstruction active")
                    adapter.disposition(g,ROOT,STATE,NAME,reason)
            # Replace only the unscheduled P099 archive copy, preserve its bytes.
            old=LAUNCH/SOURCE.name
            (RUN/"retrieve_physical_archive.p099.py").write_bytes(old.read_bytes())
            r.atomic_write(old,SOURCE.read_bytes())
            helper=LAUNCH/"physical_step1_support_adapter.py"
            r.atomic_write(helper,(p.ROOT/"DOCUMENTATION/AUDIT/tools/physical_step1_support_adapter.py").read_bytes())
            launcher=LAUNCH/"reconstruct-s1.sh"
            cmd=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),"PYTHON_BIN="+str(p.PY),
                 "PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin","MPLBACKEND=Agg","PYTHONDONTWRITEBYTECODE=1",
                 "/bin/bash",str(q.WRAPPER),str(LOG),"--","/usr/bin/flock","-n",str(q.LOCK/"guide_raw_to_corrected_s1.lock"),
                 "/bin/bash",str(q.GATE),"--tag","step1_v3_s1","--skip-exit-code","75","--",str(p.PY),"-B",str(helper),
                 "--repo-root",str(p.PROD),"--profile",str(PROFILE),"--state",str(STATE)]
            r.atomic_write(launcher,("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode())
            subprocess.run(["/bin/bash","-n",str(launcher)],check=True)
            retrieval_log=q.LOG/"STAGE_0/NEW_FILES/physical_archive_mingo01.log"
            for attempt in range(1,4):
                previous=set(STATE.glob("*/receipt.json"))
                rc,text=invoke(f"retrieve-{attempt}",LAUNCH/"retrieve-s1.sh",retrieval_log,record)
                require(rc==0,"Archive retrieval failed")
                new=set(STATE.glob("*/receipt.json"))-previous
                if not new:
                    record("No additional eligible archive or resource lock deferred");break
                require(len(new)==1,"Unexpected delivery count")
                receipt=json.loads(next(iter(new)).read_text());name=receipt["acquisition"]
                rc,text=invoke(f"reconstruct-{attempt}",launcher,LOG,record)
                require(rc==0,"Unrecognized reconstruction failure; preserve work")
                if (ROOT/"deferred"/name).is_dir():
                    record("Known support failure preserved: "+name)
                    continue
                m.verify(ROOT,"1",name)
                require(m.digest_file(ROOT/"completed"/name/(name+".dat"))==receipt["dat_sha256"],"Completed input differs")
                verified.append(name)
                record("New experimental acquisition: "+name+"; Tasks0–4; 8/8 links")
                break
            require(bool(verified),"No new successful acquisition in bounded three attempts")
            hook=("* * * * * /bin/bash "+shlex.quote(str(launcher))+" # mingo-physical-step1-1\n").encode()
            fetch=("*/5 * * * * /bin/bash "+shlex.quote(str(LAUNCH/"retrieve-s1.sh"))+" # mingo-physical-archive-1\n").encode()
            candidate=original.replace(selected[0],hook,1)+fetch
            (RUN/"crontab.candidate").write_bytes(candidate)
            apply(paused,candidate);final=candidate
            record("MINGO01 recurring archive delivery and support-aware reconstruction installed")
            expected={"1":verified[-1],"2":"mi0226299081755"}
            fresh=m.dashboard(expected,record)
            if not fresh:
                q.dashboard_refresh(p.cron(),record)
                fresh=m.dashboard(expected,record)
            require(fresh,"Dashboard does not yet expose verified acquisition")
            status=0
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        finally:
            if original is not None and paused is not None and final is None:
                try:
                    if p.cron()==paused==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED):
                        apply(paused,original)
                        record("Original station1 schedule restored")
                    elif p.cron()!=original:
                        status=1;record("Concurrent schedule change; not overwritten")
                except Exception as exc:
                    status=1;record("Schedule restoration unresolved: "+type(exc).__name__)
        record("New completed MINGO01 acquisitions: "+json.dumps(verified))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no estimator relaxation, failed data deletion, remote modification or MINGO03/04 changes.")
    return status
if __name__=="__main__":raise SystemExit(main())
