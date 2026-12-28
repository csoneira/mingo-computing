#!/usr/bin/env python3
"""One bounded database acquisition and reconstruction transaction per invocation."""
import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import time

import database_inventory as inv
import hld_export_publish
import yaml

INSTALLED="4663655fe618ccc4a6bfd42ccaab60e7e9ce538c"

def require(ok,message):
    if not ok:raise RuntimeError(message)

def ordinary(path):
    return path.is_file() and not path.is_symlink()

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def write_json(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    g.sync_directory(path.parent)

def tail(path):
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-65536))
        return f.read(65536).decode(errors="replace").splitlines()

def run(label,args,record,*,cwd=None,env=None):
    log=RUN/(label+".log")
    with log.open("xb") as f:
        rc=subprocess.run(args,cwd=REPO if cwd is None else cwd,env=ENV if env is None else env,stdout=f,stderr=subprocess.STDOUT).returncode
    lines=tail(log)
    record(f"{label}: exit={rc}")
    relevant=[v for v in lines if re.search(r"Error|Exception|Traceback|failed|saved|filtered|metadata|export|completed",v,re.I)]
    for v in (relevant[-18:] if relevant else lines[-6:]):
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",v,re.I):
            record(" ".join(v.split())[:450])
    return rc,lines

class BlockedNativeDecode(RuntimeError):
    """Preserved HLD cannot be decoded by the qualified native unpacker."""

def native_decode_block_reason(lines):
    mismatch=[line for line in lines if re.fullmatch(
        r"error: =: nonconformant arguments \(op1 is [0-9]+x1, op2 is [0-9]+x1\)",line.strip())]
    errors=[line.strip() for line in lines if line.strip().startswith("error:")]
    if (len(mismatch)==1 and errors==[mismatch[0].strip(),"error: called from"] and
            any(line.strip()=="unpackTRB3 at line 246 column 28" for line in lines)):
        return "native_trb_index_length_mismatch"
    if (errors==["error: HLD staged unpack failed: No events","error: called from"] and
            any(line.strip()=="unpackerTRB3LunchContinuous at line 94 column 13" for line in lines) and
            any(line.strip()=="unpackingContinuous at line 125 column 36" for line in lines)):
        return "native_no_events"
    return None

def blocked_native_receipt(attempt,station,name,source,digest):
    """Pin the exact source and diagnostic before excluding a blocked decode."""
    log=attempt/f"native-hld-s{station}-{name}.log"
    retained=attempt/"retained"/f"{name}.hld"
    if not retained.is_file():
        retained=attempt/f"{name}.retained.hld"
    reason=native_decode_block_reason(tail(log))
    require(ordinary(source) and ordinary(log) and ordinary(retained) and
            sha(source)==digest and reason is not None,
            "Native decode evidence changed")
    return {"acquisition":name,"status":"blocked_native_decode",
            "reason":reason,
            "source_file":source.name,"source_sha256":digest,
            "retained_hld_sha256":sha(retained),"decoder_log_sha256":sha(log)}

def validate_blocked_native(attempt,receipt,root,station):
    name=attempt.name
    require(receipt.get("acquisition")==name and receipt.get("status")=="blocked_native_decode" and
            receipt.get("reason") in ("native_trb_index_length_mismatch","native_no_events") and
            receipt.get("source_file") in (f"{name}.hld",f"{name}.hld.tar.gz"),
            "Invalid blocked native receipt")
    source=attempt/receipt["source_file"]
    require(blocked_native_receipt(attempt,station,name,source,receipt["source_sha256"])==receipt,
            "Blocked native evidence changed")
    require(not any((root/directory/name).exists() or (root/directory/name).is_symlink()
                    for directory in ("inbox","working","completed","deferred")) and
            not any((root/"metadata"/f"{prefix}_{name}.json").exists()
                    for prefix in ("calibration","selftrigger_calibration")) and
            not any(product.exists() or product.is_symlink()
                    for _,product in g.task_lake_products(root,name,(1,2))),
            "Blocked native acquisition has canonical products")

