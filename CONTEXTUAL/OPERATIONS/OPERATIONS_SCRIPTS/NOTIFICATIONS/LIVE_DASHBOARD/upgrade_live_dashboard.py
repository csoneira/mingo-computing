"""Upgrade only the existing private dashboard to a qualified source revision.

P067 authorizes the audited old pin and HTML, one guarded refresh-cron
replacement, one initial refresh, and one atomic HTML replacement.
Keep all old worker files, cache products and a private rollback backup.
"""
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from urllib.request import build_opener, ProxyHandler

from .install_watchdog import APP, HOME, cron_read, require_regular, ENV
from .install_live_refresh import FILES, MOD, D
from .refresh import REPO

QUALIFIED="29c711da0832efc458a75e4deb9b8c4e0884322e"
OLD_PIN="bb6588690594e0876043d5e5e7613f1760a4ecb3"
OLD_HTML_SHA="32b9ccc8a53e0217b58d7f518275ae5db4459d8d00bbee0ca3551fca1c0926f7"
MAX_INDEX=16*1024*1024
SETTINGS=("TMPDIR","XDG_CACHE_HOME","MPLCONFIGDIR","MPLBACKEND","OPENBLAS_NUM_THREADS",
          "OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE")


def private_dir(path):
    if path.is_symlink() or path.resolve()!=path or not path.is_dir():
        raise RuntimeError("Invalid private directory")
    s=path.stat()
    if s.st_uid!=os.getuid() or s.st_mode & 0o077:
        raise RuntimeError("Directory not private and owned by current user")


def regular_bytes(path,limit=MAX_INDEX):
    require_regular(path)
    if path.stat().st_size>limit:
        raise RuntimeError("File exceeds upgrade read bound")
    with path.open("rb") as stream:
        data=stream.read(limit+1)
    if len(data)>limit:
        raise RuntimeError("File exceeds upgrade read bound")
    return data


