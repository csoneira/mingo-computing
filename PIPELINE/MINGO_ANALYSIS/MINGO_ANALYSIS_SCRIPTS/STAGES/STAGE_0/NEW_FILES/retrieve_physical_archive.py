#!/usr/bin/env python3
"""Retrieve one verified historical remote DAT archive into a physical Step1 inbox.

Archive integrity is not an attestation of original DAQ closure. Never read a
live raw DAT remotely or delete a producer file. An unclaimed legacy raw
copy matching a verified historical archive may be replayed without removal.
"""
import argparse
from contextlib import ExitStack
import csv
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import time

MAX_ARCHIVE=128*1024**2
MAX_DAT=512*1024**2
MIN_AGE=7200
INSTALLED="4663655fe618ccc4a6bfd42ccaab60e7e9ce538c"
REMOTE=r'''
import os,sys,stat,json,re,hashlib,time
from pathlib import Path
station,mode,*args=sys.argv[1:]
assert station in ("1","2")
roots=sorted({str(Path(x).resolve()) for x in
 ("/media/externalDisk/gate/system/devices/TRB3/data/daqData/asci",
  "/home/rpcuser/gate/system/devices/TRB3/data/daqData/asci") if Path(x).is_dir()})
assert len(roots)==1,"Ambiguous or missing DAQ root"
root=Path(roots[0])
pattern=re.compile(r"mi0"+station+r"[0-9]{11}\.dat")
def sig(s): return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
if mode=="list":
    archives=[]; raw_names=set(); newest=""; count=0
    for entry in os.scandir(root):
        count+=1
        assert count<=30000,"Remote directory inventory exceeds bound"
        if not entry.is_file(follow_symlinks=False):continue
        name=entry.name
        dat=name[:-7] if name.endswith(".tar.gz") else name
        if not pattern.fullmatch(dat):continue
        newest=max(newest,dat)
        if name==dat:
            raw_names.add(dat);continue
        s=entry.stat(follow_symlinks=False)
        if 0<s.st_size<=128*1024**2 and time.time()-s.st_mtime>=7200:
            archives.append({"name":name,"signature":sig(s)})
    print(json.dumps({"archives":[a for a in archives if a["name"][:-7] not in raw_names],"newest":newest,"entries":count}))
else:
    name=args[0]
    assert name.endswith(".tar.gz") and pattern.fullmatch(name[:-7])
    path=root/name
    assert not (root/name[:-7]).exists(),"Uncompressed original still present"
    expected=json.loads(args[1])
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        initial=os.fstat(f.fileno())
        assert stat.S_ISREG(initial.st_mode) and sig(initial)==expected
        assert 0<initial.st_size<=128*1024**2 and time.time()-initial.st_mtime>=7200
        h=hashlib.sha256()
        remaining=initial.st_size
        while remaining:
            b=f.read(min(1024*1024,remaining))
            assert b,"Archive truncated"
            remaining-=len(b);h.update(b)
            if mode=="stream":sys.stdout.buffer.write(b)
        assert not f.read(1),"Archive grew"
        assert sig(os.fstat(f.fileno()))==expected and sig(path.lstat())==expected
        if mode=="hash":print(h.hexdigest())
        elif mode=="stream":sys.stdout.buffer.flush()
        else:raise ValueError("Invalid mode")
'''

class Deferred(RuntimeError): pass

def require(cond,msg):
    if not cond: raise RuntimeError(msg)

def failure_category(stderr):
    text=stderr.decode(errors="replace").lower()
    for needle,label in (("permission denied","authentication denied"),
        ("host key verification failed","host key verification failed"),
        ("remote host identification has changed","host key changed"),
        ("could not resolve hostname","name resolution failed"),
        ("no route to host","no route to host"),("network is unreachable","network unreachable"),
        ("connection refused","connection refused"),("connection timed out","connection timed out"),
        ("operation timed out","connection timed out"),("connection closed","connection closed"),
        ("connection reset","connection reset")):
        if needle in text:return label
    return "remote command or transport failure"