@contextmanager
def lock(path):
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        require(stat.S_ISREG(os.fstat(fd).st_mode),"Invalid lock")
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)

def ssh(remote,command,output=None):
    config=Path.home()/".ssh/dataflow.conf"
    require(config.is_file() and not config.is_symlink(),"Missing authenticated SSH configuration")
    argv=["ssh","-F",str(config),"-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
          "-o","UpdateHostKeys=no","-o","ConnectTimeout=10","-o","ConnectionAttempts=1",
          "-o","ControlMaster=no","-o","ControlPath=none","-o","ClearAllForwardings=yes",
          "-o","ForwardAgent=no","-o","ForwardX11=no","-o","RequestTTY=no",remote,command]
    result=subprocess.run(argv,stdout=output if output is not None else subprocess.PIPE,
                          stderr=subprocess.PIPE,timeout=180)
    if result.returncode:
        text=result.stderr.decode(errors="replace").lower()
        reason=next((v for v in ("connection refused","permission denied","connection timed out",
                     "host key verification failed","no route to host","could not resolve hostname") if v in text),
                    "backup command/transport failure")
        raise RuntimeError(f"Backup SSH {reason} (exit={result.returncode})")
    return result.stdout

def quote(value):return shlex.quote(str(value))

def fingerprint(remote,path):
    target=quote(path)
    command="test -f "+target+" && test ! -L "+target+" && stat -c '%d:%i:%s:%Y:%Z' -- "+target+" && sha256sum -- "+target
    lines=ssh(remote,command).decode().splitlines()
    require(len(lines)==2 and re.fullmatch(r"\d+:\d+:\d+:\d+:\d+",lines[0]),"Invalid backup stat")
    digest=lines[1].split()[0]
    require(re.fullmatch(r"[a-f0-9]{64}",digest),"Invalid backup SHA256")
    return lines[0],digest

def copy_remote(remote,path,dest,settings):
    before=fingerprint(remote,path)
    fields=list(map(int,before[0].split(":")))
    require(0<fields[2]<=settings["max_source_bytes"],"Backup file outside byte cap")
    require(time.time()-fields[3]>=settings["minimum_backup_age_hours"]*3600,"Backup file too recent")
    with dest.open("xb") as out:
        ssh(remote,"cat -- "+quote(path),out)
        out.flush();os.fsync(out.fileno())
    require(dest.stat().st_size==fields[2] and sha(dest)==before[1] and fingerprint(remote,path)==before,
            "Backup transfer identity changed")
    g.sync_directory(dest.parent)
    return before[1]

def unpack_archive(source,dest,maximum):
    expanded=0
    with gzip.open(source,"rb") as stream:
        while chunk:=stream.read(1024*1024):
            expanded+=len(chunk)
            require(expanded<=maximum+1024*1024,"Compressed HLD expansion exceeds cap")
    with tarfile.open(source,"r:gz") as tar:
        member=None
        for item in tar:
            path=PurePosixPath(item.name)
            require(not path.is_absolute() and ".." not in path.parts,"Unsafe archive path")
            if item.isdir():continue
            require(member is None and item.isfile() and path.name==dest.name
                    and 0<item.size<=maximum,"Require one exact regular HLD member")
            member=item
            stream=tar.extractfile(item)
            require(stream is not None,"Unreadable HLD member")
            with stream,dest.open("xb") as out:
                shutil.copyfileobj(stream,out,1024*1024);out.flush();os.fsync(out.fileno())
        require(member is not None and dest.stat().st_size==member.size,"HLD extraction incomplete")
    g.sync_directory(dest.parent)

