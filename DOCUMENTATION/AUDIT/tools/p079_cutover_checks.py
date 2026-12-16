"""P079: isolated qualification of migration transaction; no live writes."""
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WS=REPO.parents[1]
RUN=WS/"development/scratch/P079/run_001"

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
                "--basetemp",str(RUN/"pytest"),str(REPO/"DOCUMENTATION/AUDIT/tools/test_products_cutover.py")],
                cwd=REPO,env=env,capture_output=True,text=True,timeout=60)
            record(result.stdout[-5000:])
            record(result.stderr[-2000:])
            if result.returncode:
                raise RuntimeError("Cutover fixture qualification failed")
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
