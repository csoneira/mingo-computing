#!/usr/bin/env python3
"""Reconcile the approved local rendered add_to_crontab.info; never fetch code."""
import argparse
import fcntl
import os
from pathlib import Path
import stat
import subprocess
import tempfile

DESIRED="add_to_crontab.info"
APPLIED="last-applied.crontab"
MARKER=b" # mingo-crontab-reconcile"

def validate(raw):
    if not raw or len(raw)>1024*1024 or b"\0" in raw or b"\r" in raw or not raw.endswith(b"\n"):
        raise ValueError("Invalid rendered crontab bytes")
    raw.decode("utf-8")
    hooks=[l for l in raw.splitlines() if not l.lstrip().startswith(b"#") and l.endswith(MARKER)]
    if len(hooks)!=1:
        raise ValueError("Require one active reconciliation hook")
    for line in raw.splitlines():
        if line.strip() and not line.lstrip().startswith(b"#") and len(line)>1000:
            raise ValueError("Active cron line exceeds conservative 1000-byte limit")
    return raw

def private_read(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
            raise ValueError("Require private regular file owned by current user")
        raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("Configuration exceeds size limit")
    return raw

def atomic_write(path,raw):
    fd,temp=tempfile.mkstemp(prefix=".cron-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,path)
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def read_cron():
    r=subprocess.run(["/usr/bin/crontab","-l"],capture_output=True,timeout=30)
    if r.returncode:
        raise RuntimeError("Cannot read installed crontab")
    return r.stdout

def install_cron(raw):
    r=subprocess.run(["/usr/bin/crontab","-"],input=raw,capture_output=True,timeout=30)
    if r.returncode:
        # Private stderr remains available without exposing cron contents.
        return False,r.stderr
    return True,r.stderr

def reconcile(state,read=read_cron,install=install_cron):
    if (state/"maintenance-hold").exists() or (state/"maintenance-hold").is_symlink():
        return "held"
    desired=validate(private_read(state/DESIRED))
    applied=validate(private_read(state/APPLIED))
    current=read()
    if current==desired:
        if current!=applied:
            atomic_write(state/APPLIED,current)
            return "adopted-identical"
        return "unchanged"
    if current!=applied:
        return "manual-drift"
    if read()!=current or private_read(state/DESIRED)!=desired or (state/"maintenance-hold").exists():
        return "concurrent-change"
    ok,stderr=install(desired)
    if not ok:
        atomic_write(state/"last-install.stderr",stderr[:65536])
        return "install-rejected"
    if read()!=desired:
        # Do not overwrite another writer; exact previous configuration retained.
        return "verification-failed"
    atomic_write(state/APPLIED,desired)
    return "installed"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state",type=Path,required=True)
    args=parser.parse_args()
    state=args.state
    if not state.is_absolute() or state.is_symlink() or state.resolve()!=state:
        raise ValueError("Invalid reconciliation directory")
    s=state.stat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise ValueError("Require private reconciliation directory")
    fd=os.open(state/"reconcile.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
            raise ValueError("Invalid lock")
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        result=reconcile(state)
        atomic_write(state/"status.txt",(result+"\n").encode())
        return 0 if result in ("held","unchanged","installed","adopted-identical") else 1
    finally:
        os.close(fd)

if __name__=="__main__":
    raise SystemExit(main())
