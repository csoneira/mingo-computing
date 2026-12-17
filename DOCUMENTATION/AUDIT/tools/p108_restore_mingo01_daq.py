"""P108: restore MINGO01 acquisition after noninteractive PATH failure; no stop or HV."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import p106_continuous_plateau_deploy as prior

previous=prior.previous
ROOT=prior.ROOT
RUN=ROOT.parent/"scratch/P108/run_001"
require=prior.require
EXPECTED="54b16ccace5a111b81a0e0c896bcf60830155913322f015cc45e7cbc11cb89cc"

def restore():
    caen=prior.CAEN.read_text()
    function=caen[caen.index("start_daq() {"):caen.index("restore_after_failure() {")]
    # Preserve the CAEN launcher and also close the watchdog lock descriptor.
    assert "9>&- &" in function
    function=function.replace("9>&- &","8>&- 9>&- &")
    prelude=r'''
set -Eeuo pipefail
DRY_RUN=0
DAQ_DIR=/home/rpcuser/trbsoft/userscripts/trb
DAQ_START_SCRIPT="$DAQ_DIR/startRun.sh"
DAQ_START_LOG=/tmp/plateau_P108_daq_start.log
DAQ_START_TIMEOUT_SECONDS=30
log() { printf '%s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*"; }
daq_pids() { pgrep -x dabc_exe 2>/dev/null || true; }
[[ $(id -un) == rpcuser && -r "$DAQ_START_SCRIPT" && -d "$DAQ_DIR" ]]
'''
    body=r'''
# Never stop or restart an already running DAQ.
if [[ -n "$(daq_pids)" ]]; then
    log "DAQ already running: $(daq_pids)"
    exit 0
fi
# The previous launch failed because SSH's noninteractive PATH lacked DABC.
# This shell is the ordinary station login/interactive environment.
exe="$(type -P dabc_exe)" || { echo 'DABC unavailable in station login environment; report actual setup'; exit 2; }
[[ -x "$exe" && -f "$exe" ]]
printf 'Resolved DABC executable: %s\n' "$exe"
if command -v ldd >/dev/null; then
    deps="$(ldd "$exe" 2>&1 || true)"
    if grep -q 'not found' <<<"$deps"; then
        printf '%s\n' "$deps" | grep 'not found'
        exit 2
    fi
fi
[[ -f /tmp/plateau_CLI.lock && ! -L /tmp/plateau_CLI.lock ]]
exec 9>>/tmp/plateau_CLI.lock
flock -n 9 || { echo 'Original scan lock busy; no start'; exit 2; }
[[ ! -L /tmp/daq_restart.lock ]]
exec 8>>/tmp/daq_restart.lock
flock -n 8 || { echo 'DAQ watchdog active; no duplicate start'; exit 2; }
python3 - <<'PY'
import os
from pathlib import Path
lock=Path("/tmp/plateau_CLI.lock").stat()
assert (lock.st_dev,lock.st_ino)==(45826,1153),"Original lock inode changed"
for p in Path("/proc").iterdir():
    if not p.name.isdigit():continue
    try:
        if p.stat().st_uid!=os.getuid():continue
        args=(p/"cmdline").read_bytes().split(b"\0")
        assert not any(Path(os.fsdecode(a)).name in ("plateau_CLI.sh","caen_plateau_CLI.sh","plateau_legacy.sh","plateau_continuous_CLI.sh","startRun.sh","startup_TRB399.sh") for a in args if a),"Concurrent scan or startup process"
    except (FileNotFoundError,ProcessLookupError,PermissionError):continue
PY
if [[ -n "$(daq_pids)" ]]; then
    log 'DAQ appeared concurrently; no duplicate launch'
    exit 0
fi
start_daq || { echo 'DAQ start failed; no retry'; exit 1; }
sleep 3
[[ -n "$(daq_pids)" ]] || { echo 'DAQ exited after launch'; exit 1; }
exec 8>&- 9>&-
flock -n /tmp/plateau_CLI.lock true || { echo 'Scan lock busy after start'; exit 1; }
log "DAQ running: $(daq_pids); original lock available."
'''
    # Login plus interactive shell matches the operator's usual SSH shell.
    # No startup_TRB399 reconfiguration, no signal, no HV invocation.
    command=shlex.join(["/bin/bash","-lic",prelude+function+body])
    result=subprocess.run(previous.SSH+[previous.ALIAS,command],stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=85)
    return result.returncode,result.stdout.decode(errors="replace")

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            before=prior.observe()
            record("Before: "+json.dumps(before,sort_keys=True))
            require(not before["active_scans"],"Active scan; leave untouched")
            require(before["lock_inode"]==[45826,1153],"Original lock inode differs")
            require(previous.ssh("sha256sum",prior.TARGET).decode().split()[0]==EXPECTED,"Continuous script changed")
            status=1
            rc,log=restore()
            record("DAQ restoration exit="+str(rc)+"\n"+log[-6000:])
            require(rc==0,"DAQ restoration failed; no repeated start")
            final=prior.observe()
            record("After: "+json.dumps(final,sort_keys=True))
            require(not final["lock_busy"] and final["lock_inode"]==before["lock_inode"],"Original lock not free")
            record("DAQ running: "+previous.ssh("pgrep","-a","-x","dabc_exe").decode().strip()[:300])
            record("Installed continuous script unchanged; acquisition restored; scan left to user.")
            status=0
        except Exception as exc:
            record("Stop: "+str(exc))
        record("No DAQ stop/signal, scan command, HV command, lock deletion, or unrelated station change.")
    return status
if __name__=="__main__":raise SystemExit(main())
