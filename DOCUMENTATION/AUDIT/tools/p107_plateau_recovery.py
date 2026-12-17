"""P107: preserve existing station script, install reviewed version, recover lock once."""
import json
import os
from pathlib import Path
import subprocess
import p106_continuous_plateau_deploy as prior

previous=prior.previous
ROOT=prior.ROOT
RUN=ROOT.parent/"scratch/P107/run_001"
SOURCE=prior.SOURCE
TARGET=prior.TARGET
REMOTE=prior.REMOTE
require=prior.require
sha=prior.sha
EXPECTED=prior.EXPECTED_OLD
# Reuse the qualified remote observation functions from P104/P106.
PREFIX=prior.INSPECT.split("mode=sys.argv[1]",1)[0]
CHECK=PREFIX+r'''
target=Path("/home/rpcuser/station_automation_scripts/hv_analysis/plateau_continuous_CLI.sh")
assert target.parent.resolve()==target.parent and target.is_file() and not target.is_symlink()
assert target.stat().st_uid==os.getuid() and target.stat().st_nlink==1
assert not scan_processes(),"Active plateau scan"
fd,busy,holders,inode=lock_state()
try:
    if busy:
        assert inode==(45826,1153),"Original lock inode changed"
        assert {(h["pid"],h["comm"],h["fd"]) for h in holders}=={(1580947,"bash","9"),(1580950,"dabc_exe","9")},"Unexpected lock holder"
    assert digest(path)=="e9c9821f7f6d297812741315e679d49ebe18c9ad009debda12e7fe64622ccc9a","Original LIP script changed"
    mode=sys.argv[1]
    old=digest(target)
    result={"sha256":old,"mode":oct(stat.S_IMODE(target.stat().st_mode)),"lock_busy":busy,"lock_inode":inode}
    if mode=="install":
        stage=Path(sys.argv[2]);expected_old,new=sys.argv[3:5]
        assert stage.parent==target.parent and stage.name.startswith(".plateau-continuous-P107-")
        assert stage.is_file() and not stage.is_symlink() and stage.stat().st_uid==os.getuid()
        assert old==expected_old and digest(stage)==new,"Source changed"
        assert not scan_processes(),"Active scan appeared"
        if inode is not None:
            current=Path("/tmp/plateau_CLI.lock").stat()
            assert (current.st_dev,current.st_ino)==inode,"Lock inode changed"
        # Preserve the exact old file at a distinct name on the station as well
        # as the independently verified copy in the central scratch directory.
        backup=target.parent/(".plateau_continuous_CLI.sh.P107-backup-"+old)
        assert not backup.exists() and not backup.is_symlink(),"Backup already exists; preserve and review"
        os.link(target,backup)
        assert digest(backup)==old
        os.chmod(stage,stat.S_IMODE(target.stat().st_mode))
        with stage.open("rb") as f:os.fsync(f.fileno())
        assert digest(target)==old
        os.replace(stage,target)
        dirfd=os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(dirfd)
        finally:os.close(dirfd)
        assert digest(target)==new and digest(backup)==old
        result.update(installed_sha256=new,backup=backup.name)
    print(json.dumps(result,sort_keys=True))
finally:
    if fd is not None:os.close(fd)
'''
def check(mode,*args):
    return json.loads(previous.ssh("python3","-",mode,*args,data=CHECK.encode()))
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            subprocess.run(["bash","-n",str(SOURCE)],check=True)
            record("Local Bash syntax passed; P106 six hardware-free tests accepted without repeat scan invocation.")
            before=check("observe")
            record("Before: "+json.dumps(before,sort_keys=True))
            backup=RUN/"mingo01-continuous-before.sh"
            record("Backup rsync: "+previous.sync(previous.ALIAS+":"+TARGET,backup))
            require(sha(backup)==before["sha256"],"Existing station script backup mismatch")
            status=1
            if before["sha256"]!=sha(SOURCE):
                stage=previous.ssh("mktemp",REMOTE+"/.plateau-continuous-P107-XXXXXXXX").decode().strip()
                require(stage.startswith(REMOTE+"/.plateau-continuous-P107-"),"Invalid staging path")
                record("Dry-run rsync: "+previous.sync(SOURCE,previous.ALIAS+":"+stage,dry=True))
                record("Actual rsync: "+previous.sync(SOURCE,previous.ALIAS+":"+stage))
                previous.ssh("bash","-n",stage)
                result=check("install",stage,sha(backup),sha(SOURCE))
                record("Installation: "+json.dumps(result,sort_keys=True))
                require(result["installed_sha256"]==sha(SOURCE),"Installed checksum mismatch")
            previous.ssh("bash","-n",TARGET)
            require(previous.ssh("sha256sum",TARGET).decode().split()[0]==sha(SOURCE),"Remote script differs")
            after=prior.observe()
            record("Before restart: "+json.dumps(after,sort_keys=True))
            require(not after["active_scans"] and after["sha256"]==EXPECTED,"Unexpected scan or original script change")
            if after["lock_busy"]:
                require(after["lock_inode"]==[45826,1153] and
                    {(x["pid"],x["comm"],x["fd"]) for x in after["lock_holders"]}==
                    {(1580947,"bash","9"),(1580950,"dabc_exe","9")},"Unexpected lock owner; no restart")
                rc,log=prior.caen_restart()
                record("CAEN-style restart exit="+str(rc)+"\n"+log[-8000:])
                require(rc==0,"Clean restart did not complete; no retry or force")
            else:
                record("Lock already free; no restart required.")
            final=prior.observe()
            record("Final: "+json.dumps(final,sort_keys=True))
            require(not final["lock_busy"] and final["lock_inode"]==before["lock_inode"],"Original lock not verified free")
            require(not final["active_scans"],"Unexpected active scan")
            record("DAQ running: "+previous.ssh("pgrep","-a","-x","dabc_exe").decode().strip()[:300])
            require(previous.ssh("sha256sum",TARGET).decode().split()[0]==sha(SOURCE),"Installed checksum changed")
            record("Continuous script verified; original lock available; DAQ running. User will run their own scan command.")
            status=0
        except Exception as exc:
            record("Stop: "+str(exc))
        record("No scan command (including scan dry run), HV operation, SIGKILL, lock deletion, cron edit or second restart.")
    return status
if __name__=="__main__":raise SystemExit(main())
