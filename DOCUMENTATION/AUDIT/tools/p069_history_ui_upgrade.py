"""P069: deploy qualified history-window HTML only; no worker/schedule changes."""
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import traceback
from p059_physical_replay import REPO, WORKSPACE
from workspace_guard import assert_clean_workspace

RUN=WORKSPACE/"development/scratch/P069/run_001"
QUALIFIED="7da7d43af263b55465d88607186d0440d91830b2"
WORKER="29c711da0832efc458a75e4deb9b8c4e0884322e"
OLD_SHA="41a0ba571475d7fe592b05ba60b3d6b6d54621941ec38b839ac5c73087d7567e"
D="CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/"


def deploy(record):
    from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.upgrade_live_dashboard import (
        APP, HOME, private_dir, regular_bytes, source_bytes, sha, write_new,
        atomic_replace, http, validate_snapshot, cron_read, MAX_INDEX,
    )
    if os.getuid()==0 or Path.home()!=HOME:
        raise RuntimeError("Use existing MINGO user")
    private_dir(APP)
    path=APP/"index.html"
    old=regular_bytes(path,1024*1024)
    if sha(old)!=OLD_SHA or http("/",1024*1024)!=old:
        raise RuntimeError("Installed/served HTML differs from P067; preserve it")
    before=cron_read()
    lines=[x for x in before.splitlines() if b"mingo-dashboard-refresh" in x]
    if len(lines)!=1 or ("worker-src-"+WORKER).encode() not in lines[0]:
        raise RuntimeError("Unexpected refresh pin")
    snapshot=validate_snapshot(http("/api/index",MAX_INDEX))
    record("Preflight snapshot: "+json.dumps(snapshot,sort_keys=True))
    original=source_bytes(QUALIFIED,D+"index.html")
    marker=b'<small id="fresh">'
    if original.count(marker)!=1:
        raise RuntimeError("Deployment label anchor changed")
    installed=datetime.now(timezone.utc).isoformat()
    label=('<small id="deployment">Dashboard UI '+QUALIFIED[:12]+
           ' · worker '+WORKER[:12]+' · installation UTC '+installed+'</small><br>').encode()
    html=original.replace(marker,label+marker,1)
    backup=Path(tempfile.mkdtemp(prefix="dashboard-html-backup-",dir=APP))
    record("Private rollback backup: "+str(backup))
    write_new(backup/"index.html",old)
    write_new(backup/"new-index.html",html)
    result=subprocess.run(["node",str(REPO/(D+"tests/test_execution_ui.cjs")),str(backup/"new-index.html")],
                          capture_output=True,text=True,timeout=15,check=True)
    record(result.stdout.strip())
    if cron_read()!=before or regular_bytes(path)!=old:
        raise RuntimeError("Installed state changed during preparation")
    try:
        atomic_replace(path,html)
        if regular_bytes(path)!=html or http("/",1024*1024)!=html or cron_read()!=before:
            raise RuntimeError("Served HTML or unchanged cron verification failed")
        after=validate_snapshot(http("/api/index",MAX_INDEX))
        record("Verified UI source "+QUALIFIED+"; worker unchanged "+WORKER)
        record("Verified installation UTC "+installed+"; served HTML SHA256 "+sha(html))
        record("Verified snapshot: "+json.dumps(after,sort_keys=True))
        record("No cron, server, worker or reconstruction changes")
    except Exception:
        if regular_bytes(path)==html:
            atomic_replace(path,old)
            if http("/",1024*1024)!=old:
                raise RuntimeError("HTML rollback not verified")
            record("Verified HTML rollback")
        else:
            record("HTML differs from upgrade-owned bytes; manual review required")
        raise


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(value):
            print(value,flush=True)
            print(value,file=report,flush=True)
        record("Execution revision "+rev)
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            sys.path.insert(0,str(REPO))
            deploy(record)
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
            record(f"Elapsed {time.monotonic()-start:.3f}s; browser rendering remains unverified")
    return status


if __name__=="__main__":
    raise SystemExit(main())