def ssh(station,mode,*args,output=None):
    config=Path.home()/".ssh/dataflow.conf"
    require(config.is_file() and not config.is_symlink(),"Missing existing SSH configuration")
    argv=["ssh","-F",str(config),"-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
          "-o","UpdateHostKeys=no","-o","ConnectTimeout=5","-o","ConnectionAttempts=1",
          "-o","ControlMaster=no","-o","ControlPath=none","-o","ClearAllForwardings=yes",
          "-o","ForwardAgent=no","-o","ForwardX11=no","-o","PermitLocalCommand=no",
          "-o","RequestTTY=no",f"mingo0{station}",shlex.join(["python3","-c",REMOTE,station,mode,*args])]
    try:
        result=subprocess.run(argv,stdout=output if output is not None else subprocess.PIPE,
                              stderr=subprocess.PIPE,timeout=180 if mode=="stream" else 60)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("SSH archive operation timed out") from exc
    if result.returncode:
        raise RuntimeError(f"MINGO0{station} {mode}: {failure_category(result.stderr)} (exit={result.returncode})")
    return result.stdout

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def extract(archive,dest):
    """Validate gzip CRC and bounded expansion, extract one exact regular member."""
    expanded=0
    with gzip.open(archive,"rb") as stream:
        while chunk:=stream.read(1024*1024):
            expanded+=len(chunk)
            require(expanded<=MAX_DAT+1024*1024,"Archive expansion exceeds bound")
    with tarfile.open(archive,"r:gz") as tar:
        member=tar.next()
        require(member is not None and member.isfile() and member.name in (dest.name,"./"+dest.name)
                and 0<member.size<=MAX_DAT,"Require exact single regular DAT member")
        stream=tar.extractfile(member)
        require(stream is not None,"DAT archive member not readable")
        with stream,dest.open("xb") as out:
            shutil.copyfileobj(stream,out,1024*1024)
            out.flush();os.fsync(out.fileno())
        require(dest.stat().st_size==member.size and tar.next() is None,"Archive member count or length mismatch")
    return sha(dest)

def normalize(name,station,parse):
    if name.endswith(".dat"):name=name[:-4]
    try:return parse(name,station)
    except ValueError:return None

def legacy_schedule(cron,repo):
    """Recognize the installed setup renderer and underlying raw-only route."""
    stage=repo/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES"
    expected=stage/"STAGE_0/NEW_FILES/bring_data_and_config_files.sh"
    gate=repo/"CONTEXTUAL/CONFIG/SETUP/run-job.sh"
    wrapper=repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh"
    runtime=repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"
    variables={"DATAFLOW_ROOT":str(repo),"MASTER_STAGE_ROOT":str(stage),"DATAFLOW_RUNTIME_ROOT":str(runtime)}
    active=[]
    def expand(token):
        for _ in range(3):
            previous=token
            for key in ("MASTER_STAGE_ROOT","DATAFLOW_RUNTIME_ROOT","DATAFLOW_ROOT"):
                for form in ("$"+chr(123)+key+chr(125),"$"+key):
                    if token==form or token.startswith(form+"/"):
                        token=variables[key]+token[len(form):]
            if token==previous:break
        return token
    for number,raw in enumerate(cron.decode("utf-8").splitlines(),1):
        line=raw.strip()
        if not line or line.startswith("#"):continue
        match=re.fullmatch(r"(DATAFLOW_ROOT|DATAFLOW_RUNTIME_ROOT|MASTER_STAGE_ROOT)\s*=\s*(.*)",line)
        if match:
            values=shlex.split(match[2],comments=True)
            require(len(values)==1,"Ambiguous cron path assignment")
            variables[match[1]]=values[0]
            continue
        active.append((number,line))
    require(Path(expand(variables["DATAFLOW_RUNTIME_ROOT"])).resolve()==runtime.resolve(),
            "Cron runtime lock directory differs")
    require(Path(expand(variables["DATAFLOW_ROOT"])).resolve()==repo.resolve(),"Cron checkout differs")
    found=[]
    for number,line in active:
        require(not any(v in line for v in ("/legacy/COIN_TRIGGER/","guide_raw_to_corrected_v2.sh",
                   "script_0_acq_to_raw.py","guide_raw_to_corrected.sh")),
                "Direct or legacy reconstruction schedule active")
        if "bring_data_and_config_files.sh" not in line:continue
        fields=line.split(None,1 if line.startswith("@") else 5)
        require(len(fields)==(2 if line.startswith("@") else 6),"Unrecognized retrieval schedule")
        argv=[expand(v) for v in shlex.split(fields[-1],comments=True)]
        # The renderer prefixes /bin/bash run-job.sh -- . The stock wrapper
        # can also precede run-job.sh in older rendered entries.
        wrappers=[]
        logfile=None
        while len(argv)>=3 and argv[0] in ("/bin/bash","bash"):
            if Path(argv[1]).resolve()==gate.resolve() and argv[2]=="--" and "setup" not in wrappers:
                wrappers.append("setup");argv=argv[3:];continue
            if (len(argv)>=4 and Path(argv[1]).resolve()==wrapper.resolve()
                    and argv[3]=="--" and "logging" not in wrappers):
                logfile=argv[2];wrappers.append("logging");argv=argv[4:];continue
            break
        require(len(argv)==3 and argv[0] in ("/bin/bash","bash") and argv[2] in ("1","2","3","4")
                and Path(argv[1]).is_absolute() and argv[1].endswith("/STAGE_0/NEW_FILES/bring_data_and_config_files.sh"),
                f"Unrecognized retrieval command at cron line {number}; recognized wrappers={wrappers}; remaining argv count={len(argv)}")
        station=argv[2]
        if logfile is not None:
            require(logfile.endswith("/NEW_FILES/bring_data_and_config_files_"+station+".log"),
                    f"Retrieval log/station mismatch at cron line {number}")
        path=Path(argv[1])
        require(path.resolve()==expected.resolve() or not path.exists(),
                f"Legacy retrieval executable differs from pinned raw-only producer at line {number}")
        found.append({"station":station,"route":"pinned raw-only" if path.resolve()==expected.resolve() else "missing legacy path"})
    return found