def decode(station,name,source,attempt,settings,record):
    if source.suffix==".dat":
        return source,{"mode":"database_DAT"}
    workspace=attempt/"workspace";workspace.mkdir()
    inputs=workspace/"input";inputs.mkdir()
    lookup=workspace/"lookUpTables";lookup.mkdir()
    retained=attempt/(name+".retained.hld")
    if source.suffix==".hld":
        shutil.copyfile(source,retained)
    else:
        # Archive member identity must be the actual HLD basename.
        original_dir=attempt/"retained";original_dir.mkdir()
        retained=original_dir/(name+".hld")
        unpack_archive(source,retained,settings["max_expanded_hld_bytes"])
    require(0<retained.stat().st_size<=settings["max_expanded_hld_bytes"],"Invalid HLD size")
    g.sync_file(retained)
    hld=inputs/(name+".hld")
    shutil.copyfile(retained,hld)
    require(sha(hld)==sha(retained),"Private HLD copy mismatch")
    g.sync_file(hld)
    origin=LOOKUP
    exact=f"mingo0{station}export2asic.m"
    exporter=exact if ordinary(origin/exact) else "mingo01export2asic.m"
    require(exporter==exact or settings["export_policy"]=="legacy-common-if-missing",
            "Missing exact station exporter")
    hashes={}
    for filename in ("lookUpTables_RPC.m","timeCalibrationParametersC001.mat",exporter):
        path=origin/filename
        require(ordinary(path) and path.stat().st_size>0,"Missing real unpacker calibration/lookup: "+filename)
        shutil.copyfile(path,lookup/filename)
        hashes[filename]=sha(path)
        require(sha(lookup/filename)==hashes[filename],"Lookup copy differs")
    # The private runtime contains only the qualified, pinned decoder source.
    software=SOFTWARE
    env=dict(ENV,RPCSYSTEM=f"mingo0{station}",RPCRUNMODE="oneRun",
             MINGO_HLD_STAGED_EXPORT="1",MINGO_HLD_SELECTED=hld.name,
             MINGO_HLD_SOURCE_MAT=name+".mat",MINGO_HLD_WORKSPACE=str(workspace),
             MINGO_HLD_EXPORT_POLICY=settings["export_policy"] if exporter!=exact else "")
    provenance={"mode":"native_HLD","hld_sha256":sha(retained),"lookup_sha256":hashes,
                "exporter":exporter,"legacy_common_export":exporter!=exact}
    record(f"MINGO0{station}: HLD decode using {exporter}; legacy common serialization={exporter!=exact}")
    rc,lines=run("native-hld-s"+station+"-"+name,["octave","--quiet","--no-gui","unpackingContinuous.m"],record,cwd=software,env=env)
    reason=native_decode_block_reason(lines) if rc else None
    if reason:
        raise BlockedNativeDecode(reason)
    require(rc==0,"Actual native HLD decoder failed")
    var=workspace/"system/devices/TRB3"/f"mingo0{station}"/"data/daqData"
    mat=hld_export_publish.verify_retained_mat(var,name)
    provenance["mat_sha256"]=sha(mat)
    record("Verified exact retained MAT "+mat.name+"; SHA256="+provenance["mat_sha256"])
    output=var/"asci"
    stage=output/f".{name}.dat.hld-stage";dat=output/(name+".dat")
    hld_export_publish.publish(stage,dat,hld.name,name+".mat")
    require(sha(retained)==provenance["hld_sha256"],"Retained original HLD changed")
    return dat,provenance


def verify(root,station,name):
    g.validate_completed_lake(root,station)
    archive=root/"completed"/name
    populations=g.available_populations(archive,name)
    links=list(g.task_lake_products(root,name,populations))
    require(len(links)==3+5*len(populations),"Unexpected scientific product count")
    for relative,target in links:
        require(ordinary(archive/relative) and ordinary(target) and target.samefile(archive/relative),
                "Archive/lake product mismatch")
    for population in populations:
        prefix="selftrigger_" if population==2 else ""
        require(ordinary(root/"metadata"/f"{prefix}calibration_{name}.json"),"Missing calibration metadata")
    for population,task in [(1,0),*( (pop,task) for pop in populations for task in range(1,5))]:
        prefix="selftrigger_" if population==2 else ""
        with (root/"metadata"/f"{prefix}task_{task}.csv").open(newline="") as f:
            rows=[row for row in csv.DictReader(f) if row.get("acquisition")==name]
        require(bool(rows) and float(rows[-1]["completion_fraction"])==1,f"Task {task} completion not recorded")
    require(not any((root/"working").iterdir()) and not any((root/"inbox").iterdir()),"Incomplete station transaction")

