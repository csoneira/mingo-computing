"""Install the qualified archive preview under the MINGO user's home.

Explicit user authorization required. No sudo, production checkout, source
Parquet, refresh job, package installation, or unrelated cron changes.
"""
from pathlib import Path
import json
import os
import pwd
import shutil
import subprocess
import sys
import tempfile

SOURCE=Path(__file__).resolve().parent
HOME=Path("/home/mingo")
APP=HOME/".local/share/mingo-dashboard"
SNAPSHOT=HOME/"mingo-workspace/development/scratch/P048/run_001/histogram-cache"
START=b"# BEGIN MINGO DASHBOARD LOGIN NOTICE"
END=b"# END MINGO DASHBOARD LOGIN NOTICE"
NOTICE=START+b"\n"+b"""if [[ $- == *i* && -n ${SSH_CONNECTION:-} ]]; then
    printf '\\nMINGO dashboard: http://localhost:8765 (via SSH port 8765)\\n\\n'
fi
"""+END+b"\n"
ENV=dict(os.environ,LC_ALL="C")


def cron_read():
    result=subprocess.run(["crontab","-l"],capture_output=True,env=ENV)
    if result.returncode==0:
        return result.stdout
    if result.returncode==1 and result.stderr.strip()==b"no crontab for mingo":
        return b""
    raise RuntimeError("Cannot read existing crontab; no replacement attempted")


def append_line(old,new):
    return old+(b"\n" if old and not old.endswith(b"\n") else b"")+new


def require_regular(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Expected regular file: {path}")


def install_file(source,target):
    require_regular(source)
    if target.exists() or target.is_symlink():
        require_regular(target)
        if source.read_bytes()!=target.read_bytes():
            raise RuntimeError(f"Installed file differs; preserve and review: {target}")
    else:
        with target.open("xb") as f:
            f.write(source.read_bytes())


def main():
    if pwd.getpwuid(os.getuid()).pw_name!="mingo" or Path(pwd.getpwuid(os.getuid()).pw_dir)!=HOME:
        raise RuntimeError("Run as the MINGO user, not root")
    if not shutil.which("crontab"):
        raise RuntimeError("crontab not available")
    if not sys.executable.startswith(str(HOME/"mingo-workspace/development/environment/venv/")):
        raise RuntimeError("Use the existing development interpreter")
    bashrc=HOME/".bashrc"
    require_regular(bashrc)
    old_bashrc=bashrc.read_bytes()
    if START in old_bashrc or END in old_bashrc:
        if old_bashrc.count(NOTICE)!=1 or old_bashrc.count(START)!=1 or old_bashrc.count(END)!=1:
            raise RuntimeError("Conflicting dashboard notice in .bashrc")
        new_bashrc=old_bashrc
    else:
        new_bashrc=append_line(old_bashrc,b"\n"+NOTICE)
    old_cron=cron_read()
    cron_line=f"* * * * * {sys.executable} -B {APP}/watchdog.py >> {APP}/watchdog.log 2>&1 # mingo-dashboard-watchdog\n".encode()
    existing=[line for line in old_cron.splitlines() if b"mingo-dashboard-watchdog" in line or str(APP/"watchdog.py").encode() in line]
    if existing:
        if existing!=[cron_line.rstrip(b"\n")]:
            raise RuntimeError("Conflicting existing dashboard cron entry")
        new_cron=old_cron
    else:
        new_cron=append_line(old_cron,cron_line)
    if APP.is_symlink() or APP.resolve()!=APP:
        raise RuntimeError("Dashboard path must not use symlinks")
    APP.mkdir(parents=True,mode=0o700,exist_ok=True)
    if APP.stat().st_uid!=os.getuid() or APP.stat().st_mode & 0o077:
        raise RuntimeError("Dashboard directory must be private and user-owned")
    for filename in ("server.py","index.html","watchdog.py"):
        install_file(SOURCE/filename,APP/filename)
    require_regular(SNAPSHOT/"index.json")
    snapshot=json.loads((SNAPSHOT/"index.json").read_bytes())
    keys=[row["key"] for row in snapshot["index"]]
    if len(keys)!=14 or len(set(keys))!=14 or snapshot["errors"] or any(not k.replace("_","").isalnum() for k in keys):
        raise RuntimeError("Expected the qualified P048 archive snapshot")
    files=["index.json",*(key+".json" for key in keys)]
    for filename in files:
        require_regular(SNAPSHOT/filename)
    cache=APP/"cache"
    if cache.is_symlink() or (cache.exists() and not cache.is_dir()):
        raise RuntimeError("Invalid installed cache")
    if not cache.exists():
        # Copy into a private directory; publish only once the copy is complete.
        staging=Path(tempfile.mkdtemp(prefix="cache-stage-",dir=APP))
        for filename in files:
            install_file(SNAPSHOT/filename,staging/filename)
        staging.rename(cache)
    else:
        for filename in files:
            require_regular(cache/filename)
            if (cache/filename).read_bytes()!=(SNAPSHOT/filename).read_bytes():
                raise RuntimeError("Existing cache differs; preserve and review")
    if old_bashrc!=new_bashrc or old_cron!=new_cron:
        backup=Path(tempfile.mkdtemp(prefix="install-backup-",dir=APP))
        (backup/"bashrc").write_bytes(old_bashrc)
        (backup/"crontab").write_bytes(old_cron)
        print(f"Configuration backups: {backup}",flush=True)
    # Check again immediately before editing. A concurrent external editor is
    # not coordinated by crontab; do not retry conflicts automatically.
    if bashrc.read_bytes()!=old_bashrc or cron_read()!=old_cron:
        raise RuntimeError("Configuration changed during preparation; no update attempted")
    if old_cron!=new_cron:
        subprocess.run(["crontab","-"],input=new_cron,check=True,env=ENV)
    if old_bashrc!=new_bashrc:
        if bashrc.read_bytes()!=old_bashrc:
            raise RuntimeError("Cron installed, but .bashrc changed; preserve and review")
        with bashrc.open("ab") as f:
            f.write(new_bashrc[len(old_bashrc):])
    if cron_read()!=new_cron or bashrc.read_bytes()!=new_bashrc:
        raise RuntimeError("Configuration verification failed; inspect backup")
    print("Verified: one dashboard cron entry, one SSH login notice, 14 archived summaries.",flush=True)
    # Existing foreground preview is left alone. Cron takes over when it stops.
    subprocess.run([sys.executable,"-B",str(APP/"watchdog.py"),"--verbose"],check=True)


if __name__=="__main__":
    main()