def queue_identity(path):
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and not path.is_symlink() and s.st_size>0,"Invalid queued raw DAT")
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def excluded_and_cutoff(repo,root,station,g):
    legacy=repo/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"/f"MINGO0{station}"
    task=legacy/"STAGE_1/EVENT_DATA/STEP_1/TASK_0/INPUT_FILES"
    done=task/"COMPLETED_DIRECTORY"
    require(done.is_dir(),"Missing legacy completion history")
    def stamps(directory):
        if not directory.exists():return set()
        require(directory.is_dir(),"Invalid legacy queue")
        return {stamp for entry in directory.iterdir()
                if (stamp:=normalize(entry.name,station,g.acquisition_timestamp)) is not None}
    completed=stamps(done)
    require(bool(completed),"Empty legacy completion baseline")
    history=legacy/"STAGE_0/NEW_FILES/METADATA/raw_files_brought.csv"
    require(history.is_file() and not history.is_symlink() and history.stat().st_size<=64*1024**2,
            "Missing or oversized legacy retrieval history")
    with history.open(newline="") as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames and "filename" in reader.fieldnames,"Invalid retrieval history")
        brought={stamp for row in reader if (stamp:=normalize(row["filename"],station,g.acquisition_timestamp)) is not None}
    excluded=completed|brought|stamps(legacy/"STAGE_0_TO_1")
    attempted=set(completed)
    for directory in ("UNPROCESSED_DIRECTORY","PROCESSING_DIRECTORY","COMPLETED_DIRECTORY","OUT_OF_DATE_DIRECTORY","ERROR_DIRECTORY"):
        attempted|=stamps(task/directory)
    for directory in ("EMPTY_FILES","REJECTED_FILES"):
        attempted|=stamps(task.parent/"ANCILLARY"/directory)
    metadata=task.parent/"METADATA"
    evidence_available=True
    for filename in ("task_0_metadata_execution.csv","task_0_metadata_status.csv"):
        path=metadata/filename
        if not path.is_file() or path.is_symlink() or path.stat().st_size>64*1024**2:
            evidence_available=False
            continue
        with path.open(newline="") as f:
            reader=csv.DictReader(f)
            keys=[key for key in ("filename_base","original_input_filename") if key in (reader.fieldnames or [])]
            if not keys:
                evidence_available=False
                continue
            for row in reader:
                for key in keys:
                    stamp=normalize(row.get(key) or "",station,g.acquisition_timestamp)
                    if stamp is not None:attempted.add(stamp)
    excluded|=attempted
    canonical=set()
    for directory in ("completed","working","inbox","deferred"):
        canonical|=stamps(root/directory)
    excluded|=canonical
    queue={}
    raw=legacy/"STAGE_0_TO_1"
    if evidence_available and raw.is_dir():
        seen=set()
        for path in raw.iterdir():
            if path.suffix!=".dat" or path.is_symlink() or not path.is_file():continue
            stamp=normalize(path.name,station,g.acquisition_timestamp)
            if stamp is None or stamp in attempted or stamp in canonical or stamp not in brought:continue
            if stamp in seen:queue.pop(stamp,None);continue
            seen.add(stamp)
            queue[stamp]=path
    return excluded,max(completed),queue

