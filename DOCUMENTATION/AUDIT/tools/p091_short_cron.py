"""P091: install short launchers for exactly the P090-qualified commands."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time
import p090_downstream_activation as q
p=q.p
require=p.require
RUN=p.WORK/"scratch/P091/run_001"
PREV=p.WORK/"scratch/P090/run_001"
LAUNCH=Path("/home/mingo/.local/share/mingo-station0-cron")

def install_cron(raw, label, record):
    result=subprocess.run(["crontab","-"],input=raw,capture_output=True,env=p.ENV,timeout=30)
    (RUN/(label+".stdout")).write_bytes(result.stdout)
    (RUN/(label+".stderr")).write_bytes(result.stderr)
    record(f"{label}: exit={result.returncode}")
    # Do not publish arbitrary contents of the existing private crontab.
    for line in result.stderr.decode(errors="replace").splitlines()[:10]:
        if re.search(r"too long|bad minute|bad hour|bad command|invalid|syntax|error|permission denied|not allowed|cannot|failed",line,re.I) and not re.search(r"password|secret|credential|token|authorization|https?://|@",line,re.I) and len(line)<250:
            record("crontab diagnostic: "+line)
    require(result.returncode==0,label+" failed; exact stderr retained privately")

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    original=None
    candidate=None
    installed=False
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):
            print(s,file=out,flush=True)
            print(s,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal revision changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked principal changes")
            original=p.cron()
            require(original==(PREV/"crontab.original").read_bytes(),"Cron changed since P090")
            require(not any(p.active(l) and p.contains(l,p.SCI) for l in original.splitlines()),"Scientific job already scheduled")
            p.no_workers()
            require(p.ordinary(p.OWNER) and p.ordinary(p.PROFILE),"Missing qualified canonical route")
            owner=json.loads(p.OWNER.read_text())
            require(owner.get("mode")=="canonical-step1" and owner.get("profile")==str(p.PROFILE)
                    and owner.get("root")==str(p.S0) and owner.get("source_dir")==str(p.FILES)
                    and owner.get("registry")==str(p.REG) and owner.get("repository_root")==str(p.PROD)
                    and isinstance(owner.get("baseline_files"),dict),"Canonical owner changed")
            require(p.ordinary(p.DELIVERY/(q.ACQ+".receipt.json")),"P089 receipt missing")
            require(not any((p.S0/"working").iterdir()) and not any((p.S0/"inbox").iterdir())
                    and not list(p.DELIVERY.glob("*.intent.json"))
                    and not (p.SIM/".step-final-publication.json").exists(),"Unresolved work")
            require(p.dat_names()<=set(owner["baseline_files"]),"Unexpected new producer files")
            record(p.verify_products(q.ACQ))
            for path in (q.WRAPPER,q.GATE,q.ING,q.GUIDE,p.PY):
                require(path.is_file(),"Qualified executable missing")
            # Verify P090 evidence and reconstruct its exact rejected candidate.
            prefix=original+(b"" if original.endswith(b"\n") else b"\n")
            old_lines=[]
            commands=q.commands()
            for label,cmd in commands:
                old_lines.append("* * * * * "+shlex.join(cmd)+" # mingo-station0-"+label+"\n")
            require((PREV/"crontab.candidate").read_bytes()==prefix+"".join(old_lines).encode(),
                    "P090 candidate differs from qualified commands")
            record("P090 appended command line lengths: "+json.dumps([len(l.encode().rstrip(b"\n")) for l in old_lines]))
            for path in (q.STATUS/"STAGE_0/SIMULATION/ingest_simulated_station_data.csv",
                         q.STATUS/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_0.csv"):
                with path.open(newline="") as f: rows=list(csv.DictReader(f))
                require(len(rows)==1 and rows[0]["status"]=="ok" and rows[0]["exit_code"]=="0"
                        and rows[0]["finished_at_utc"].startswith("2026-12-16T17:19:"),
                        "P090 successful manual status changed")
            require(LAUNCH.parent.resolve(strict=True)==LAUNCH.parent and LAUNCH.parent.is_dir(),
                    "Invalid private launcher parent")
            require(not LAUNCH.exists() and not LAUNCH.is_symlink(),"Launcher directory already exists; preserve")
            LAUNCH.mkdir(mode=0o700)
            new_lines=[]
            for label,cmd in commands:
                target=LAUNCH/(label+".sh")
                payload=("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode()
                fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o700)
                with os.fdopen(fd,"wb") as f:
                    f.write(payload)
                    f.flush()
                    os.fsync(f.fileno())
                subprocess.run(["/bin/bash","-n",str(target)],check=True)
                require(target.read_bytes()==payload and target.stat().st_uid==os.getuid(),"Launcher verification failed")
                record(label+" exact command SHA256="+hashlib.sha256(shlex.join(cmd).encode()).hexdigest())
                new_lines.append("* * * * * /bin/bash "+shlex.quote(str(target))+" # mingo-station0-"+label+"\n")
            fd=os.open(LAUNCH,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try: os.fsync(fd)
            finally: os.close(fd)
            candidate=prefix+"".join(new_lines).encode()
            require(all(len(l.encode())<200 and "%" not in l for l in new_lines),"Short cron line invariant")
            (RUN/"crontab.original").write_bytes(original)
            (RUN/"crontab.candidate").write_bytes(candidate)
            record("P091 appended command line lengths: "+json.dumps([len(l.encode().rstrip(b"\n")) for l in new_lines]))
            require(p.cron()==original,"Cron changed before installation")
            install_cron(candidate,"install-short-cron",record)
            require(p.cron()==candidate,"Installed schedule verification failed")
            installed=True
            status=0
            record("Two exact short-launcher jobs installed; all prior cron bytes preserved")
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if candidate is not None and not installed:
                try:
                    current=p.cron()
                    if current==candidate:
                        install_cron(original,"restore-original",record)
                    require(p.cron()==original,"Cron externally changed; not overwritten")
                    record("Original schedule verified")
                except Exception:
                    status=1
                    record("Cron rollback unresolved; private evidence retained")
        try:
            age,products,tasks=q.snapshot(record)
            require(0<=age<=180 and len(products)==7 and tasks==list(range(5)),"Dashboard evidence incomplete")
            record("P089 acquisition visible in fresh dashboard")
        except Exception as exc:
            record("Dashboard verification: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            if status==0: status=1
        record(f"Downstream cron installed={installed}; generator held; elapsed={time.monotonic()-started:.3f}s")
        record("No scientific command rerun, no source deployment, no legacy baseline adoption.")
    return status

if __name__=="__main__":
    raise SystemExit(main())