def support_reason(lines,returncode=None):
    reasons=set()
    # The guide uses check=True for Task 2. A Task 2 exit 77 therefore
    # reaches this caller as guide exit 1 plus the exact nested exit marker.
    nested_reference_exit=(returncode==1 and any(
        "script_2_clean_to_cal.py" in line and
        "returned non-zero exit status 77." in line for line in lines))
    for line in lines:
        if re.fullmatch(r"ValueError: Tsum calibration has (?:[2-9]|[1-9][0-9]+) disconnected strip groups",line.strip()):
            reasons.add("disconnected_timing_graph")
        if (returncode==76 and re.match(
                r"^Insufficient timing support: Tsum calibration (?:has [0-9]+ disconnected strip groups|has no complete measured itinerary); ",
                line.strip())):
            reasons.add("disconnected_timing_graph")
        if ((returncode==77 or nested_reference_exit) and re.fullmatch(
                r"Insufficient calibration reference: No compatible original Task 2 calibration within (?:[0-9]+(?:\.[0-9]+)?) hours for mi0[0-4][0-9]{11}",
                line.strip())):
            reasons.add("missing_calibration_reference")
        if line.strip()=="ValueError: Empty coincidence acquisition has no reconstructible calibration population":
            reasons.add("empty_coincidence")
        if line.strip()=="ValueError: Empty main Task 2 calibration support; no fallback authorized":
            reasons.add("empty_calibration_support")
        if re.fullmatch(
                r"RuntimeError: No successful three-strip crosstalk centers or configured historical median for \([1-4], [1-4], '[FB]'\); cannot calibrate the charge pedestal coherently\.",
                line.strip()):
            reasons.add("insufficient_pedestal_support")
    return next(iter(reasons)) if len(reasons)==1 else None

def defer(root,station,name,digest,reason):
    work=root/"working"/name
    with g.station_lock(root) as acquired:
        require(acquired and set((root/"working").iterdir())=={work},"Unexpected interrupted work")
        require(sha(work/(name+".dat"))==digest,"Failed DAT differs")
        populations=tuple((prefix,directory,filename,report) for prefix,directory,filename,report in (
            ("","task1",f"cleaned_{name}.parquet","task_1.csv"),
            ("selftrigger_","selftrigger_task1",f"selftrigger_cleaned_{name}.parquet","selftrigger_task_1.csv"))
            if ordinary(work/directory/filename))
        require(populations,"Missing Task1 evidence")
        require(not any((work/f"{prefix}task{n}").exists() for n in (2,3,4)
                        for prefix in ("","selftrigger_")) and
                not any((root/"metadata"/f"{prefix}calibration_{name}.json").exists()
                        for prefix in ("","selftrigger_")),"Partial scientific outputs; review")
        def latest_fraction(report):
            with (root/"metadata"/report).open(newline="") as f:
                rows=[row for row in csv.DictReader(f) if row.get("acquisition")==name]
            require(bool(rows),"Missing Task status")
            return float(rows[-1]["completion_fraction"])
        require(latest_fraction("task_0.csv")==1,"Unexpected Task 0 status")
        for _,_,_,report in populations:
            require(latest_fraction(report)==1,"Unexpected Task 1 status")
        incomplete=[]
        for prefix,_,_,_ in populations:
            report=root/"metadata"/f"{prefix}task_2.csv"
            if report.exists():
                with report.open(newline="") as f:
                    rows=[row for row in csv.DictReader(f) if row.get("acquisition")==name]
                if rows:
                    incomplete.append(float(rows[-1]["completion_fraction"]))
        require(bool(incomplete) and all(0<=fraction<1 for fraction in incomplete),
                "Unexpected Task 2 status")
        for _,product in g.task_lake_products(root,name,(1,2)):
            require(not product.exists() and not product.is_symlink(),"Unexpected published products")
        deferred=root/"deferred";deferred.mkdir(exist_ok=True)
        require(deferred.is_dir() and not deferred.is_symlink() and not (deferred/name).exists(),
                "Invalid deferral")
        write_json(work/"deferral.json",{"reason":reason,"source":"database","acquisition":name,"dat_sha256":digest})
        g.sync_directory(root)
        guard=root/"working"/".deferring";guard.mkdir();g.sync_directory(guard.parent)
        work.rename(deferred/name)
        g.sync_directory(deferred);g.sync_directory(guard.parent)
        guard.rmdir();g.sync_directory(guard.parent)
        g.validate_completed_lake(root,station)

