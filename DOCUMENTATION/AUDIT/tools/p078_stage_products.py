"""P078: non-destructive staging of cross-device products, not a cutover."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WS=REPO.parents[1]
RUN=WS/"development/scratch/P078/run_001"
PROD=Path("/home/mingo/mingo-computing")
SIM=PROD/"PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
TIMES=PROD/"PIPELINE/MINGO_DIGITAL_TWIN/PLOTTERS/EXECUTION/SIMULATION_TIME/simulation_execution_times.csv"

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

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
            import sys
            sys.path.insert(0,str(REPO))
            from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_products_root
            root=get_products_root(REPO/"CONTEXTUAL/CONFIG/config_paths.yaml")
            if root!=Path("/home/data/mingo-computing-products") or root.exists() or root.is_symlink():
                raise RuntimeError("Unexpected products root; preserve existing state")
            if SIM.resolve(strict=True)!=SIM or not SIM.is_dir() or TIMES.resolve(strict=True)!=TIMES or not TIMES.is_file():
                raise RuntimeError("Unexpected source identity")
            rsync=shutil.which("rsync")
            if not rsync:
                raise RuntimeError("rsync unavailable")
            apparent=subprocess.check_output(["du","-sx","--apparent-size","--block-size=1","--",str(SIM)],text=True,timeout=30)
            needed=int(apparent.split()[0])+TIMES.stat().st_size
            free=shutil.disk_usage(root.parent).free
            record("Capacity",dict(apparent_bytes=needed,available_bytes=free))
            if free<2*needed+5*1024**3:
                raise RuntimeError("Insufficient staging reserve")
            root.mkdir(mode=0o750)
            stage=root/".staging-P078"
            stage.mkdir(mode=0o700)
            target=stage/"SIMULATED_DATA"
            target.mkdir()
            timing=stage/"SIMULATION_TIME"
            timing.mkdir()
            # Preserve source paths and original scientific data. No active aliases.
            # Logs stay in private scratch; never publish raw paths/file listings.
            def invoke(label,args,timeout):
                with (RUN/(label+".log")).open("xb") as out:
                    result=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,timeout=timeout)
                size=(RUN/(label+".log")).stat().st_size
                record(label,dict(exit=result.returncode,output_bytes=size))
                if result.returncode:
                    raise RuntimeError(label+" failed")
                return size
            options=[rsync,"-aHAXx","--numeric-ids"]
            invoke("Copy producer",options+["--",str(SIM)+"/",str(target)+"/"],600)
            original=sha256(TIMES)
            shutil.copy2(TIMES,timing/TIMES.name)
            if sha256(TIMES)!=original or sha256(timing/TIMES.name)!=original:
                raise RuntimeError("Timing CSV changed or copy mismatch")
            # --delete is ONLY in dry-run verification, never in the copy.
            diff=invoke("Verify producer",options+["--dry-run","--checksum","--itemize-changes","--delete","--",str(SIM)+"/",str(target)+"/"],600)
            if diff:
                raise RuntimeError("Producer checksum/metadata comparison differs; staging retained")
            if sha256(SIM/"step_final_simulation_params.csv")!=sha256(target/"step_final_simulation_params.csv"):
                raise RuntimeError("Registry checksum mismatch")
            record("Staged",dict(path=str(stage),timing_sha256=original,producer_comparison_empty=True))
            record("Limits","Staging only; sources retained, no redirects, no live configuration change, no proof of writer quiescence. Revalidate under authorized writer boundary before promotion.")
            status=0
        except Exception:
            record("Blocker",traceback.format_exc(limit=5))
            record("Preservation","Do not delete or retry staging automatically; originals remain authoritative")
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
