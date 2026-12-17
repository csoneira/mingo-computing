"""P103: qualify and schedule recurring database processing for stations2/4."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time
import p095_physical_recovery as m

p=m.p;q=m.q;r=m.r;g=m.g
RUN=p.WORK/"scratch/P103/run_001"
ANREL=p.AN.relative_to(p.PROD)
REPROC=ANREL/"STAGES/STAGE_0/REPROCESSING"
UNPACK=REPROC/"UNPACKER_ZERO_STAGE_FILES"
STATE=m.BASE/".database-delivery"
SNAP=m.BASE/".database-inventory"
RUNTIME=p.RUNTIME/"SETUP/database-delivery"
require=p.require

def read_tail(path,offset=0):
    with path.open("rb") as f:
        f.seek(max(offset,path.stat().st_size-131072))
        return f.read(131072).decode(errors="replace").splitlines()

def invoke(station,launcher,record):
    log=q.LOG/f"STAGE_0/REPROCESSING/database_delivery_{station}.log"
    before=log.stat().st_size if log.exists() else 0
    rc=subprocess.run(["/bin/bash",str(launcher)],cwd=p.PROD,env=p.ENV).returncode
    record(f"Station{station} launcher exit={rc}")
    if log.is_file():
        for line in read_tail(log,before)[-35:]:
            if not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I):
                record(" ".join(line.split())[:450])
    return rc

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    m.RUN=RUN;q.RUN=RUN
    status=2;verified={};launchers={}
    started=time.monotonic()
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            original=p.cron()
            require(original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron drift")
            require(not (m.CRON/"maintenance-hold").exists(),"Maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(all(sum(marker in l for l in active)==1 for marker in
                        (b"# mingo-database-inventory",b"# mingo-physical-archive-1",b"# mingo-physical-step1-2")),
                    "Expected existing routes")
            require(not any(b"# mingo-database-delivery-" in l or b"/legacy/COIN_TRIGGER/" in l or
                            b"guide_raw_to_corrected.sh" in l for l in active),"Unexpected competing schedule")
            require(not STATE.exists() and not RUNTIME.exists(),"Existing delivery runtime; preserve")
            selection=SNAP/"config_database_delivery.yaml"
            require(p.ordinary(selection),"Missing installed inventory config")
            testbase=p.ROOT/REPROC/"tests"
            env=dict(p.ENV,PYTHONPATH=str(p.ROOT),DATAFLOW_ROOT=str(p.ROOT),PYTHONDONTWRITEBYTECODE="1")
            tests=subprocess.run([sys.executable,"-B","-m","pytest","-p","no:cacheprovider","-q",
                  str(testbase/"test_database_inventory.py"),str(testbase/"test_hld_canonical_transaction.py")],
                  cwd=p.ROOT,env=env,capture_output=True,text=True,timeout=180)
            record("Focused tests: "+tests.stdout[-1800:])
            require(tests.returncode==0,"Focused tests failed")
            RUNTIME.mkdir(mode=0o700);STATE.mkdir(mode=0o700)
            revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=p.ROOT,text=True).strip()
            # Copy the exact reviewed tracked decoder, never an operating
            # dependency on the development checkout.
            tarpath=RUN/"decoder-source.tar"
            with tarpath.open("xb") as f:
                subprocess.run(["git","archive","--format=tar",revision,str(UNPACK/"software")],cwd=p.ROOT,stdout=f,check=True)
            subprocess.run(["tar","-xf",str(tarpath),"-C",str(RUNTIME)],check=True)
            for filename in ("database_delivery.py","database_inventory.py","hld_export_publish.py"):
                r.atomic_write(RUNTIME/filename,(p.ROOT/REPROC/filename).read_bytes())
            software=RUNTIME/UNPACK/"software"
            require(software.is_dir(),"Missing pinned decoder software")
            files={}
            for path in sorted(software.rglob("*")):
                require(not path.is_symlink(),"Aliased software source")
                if path.is_file():files[str(path.relative_to(RUNTIME))]=m.digest_file(path)
            for filename in ("database_delivery.py","database_inventory.py","hld_export_publish.py"):
                files[filename]=m.digest_file(RUNTIME/filename)
            r.atomic_write(RUNTIME/"manifest.json",(json.dumps({"revision":revision,"files":files},sort_keys=True)+"\n").encode())
            cfg={"activation_enabled":True,"state_root":str(STATE),"inventory_config":str(selection),
                 "backup_config":str(p.PROD/ANREL/"SUPPORT/CONFIG_FILES/STAGE_0/REPROCESSING/STEP_0/config_step_0.yaml"),
                 "decoder_software":str(software),"lookup_dir":str(p.PROD/UNPACK/"system/lookUpTables"),
                 "guide":str(q.GUIDE),"minimum_free_bytes":p.RESERVE,"stations":{}}
            for station in ("2","4"):
                cfg["stations"][station]={"enabled":True,"root":str(m.BASE/f"MINGO0{station}"),
                    "run_config":str(p.AN/f"SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_{station}/input_file_mingo0{station}.csv"),
                    "step1_config":str(p.STEP1)}
            operations=RUNTIME/"operations.yaml"
            r.atomic_write(operations,m.yaml.safe_dump(cfg,sort_keys=False).encode())
            status=1
            for station in ("2","4"):
                try:
                    state=STATE/f"MINGO0{station}";state.mkdir(mode=0o700)
                    launcher=RUNTIME/f"deliver-s{station}.sh"
                    cmd=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),
                         "PYTHONDONTWRITEBYTECODE=1","PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin",
                         "/bin/bash",str(q.WRAPPER),str(q.LOG/f"STAGE_0/REPROCESSING/database_delivery_{station}.log"),
                         "--","/bin/bash",str(q.GATE),"--tag",f"step0_database_s{station}","--skip-exit-code","75","--",
                         str(p.PY),"-B",str(RUNTIME/"database_delivery.py"),"--repo-root",str(p.PROD),
                         "--operations",str(operations),"--station",station]
                    r.atomic_write(launcher,("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode())
                    subprocess.run(["/bin/bash","-n",str(launcher)],check=True)
                    for _ in range(3):
                        previous=set(state.glob("*/result.json"))
                        require(invoke(station,launcher,record)==0,"Runtime qualification failed")
                        results=set(state.glob("*/result.json"))-previous
                        require(len(results)==1,"No new terminal acquisition; route not qualified")
                        receipt=json.loads(next(iter(results)).read_text())
                        name=receipt["acquisition"]
                        if receipt["status"]=="deferred":
                            record(f"Station{station}: preserved known support failure {name}");continue
                        require(receipt["status"]=="completed","Invalid terminal status")
                        root=m.BASE/f"MINGO0{station}"
                        m.verify(root,station,name)
                        require(m.digest_file(root/"completed"/name/(name+".dat"))==receipt["dat_sha256"],"Completed DAT differs")
                        verified[station]=name;launchers[station]=launcher
                        record(f"Station{station}: actual runtime database acquisition {name} verified Tasks0–4; eight links")
                        break
                except Exception as exc:
                    record(f"Station{station} blocked: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if launchers:
                require(p.cron()==original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Concurrent cron change")
                times={"2":"2,17,32,47","4":"9,24,39,54"}
                hooks="".join(f"{times[s]} * * * * /bin/bash "+shlex.quote(str(path))+f" # mingo-database-delivery-{s}\n"
                              for s,path in sorted(launchers.items())).encode()
                candidate=r.validate(original+hooks)
                (RUN/"crontab.original").write_bytes(original)
                (RUN/"crontab.candidate").write_bytes(candidate)
                r.atomic_write(m.CRON/r.DESIRED,candidate)
                rc=subprocess.run(["/usr/bin/python3","-B",str(m.CRON/"reconcile_cron.py"),"--state",str(m.CRON)],
                                  capture_output=True,timeout=30).returncode
                require(rc==0 and p.cron()==candidate==r.private_read(m.CRON/r.APPLIED),"Cron reconciliation not verified")
                record("Installed staggered 15-minute database delivery routes: "+json.dumps(sorted(launchers)))
            expected={"2":"mi0224332215827","4":"mi0426288070616",**verified}
            fresh=m.dashboard(expected,record)
            if not fresh:
                q.dashboard_refresh(p.cron(),record)
                fresh=m.dashboard(expected,record)
            if len(verified)==2 and len(launchers)==2 and fresh:status=0
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record("New qualified recurring database acquisitions: "+json.dumps(verified,sort_keys=True))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no remote deletion, full source deployment or Station3 changes.")
    return status
if __name__=="__main__":raise SystemExit(main())
