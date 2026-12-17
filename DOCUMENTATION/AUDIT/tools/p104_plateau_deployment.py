"""P104: single-file rsync deployment of plateau lock fix; no HV/DAQ commands."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
RUN=ROOT.parent/"scratch/P104/run_001"
REL="FOR_MINGO_SYSTEMS/station_automation_scripts/hv_analysis/plateau_CLI.sh"
REMOTE_DIR="/home/rpcuser/station_automation_scripts/hv_analysis"
REMOTE_FILE=REMOTE_DIR+"/plateau_CLI.sh"
ALIAS="mingo01"
BASE="4048055312ba8a013da9d76cdb078bc44b698250"
SSH=["ssh","-F",str(Path.home()/".ssh/dataflow.conf"),"-o","BatchMode=yes",
     "-o","StrictHostKeyChecking=yes","-o","UpdateHostKeys=no","-o","ConnectTimeout=10",
     "-o","ConnectionAttempts=1","-o","ControlMaster=no","-o","ControlPath=none",
     "-o","ClearAllForwardings=yes","-o","ForwardAgent=no","-o","ForwardX11=no"]
INSPECT=r'''
import os,sys,stat,hashlib,json,fcntl
from pathlib import Path
from pwd import getpwuid
assert getpwuid(os.getuid()).pw_name=="rpcuser"
path=Path("/home/rpcuser/station_automation_scripts/hv_analysis/plateau_CLI.sh")
assert path.parent.resolve()==path.parent and path.is_file() and not path.is_symlink()
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def scan_processes():
    result=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdigit() or int(p.name)==os.getpid():continue
        try:
            if p.stat().st_uid!=os.getuid():continue
            args=(p/"cmdline").read_bytes().split(b"\0")
            if any(Path(os.fsdecode(a)).name in ("plateau_CLI.sh","caen_plateau_CLI.sh","plateau_legacy.sh")
                   for a in args if a):result.append(int(p.name))
        except (FileNotFoundError,ProcessLookupError,PermissionError):continue
    return result
def lock_state():
    lock=Path("/tmp/plateau_CLI.lock")
    if not lock.exists() and not lock.is_symlink():return None,False,[],None
    fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    info=os.fstat(fd)
    assert stat.S_ISREG(info.st_mode)
    inode=(info.st_dev,info.st_ino)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return fd,False,[],inode
    except BlockingIOError:
        holders=[]
        for p in Path("/proc").iterdir():
            if not p.name.isdigit() or int(p.name)==os.getpid():continue
            try:
                if p.stat().st_uid!=os.getuid():continue
                comm=(p/"comm").read_text().strip()
                for item in (p/"fd").iterdir():
                    try:
                        s=item.stat()
                        if (s.st_dev,s.st_ino)==inode:
                            holders.append({"pid":int(p.name),"comm":comm,"fd":item.name})
                    except (FileNotFoundError,ProcessLookupError,PermissionError):continue
            except (FileNotFoundError,ProcessLookupError,PermissionError):continue
        return fd,True,holders,inode
mode=sys.argv[1]
active=scan_processes()
fd,busy,holders,inode=lock_state()
try:
    result={"sha256":digest(path),"mode":oct(stat.S_IMODE(path.stat().st_mode)),
            "active_scans":active,"lock_busy":busy,"lock_holders":holders,"lock_inode":inode}
    if mode=="install":
        stage=Path(sys.argv[2]);old,new=sys.argv[3:5]
        assert not active,"Active plateau scan; no replacement"
        assert path.parent==stage.parent and stage.name.startswith(".plateau-P104-")
        assert stage.is_file() and not stage.is_symlink() and stage.stat().st_uid==os.getuid()
        assert digest(path)==old and digest(stage)==new,"Source identity changed"
        if busy:
            # The old daemon can retain this inode. Installing a script is
            # harmless; never unlock, delete, restart or signal that daemon.
            # Only proceed with positive evidence of DAQ-associated holders.
            assert holders and any(h["comm"]=="dabc_exe" for h in holders), "Unidentified lock owner"
            assert all(h["comm"] in ("dabc_exe","startRun.sh","bash","sh","nohup")
                       for h in holders),"Unexpected lock holder"
        assert not scan_processes(),"Plateau scan appeared before installation"
        if inode is not None:
            current=Path("/tmp/plateau_CLI.lock").stat()
            assert (current.st_dev,current.st_ino)==inode,"Lock inode changed"
        os.chmod(stage,stat.S_IMODE(path.stat().st_mode))
        with stage.open("rb") as f:os.fsync(f.fileno())
        os.replace(stage,path)
        dirfd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(dirfd)
        finally:os.close(dirfd)
        assert digest(path)==new
        result["installed_sha256"]=new
    print(json.dumps(result,sort_keys=True))
finally:
    if fd is not None:os.close(fd)
'''
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def ssh(*args,data=None):
    command=shlex.join(list(args))
    result=subprocess.run(SSH+[ALIAS,command],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    require(result.returncode==0,"Remote check/deploy failed: "+result.stderr.decode(errors="replace")[-800:])
    return result.stdout
def inspect(mode,*args):return json.loads(ssh("python3","-",mode,*args,data=INSPECT.encode()))
def sync(src,dest,dry=False):
    args=["rsync","-a","--itemize-changes","--checksum"]
    if dry:args.append("--dry-run")
    args+=["-e",shlex.join(SSH),str(src),str(dest)]
    result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
    require(result.returncode==0,"Targeted rsync failed: "+result.stderr.decode(errors="replace")[-800:])
    return result.stdout.decode(errors="replace").strip()
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(Path.home().joinpath(".ssh/dataflow.conf").is_file(),"Missing established SSH config")
            source=ROOT/REL
            result=subprocess.run([sys.executable,"-B",str(ROOT/"DOCUMENTATION/AUDIT/tools/test_plateau_lock.py")],
                                  capture_output=True,text=True,timeout=30)
            record("Hardware-free tests: "+result.stderr[-2000:])
            require(result.returncode==0,"Lock regression failed")
            old=RUN/"repository-before.sh"
            old.write_bytes(subprocess.check_output(["git","show",BASE+":"+REL],cwd=ROOT))
            before=inspect("observe")
            record("Before: "+json.dumps(before,sort_keys=True))
            require(not before["active_scans"],"Active plateau scan; no deployment")
            require(before["sha256"] in (sha(old),sha(source)),"Remote script differs from reviewed prior version; no overwrite")
            backup=RUN/"mingo01-plateau-before.sh"
            record("Backup rsync: "+sync(ALIAS+":"+REMOTE_FILE,backup))
            require(sha(backup)==before["sha256"],"Remote backup identity mismatch")
            status=1
            if before["sha256"]!=sha(source):
                # Stage on the same filesystem; no full-tree rsync or delete.
                stage=ssh("mktemp",REMOTE_DIR+"/.plateau-P104-XXXXXXXX").decode().strip()
                require(stage.startswith(REMOTE_DIR+"/.plateau-P104-"),"Invalid remote staging path")
                record("Dry-run rsync: "+sync(source,ALIAS+":"+stage,dry=True))
                record("Actual rsync: "+sync(source,ALIAS+":"+stage))
                ssh("bash","-n",stage)
                result=inspect("install",stage,sha(backup),sha(source))
                record("Installation: "+json.dumps(result,sort_keys=True))
            ssh("bash","-n",REMOTE_FILE)
            after=inspect("observe")
            record("After: "+json.dumps(after,sort_keys=True))
            require(after["sha256"]==sha(source),"Installed script checksum mismatch")
            require(after["lock_inode"]==before["lock_inode"],"Unexpected lock inode change")
            record("Verified MINGO01 installed script matches reviewed Git source. Existing lock and DAQ left untouched.")
            if after["lock_busy"]:
                record("Pre-existing lock is still held; new scan remains blocked until its existing owner closes the descriptor. No forced release.")
            status=0
        except Exception as exc:
            record("Stop: "+str(exc))
        record("No HV command, scan start, DAQ signal, cron edit or full-tree synchronization executed.")
    return status
if __name__=="__main__":raise SystemExit(main())
