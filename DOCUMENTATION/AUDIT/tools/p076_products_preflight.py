"""P076: bounded, read-only products cutover preflight."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WS=REPO.parents[1]
RUN=WS/"development/scratch/P076/run_001"
PROD=Path("/home/mingo/mingo-computing")
DT=PROD/"PIPELINE/MINGO_DIGITAL_TWIN"
RUNTIME=PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"
TARGET=Path("/home/data/mingo-computing-products")
CANON=Path("/home/data/mingo/ESSENTIAL_STEP1_V3")
LEGACY=Path("/home/data/mingo/MINGO_ANALYSIS_STATIONS")
INTER=Path("/home/data/mingo/SIMULATION_INTERSTEPS")
SIM=DT/"SIMULATION_OUTPUTS/SIMULATED_DATA"
TIMES=DT/"PLOTTERS/EXECUTION/SIMULATION_TIME/simulation_execution_times.csv"


def observe(path):
    p=Path(path)
    detail={"path":str(p),"exists":p.exists(),"symlink":p.is_symlink(),
            "resolved":str(p.resolve())}
    if p.exists():
        s=p.stat()
        detail.update(device=s.st_dev,inode=s.st_ino,mode=oct(stat.S_IMODE(s.st_mode)),
                      uid=s.st_uid,gid=s.st_gid,bytes=s.st_size,links=s.st_nlink)
    return detail


def command(args,timeout):
    return subprocess.run(args,capture_output=True,text=True,timeout=timeout,check=False)


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    revision=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    status=1
    with (RUN/"report.md").open("x") as stream:
        def record(key,value):
            line=key+": "+json.dumps(value,default=str,sort_keys=True)
            print(line,flush=True)
            print(line,file=stream,flush=True)
        record("Revision",revision)
        try:
            assert_clean_workspace(WS,"main",revision)
            record("Preflight guard","PASS")
            if TARGET.exists() or TARGET.is_symlink():
                raise RuntimeError("Unexpected destination exists; preserve and review")
            fs=os.statvfs(TARGET.parent)
            record("Destination",dict(path=str(TARGET),parent=observe(TARGET.parent),
                free_bytes=shutil.disk_usage(TARGET.parent).free,free_inodes=fs.f_favail,
                writable=os.access(TARGET.parent,os.W_OK|os.X_OK)))
            aliases={"legacy_checkout":PROD/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS",
                "intersteps_checkout":DT/"SIMULATION_OUTPUTS/INTERSTEPS",
                "canonical":CANON,"legacy":LEGACY,"intersteps":INTER,
                "simulated_data":SIM,"simulation_times_csv":TIMES,"runtime":RUNTIME}
            for label,path in aliases.items():
                record(label,observe(path))
            for label,path in {"producer_FILES":SIM/"FILES","registry":SIM/"step_final_simulation_params.csv",
                "canonical_marker":CANON/"MINGO00/.essential-step1-v3-station-0",
                "canonical_owner":LEGACY/"MINGO00/STAGE_0/SIMULATION/.canonical-step1-owner.json",
                "production_gate":RUNTIME/"SETUP/production-enabled",
                "sim_enqueue_lock":RUNTIME/"LOCKS/cron/sim_enqueue.lock",
                "sim_processing_lock":RUNTIME/"LOCKS/cron/sim_processing.lock",
                "sim_final_lock":RUNTIME/"LOCKS/cron/sim_final.lock"}.items():
                record(label,observe(path))
            for sub in ("inbox","working","completed"):
                p=CANON/"MINGO00"/sub
                if p.is_dir():
                    with os.scandir(p) as entries:
                        count=0
                        for _ in entries:
                            count+=1
                            if count==1001: break
                    record("Canonical "+sub,dict(entries=min(count,1000),capped=count>1000))
                else: record("Canonical "+sub,dict(present=False))
            # Only cross-device scientific producer payload needs copy capacity.
            # Do not recursively inventory massive same-device historical trees.
            try:
                result=command(["du","-sx","--block-size=1","--",str(SIM)],30)
                allocated=int(result.stdout.split()[0]) if result.returncode==0 else None
                record("Cross-device allocated bytes",dict(exit=result.returncode,bytes=allocated))
                result=command(["du","-sx","--apparent-size","--block-size=1","--",str(SIM)],30)
                apparent=int(result.stdout.split()[0]) if result.returncode==0 else None
                record("Cross-device apparent bytes",dict(exit=result.returncode,bytes=apparent,
                    timing_bytes=TIMES.stat().st_size if TIMES.is_file() else None))
                if allocated is None or apparent is None:
                    raise RuntimeError("Incomplete cross-device capacity evidence")
            except subprocess.TimeoutExpired:
                raise RuntimeError("Bounded producer size check timed out")
            cron=command(["crontab","-l"],5)
            lines=[v for v in cron.stdout.splitlines() if v.strip() and not v.lstrip().startswith("#")]
            categories={"generator":("run_main_simulation_cycle","run_step_final_cron"),
                "ingress":("ingest_simulated_station_data",),"reconstruction":("guide_raw_to_corrected",),
                "dashboard":("live_worker",),"physical_ingress":("new_files","unpack.sh")}
            record("Literal user cron counts",dict(exit=cron.returncode,
                counts={k:sum(any(t.lower() in v.lower() for t in tokens) for v in lines)
                    for k,tokens in categories.items()}))
            record("Limits","Observations only; no writer quiescence proof, no full scheduler audit, no hashes or actual transfer; no data or operational changes")
            status=0
        except Exception:
            record("Blocker",traceback.format_exc(limit=5))
        finally:
            try:
                assert_clean_workspace(WS,"main",revision)
                record("Postflight guard","PASS")
            except Exception:
                record("Postflight blocker",traceback.format_exc(limit=5))
                status=1
            record("Elapsed seconds",round(time.monotonic()-start,3))
    return status


if __name__=="__main__":
    raise SystemExit(main())
