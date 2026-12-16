#!/usr/bin/env python3
"""Retrieve one verified historical remote DAT archive into a physical Step1 inbox.

Archive integrity is not an attestation of original DAQ closure. Never read a
live raw DAT remotely, delete a producer file, or adopt an existing legacy queue.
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
    archives=[]; newest=""; count=0
    for entry in os.scandir(root):
        count+=1
        assert count<=30000,"Remote directory inventory exceeds bound"
        if not entry.is_file(follow_symlinks=False):continue
        name=entry.name
        dat=name.removesuffix(".tar.gz")
        if not pattern.fullmatch(dat):continue
        newest=max(newest,dat)
        if name==dat:continue
        s=entry.stat(follow_symlinks=False)
        if 0<s.st_size<=128*1024**2 and time.time()-s.st_mtime>=7200:
            archives.append({"name":name,"signature":sig(s)})
    print(json.dumps({"archives":archives,"newest":newest,"entries":count}))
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
    for directory in ("UNPROCESSED_DIRECTORY","PROCESSING_DIRECTORY","COMPLETED_DIRECTORY"):
        excluded|=stamps(task/directory)
    for directory in ("completed","working","inbox"):
        excluded|=stamps(root/directory)
    return excluded,max(completed)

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
        active=[line for line in cron.splitlines() if line.strip() and not line.lstrip().startswith(b"#")]
        require(not any(b"bring_data_and_config_files.sh" in line or b"/legacy/COIN_TRIGGER/" in line for line in active),
                "Legacy physical producer or reconstruction schedule active")
        require(not any((root/"working").iterdir()),"Interrupted station processing; review")
        if any((root/"inbox").iterdir()):raise Deferred("Canonical inbox awaiting reconstruction")
        for attempt in state.glob("mi0*.dat.tar.gz"):
            require(attempt.is_dir() and not attempt.is_symlink() and (attempt/"receipt.json").is_file(),
                    "Unresolved archive attempt; preserve evidence")
        excluded,cutoff=excluded_and_cutoff(repo,root,station,g)
        config_hash=sha(config)
        table=pd.read_csv(config,skiprows=1)
        def compatible(name):
            try:return g.compatible_run_group(table,[name],station)
            except (ValueError,TypeError,KeyError):return False
        inventory=json.loads(ssh(station,"list"))
        require(len(inventory["archives"])<=30000,"Remote inventory exceeds bound")
        item=select(inventory,station,excluded,cutoff,g.acquisition_timestamp,compatible)
        print(f"MINGO0{station} archived candidates={len(inventory['archives'])}; eligible={bool(item)}",flush=True)
        if item is None:return
        g.require_free_space(state,reserve,MAX_ARCHIVE+4*MAX_DAT)
        name=item["name"]
        sig=json.dumps(item["signature"],separators=(",",":"))
        remote_sha=ssh(station,"hash",name,sig).decode().strip()
        require(re.fullmatch(r"[0-9a-f]{64}",remote_sha),"Invalid remote archive hash")
        attempt=state/name
        attempt.mkdir(mode=0o700)
        write_json(attempt/"intent.json",{"archive":name,"remote_signature":item["signature"],
            "archive_sha256":remote_sha,"run_config_sha256":config_hash,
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
        excluded2,cutoff2=excluded_and_cutoff(repo,root,station,g)
        stamp=g.acquisition_timestamp(dat.stem,station)
        require(stamp not in excluded2 and stamp>cutoff2,"Acquisition appeared in legacy/canonical history")
        require(not any((root/"inbox").iterdir()) and not any((root/"working").iterdir()),"Station work changed")
        # Transfer only the private verified replay copy; leave remote bytes intact.
        destination=ingest_step1.deliver_sealed_dat(dat,root,station,reserve,run_config=config)
        require(destination==root/"inbox"/dat.name and sha(destination)==dat_hash,"Delivery bytes differ")
        write_json(attempt/"receipt.json",{"acquisition":dat.stem,"archive_sha256":remote_sha,
            "dat_sha256":dat_hash,"run_config_sha256":config_hash,"delivered_at_unix":time.time()})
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