def process(station,root,config,step1,reserve,name,dat,attempt,record,
            selftrigger_calibration=None,reference_max_age_hours=None):
    digest=sha(dat)
    private=attempt/"sealed";private.mkdir()
    copy=private/dat.name
    shutil.copyfile(dat,copy)
    require(sha(copy)==digest,"Private DAT copy mismatch")
    target=ingest_step1.deliver_sealed_dat(copy,root,station,reserve,run_config=config)
    require(sha(target)==digest,"Delivered DAT differs")
    write_json(attempt/"delivery.json",{"acquisition":name,"station":station,"dat_sha256":digest})
    command=["/bin/bash",str(GUIDE),"--station",station,"--root",str(root),
        "--run-config",str(config),"--step1-config",str(step1),"--minimum-free-bytes",str(reserve),"--max-files","1"]
    if selftrigger_calibration is not None:
        command.extend(["--selftrigger-calibration-file",str(selftrigger_calibration)])
    if reference_max_age_hours is not None:
        command.extend(["--reference-max-age-hours",str(reference_max_age_hours)])
    rc,lines=run("reconstruct",command,record)
    if rc:
        reason=support_reason(lines,rc)
        require(reason is not None and (rc in (76,77) or
                any("script_2_clean_to_cal.py" in line for line in lines)),
                "Unrecognized reconstruction failure; preserve work")
        defer(root,station,name,digest,reason)
        return "deferred",reason
    verify(root,station,name)
    require(sha(root/"completed"/name/(name+".dat"))==digest,"Completed DAT differs")
    return "completed",None

def validate_runtime(runtime):
    manifest=runtime/"manifest.json"
    require(ordinary(manifest),"Missing runtime manifest")
    data=json.loads(manifest.read_text())
    require(re.fullmatch(r"[a-f0-9]{40}",data["revision"]) is not None,"Invalid pinned runtime revision")
    for rel,digest in data["files"].items():
        path=runtime/rel
        require(path.resolve()==path and path.is_relative_to(runtime) and ordinary(path) and sha(path)==digest,
                "Pinned runtime source changed")
    actual={str(x.relative_to(runtime)) for x in SOFTWARE.rglob("*") if x.is_file() or x.is_symlink()}
    expected={x for x in data["files"] if x.startswith(str(SOFTWARE.relative_to(runtime))+"/")}
    require(actual==expected,"Unexpected decoder software content")
    for name in ("database_delivery.py","database_inventory.py","hld_export_publish.py"):
        require(name in data["files"],"Runtime module missing")
    return data["revision"]

