"""P065: focused scientific navigation and execution reader checks."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
from p059_physical_replay import REPO, WORKSPACE
from workspace_guard import assert_clean_workspace

RUN=WORKSPACE/"development/scratch/P065/run_001"
D=REPO/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/"
QA=REPO/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_step1_calibration_qa.py"


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    start=time.monotonic()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(value):
            print(value,flush=True)
            print(value,file=report,flush=True)
        record(f"Revision {rev}; Python {sys.version.split()[0]}; private focused tests")
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            for name in ("tmp","mpl","xdg"):
                (RUN/name).mkdir()
            env=dict(os.environ,TMPDIR=str(RUN/"tmp"),MPLCONFIGDIR=str(RUN/"mpl"),
                     XDG_CACHE_HOME=str(RUN/"xdg"),PYTHONDONTWRITEBYTECODE="1")
            def run(args):
                result=subprocess.run(args,cwd=REPO,env=env,capture_output=True,text=True,timeout=90)
                record(result.stdout[-6000:])
                record(result.stderr[-2000:])
                record(f"Exit {result.returncode}")
                if result.returncode:
                    raise RuntimeError("Focused check failed")
            run([sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider",
                 str(QA),str(D/"tests/test_dashboard.py")])
            node=shutil.which("node")
            if node:
                run([node,str(D/"tests/test_execution_ui.cjs"),str(D/"index.html")])
                status=0
            else:
                record("Node unavailable; UI model test unexecuted; no installation authorized")
                status=2
        except Exception:
            record(traceback.format_exc(limit=5))
        finally:
            try:
                assert_clean_workspace(WORKSPACE,"develop",rev)
                record("Postflight guard PASS")
            except Exception:
                record(traceback.format_exc(limit=5))
                status=1
            record(f"Elapsed {time.monotonic()-start:.3f}s; no production writes; actual browser not qualified")
    return status


if __name__=="__main__":
    raise SystemExit(main())
