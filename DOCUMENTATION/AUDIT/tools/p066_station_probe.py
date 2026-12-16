"""P066: one bounded read-only station connectivity observation and focused tests."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys
import time
import traceback
from p059_physical_replay import REPO, WORKSPACE
from workspace_guard import assert_clean_workspace

RUN=WORKSPACE/"development/scratch/P066/run_001"
D=REPO/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/"


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(text):
            print(text,flush=True)
            print(text,file=report,flush=True)
        record(f"Revision {rev}; read-only station probe; no activation")
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            (RUN/"tmp").mkdir()
            env=dict(os.environ,TMPDIR=str(RUN/"tmp"),PYTHONDONTWRITEBYTECODE="1")
            result=subprocess.run([sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider",
                str(D/"tests/test_station_probe.py")],cwd=REPO,env=env,text=True,capture_output=True,timeout=60)
            record(result.stdout[-4000:])
            record(result.stderr[-2000:])
            if result.returncode:
                raise RuntimeError("Probe regressions failed")
            sys.path.insert(0,str(REPO))
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.station_probe import STATIONS,probe
            # Maximum four concurrent bounded SSH observations, one per alias.
            with ThreadPoolExecutor(max_workers=4) as pool:
                rows=list(pool.map(probe,STATIONS))
            (RUN/"station_status.json").write_text(json.dumps(rows,indent=2)+"\n")
            for row in rows:
                record(json.dumps({k:v for k,v in row.items() if k!="filename"},sort_keys=True))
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
            record(f"Elapsed {time.monotonic()-start:.3f}s; no production writes or DAQ commands")
    return status


if __name__=="__main__":
    raise SystemExit(main())
