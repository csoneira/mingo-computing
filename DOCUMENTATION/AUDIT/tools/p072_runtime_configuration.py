"""P072: focused environment configuration and dashboard reader qualification."""
import json
import os
import subprocess
import sys
import time
import traceback
from p059_physical_replay import REPO, WORKSPACE
from workspace_guard import assert_clean_workspace

RUN=WORKSPACE/"development/scratch/P072/run_001"
D=REPO/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/"


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    status=1
    with (RUN/"report.md").open("x") as stream:
        def record(value):
            print(value,flush=True)
            print(value,file=stream,flush=True)
        record("Revision "+rev)
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            (RUN/"tmp").mkdir()
            (RUN/"mpl").mkdir()
            (RUN/"xdg").mkdir()
            env=dict(os.environ,TMPDIR=str(RUN/"tmp"),MPLCONFIGDIR=str(RUN/"mpl"),
                     XDG_CACHE_HOME=str(RUN/"xdg"),PYTHONDONTWRITEBYTECODE="1")
            def run(args):
                result=subprocess.run(args,cwd=REPO,env=env,capture_output=True,text=True,timeout=60)
                record(result.stdout[-4000:])
                record(result.stderr[-2000:])
                if result.returncode:
                    raise RuntimeError("Focused check failed")
            run([sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider",
                str(D/"tests/test_runtime_sources.py"),str(D/"tests/test_dashboard.py")])
            run(["node",str(D/"tests/test_execution_ui.cjs"),str(D/"index.html")])
            sys.path.insert(0,str(REPO))
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.runtime_sources import load_config,configured_roots
            base,inputs,p=load_config(REPO/"CONTEXTUAL/CONFIG/runtime_environments.yaml")
            from pathlib import Path
            if Path(p["declared_repository"]).resolve()!=REPO.resolve():
                raise RuntimeError("Declared development checkout differs")
            if Path(p["declared_interpreter"])!=Path(sys.executable):
                raise RuntimeError("Declared interpreter differs")
            roots=configured_roots(base)
            record("Observed read-only role "+json.dumps(p,sort_keys=True))
            record("Configured station root availability "+json.dumps([r.split("=")[0] for r in roots]))
            record("Configured simulation input availability "+json.dumps({k:v is not None and v.is_file() for k,v in inputs.items()}))
            record("No writer data root selected; no job activation")
            status=0
        except Exception:
            record(traceback.format_exc(limit=5))
        finally:
            try:
                assert_clean_workspace(WORKSPACE,"develop",rev)
                record("Postflight guard PASS")
            except Exception:
                record(traceback.format_exc(limit=5))
                status=1
            record(f"Elapsed {time.monotonic()-start:.3f}s; no installed changes or live worker invocation")
    return status


if __name__=="__main__":
    raise SystemExit(main())
