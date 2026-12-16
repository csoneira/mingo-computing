"""P080: qualify configured writer paths without operational activation."""
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WS=REPO.parents[1]
RUN=WS/"development/scratch/P080/run_001"

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    revision=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    start=time.monotonic()
    status=1
    with (RUN/"report.md").open("x") as stream:
        def record(value):
            print(value,flush=True)
            print(value,file=stream,flush=True)
        record("Revision "+revision)
        try:
            assert_clean_workspace(WS,"main",revision)
            record("Preflight guard PASS")
            (RUN/"tmp").mkdir()
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",TMPDIR=str(RUN/"tmp"))
            result=subprocess.run([sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider",
                "--basetemp",str(RUN/"pytest"),
                str(REPO/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_simulation_products_paths.py"),
                str(REPO/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/SIMULATION/tests/test_canonical_delivery.py"),
                str(REPO/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_path_config.py")],
                cwd=REPO,env=env,capture_output=True,text=True,timeout=90)
            record(result.stdout[-7000:])
            record(result.stderr[-2000:])
            if result.returncode:
                raise RuntimeError("Writer route qualification failed")
            check=subprocess.run(["bash","-n",str(REPO/"PIPELINE/MINGO_DIGITAL_TWIN/ORCHESTRATOR/core/run_step.sh")],capture_output=True,text=True,timeout=10)
            record("Shell syntax exit "+str(check.returncode))
            if check.returncode:
                raise RuntimeError(check.stderr)
            status=0
        except Exception:
            record(traceback.format_exc(limit=5))
        finally:
            try:
                assert_clean_workspace(WS,"main",revision)
                record("Postflight guard PASS")
            except Exception:
                record(traceback.format_exc(limit=5))
                status=1
            record(f"Elapsed {time.monotonic()-start:.3f}s; fixtures only, no live changes")
    return status

if __name__=="__main__":
    raise SystemExit(main())
