"""Install the live refresh worker without changing the existing HTTP server."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .install_watchdog import APP, HOME, cron_read, append_line, install_file, require_regular, ENV
from .refresh import REPO

MOD="CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD"
D=MOD.replace(".","/")+"/"
A="PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/"
FILES=(
    D+"__init__.py", D+"refresh.py", D+"live_worker.py", D+"runtime_sources.py", D+"station_probe.py",
    A+"STAGES/STAGE_1/EVENT_DATA/ANCILLARY/completed.py",
    A+"STAGES/STAGE_1/EVENT_DATA/ANCILLARY/__init__.py",
    A+"SUPPORT/SHARED_CODE/reconstruction_activity.py",
    A+"SUPPORT/SHARED_CODE/path_config.py",
    A+"QUALITY_ASSURANCE/step1_calibration.py",
    "CONTEXTUAL/CONFIG/config_paths.yaml",
    "CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/STATUS_GUI/step1_status_timeline_gui.py",
    "CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/STATUS_GUI/simulation_status_timeline_gui.py",
    "PIPELINE/MINGO_DIGITAL_TWIN/PLOTTERS/EXECUTION/MESH/plot_param_mesh.py",
)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--simulation-times",required=True)
    p.add_argument("--registry")
    p.add_argument("--mesh")
    args=p.parse_args()
    if os.getuid()==0 or Path.home()!=HOME or APP.is_symlink() or APP.resolve()!=APP:
        raise RuntimeError("Use the existing private MINGO installation")
    if APP.stat().st_uid!=os.getuid() or APP.stat().st_mode & 0o077:
        raise RuntimeError("Installed app must be private")
    require_regular(APP/"cache/index.json")
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
    if not re.fullmatch(r"[a-f0-9]{40}",rev):
        raise RuntimeError("Invalid source revision")
    target=APP/("worker-src-"+rev)
    if target.exists() or target.is_symlink():
        raise RuntimeError("Worker revision already staged; preserve and inspect")
    old_cron=cron_read()
    if any(b"mingo-dashboard-refresh" in line for line in old_cron.splitlines()):
        raise RuntimeError("Existing live refresh cron entry; update separately")
    target.mkdir(mode=0o700)
    for filename in FILES:
        dest=target/filename
        dest.parent.mkdir(parents=True,exist_ok=True)
        install_file(REPO/filename,dest)
    config=target/"live-config.json"
    config.write_text(json.dumps(vars(args),indent=2)+"\n",encoding="utf-8")
    runtime=APP/"worker-runtime"
    runtime.mkdir(mode=0o700,exist_ok=True)
    if runtime.is_symlink() or runtime.resolve()!=runtime or runtime.stat().st_uid!=os.getuid() or runtime.stat().st_mode & 0o077:
        raise RuntimeError("Invalid private worker runtime directory")
    for d in ("tmp","xdg","mpl"):
        path=runtime/d
        path.mkdir(mode=0o700,exist_ok=True)
        if path.is_symlink() or path.resolve()!=path:
            raise RuntimeError("Invalid worker runtime path")
    env=dict(os.environ,TMPDIR=str(runtime/"tmp"),XDG_CACHE_HOME=str(runtime/"xdg"),
        MPLCONFIGDIR=str(runtime/"mpl"),MPLBACKEND="Agg",OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH",None)
    base=["/usr/bin/nice","-n","15","/usr/bin/ionice","-c","3",sys.executable,"-B","-m",MOD+".live_worker","--config",str(config)]
    # Preserve the exact old preview index and cron before first publication.
    backup=Path(tempfile.mkdtemp(prefix="live-install-backup-",dir=APP))
    (backup/"crontab").write_bytes(old_cron)
    (backup/"index.json").write_bytes((APP/"cache/index.json").read_bytes())
    print(f"Live install backup: {backup}",flush=True)
    subprocess.run(base+["--initial"],cwd=target,env=env,check=True)
    if cron_read()!=old_cron:
        raise RuntimeError("Cron changed during installation; live snapshot published, no cron update")
    # Paths and values are fixed private paths; no external source path in cron.
    import shlex
    settings=["TMPDIR","XDG_CACHE_HOME","MPLCONFIGDIR","MPLBACKEND","OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE"]
    cmd=["/usr/bin/env","-u","PYTHONPATH",*(f"{k}={env[k]}" for k in settings),*base]
    line=("* * * * * cd "+shlex.quote(str(target))+" && "+shlex.join(cmd)
          +" >> "+shlex.quote(str(APP/"refresh.log"))+" 2>&1 # mingo-dashboard-refresh\n").encode()
    new_cron=append_line(old_cron,line)
    subprocess.run(["crontab","-"],input=new_cron,check=True,env=ENV)
    if cron_read()!=new_cron:
        raise RuntimeError("Cron verification failed; preserve backup")
    print(f"Live refresh cron installed; source revision {rev}; worker {target}",flush=True)


if __name__=="__main__":
    main()
