"""Reference-compatible, read-only station DAQ status probe.

No credentials, host enrollment, control commands, scheduler or HTTP endpoint.
Only four fixed station aliases in the existing explicit dataflow SSH config.
"""
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess

STATIONS=(1,2,3,4)
CONFIG=Path.home()/".ssh/dataflow.conf"
DAQ="/home/rpcuser/gate/system/devices/TRB3/data/daqData/asci"
STALE_SECONDS=3*3600


def status_color(ssh, running, age):
    if ssh=="failed":
        return "red"
    if ssh!="connected" or running is None:
        return "gray"
    if not running:
        return "orange"
    return "green" if age is not None and 0<=age<=STALE_SECONDS else "purple"


def parse_observation(output, rc):
    """Distinguish confirmed remote authentication from probe/transport errors."""
    lines=output.splitlines()
    if not lines or lines[0]!="MINGO_PROBE_V1":
        return dict(ssh="failed" if rc==255 else "unknown",running=None,
                    file_state="unknown",age_seconds=None,filename=None)
    if rc!=0 or len(lines)!=3:
        return dict(ssh="connected",running=None,file_state="probe error",
                    age_seconds=None,filename=None)
    running={"process=0":True,"process=1":False}.get(lines[1])
    state,age,name="probe error",None,None
    if lines[2]=="file=missing":
        state="missing"
    elif lines[2].startswith("file=present "):
        parts=lines[2].split(" ",3)
        if len(parts)==4:
            try:
                now,mtime=int(parts[1]),int(parts[2])
                candidate=parts[3]
                if not re.fullmatch(r"mi0[1-4][A-Za-z0-9._-]*\.dat[A-Za-z0-9._-]*",candidate):
                    raise ValueError("Invalid acquisition filename")
                age=now-mtime
                name=candidate
                state="future timestamp" if age<0 else "recent" if age<=STALE_SECONDS else "stale"
            except ValueError:
                pass
    return dict(ssh="connected",running=running,file_state=state,
                age_seconds=age,filename=name)


def remote_command(station):
    if station not in STATIONS:
        raise ValueError("Invalid station")
    # Same station directory and filename family as GUI_NETWORK_CONTROL.
    # No shell input comes from the browser. Stream only the newest match.
    return (
        "export LC_ALL=C; printf 'MINGO_PROBE_V1\\n'; "
        "pgrep -f '[d]abc_exe' >/dev/null 2>&1; printf 'process=%s\\n' \"$?\"; "
        "if [ ! -d '"+DAQ+"' ] || [ ! -r '"+DAQ+"' ]; then echo file=error; exit 0; fi; "
        "latest=$(find '"+DAQ+"' -maxdepth 1 -type f -name 'mi0"+str(station)+
        "*.dat*' -printf '%T@ %f\\n' | sort -nr | head -n 1); "
        "if [ -z \"$latest\" ]; then echo file=missing; exit 0; fi; "
        "stamp=${latest%% *}; name=${latest#* }; "
        "printf 'file=present %s %s %s\\n' \"$(date +%s)\" \"${stamp%%.*}\" \"$name\""
    )


def probe(station, config=CONFIG, *, run=subprocess.run):
    if station not in STATIONS:
        raise ValueError("Invalid station")
    row=dict(station=station,observed_at=datetime.now(timezone.utc).isoformat(),
             ssh="unknown",running=None,file_state="not checked",age_seconds=None,filename=None)
    if not config.is_file() or config.is_symlink():
        row["reason"]="existing SSH config unavailable"
    else:
        argv=["ssh","-F",str(config),"-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
              "-o","UpdateHostKeys=no","-o","ConnectTimeout=5","-o","ConnectionAttempts=1",
              "-o","ControlMaster=no","-o","ControlPath=none","-o","ClearAllForwardings=yes",
              "-o","ForwardAgent=no","-o","ForwardX11=no","-o","PermitLocalCommand=no",
              "-o","RequestTTY=no",f"mingo0{station}",remote_command(station)]
        try:
            result=run(argv,capture_output=True,text=True,timeout=12,check=False)
            row.update(parse_observation(result.stdout,result.returncode))
            if row["filename"] and not row["filename"].startswith(f"mi0{station}"):
                row.update(file_state="identity mismatch",age_seconds=None,filename=None)
            row["reason"]="observed" if row["ssh"]=="connected" else "SSH or probe unsuccessful"
        except subprocess.TimeoutExpired:
            row["reason"]="probe timed out"
        except OSError:
            row["reason"]="SSH executable unavailable"
    row["color"]=status_color(row["ssh"],row["running"],row["age_seconds"])
    return row
