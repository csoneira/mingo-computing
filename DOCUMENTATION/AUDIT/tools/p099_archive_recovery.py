"""P099: qualify archive delivery using actual rendered setup command structure."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time

import p095_physical_recovery as m
p=m.p;q=m.q;r=m.r;g=m.g
RUN=p.WORK/"scratch/P099/run_001"
SRC=p.ROOT/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/NEW_FILES/retrieve_physical_archive.py"
STATE=m.BASE/".physical-archive-delivery"
LAUNCH=p.RUNTIME/"SETUP/physical-archive-delivery"
require=p.require

def run(label,args,record):
    log=RUN/(label+".log")
    with log.open("xb") as f:
        rc=subprocess.run(args,cwd=p.PROD,env=p.ENV,stdout=f,stderr=subprocess.STDOUT).returncode
    with log.open("rb") as f:
        f.seek(max(0,log.stat().st_size-65536))
        raw=f.read(65536).decode(errors="replace")
    record(f"{label}: exit={rc}")
    for line in raw.splitlines()[-20:]:
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
            record(" ".join(line.split())[:400])
    return rc,raw

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    m.RUN=RUN;q.RUN=RUN
    started=time.monotonic()
    status=2
    verified={}
    launchers={}
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            original=p.cron()
            require(original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron desired/applied/live differ")
            require(not (m.CRON/"maintenance-hold").exists(),"Maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(all(sum(marker in l for l in active)==1 for marker in
                        (b"# mingo-physical-step1-1",b"# mingo-physical-step1-2")),"Expected qualified physical reconstruction")
            sys.path.insert(0,str(SRC.parent))
            import retrieve_physical_archive as archive_route
            (RUN/"crontab.observed").write_bytes(original)
            test=subprocess.run([sys.executable,"-B",str(SRC.parent/"tests/test_retrieve_physical_archive.py")],capture_output=True,text=True)
            record("Archive route regressions: "+test.stderr[-1800:])
            require(test.returncode==0,"Archive route tests failed")
            # Obtain independent connectivity evidence before schedule qualification.
            for station in ("1","2"):
                try:
                    inv=json.loads(archive_route.ssh(station,"list"))
                    record(f"MINGO0{station} authenticated archive inventory: {len(inv['archives'])} candidates; newest={inv['newest']}")
                except Exception as exc:
                    record(f"MINGO0{station} connectivity/inventory: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            record("Recognized raw-only schedules: "+json.dumps(archive_route.legacy_schedule(original,p.PROD)))
            require(not any(b"/legacy/COIN_TRIGGER/" in l for l in p.capture(["ps","-eo","args="]).splitlines()),"Legacy reconstruction worker active")
            require(not any(b"# mingo-physical-archive-" in l for l in active),"Archive retrieval already scheduled")
            require(not STATE.exists() and not LAUNCH.exists(),"Existing delivery state; preserve")
            STATE.mkdir(mode=0o700);LAUNCH.mkdir(mode=0o700)
            r.atomic_write(LAUNCH/SRC.name,SRC.read_bytes())
            status=1
            for station in ("1","2"):
                try:
                    state=STATE/f"MINGO0{station}";state.mkdir(mode=0o700)
                    profile=m.BASE/f"station{station}-operations.yaml"
                    require(p.ordinary(profile),"Missing qualified physical profile")
                    cmd=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),
                         "PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin",
                         "/bin/bash",str(q.WRAPPER),str(q.LOG/f"STAGE_0/NEW_FILES/physical_archive_mingo0{station}.log"),
                         "--",str(p.PY),"-B",str(LAUNCH/SRC.name),"--repo-root",str(p.PROD),
                         "--profile",str(profile),"--state",str(state),"--station",station]
                    launcher=LAUNCH/f"retrieve-s{station}.sh"
                    r.atomic_write(launcher,("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode())
                    subprocess.run(["/bin/bash","-n",str(launcher)],check=True)
                    log=q.LOG/f"STAGE_0/NEW_FILES/physical_archive_mingo0{station}.log"
                    before=log.stat().st_size if log.exists() else 0
                    rc,_=run("retrieve-s"+station,["/bin/bash",str(launcher)],record)
                    if log.is_file():
                        with log.open("rb") as f:
                            f.seek(before);lines=f.read(65536).decode(errors="replace").splitlines()
                        for line in lines[-12:]:
                            if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
                                record(line[:450])
                    require(rc==0,"Archive retrieval failed; see category above")
                    receipts=list(state.glob("*/receipt.json"))
                    require(len(receipts)==1,"No new eligible archived acquisition")
                    receipt=json.loads(receipts[0].read_text())
                    name=receipt["acquisition"]
                    root=m.BASE/f"MINGO0{station}"
                    # Existing cron may already have consumed the inbox. Invoke the same
                    # qualified launcher only if the acquisition is still awaiting work.
                    if (root/"inbox"/(name+".dat")).is_file():
                        run("reconstruct-s"+station,["/bin/bash",str(m.LAUNCH/f"reconstruct-s{station}.sh")],record)
                    # Allow an already running reconstruction to finish without killing it.
                    for _ in range(30):
                        if (root/"completed"/name).is_dir() and not any((root/"working").iterdir()):break
                        time.sleep(2)
                    m.verify(root,station,name)
                    require(m.digest_file(root/"completed"/name/(name+".dat"))==receipt["dat_sha256"],"Archived input differs from remote delivery")
                    verified[station]=name;launchers[station]=launcher
                    record(f"MINGO0{station}: newly retrieved experimental archive, Tasks 0–4, 8/8 links verified")
                except Exception as exc:
                    record(f"MINGO0{station} blocked: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if launchers:
                require(p.cron()==original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Concurrent cron change")
                hooks="".join("*/5 * * * * /bin/bash "+shlex.quote(str(path))+f" # mingo-physical-archive-{s}\n"
                              for s,path in sorted(launchers.items())).encode()
                candidate=r.validate(original+hooks)
                (RUN/"crontab.original").write_bytes(original)
                (RUN/"crontab.candidate").write_bytes(candidate)
                r.atomic_write(m.CRON/r.DESIRED,candidate)
                rc=subprocess.run(["/usr/bin/python3","-B",str(m.CRON/"reconcile_cron.py"),"--state",str(m.CRON)],capture_output=True,timeout=30).returncode
                require(rc==0 and p.cron()==candidate==r.private_read(m.CRON/r.APPLIED),"Reconciliation not verified")
                record("Qualified five-minute archive retrieval jobs installed: "+json.dumps(sorted(launchers)))
            expected={"1":"mi0126343145302","2":"mi0226299081755",**verified}
            fresh=m.dashboard(expected,record)
            if not fresh:
                q.dashboard_refresh(p.cron(),record)
                fresh=m.dashboard(expected,record)
            if len(verified)==2 and len(launchers)==2 and fresh:status=0
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record("New physical acquisitions verified: "+json.dumps(verified,sort_keys=True))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; MINGO03/04 untouched; no live raw DAT, remote mutation or legacy queue removal.")
    return status

if __name__=="__main__":raise SystemExit(main())