def cycle(args):
    global REPO,ENV,SOFTWARE,LOOKUP,GUIDE,RUN,g,ingest_step1
    REPO=args.repo_root
    runtime=Path(__file__).resolve().parent
    require(REPO.resolve()==REPO and runtime.resolve()==runtime and runtime.is_relative_to(REPO),"Invalid runtime")
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()==INSTALLED,
            "Installed principal changed; requalification required")
    require(not subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=REPO),
            "Tracked principal changes")
    sys.path.insert(0,str(REPO))
    import pandas as pd
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as g,ingest_step1
    cfg=yaml.safe_load(args.operations.read_text())
    require(cfg["activation_enabled"] is True,"Database delivery disabled")
    station=args.station
    route=cfg["stations"][station]
    require(route["enabled"] is True,"Station database route disabled")
    root=Path(route["root"]);config=Path(route["run_config"]);step1=Path(route["step1_config"])
    selftrigger_calibration=(Path(route["selftrigger_calibration_file"])
                             if "selftrigger_calibration_file" in route else None)
    reference_max_age_hours=route.get("reference_max_age_hours")
    if reference_max_age_hours is not None:
        require(type(reference_max_age_hours) in (int,float) and
                math.isfinite(reference_max_age_hours) and 0<reference_max_age_hours<=168,
                "Invalid bounded calibration reference age")
    state=Path(cfg["state_root"])/f"MINGO0{station}"
    reserve=cfg["minimum_free_bytes"]
    SOFTWARE=Path(cfg["decoder_software"]);LOOKUP=Path(cfg["lookup_dir"]);GUIDE=Path(cfg["guide"])
    for path in (root,config,step1,state,SOFTWARE,LOOKUP,GUIDE,*(() if selftrigger_calibration is None else (selftrigger_calibration,))):
        require(path.is_absolute() and path.resolve()==path,"Invalid configured path")
    require(SOFTWARE.is_relative_to(runtime) and ordinary(config) and ordinary(step1) and ordinary(GUIDE),
            "Missing exact route/configuration")
    if selftrigger_calibration is not None:
        require(ordinary(selftrigger_calibration),"Missing selftrigger calibration")
    require(not state.is_relative_to(root) and not root.is_relative_to(state),"State overlaps canonical root")
    require(type(reserve) is int and reserve>=5*1024**3,"Invalid storage reserve")
    revision=validate_runtime(runtime)
    ENV=dict(os.environ,DATAFLOW_ROOT=str(REPO),PYTHON_BIN=sys.executable,PYTHONPATH=str(REPO),
             PYTHONDONTWRITEBYTECODE="1",MPLBACKEND="Agg")
    settings=inv.load_settings(Path(cfg["inventory_config"]))
    require(int(station) in settings["stations"] and settings["allow_legacy_replay"] is True,"Database replay policy disabled")
    remote,base=inv.backup_route(Path(cfg["backup_config"]))
    reconcile=REPO/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/cron-reconcile"
    if (reconcile/"maintenance-hold").exists():
        print("DEFERRED maintenance hold",flush=True);return
    state.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(state.resolve()==state and state.is_dir(),"Invalid delivery state")
    locks=REPO/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/LOCKS/cron"
    with lock(locks/f"guide_raw_to_corrected_s{station}.lock"),lock(state/"database-cycle.lock"):
        active=[l for l in subprocess.check_output(["crontab","-l"]).splitlines() if l.strip() and not l.lstrip().startswith(b"#")]
        require(not any(b"/legacy/COIN_TRIGGER/" in l or b"guide_raw_to_corrected.sh" in l for l in active),
                "Legacy reconstruction route")
        g.prepare_root(root,station)
        g.validate_completed_lake(root,station)
        require(not any((root/"working").iterdir()),"Interrupted station processing; review")
        if any((root/"inbox").iterdir()):
            print("DEFERRED canonical inbox occupied",flush=True);return
        blocked=set()
        for previous in state.iterdir():
            if previous.name=="database-cycle.lock":continue
            require(previous.is_dir() and not previous.is_symlink(),"Unexpected state entry")
            result=previous/"result.json"
            require(ordinary(result),"Unresolved previous database attempt; preserve evidence")
            receipt=json.loads(result.read_text())
            if receipt.get("status")=="blocked_native_decode":
                validate_blocked_native(previous,receipt,root,station)
                blocked.add(g.acquisition_timestamp(previous.name,station))
            else:
                require(receipt["acquisition"]==previous.name and receipt["status"] in ("completed","deferred") and
                        (root/receipt["status"]/previous.name).is_dir(),"Database terminal disposition mismatch")
        path=Path(settings["snapshot_root"])/f"MINGO0{station}.json"
        snapshot=inv.read_snapshot(path,station,remote,base/f"MINGO0{station}")
        age=time.time()-snapshot["observed_at_unix"]
        require(0<=age<=(settings["refresh_interval_hours"]+2)*3600,"Complete snapshot stale; refresh before selection")
        excluded=set(blocked)
        for directory in ("inbox","working","completed","deferred"):
            path=root/directory
            if path.is_dir():
                for entry in path.iterdir():
                    try:excluded.add(g.acquisition_timestamp(entry.name.removesuffix(".dat"),station))
                    except ValueError:pass
        table=pd.read_csv(config,skiprows=1)
        selected=inv.select(snapshot,settings,station,g.acquisition_timestamp,
            lambda name:g.compatible_run_group(table,[name],station),excluded,limit=1)
        if not selected:
            print("NO_ELIGIBLE_ACQUISITION",flush=True);return
        item=selected[0];name=item["acquisition"]
        path=PurePosixPath(item["path"])
        require(not path.is_absolute() and ".." not in path.parts,"Invalid snapshot path")
        g.require_free_space(state,reserve,4*settings["max_expanded_hld_bytes"])
        attempt=state/name
        attempt.mkdir(mode=0o700)
        RUN=attempt
        record=lambda s:print(s,flush=True)
        write_json(attempt/"intent.json",{"station":station,"acquisition":name,"backup_path":str(path),
                   "snapshot_observed_at":snapshot["observed_at_utc"],"runtime_revision":revision})
        config_sha=sha(config);step1_sha=sha(step1)
        source=attempt/path.name
        digest=copy_remote(remote,base/f"MINGO0{station}"/path,source,settings)
        try:
            dat,provenance=decode(station,name,source,attempt,settings,record)
        except BlockedNativeDecode:
            require(sha(config)==config_sha and sha(step1)==step1_sha,
                    "Configuration changed during blocked decode")
            blocked_receipt=blocked_native_receipt(attempt,station,name,source,digest)
            write_json(attempt/"result.json",blocked_receipt)
            record("ERROR BLOCKED_NATIVE_DECODE "+name)
            return
        require(sha(source)==digest and sha(config)==config_sha and sha(step1)==step1_sha,"Source/config changed")
        receipt=dict(provenance,backup_path=str(path),backup_sha256=digest,run_config_sha256=config_sha,
            step1_config_sha256=step1_sha,station=station,acquisition=name,dat_sha256=sha(dat),
            runtime_revision=revision,snapshot_observed_at=snapshot["observed_at_utc"],
            source_closure="stable historical backup bytes; remote original writer closure not independently attested")
        write_json(attempt/"provenance.json",receipt)
        status,reason=process(station,root,config,step1,reserve,name,dat,attempt,record,
                              selftrigger_calibration,reference_max_age_hours)
        require(sha(config)==config_sha and sha(step1)==step1_sha,"Configuration changed during reconstruction")
        write_json(attempt/"result.json",{"acquisition":name,"status":status,"reason":reason,"dat_sha256":receipt["dat_sha256"]})
        record(status.upper()+" "+name)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--operations",type=Path,required=True)
    parser.add_argument("--station",choices=("2","4"),required=True)
    args=parser.parse_args()
    os.umask(0o077)
    try:cycle(args)
    except BlockingIOError:print("DEFERRED lock busy",flush=True)
    except Exception as exc:
        print("ERROR "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__),file=sys.stderr,flush=True)
        return 1
    return 0
if __name__=="__main__":raise SystemExit(main())
