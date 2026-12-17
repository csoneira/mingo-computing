"""P106: deploy continuous LIP scan and release the known inherited lock once."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import p104_plateau_deployment as previous

ROOT=Path(__file__).resolve().parents[3]
RUN=ROOT.parent/"scratch/P106/run_001"
REL="FOR_MINGO_SYSTEMS/station_automation_scripts/hv_analysis/"
SOURCE=ROOT/REL/"plateau_continuous_CLI.sh"
CAEN=ROOT/REL/"caen_plateau_CLI.sh"
REMOTE=previous.REMOTE_DIR
TARGET=REMOTE+"/plateau_continuous_CLI.sh"
LOCK="/tmp/plateau_CLI.lock"
EXPECTED_OLD="e9c9821f7f6d297812741315e679d49ebe18c9ad009debda12e7fe64622ccc9a"
ARGS=["-s","5.600","-e","6.050","-i","0.050","-t","1440","-f","5.975","-w","300","--dry-run","--yes"]
require=previous.require
sha=previous.sha
INSPECT=previous.INSPECT.replace('"plateau_legacy.sh")','"plateau_legacy.sh","plateau_continuous_CLI.sh")')
def observe():
    return json.loads(previous.ssh("python3","-","observe",data=INSPECT.encode()))

INSTALL=r'''
import os,sys,stat,hashlib
from pathlib import Path
from pwd import getpwuid
assert getpwuid(os.getuid()).pw_name=="rpcuser"
stage=Path(sys.argv[1]);target=Path(sys.argv[2]);digest=sys.argv[3]
assert target.parent.resolve()==target.parent and stage.parent==target.parent
assert stage.name.startswith(".plateau-continuous-P106-")
assert stage.is_file() and not stage.is_symlink() and stage.stat().st_uid==os.getuid()
assert hashlib.sha256(stage.read_bytes()).hexdigest()==digest
if target.exists() or target.is_symlink():
    assert target.is_file() and not target.is_symlink()
    assert hashlib.sha256(target.read_bytes()).hexdigest()==digest,"Existing different continuous script; preserve"
else:
    os.chmod(stage,0o775)
    with stage.open("rb") as f:os.fsync(f.fileno())
    os.link(stage,target)
os.unlink(stage)
fd=os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(hashlib.sha256(target.read_bytes()).hexdigest())
'''
# The exact clean stop/start functions come from the current CAEN source.
# Use the same timeout, grace interval and launch redirections; no HV functions.
def caen_restart():
    text=CAEN.read_text()
    functions=text[text.index("daq_pids() {"):text.index("kv_to_volts() {")]
    functions+=text[text.index("start_daq() {"):text.index("restore_after_failure() {")]
    prelude=r'''
set -Eeuo pipefail
DRY_RUN=0
DAQ_DIR=/home/rpcuser/trbsoft/userscripts/trb
DAQ_START_SCRIPT="$DAQ_DIR/startRun.sh"
DAQ_START_LOG=/tmp/plateau_P106_daq_start.log
DAQ_STOP_TIMEOUT_SECONDS=30
DAQ_START_TIMEOUT_SECONDS=30
FILE_CLOSE_GRACE_SECONDS=2
log() { printf '%s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*"; }
sleep_for() { sleep "$1"; }
die() { echo "ERROR: $*" >&2; exit 1; }
[[ $(id -un) == rpcuser && -r "$DAQ_START_SCRIPT" && -d "$DAQ_DIR" ]] || die 'DAQ startup unavailable'
'''
    body=r'''
# Verify exact previously observed DAQ identity and inherited inode again.
python3 - <<'PY'
import os,stat
from pathlib import Path
from pwd import getpwuid
assert getpwuid(os.getuid()).pw_name=="rpcuser"
lock=Path("/tmp/plateau_CLI.lock")
s=lock.lstat()
assert stat.S_ISREG(s.st_mode)
assert (s.st_dev,s.st_ino)==(45826,1153),"Original lock inode changed"
for pid,comm in ((1580947,"bash"),(1580950,"dabc_exe")):
    p=Path("/proc")/str(pid)
    assert p.stat().st_uid==os.getuid() and (p/"comm").read_text().strip()==comm
    fd=(p/"fd/9").stat()
    assert (fd.st_dev,fd.st_ino)==(s.st_dev,s.st_ino)
args=(Path("/proc/1580947/cmdline").read_bytes()).split(b"\0")
assert any(Path(os.fsdecode(a)).name=="startRun.sh" for a in args if a),"Unexpected DAQ parent command"
for p in Path("/proc").iterdir():
    if not p.name.isdigit():continue
    try:
        if p.stat().st_uid!=os.getuid():continue
        args=(p/"cmdline").read_bytes().split(b"\0")
        assert not any(Path(os.fsdecode(a)).name in ("plateau_CLI.sh","caen_plateau_CLI.sh","plateau_legacy.sh","plateau_continuous_CLI.sh") for a in args if a),"Active plateau scan"
    except (FileNotFoundError,ProcessLookupError,PermissionError):continue
PY
[[ "$(daq_pids)" == 1580950 ]] || die 'DAQ identity changed'
# Exact CAEN stop procedure: SIGINT, bounded wait, no SIGKILL, file-close grace.
stop_daq_cleanly || die 'Clean DAQ stop failed; no forced signal'
# Hold the original scan lock during restart; do not remove or replace it.
[[ -f /tmp/plateau_CLI.lock && ! -L /tmp/plateau_CLI.lock ]] || die 'Invalid existing lock'
exec 9>>/tmp/plateau_CLI.lock
if ! flock -w 30 9; then
    die 'Inherited lock not released after clean shutdown; review remaining holder before restart'
fi
# Exact CAEN startup closes descriptor 9 before launching DABC.
start_daq || die 'DAQ restart failed; operator intervention required'
exec 9>&-
flock -n /tmp/plateau_CLI.lock true || die 'Lock remains held after restart'
log "DAQ restarted; PID(s): $(daq_pids); original lock available."
'''
    result=subprocess.run(previous.SSH+[previous.ALIAS,"bash -s"],input=(prelude+functions+body).encode(),
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=125)
    return result.returncode,result.stdout.decode(errors="replace")
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            for test in ("test_plateau_lock.py","test_plateau_continuous.py"):
                result=subprocess.run([sys.executable,"-B",str(ROOT/"DOCUMENTATION/AUDIT/tools"/test)],
                    capture_output=True,text=True,timeout=30)
                record(test+": "+result.stderr[-1800:])
                require(result.returncode==0,"Hardware-free regression failed")
            before=observe()
            record("Before: "+json.dumps(before,sort_keys=True))
            require(not before["active_scans"],"Active plateau scan; no deployment/restart")
            require(before["sha256"]==EXPECTED_OLD,"Original LIP script differs from P104")
            if before["lock_busy"]:
                require(before["lock_inode"]==[45826,1153],"Lock inode differs from P104")
                require({(x["pid"],x["comm"],x["fd"]) for x in before["lock_holders"]}==
                    {(1580947,"bash","9"),(1580950,"dabc_exe","9")},"Unexpected lock owner; no restart")
            # Deploy first, so a failed copy never causes a DAQ interruption.
            stage=previous.ssh("mktemp",REMOTE+"/.plateau-continuous-P106-XXXXXXXX").decode().strip()
            require(stage.startswith(REMOTE+"/.plateau-continuous-P106-"),"Invalid staging path")
            record("Dry-run rsync: "+previous.sync(SOURCE,previous.ALIAS+":"+stage,dry=True))
            record("Actual rsync: "+previous.sync(SOURCE,previous.ALIAS+":"+stage))
            previous.ssh("bash","-n",stage)
            digest=previous.ssh("python3","-",stage,TARGET,sha(SOURCE),data=INSTALL.encode()).decode().strip()
            require(digest==sha(SOURCE),"Remote script checksum mismatch")
            status=1
            previous.ssh("bash","-n",TARGET)
            plan=previous.ssh("bash",TARGET,*ARGS).decode()
            record("Remote dry run:\n"+plan.strip())
            require(plan.count("DRY RUN: set ")==10 and "DRY RUN: restore 5.975" in plan,"Unexpected remote scan plan")
            after=observe()
            require(not after["active_scans"] and after["sha256"]==EXPECTED_OLD,"Original route changed")
            if after["lock_busy"]:
                require(after["lock_inode"]==before["lock_inode"] and after["lock_holders"]==before["lock_holders"],
                    "Lock holders changed before restart")
                rc,log=caen_restart()
                record("CAEN-style restart exit="+str(rc)+"\n"+log[-8000:])
                require(rc==0,"Clean restart did not complete; no retry or force")
            else:
                record("Existing lock already free; no restart needed")
            final=observe()
            record("Final: "+json.dumps(final,sort_keys=True))
            require(not final["lock_busy"] and final["lock_inode"]==before["lock_inode"],"Original lock not verified free")
            require(not final["active_scans"],"Unexpected active scan")
            record("DAQ running: "+previous.ssh("pgrep","-a","-x","dabc_exe").decode().strip()[:300])
            require(previous.ssh("sha256sum",TARGET).decode().split()[0]==sha(SOURCE),"Installed checksum changed")
            record("Continuous script installed, remote plan verified, original shared lock available; no HV commands issued.")
            status=0
        except Exception as exc:
            record("Stop: "+str(exc))
        record("No live HV scan, setpoint change, SIGKILL, lock deletion, cron edit or second restart authorized.")
    return status
if __name__=="__main__":raise SystemExit(main())
