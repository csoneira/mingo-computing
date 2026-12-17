#!/usr/bin/env python3
"""Complete remote backup inventory, atomic snapshots and independent selection."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import json
import math
import os
from pathlib import Path, PurePosixPath
import random
import re
import shlex
import subprocess
import tempfile
import time

import yaml

SUFFIXES=(".hld.tar.gz",".hld-tar-gz",".hld",".tar.gz",".dat")
MAX_LISTING_BYTES=128*1024**2

def require(condition,message):
    if not condition:raise ValueError(message)

def parse_listing(raw):
    require(len(raw)<=MAX_LISTING_BYTES,"Complete listing exceeds safety bound; no truncated snapshot")
    if not raw:return []
    require(raw.endswith(b"\0"),"Incomplete NUL-delimited listing")
    fields=raw[:-1].split(b"\0")
    require(len(fields)%3==0,"Incomplete listing record")
    rows=[];seen=set()
    for i in range(0,len(fields),3):
        path=fields[i].decode("utf-8")
        size=int(fields[i+1]);mtime=float(fields[i+2])
        rel=PurePosixPath(path)
        require(bool(path) and not rel.is_absolute() and ".." not in rel.parts and
                str(rel)==path and path not in seen and size>=0 and math.isfinite(mtime),
                "Malformed or duplicate database path")
        seen.add(path);rows.append({"path":path,"size":size,"mtime":mtime})
    return sorted(rows,key=lambda row:row["path"])

def atomic_snapshot(path,value):
    fd,temp=tempfile.mkstemp(prefix=".snapshot-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump(value,out,separators=(",",":"),ensure_ascii=True)
            out.write("\n");out.flush();os.fsync(out.fileno())
        os.replace(temp,path)
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:
        if os.path.exists(temp):os.unlink(temp)

def load_settings(path):
    data=yaml.safe_load(Path(path).read_text())
    require(isinstance(data,dict),"Invalid database configuration")
    stations=data["stations"]
    require(isinstance(stations,list) and bool(stations) and all(type(n) is int and n in (1,2,3,4) for n in stations)
            and len(set(stations))==len(stations),"Invalid physical station selection")
    require(data["selection_mode"] in ("random","recent","date_range","newest"),"Invalid selection mode")
    require(type(data["refresh_interval_hours"]) is int and 1<=data["refresh_interval_hours"]<=168,"Invalid snapshot interval")
    require(type(data["lookback_days"]) is int and data["lookback_days"]>0,"Invalid lookback")
    require(type(data["minimum_backup_age_hours"]) is int and data["minimum_backup_age_hours"]>=1,"Invalid source age")
    for key in ("max_candidates_per_station","max_source_bytes","max_expanded_hld_bytes"):
        require(type(data[key]) is int and data[key]>0,"Invalid "+key)
    require(data["max_candidates_per_station"]<=1000 and data["max_source_bytes"]<=512*1024**2
            and data["max_expanded_hld_bytes"]<=2*1024**3,"Invalid upper safety bounds")
    if data["selection_mode"]=="date_range":
        start,end=date_bounds(data)
        require(start<=end,"Invalid date range")
    root=Path(data["snapshot_root"])
    require(root.is_absolute() and root.resolve()==root and not root.is_symlink(),"Invalid snapshot directory")
    return data

def date_bounds(settings):
    values=settings["date_range"]
    def parse(value,end=False):
        text=str(value)
        require(re.fullmatch(r"\d{4}-\d{2}-\d{2}",text) is not None,"Use explicit UTC calendar dates")
        day=datetime.strptime(text,"%Y-%m-%d")
        return day+timedelta(days=1)-timedelta(microseconds=1) if end else day
    return parse(values["start"]),parse(values["end"],True)

def backup_route(path):
    data=yaml.safe_load(Path(path).read_text())["prepare_reprocessing_metadata"]
    remote=data["remote_user"]+"@"+data["remote_host"]
    directory=Path(data["remote_directory_root"])
    require(re.fullmatch(r"[a-zA-Z0-9_.-]+@[a-zA-Z0-9_.-]+",remote) is not None and
            directory.is_absolute() and ".." not in directory.parts,"Invalid configured backup route")
    return remote,directory

def remote_listing(remote,directory):
    command="cd "+shlex.quote(str(directory))+" && find . -type f -printf "+shlex.quote(r"%P\0%s\0%T@\0")
    ssh_config=Path.home()/".ssh/dataflow.conf"
    require(ssh_config.is_file() and not ssh_config.is_symlink(),"Missing authenticated SSH configuration")
    argv=["ssh","-F",str(ssh_config),"-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
          "-o","UpdateHostKeys=no","-o","ConnectTimeout=10","-o","ConnectionAttempts=1",
          "-o","ControlMaster=no","-o","ControlPath=none","-o","ClearAllForwardings=yes",
          "-o","ForwardAgent=no","-o","ForwardX11=no","-o","RequestTTY=no",remote,command]
    # Stream to a temporary file, not a series of per-file shell/SSH calls.
    with tempfile.TemporaryFile() as out:
        result=subprocess.run(argv,stdout=out,stderr=subprocess.PIPE,timeout=300)
        if result.returncode:
            msg=result.stderr.decode(errors="replace").lower()
            reason=next((x for x in ("connection refused","permission denied","connection timed out",
                        "host key verification failed","no route to host","could not resolve hostname") if x in msg),
                        "remote listing failed")
            raise RuntimeError(f"Backup {reason} (exit={result.returncode})")
        require(out.tell()<=MAX_LISTING_BYTES,"Complete listing exceeds safety bound")
        out.seek(0)
        return out.read(MAX_LISTING_BYTES+1)

def read_snapshot(path,station,remote,directory):
    require(path.is_file() and not path.is_symlink(),"Missing or aliased complete snapshot")
    value=json.loads(path.read_text())
    require(value["version"]==1 and value["station"]==station and value["complete"] is True and
            value["remote"]==remote and value["directory"]==str(directory) and
            value["file_count"]==len(value["files"]),"Snapshot identity mismatch")
    require(math.isfinite(value["observed_at_unix"]),"Invalid snapshot time")
    return value

def refresh(settings,station,remote,base,*,force=False,listing=remote_listing,clock=time.time):
    station=str(station)
    require(station in ("1","2","3","4"),"Invalid station")
    directory=base/f"MINGO0{station}"
    root=Path(settings["snapshot_root"])
    root.mkdir(mode=0o700,parents=False,exist_ok=True)
    require(root.resolve()==root and root.is_dir() and not root.is_symlink(),"Invalid snapshot root")
    path=root/f"MINGO0{station}.json"
    lock=root/f"MINGO0{station}.lock"
    fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if path.exists() or path.is_symlink():
            previous=read_snapshot(path,station,remote,directory)
            age=clock()-previous["observed_at_unix"]
            if not force and 0<=age<settings["refresh_interval_hours"]*3600:
                return previous,"cached"
        started=clock()
        rows=parse_listing(listing(remote,directory))
        finished=clock()
        value={"version":1,"complete":True,"station":station,"remote":remote,
               "directory":str(directory),"started_at_unix":started,"observed_at_unix":finished,
               "observed_at_utc":datetime.fromtimestamp(finished,timezone.utc).isoformat(),
               "file_count":len(rows),"files":rows}
        atomic_snapshot(path,value)
        return value,"refreshed"
    finally:
        os.close(fd)

def select(snapshot,settings,station,parse,compatible,excluded,*,now=None,rng=None,limit=None):
    """Select unique acquisition stems, not archive variants, from full inventory."""
    require(snapshot["complete"] is True and snapshot["station"]==station,"Wrong inventory")
    now=now or datetime.now(timezone.utc).replace(tzinfo=None)
    now_epoch=now.replace(tzinfo=timezone.utc).timestamp()
    mode=settings["selection_mode"]
    start,end=date_bounds(settings) if mode=="date_range" else (None,None)
    if mode=="recent":start=now-timedelta(days=settings["lookback_days"]);end=now
    groups={}
    pattern=re.compile(r"mi0"+station+r"\d{11}")
    for row in snapshot["files"]:
        basename=PurePosixPath(row["path"]).name
        suffix=next((x for x in SUFFIXES if basename.endswith(x)),None)
        if suffix is None:continue
        name=basename[:-len(suffix)]
        if not pattern.fullmatch(name) or not 0<row["size"]<=settings["max_source_bytes"]:continue
        if now_epoch-row["mtime"]<settings["minimum_backup_age_hours"]*3600:continue
        try:stamp=parse(name,station)
        except ValueError:continue
        if stamp>now or stamp in excluded or (start is not None and not start<=stamp<=end):continue
        groups.setdefault(name,[]).append((SUFFIXES.index(suffix),row))
    require(limit is None or type(limit) is int and limit>0,"Invalid selection limit")
    ordered=sorted(groups,reverse=True)
    if mode=="random":(rng or random.SystemRandom()).shuffle(ordered)
    candidates=[]
    for name in ordered:
        variants=groups[name]
        try:
            if not compatible(name):continue
        except (ValueError,TypeError,KeyError):continue
        _,row=min(variants,key=lambda v:(v[0],v[1]["path"]))
        candidates.append({"acquisition":name,**row})
        if limit is not None and len(candidates)>=limit:break
    return candidates

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--backup-config",type=Path,required=True)
    parser.add_argument("--force",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    settings=load_settings(args.config)
    remote,base=backup_route(args.backup_config)
    failed=False
    for station in settings["stations"]:
        try:
            value,status=refresh(settings,str(station),remote,base,force=args.force)
            print(f"MINGO0{station}: {status}; complete files={value['file_count']}; observed={value['observed_at_utc']}",flush=True)
        except Exception as exc:
            failed=True
            print(f"MINGO0{station}: refresh failed; previous snapshot retained; {type(exc).__name__}",flush=True)
    return int(failed)
if __name__=="__main__":raise SystemExit(main())
