"""P110: stagger the three qualified recurring producers, preserve all other cron bytes."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import p105_observe_recurring as observation

p=observation.p;m=observation.m;r=observation.r
RUN=p.WORK/"scratch/P110/run_001"
ROOT=p.RUNTIME/"SETUP"
ROUTES={
    "mingo-bounded-native-cycle":("* * * * *",ROOT/"bounded-simulation/run.sh",25),
    "mingo-physical-archive-1":("*/5 * * * *",ROOT/"physical-archive-delivery/retrieve-s1.sh",20),
    "mingo-database-delivery-2":("2,17,32,47 * * * *",ROOT/"database-delivery/deliver-s2.sh",30),
}
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def rewrite(raw):
    candidate=raw
    for marker,(schedule,launcher,delay) in ROUTES.items():
        suffix=(" # "+marker).encode()
        selected=[l for l in raw.splitlines(keepends=True)
                  if p.active(l) and l.rstrip(b"\n").endswith(suffix)]
        require(len(selected)==1,"Expected exactly one active "+marker)
        old=selected[0]
        expected=(schedule+" /bin/bash "+shlex.quote(str(launcher))+" # "+marker+"\n").encode()
        require(old==expected,"Unexpected existing route: "+marker)
        new=(schedule+" /bin/sleep "+str(delay)+" && /bin/bash "+shlex.quote(str(launcher))+" # "+marker+"\n").encode()
        require(candidate.count(old)==1,"Ambiguous route: "+marker)
        candidate=candidate.replace(old,new,1)
    return r.validate(candidate)
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(Path("/bin/sleep").is_file() and os.access("/bin/sleep",os.X_OK),"Missing sleep executable")
            original=p.cron()
            require(original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron desired/applied/live differ")
            require(not (m.CRON/"maintenance-hold").exists() and not (m.CRON/"maintenance-hold").is_symlink(),"Maintenance hold")
            for marker,(_,launcher,delay) in ROUTES.items():
                require(p.ordinary(launcher),"Missing launcher: "+marker)
                subprocess.run(["/bin/bash","-n",str(launcher)],check=True)
            candidate=rewrite(original)
            require(rewrite(original)==candidate,"Nondeterministic candidate")
            (RUN/"crontab.original").write_bytes(original)
            (RUN/"crontab.candidate").write_bytes(candidate)
            old_lines=original.splitlines()
            new_lines=candidate.splitlines()
            require(len(old_lines)==len(new_lines) and sum(a!=b for a,b in zip(old_lines,new_lines))==3,"Unexpected cron diff")
            require(original==p.cron()==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Concurrent cron change")
            status=1
            r.atomic_write(m.CRON/r.DESIRED,candidate)
            result=subprocess.run(["/usr/bin/python3","-B",str(m.CRON/"reconcile_cron.py"),"--state",str(m.CRON)],
                                  capture_output=True,timeout=30)
            record("Reconciler exit="+str(result.returncode))
            require(result.returncode==0 and candidate==p.cron()==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron installation not verified; preserve evidence")
            record("Installed producer offsets "+json.dumps({k:v[2] for k,v in ROUTES.items()},sort_keys=True))
            record("Exactly three schedule lines changed; existing minute cadence, launchers, gates and locks unchanged.")
            for station in ("0","1","2","4"):
                observation.observe_station(station,record)
            record("New scheduled scientific outputs require later observation; no manual job launched.")
            status=0
        except Exception as exc:
            record("Stop: "+type(exc).__name__+": "+str(exc)[:300])
        record("No lock deletion, process signals, product mutation, station SSH, hardware or dashboard changes.")
    return status
if __name__=="__main__":raise SystemExit(main())
