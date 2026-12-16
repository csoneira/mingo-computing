"""P064: verify station coverage using retained private P062 evidence."""
import json
import os
import subprocess
import sys
import time
import traceback
import unittest
from types import SimpleNamespace
from p059_physical_replay import REPO, WORKSPACE, RESERVE
from workspace_guard import assert_clean_workspace

ROOT=WORKSPACE/"development/scratch/P062/run_001/station1"
RUN=WORKSPACE/"development/scratch/P064/run_001"


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    start=time.monotonic()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(text):
            print(text,flush=True)
            print(text,file=report,flush=True)
        record(f"Revision {rev}; Python {sys.version.split()[0]}; private P062 evidence")
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            for name in ("tmp","mpl","xdg"):
                (RUN/name).mkdir()
            os.environ.update(TMPDIR=str(RUN/"tmp"),MPLCONFIGDIR=str(RUN/"mpl"),
                              XDG_CACHE_HOME=str(RUN/"xdg"))
            import tempfile
            tempfile.tempdir=str(RUN/"tmp")
            sys.path.insert(0,str(REPO))
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.refresh import refresh, signature, PRODUCTS
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.tests import test_dashboard
            paths=[ROOT/"metadata"/f"task_{i}.csv" for i in range(5)]
            before={p:signature(p) for p in paths}
            result=unittest.TextTestRunner(stream=report,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(test_dashboard))
            record(f"Dashboard tests {result.testsRun}; passed={result.wasSuccessful()}")
            if not result.wasSuccessful():
                raise RuntimeError("Dashboard regressions failed")
            args=SimpleNamespace(station_root=[f"1={ROOT}"],expected_stations=range(5),
                cache=RUN/"cache",bins=100,limit=5,max_new=7,calibration_limit=100,
                parameter_limit=2000,sim_days=7,simulation_times=None,registry=None,mesh=None,
                backfill=True,minimum_free_bytes=RESERVE,quiet=True)
            for i in range(2):
                t=time.monotonic()
                snap=refresh(args)
                if snap["errors"]:
                    raise RuntimeError("Snapshot refresh errors")
                coverage=snap["station_coverage"]
                if [r["station"] for r in coverage]!=list(range(5)):
                    raise RuntimeError("Missing station coverage")
                if [r["coverage_state"] for r in coverage]!=["root unavailable","metadata observed","root unavailable","root unavailable","root unavailable"]:
                    raise RuntimeError("Incorrect station coverage")
                if not coverage[1]["latest_task4_completion"] or not coverage[1]["latest_execution"]:
                    raise RuntimeError("Missing real source timestamps")
                if any(r["latest_execution"] is not None or r["latest_task4_completion"] is not None for r in coverage if r["station"]!=1):
                    raise RuntimeError("Invented missing-station observations")
                small=[r for r in snap["execution_latest"] if r["acquisition"]=="mi0126350001757" and r["task"]==2]
                if len(small)!=1 or small[0]["completion"]!=.6 or small[0]["retention"] is not None:
                    raise RuntimeError("Lost incomplete progress")
                if {r["product"] for r in snap["index"]}!=set(PRODUCTS):
                    raise RuntimeError("Unexpected product coverage")
                if (snap["built"],snap["reused"])!=((7,0) if i==0 else (0,7)):
                    raise RuntimeError("Unexpected incremental cache behavior")
                record(json.dumps(dict(pass_number=i+1,seconds=round(time.monotonic()-t,3),
                    built=snap["built"],reused=snap["reused"],coverage=coverage,small_task2=small[0]),sort_keys=True))
            if any(signature(p)!=v for p,v in before.items()):
                raise RuntimeError("P062 metadata changed")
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
            record(f"Elapsed {time.monotonic()-start:.3f}s; no production writes; browser not qualified")
    return status


if __name__=="__main__":
    raise SystemExit(main())