def source_bytes(rev,path):
    return subprocess.check_output(["git","-C",str(REPO),"show",rev+":"+path])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_new(path,data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def atomic_replace(path,data):
    fd,name=tempfile.mkstemp(prefix=".dashboard-upgrade-",dir=path.parent)
    with os.fdopen(fd,"wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(name,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def runtime_env():
    runtime=APP/"worker-runtime"
    for path in (runtime,*(runtime/x for x in ("tmp","xdg","mpl"))):
        private_dir(path)
    env=dict(os.environ,TMPDIR=str(runtime/"tmp"),XDG_CACHE_HOME=str(runtime/"xdg"),
        MPLCONFIGDIR=str(runtime/"mpl"),MPLBACKEND="Agg",OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH",None)
    return env


def worker_command(target):
    return ["/usr/bin/nice","-n","15","/usr/bin/ionice","-c","3",sys.executable,
            "-B","-m",MOD+".live_worker","--config",str(target/"live-config.json")]


def cron_line(target,env):
    cmd=["/usr/bin/env","-u","PYTHONPATH",*(f"{k}={env[k]}" for k in SETTINGS),*worker_command(target)]
    return ("* * * * * cd "+shlex.quote(str(target))+" && "+shlex.join(cmd)
          +" >> "+shlex.quote(str(APP/"refresh.log"))+" 2>&1 # mingo-dashboard-refresh").encode()


def replacement_cron(old,old_line,new_line):
    matches=[line for line in old.splitlines() if b"mingo-dashboard-refresh" in line]
    if matches!=[old_line] or old.count(old_line)!=1:
        raise RuntimeError("Unexpected dashboard refresh schedule; preserve it")
    watchdog=[line for line in old.splitlines() if b"mingo-dashboard-watchdog" in line]
    if len(watchdog)!=1:
        raise RuntimeError("Unexpected watchdog schedule")
    return old.replace(old_line,new_line,1)


def http(path,limit):
    with build_opener(ProxyHandler({})).open("http://127.0.0.1:8765"+path,timeout=5) as response:
        data=response.read(limit+1)
        if response.status!=200 or len(data)>limit:
            raise RuntimeError("Unexpected dashboard response")
        return data


def validate_snapshot(data):
    snap=json.loads(data)
    for key in ("execution_latest","execution_sources","station_coverage","index"):
        if not isinstance(snap.get(key),list):
            raise RuntimeError("Qualified snapshot schema not served")
    if snap.get("errors")!=[] or sorted(x["station"] for x in snap["station_coverage"])!=list(range(5)):
        raise RuntimeError("Initial snapshot errors or missing station coverage")
    updated=datetime.fromisoformat(snap["updated"])
    age=(datetime.now(timezone.utc)-updated).total_seconds()
    if not 0<=age<180:
        raise RuntimeError("New snapshot is not fresh")
    return dict(updated=snap["updated"],age_seconds=round(age,2),products=len(snap["index"]),
                execution_rows=len(snap["execution"]),coverage=[{"station":x["station"],
                "coverage_state":x["coverage_state"]} for x in snap["station_coverage"]])


def no_old_worker(target):
    # A running worker is not interrupted. The lock below guards cache publication.
    result=subprocess.run(["ps","-u",str(os.getuid()),"-o","args="],capture_output=True,check=True)
    if any(str(target).encode() in line and b"live_worker" in line for line in result.stdout.splitlines()):
        raise RuntimeError("Old refresh worker still active; no forced stop")


def deploy(record):
    if os.getuid()==0 or Path.home()!=HOME or not sys.executable.startswith(str(HOME/"mingo-workspace/development/environment/venv/")):
        raise RuntimeError("Run as existing MINGO user in provisioned interpreter")
    private_dir(APP)
    cache=APP/"cache"
    private_dir(cache)
    old=APP/("worker-src-"+OLD_PIN)
    target=APP/("worker-src-"+QUALIFIED)
    private_dir(old)
    if target.exists() or target.is_symlink():
        raise RuntimeError("Target revision already staged; preserve for review")
    env=runtime_env()
    # Check installed server/watchdog match the qualified source, and old HTML
    # matches the independently audited served bytes; no restart is needed.
    for name in ("server.py","watchdog.py"):
        if regular_bytes(APP/name)!=source_bytes(QUALIFIED,D+name):
            raise RuntimeError("Installed server/watchdog changed")
    old_html=regular_bytes(APP/"index.html",1024*1024)
    if sha(old_html)!=OLD_HTML_SHA or http("/",1024*1024)!=old_html:
        raise RuntimeError("Old installed/served HTML differs from audit")
    for path in FILES:
        if regular_bytes(old/path)!=source_bytes(OLD_PIN,path):
            raise RuntimeError("Existing pinned worker file changed")
    config=regular_bytes(old/"live-config.json",256*1024)
    cfg=json.loads(config)
    if set(cfg)!={"simulation_times","registry","mesh"}:
        raise RuntimeError("Unexpected worker configuration")
    if any(value is not None and (not isinstance(value,str) or not Path(value).is_absolute()) for value in cfg.values()):
        raise RuntimeError("Nonabsolute configured input")
    old_cron=cron_read()
    new_cron=replacement_cron(old_cron,cron_line(old,env),cron_line(target,env))
    if shutil.disk_usage(APP).free<5368709120:
        raise RuntimeError("Insufficient existing dashboard disk reserve")
    backup=Path(tempfile.mkdtemp(prefix="dashboard-upgrade-backup-",dir=APP))
    record("Private rollback backup: "+str(backup))
    write_new(backup/"crontab",old_cron)
    write_new(backup/"new-crontab",new_cron)
    write_new(backup/"index.html",old_html)
    write_new(backup/"manifest.json",(json.dumps(dict(old_pin=OLD_PIN,new_pin=QUALIFIED,
              old_html_sha256=sha(old_html)),indent=2)+"\n").encode())
    target.mkdir(mode=0o700)
    for path in FILES:
        dest=target/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        write_new(dest,source_bytes(QUALIFIED,path))
    write_new(target/"live-config.json",config)
    # Prepare a deterministic qualified HTML variant; only a plain-text
    # deployment label differs from the tested repository file.
    original=source_bytes(QUALIFIED,D+"index.html")
    label_time=datetime.now(timezone.utc).isoformat()
    marker=b'<small id="fresh">'
    if original.count(marker)!=1:
        raise RuntimeError("Deployment label anchor changed")
    label=('<small id="deployment">Dashboard source '+QUALIFIED[:12]+
           ' · installation UTC '+label_time+'</small><br>').encode()
    html=original.replace(marker,label+marker,1)
    write_new(backup/"new-index.html",html)
    node=shutil.which("node")
    if not node:
        raise RuntimeError("Existing Node test runtime unavailable")
    result=subprocess.run([node,str(REPO/(D+"tests/test_execution_ui.cjs")),str(backup/"new-index.html")],
                          capture_output=True,text=True,timeout=15,check=True)
    record(result.stdout.strip())
    # No unrelated crontab entry is changed. Preserve prepublication evidence
    # under the same advisory lock used by both old and new refresh workers.
    lock_path=cache/".refresh.lock"
    require_regular(lock_path)
    cron_changed=False
    html_changed=False
    try:
        with lock_path.open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            no_old_worker(old)
            if cron_read()!=old_cron or regular_bytes(APP/"index.html")!=old_html:
                raise RuntimeError("Installation changed during staging")
            write_new(backup/"index.json",regular_bytes(cache/"index.json"))
            subprocess.run(["crontab","-"],input=new_cron,check=True,env=ENV)
            cron_changed=True
            if cron_read()!=new_cron:
                raise RuntimeError("Refresh cron verification failed")
        no_old_worker(old)
        # One initial refresh. Do not terminate an active cache writer to
        # enforce an agent time budget. Existing worker limits remain unchanged.
        subprocess.run(worker_command(target)+["--initial"],cwd=target,env=env,check=True)
        snapshot=validate_snapshot(http("/api/index",MAX_INDEX))
        if cron_read()!=new_cron or regular_bytes(APP/"index.html")!=old_html:
            raise RuntimeError("Installation changed before HTML publication")
        no_old_worker(old)
        atomic_replace(APP/"index.html",html)
        html_changed=True
        if http("/",1024*1024)!=html or regular_bytes(APP/"index.html")!=html:
            raise RuntimeError("Served HTML mismatch")
        if cron_read()!=new_cron:
            raise RuntimeError("Refresh cron changed after publication")
        final_snapshot=validate_snapshot(http("/api/index",MAX_INDEX))
        record("Verified served HTML SHA256: "+sha(html))
        record("Verified dashboard source revision: "+QUALIFIED)
        record("Verified deployment label UTC: "+label_time)
        record("Verified live snapshot: "+json.dumps(final_snapshot,sort_keys=True))
        record("Initial snapshot: "+json.dumps(snapshot,sort_keys=True))
        record("Only dashboard refresh entry replaced; watchdog and server unchanged")
    except Exception:
        # Roll back only our exact bytes; never overwrite another operator's
        # changes. Retain all cache products and both worker versions.
        if html_changed or regular_bytes(APP/"index.html")==html:
            if regular_bytes(APP/"index.html")==html:
                atomic_replace(APP/"index.html",old_html)
                record("Rolled back HTML")
            else:
                record("HTML changed externally; manual rollback review required")
        current=cron_read()
        if current==new_cron:
            subprocess.run(["crontab","-"],input=old_cron,check=True,env=ENV)
            if cron_read()!=old_cron:
                raise RuntimeError("Cron rollback could not be verified")
            record("Rolled back dashboard refresh schedule")
        elif current!=old_cron or cron_changed:
            record("Cron changed externally; manual rollback review required")
        record("Cache/evidence retained; old worker can refresh additive snapshot on next tick")
        raise
