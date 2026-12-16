"""P074: main authority and exact products destination preflight (read-only host)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
from workspace_guard import assert_clean_workspace

REPO=Path(__file__).resolve().parents[3]
WORKSPACE=REPO.parents[1]
RUN=WORKSPACE/"development/scratch/P074/run_001"
PROD=Path("/home/mingo/mingo-computing")


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    status=1
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    with (RUN/"report.md").open("x") as stream:
        def record(key,value):
            line=key+": "+json.dumps(value,default=str,sort_keys=True)
            print(line,flush=True)
            print(line,file=stream,flush=True)
        record("Revision",rev)
        try:
            assert_clean_workspace(WORKSPACE,"main",rev)
            record("Preflight guard","PASS")
            sys.path.insert(0,str(REPO))
            from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_products_root
            from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.runtime_sources import load_config,configured_roots
            config=REPO/"CONTEXTUAL/CONFIG/config_paths.yaml"
            target=get_products_root(config)
            if target!=Path("/home/data/mingo-computing-products"):
                raise RuntimeError("Unexpected products destination")
            base,inputs,p=load_config(config)
            if p["source_layout"]!="existing" or p["writer_activation"] is not False:
                raise RuntimeError("Unsafe transition layout")
            parent=target.parent
            record("Products root",str(target))
            record("Target",dict(exists=target.exists(),symlink=target.is_symlink(),
                directory=target.is_dir(),device=target.stat().st_dev if target.exists() else None))
            if not parent.is_dir():
                raise RuntimeError("Configured products parent unavailable")
            record("Target parent",dict(path=str(parent),resolved=str(parent.resolve()),
                device=parent.stat().st_dev,free_bytes=shutil.disk_usage(parent).free,
                writable=os.access(parent,os.W_OK|os.X_OK)))
            observed={"canonical":base,"legacy_stations":Path("/home/data/mingo/MINGO_ANALYSIS_STATIONS"),
                "simulation_intersteps":Path("/home/data/mingo/SIMULATION_INTERSTEPS"),
                "simulated_data":inputs["registry"].parent,"simulation_times":inputs["simulation_times"].parent,
                "operations_runtime":PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"}
            for label,path in observed.items():
                detail=dict(path=str(path),resolved=str(path.resolve()),present=path.exists(),symlink=path.is_symlink())
                if path.exists():
                    detail.update(device=path.stat().st_dev,same_destination_device=path.stat().st_dev==parent.stat().st_dev)
                record(label,detail)
            record("Current readable stations",[v.split("=")[0] for v in configured_roots(base)])
            record("Existing simulation inputs",{k:v is not None and v.is_file() for k,v in inputs.items()})
            def git(*args):
                result=subprocess.run(["git","-C",str(PROD),*args],capture_output=True,timeout=10,
                    env=dict(os.environ,GIT_OPTIONAL_LOCKS="0"),check=True)
                return result.stdout
            record("Installed checkout",dict(branch=git("branch","--show-current").decode().strip(),
                revision=git("rev-parse","HEAD").decode().strip(),
                tracked_status_entries=len([v for v in git("status","--porcelain=v1","-z","--untracked-files=no").split(b"\0") if v])))
            cron=subprocess.run(["crontab","-l"],capture_output=True,timeout=5,check=False)
            lines=[v for v in cron.stdout.splitlines() if v.strip() and not v.lstrip().startswith(b"#")]
            record("Literal Git update cron entries",dict(exit=cron.returncode,
                count=sum(b"git pull" in v or b"git fetch" in v or b"git merge" in v for v in lines)))
            record("Candidate version",(REPO/"VERSION").read_text().strip())
            record("Limits","Stat only; no size inventory, writer quiescence or automatic update proof; no production writes or data relocation")
            status=0
        except Exception:
            record("Blocker",traceback.format_exc(limit=5))
        finally:
            try:
                assert_clean_workspace(WORKSPACE,"main",rev)
                record("Postflight guard","PASS")
            except Exception:
                record("Postflight blocker",traceback.format_exc(limit=5))
                status=1
            record("Elapsed seconds",round(time.monotonic()-start,3))
    return status


if __name__=="__main__":
    raise SystemExit(main())