def select(inventory,station,excluded,cutoff,parse,compatible):
    newest=normalize(inventory["newest"],station,parse)
    if newest is None:return None
    for item in sorted(inventory["archives"],key=lambda x:x["name"],reverse=True):
        name=item["name"]
        if not re.fullmatch(r"mi0"+station+r"[0-9]{11}\.dat\.tar\.gz",name):continue
        stamp=normalize(name[:-7],station,parse)
        if stamp is None or stamp<=cutoff or stamp>=newest or stamp in excluded:continue
        if compatible(name[:-11]):return item
    return None

def lock(stack,path):
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    stack.callback(os.close,fd)
    require(stat.S_ISREG(os.fstat(fd).st_mode),"Invalid lock")
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise Deferred("Station retrieval or reconstruction busy") from None

def write_json(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def cycle(repo,profile,state,station):
    require(repo.resolve()==repo and state.resolve()==state and state.is_dir(),"Invalid configured directories")
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()==INSTALLED,
            "Installed source changed; requalification required")
    require(not subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=repo),
            "Tracked principal changes")
    sys.path.insert(0,str(repo))
    import pandas as pd
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations import station_arguments
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as g,ingest_step1
    args=station_arguments(profile,station)
    if args is None:raise Deferred("Station disabled")
    options=dict(zip(args[::2],args[1::2]))
    root=g.prepare_root(Path(options["--root"]),station)
    config=Path(options["--run-config"])
    reserve=int(options["--minimum-free-bytes"])
    require(root not in state.parents and state not in root.parents and root!=state,"Private archive state overlaps station root")
    runtime=repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"
    if (runtime/"SETUP/cron-reconcile/maintenance-hold").exists():raise Deferred("Maintenance hold")
    locks=runtime/"LOCKS/cron"
    with ExitStack() as stack:
        lock(stack,locks/f"bring_data_and_config_files_mingo0{station}.lock")
        lock(stack,locks/f"guide_raw_to_corrected_s{station}.lock")
        lock(stack,state/"archive-delivery.lock")
        cron=subprocess.check_output(["crontab","-l"])
        print("Recognized legacy raw retrieval: "+json.dumps(legacy_schedule(cron,repo)),flush=True)
        processes=subprocess.check_output(["ps","-eo","args="],text=True)
        require(not any("/legacy/COIN_TRIGGER/" in line or "guide_raw_to_corrected_v2.sh" in line
                        for line in processes.splitlines()),"Legacy reconstruction worker active")
        require(not any((root/"working").iterdir()),"Interrupted station processing; review")
        if any((root/"inbox").iterdir()):raise Deferred("Canonical inbox awaiting reconstruction")
        delivered=set()
        for attempt in state.glob("mi0*.dat.tar.gz"):
            receipt=attempt/"receipt.json"
            require(attempt.is_dir() and not attempt.is_symlink() and receipt.is_file() and not receipt.is_symlink(),
                    "Unresolved archive attempt; preserve evidence")
            item=json.loads(receipt.read_text())
            name=item["acquisition"]
            require(attempt.name==name+".dat.tar.gz","Archive receipt identity mismatch")
            stamp=g.acquisition_timestamp(name,station)
            require(stamp not in delivered,"Duplicate delivery receipt identity")
            require((root/"completed"/name).is_dir() or (root/"deferred"/name).is_dir(),
                    "Delivered acquisition has no terminal disposition")
            delivered.add(stamp)
        excluded,cutoff,queued=excluded_and_cutoff(repo,root,station,g)
        excluded|=delivered
        config_hash=sha(config)
        table=pd.read_csv(config,skiprows=1)
        def compatible(name):
            try:return g.compatible_run_group(table,[name],station)
            except (ValueError,TypeError,KeyError):return False
        inventory=json.loads(ssh(station,"list"))
        require(len(inventory["archives"])<=30000,"Remote inventory exceeds bound")
        item=select(inventory,station,excluded,cutoff,g.acquisition_timestamp,compatible)
        replay=False
        if item is None and queued:
            item=select(inventory,station,excluded-set(queued),cutoff,g.acquisition_timestamp,compatible)
            replay=item is not None
        print(f"MINGO0{station} archived candidates={len(inventory['archives'])}; legacy exclusions={len(excluded)}; unclaimed raw copies={len(queued)}; eligible={bool(item)}; queue_replay={replay}",flush=True)
        if item is None:return
        local=None
        if replay:
            local=queued[g.acquisition_timestamp(item["name"][:-11],station)]
            local_signature=queue_identity(local)
        g.require_free_space(state,reserve,MAX_ARCHIVE+4*MAX_DAT)
        name=item["name"]
        sig=json.dumps(item["signature"],separators=(",",":"))
        remote_sha=ssh(station,"hash",name,sig).decode().strip()
        require(re.fullmatch(r"[0-9a-f]{64}",remote_sha),"Invalid remote archive hash")
        attempt=state/name
        attempt.mkdir(mode=0o700)
        write_json(attempt/"intent.json",{"archive":name,"remote_signature":item["signature"],
            "archive_sha256":remote_sha,"run_config_sha256":config_hash,
            "legacy_queue_copy":str(local) if local is not None else None,
            "provenance":"historical compressed archive; original DAQ closure not independently attested"})
        archive=attempt/name
        with archive.open("xb") as f:
            ssh(station,"stream",name,sig,output=f)
            f.flush();os.fsync(f.fileno())
        require(archive.stat().st_size==item["signature"][2] and sha(archive)==remote_sha
                and ssh(station,"hash",name,sig).decode().strip()==remote_sha,
                "Remote archive transfer/hash mismatch")
        dat=attempt/name[:-7]
        dat_hash=extract(archive,dat)
        require(sha(config)==config_hash,"Run dictionary changed")
        excluded2,cutoff2,queued2=excluded_and_cutoff(repo,root,station,g)
        stamp=g.acquisition_timestamp(dat.stem,station)
        require(stamp>cutoff2,"Acquisition appeared in completed legacy history")
        if replay:
            require(queued2.get(stamp)==local and queue_identity(local)==local_signature
                    and sha(local)==dat_hash and queue_identity(local)==local_signature,
                    "Legacy raw copy differs or was claimed; retain all evidence")
        else:
            require(stamp not in excluded2,"Acquisition appeared in legacy/canonical history")
        require(not any((root/"inbox").iterdir()) and not any((root/"working").iterdir()),"Station work changed")
        # Transfer only the private verified replay copy; leave remote bytes intact.
        destination=ingest_step1.deliver_sealed_dat(dat,root,station,reserve,run_config=config)
        require(destination==root/"inbox"/dat.name and sha(destination)==dat_hash,"Delivery bytes differ")
        write_json(attempt/"receipt.json",{"acquisition":dat.stem,"archive_sha256":remote_sha,
            "dat_sha256":dat_hash,"run_config_sha256":config_hash,"legacy_queue_copy":str(local) if local is not None else None,
            "delivered_at_unix":time.time()})
        print("DELIVERED "+destination.name,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--state",type=Path,required=True)
    parser.add_argument("--station",choices=("1","2"),required=True)
    a=parser.parse_args()
    os.umask(0o077)
    try:cycle(a.repo_root,a.profile,a.state,a.station)
    except Deferred as exc:print("DEFERRED "+str(exc),flush=True)
    except (RuntimeError,OSError,ValueError,tarfile.TarError,EOFError) as exc:
        print("ERROR "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__),file=sys.stderr,flush=True)
        return 1
    return 0

if __name__=="__main__":raise SystemExit(main())
