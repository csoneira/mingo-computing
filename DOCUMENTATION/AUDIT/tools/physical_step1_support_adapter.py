#!/usr/bin/env python3
"""Station1 adapter: preserve only explicitly recognized Task2 support failures.

Runs the installed guide and scientific scripts unchanged. Caller must hold
the canonical station cron flock; the guide station lock is acquired here.
Unknown failures remain blocking, never falsely reported as completed.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

INSTALLED="4663655fe618ccc4a6bfd42ccaab60e7e9ce538c"

def require(condition,message):
    if not condition:raise RuntimeError(message)

def support_failure(lines,returncode=None):
    reasons=set()
    for line in lines:
        if re.fullmatch(r"ValueError: Tsum calibration has [2-9][0-9]* disconnected strip groups|ValueError: Tsum calibration has 1[0-9]+ disconnected strip groups",line.strip()):
            reasons.add("disconnected_timing_graph")
        if line.strip()=="ValueError: Empty coincidence acquisition has no reconstructible calibration population":
            reasons.add("empty_coincidence")
        if (returncode==77 and re.fullmatch(
                r"Insufficient calibration reference: No compatible original Task 2 calibration within (?:[0-9]+(?:\.[0-9]+)?) hours for mi01[0-9]{11}",
                line.strip())):
            reasons.add("missing_calibration_reference")
    if returncode==76 and any(re.match(r"^Insufficient timing support: Tsum calibration (?:has [0-9]+ disconnected strip groups|has no complete measured itinerary); ", line.strip()) for line in lines):
        reasons.add("disconnected_timing_graph")
    return next(iter(reasons)) if len(reasons)==1 else None

def prior_failure(text,name):
    """Match only a failed run containing the exact Task2 command/acquisition."""
    blocks=re.split(r"(?m)^[^\n]* \[CRON_RUN\] command=",text)
    for block in reversed(blocks):
        if name not in block or "script_2_clean_to_cal.py" not in block:continue
        if "[CRON_RUN] status=failed" not in block:continue
        output=[line.split("[CRON_OUTPUT] ",1)[1] for line in block.splitlines() if "[CRON_OUTPUT] " in line]
        reason=support_failure(output)
        if reason:return reason
    return None

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def latest_status(root,task,name):
    path=root/"metadata"/f"task_{task}.csv"
    require(path.is_file() and not path.is_symlink(),"Missing task status")
    with path.open(newline="") as f:
        rows=[row for row in csv.DictReader(f) if row.get("acquisition")==name]
    require(bool(rows),"Missing acquisition task status")
    return float(rows[-1]["completion_fraction"])

def disposition(g,root,state,name,reason):
    """Archive intact, with durable interruption guard, only before Task2 publication."""
    require(reason in ("disconnected_timing_graph","empty_coincidence","missing_calibration_reference"),"Unsupported failure")
    g.acquisition_timestamp(name,"1")
    work=root/"working"/name
    require(set((root/"working").iterdir())=={work} and work.is_dir() and not work.is_symlink(),"Unexpected working state")
    require(not any((root/"inbox").iterdir()),"Unexpected additional queued work")
    attempt=state/(name+".dat.tar.gz")
    receipt=attempt/"receipt.json"
    require(receipt.is_file() and not receipt.is_symlink(),"Missing delivery receipt")
    value=json.loads(receipt.read_text())
    require(value["acquisition"]==name and sha(work/(name+".dat"))==value["dat_sha256"],
            "Interrupted DAT differs from delivery receipt")
    require(sha(attempt/attempt.name)==value["archive_sha256"],"Compressed archive changed")
    require(latest_status(root,0,name)==1 and latest_status(root,1,name)==1 and latest_status(root,2,name)==-1,
            "Expected Task0/1 complete and Task2 failed")
    g.require_regular_file(work/"task1"/f"cleaned_{name}.parquet")
    for task in (2,3,4):
        path=work/f"task{task}"
        require(not path.exists() and not path.is_symlink(),"Unexpected partial scientific output")
    calibration=root/"metadata"/f"calibration_{name}.json"
    require(not calibration.exists() and not calibration.is_symlink(),"Unexpected calibration record")
    require(not (root/"completed"/name).exists(),"Already completed")
    for _,target in g.task_lake_products(root,name):
        require(not target.exists() and not target.is_symlink(),"Unexpected published scientific product")
    directory=root/"deferred"
    if not directory.exists():
        directory.mkdir(mode=0o700)
        g.sync_directory(root)
    require(directory.is_dir() and not directory.is_symlink() and directory.stat().st_dev==work.stat().st_dev,
            "Invalid deferral archive")
    target=directory/name
    require(not target.exists() and not target.is_symlink(),"Existing deferred identity")
    for current,dirs,files in os.walk(work,topdown=False,followlinks=False):
        current=Path(current)
        for child in dirs:
            require((current/child).is_dir() and not (current/child).is_symlink(),"Invalid private directory")
        for child in files:g.sync_file(current/child)
        g.sync_directory(current)
    report=work/"deferral.json"
    with report.open("x",encoding="utf-8") as f:
        json.dump({"version":1,"station":"1","acquisition":name,"reason":reason,
                   "task":2,"utc":datetime.now(timezone.utc).isoformat(),"dat_sha256":value["dat_sha256"]},f)
        f.write("\n");f.flush();os.fsync(f.fileno())
    g.sync_directory(work)
    g.sync_file(root/"metadata"/"task_2.csv")
    guard=root/"working"/".deferring"
    guard.mkdir()
    g.sync_directory(guard);g.sync_directory(guard.parent)
    work.rename(target)
    g.sync_directory(directory);g.sync_directory(guard.parent)
    guard.rmdir();g.sync_directory(guard.parent)
    g.validate_completed_lake(root,"1")
    print(f"DEFERRED {name}: {reason}; no calibrated products published",flush=True)

def setup(repo,profile):
    require(repo.resolve()==repo,"Noncanonical repository")
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()==INSTALLED,
            "Installed principal changed")
    require(not subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=repo),"Tracked changes")
    sys.path.insert(0,str(repo))
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as g
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations import station_arguments
    args=station_arguments(profile,"1")
    require(args is not None,"Station1 profile disabled")
    options=dict(zip(args[::2],args[1::2]))
    root=g.prepare_root(Path(options["--root"]),"1")
    settings=Path(options["--step1-config"])
    require(g.load_step1_settings(settings)[0]==1 and int(options.get("--max-files","1"))==1,"Expected single acquisition processing")
    reference=float(options["--reference-max-age-hours"]) if "--reference-max-age-hours" in options else None
    require(reference is None or 0<reference<=168,"Invalid station1 reference age")
    return g,root,Path(options["--run-config"]),settings,int(options["--minimum-free-bytes"]),reference

def cycle(repo,profile,state):
    g,root,config,settings,reserve,reference=setup(repo,profile)
    if (repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/cron-reconcile/maintenance-hold").exists():
        print("DEFERRED maintenance hold",flush=True);return
    reason=None
    with g.station_lock(root) as acquired:
        if not acquired:print("DEFERRED station lock busy",flush=True);return
        def execute(argv):
            nonlocal reason
            # Retain exact failed task output privately without an unbounded RAM buffer.
            with tempfile.NamedTemporaryFile(prefix="task-",suffix=".log",dir=state,delete=False) as out:
                log=Path(out.name)
                result=subprocess.run(argv,stdout=out,stderr=subprocess.STDOUT)
            with log.open("rb") as out:
                out.seek(max(0,log.stat().st_size-262144))
                lines=out.read(262144).decode(errors="replace").splitlines()
            for line in lines[-35:]:print(line,flush=True)
            if result.returncode:
                if Path(argv[1]).name=="script_2_clean_to_cal.py":
                    reason=support_failure(lines,result.returncode)
                raise subprocess.CalledProcessError(result.returncode,argv)
            log.unlink()
        try:
            for path in g.process_ready(root,"1",config,None,1,step1_config=settings,
                                         execute=execute,minimum_free_bytes=reserve,
                                         reference_max_age_hours=reference):
                print("COMPLETED "+str(path),flush=True)
        except subprocess.CalledProcessError:
            if reason is None:raise
            pending=list((root/"working").iterdir())
            require(len(pending)==1,"Ambiguous failed work")
            disposition(g,root,state,pending[0].name,reason)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--state",type=Path,required=True)
    a=parser.parse_args()
    os.umask(0o077)
    cycle(a.repo_root,a.profile,a.state)
    return 0
if __name__=="__main__":raise SystemExit(main())
