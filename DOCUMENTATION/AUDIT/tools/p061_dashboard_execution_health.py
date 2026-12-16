"""Qualify dashboard execution health using the existing P060 private replay."""
import json
import os
import subprocess
import sys
import time
import traceback
import unittest
from types import SimpleNamespace
from p059_physical_replay import REPO, WORKSPACE
from workspace_guard import assert_clean_workspace

ROOT=WORKSPACE/"development/scratch/P060/run_001/station1"
RUN=WORKSPACE/"development/scratch/P061/run_001"
SMALL="mi0126350001757"
LARGE="mi0126349221730"

def main():
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(value):
            print(value,flush=True)
            print(value,file=report,flush=True)
        record(f"Revision {rev}; Python {sys.version.split()[0]}; private P060 replay only")
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            for name in ("tmp","mpl","xdg"):
                (RUN/name).mkdir()
            os.environ.update(TMPDIR=str(RUN/"tmp"),MPLCONFIGDIR=str(RUN/"mpl"),XDG_CACHE_HOME=str(RUN/"xdg"))
            import tempfile
            tempfile.tempdir=str(RUN/"tmp")
            sys.path.insert(0,str(REPO))
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.refresh import refresh, signature, PRODUCTS
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.tests import test_dashboard
            paths=[ROOT/"metadata"/f"task_{i}.csv" for i in range(5)]
            receipt=ROOT/"deferred"/SMALL/"deferral.json"
            paths.append(receipt)
            before={p:signature(p) for p in paths}
            if json.loads(receipt.read_text())["reason"]!="disconnected_timing_graph":
                raise RuntimeError("Unexpected deferral reason")
            result=unittest.TextTestRunner(stream=report,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(test_dashboard))
            record(f"Dashboard tests: {result.testsRun}; passed={result.wasSuccessful()}")
            if not result.wasSuccessful():
                raise RuntimeError("Dashboard regression failed")
            args=SimpleNamespace(station_root=[f"1={ROOT}"],cache=RUN/"cache",bins=100,
                limit=5,max_new=7,calibration_limit=100,parameter_limit=2000,sim_days=7,
                simulation_times=None,registry=None,mesh=None,backfill=True,
                minimum_free_bytes=1073741824,quiet=True)
            snap=refresh(args)
            if snap["errors"]:
                raise RuntimeError("Refresh errors: "+json.dumps(snap["errors"]))
            if len(snap["execution_sources"])!=5 or any(r["state"]!="ok" for r in snap["execution_sources"]):
                raise RuntimeError("Expected five available task metadata sources")
            latest={(r["acquisition"],r["task"]):r for r in snap["execution_latest"]}
            small={task:r for (name,task),r in latest.items() if name==SMALL}
            large={task:r for (name,task),r in latest.items() if name==LARGE}
            if {k:r["completion"] for k,r in small.items()}!={0:1,1:1,2:-1}:
                raise RuntimeError("Small acquisition latest statuses incorrect")
            if {k:r["completion"] for k,r in large.items()}!={i:1 for i in range(5)}:
                raise RuntimeError("Large acquisition latest statuses incorrect")
            if small[2]["retention"] is not None:
                raise RuntimeError("Failed task retention must be unavailable")
            if any(r["acquisition"]==SMALL for r in snap["index"]):
                raise RuntimeError("Deferred acquisition incorrectly exposed as published")
            if {r["product"] for r in snap["index"] if r["acquisition"]==LARGE}!=set(PRODUCTS):
                raise RuntimeError("Large acquisition dashboard product coverage mismatch")
            if any(signature(p)!=v for p,v in before.items()):
                raise RuntimeError("P060 evidence changed")
            record(json.dumps({"small":small,"large":large,"products":len(snap["index"]),
                "raw_execution_rows":len(snap["execution"]),"latest_execution_rows":len(latest),
                "sources":snap["execution_sources"]},sort_keys=True))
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
            record(f"Elapsed {time.monotonic()-started:.3f}s; no production writes; browser not qualified")
    return status

if __name__=="__main__":
    raise SystemExit(main())
