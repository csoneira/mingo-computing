"""P101: native database metadata, private archived HLD decode and real Tasks0–4."""
from contextlib import contextmanager
import csv
from datetime import datetime, timedelta, timezone
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import stat
import subprocess
import tarfile
import time
import p095_physical_recovery as m

p=m.p;q=m.q;r=m.r;g=m.g
RUN=p.WORK/"scratch/P101/run_001"
ANREL=p.AN.relative_to(p.PROD)
REPROC=Path("STAGES/STAGE_0/REPROCESSING")
CONFIG=Path("SUPPORT/CONFIG_FILES/STAGE_0/REPROCESSING")
UNPACK=REPROC/"UNPACKER_ZERO_STAGE_FILES"
STATE=m.BASE/".database-delivery-P101"
require=p.require
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.REPROCESSING import hld_export_publish
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import ingest_step1
from physical_step1_support_adapter import support_failure

def tail(path):
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-65536))
        return f.read(65536).decode(errors="replace").splitlines()

def run(label,args,record,*,cwd=p.PROD,env=None):
    log=RUN/(label+".log")
    with log.open("xb") as f:
        rc=subprocess.run(args,cwd=cwd,env=p.ENV if env is None else env,stdout=f,stderr=subprocess.STDOUT).returncode
    lines=tail(log)
    record(f"{label}: exit={rc}")
    relevant=[v for v in lines if re.search(r"Error|Exception|Traceback|failed|saved|filtered|metadata|export|completed",v,re.I)]
    for v in (relevant[-18:] if relevant else lines[-6:]):
        if not re.search(r"password|secret|credential|token|authorization|https?://|@",v,re.I):
            record(" ".join(v.split())[:450])
    return rc,lines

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
    require(dest.stat().st_size==fields[2] and m.digest_file(dest)==before[1] and fingerprint(remote,path)==before,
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

def candidate_names(station,root,config,settings,record):
    legacy=m.LEGACY/f"MINGO0{station}"
    meta=legacy/"STAGE_0/REPROCESSING/STEP_0/OUTPUT_FILES"/f"clean_remote_database_{station}.csv"
    with lock(q.LOCK/f"prepare_reprocessing_metadata_s{station}.lock"):
        rc,_=run("database-metadata-s"+station,["/bin/bash",str(p.AN/REPROC/"STEP_0/prepare_reprocessing_metadata.sh"),
                                                station,"--refresh-metadata"],record)
        require(rc==0,"Native Stage0 metadata preparation failed")
        require(p.ordinary(meta),"Missing cleaned database metadata")
        with meta.open(newline="") as f:
            names=[row["basename"] for row in csv.DictReader(f)]
    now=datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff=now-timedelta(days=settings["lookback_days"])
    excluded=set()
    if root.is_dir():
        for directory in ("inbox","working","completed","deferred"):
            path=root/directory
            if path.is_dir():
                for entry in path.iterdir():
                    try:excluded.add(g.acquisition_timestamp(entry.name.removesuffix(".dat"),station))
                    except ValueError:pass
    table=m.pd.read_csv(config,skiprows=1)
    results=[]
    for name in set(names):
        if not re.fullmatch(r"mi0"+station+r"\d{11}",name):continue
        try:
            stamp=g.acquisition_timestamp(name,station)
            if cutoff<=stamp<=now and stamp not in excluded and g.compatible_run_group(table,[name],station):
                results.append((stamp,name))
        except (ValueError,TypeError,KeyError):continue
    record(f"MINGO0{station}: cleaned database entries={len(names)}, recent compatible canonical-new candidates={len(results)}; UTC window={cutoff.isoformat()} to {now.isoformat()}")
    return [name for _,name in sorted(results,reverse=True)[:settings["max_candidates_per_station"]]]

def remote_file(station,names,remote,remote_dir,settings):
    for name in names:
        # Exact safe stem, no glob expansion outside the configured station directory.
        cmd="find "+quote(remote_dir)+" -maxdepth 1 -type f -name "+quote(name+"*")+" -printf '%f,%s,%T@\\n'"
        rows=ssh(remote,cmd).decode().splitlines()
        by_name={}
        for line in rows:
            filename,size,mtime=line.split(",")
            if (filename in (name+".dat",name+".hld",name+".hld.tar.gz",name+".hld-tar-gz",name+".tar.gz")
                    and 0<int(size)<=settings["max_source_bytes"]
                    and time.time()-float(mtime)>=settings["minimum_backup_age_hours"]*3600):
                by_name[filename]=int(size)
        # Prefer an HLD so actual native reprocessing is exercised; a stored DAT
        # is also a valid database source and requires no new HLD unpacking.
        for suffix in (".hld.tar.gz",".hld-tar-gz",".hld",".tar.gz",".dat"):
            filename=name+suffix
            if filename in by_name:return name,filename
    raise RuntimeError("No matching sufficiently old bounded source in configured database window")

def decode(station,name,source,attempt,settings,record):
    if source.suffix==".dat":
        return source,{"mode":"database_DAT"}
    workspace=attempt/"workspace";workspace.mkdir()
    inputs=workspace/"input";inputs.mkdir()
    lookup=workspace/"lookUpTables";lookup.mkdir()
    hld=inputs/(name+".hld")
    if source.suffix==".hld":
        shutil.copyfile(source,hld)
    else:
        unpack_archive(source,hld,settings["max_expanded_hld_bytes"])
    require(0<hld.stat().st_size<=settings["max_expanded_hld_bytes"],"Invalid HLD size")
    g.sync_file(hld)
    origin=p.AN/UNPACK/"system/lookUpTables"
    exact=f"mingo0{station}export2asic.m"
    exporter=exact if p.ordinary(origin/exact) else "mingo01export2asic.m"
    require(exporter==exact or settings["export_policy"]=="legacy-common-if-missing",
            "Missing exact station exporter")
    hashes={}
    for filename in ("lookUpTables_RPC.m","timeCalibrationParametersC001.mat",exporter):
        path=origin/filename
        require(p.ordinary(path) and path.stat().st_size>0,"Missing real unpacker calibration/lookup: "+filename)
        shutil.copyfile(path,lookup/filename)
        hashes[filename]=m.digest_file(path)
        require(m.digest_file(lookup/filename)==hashes[filename],"Lookup copy differs")
    # Use the independent, qualified candidate source only for this actual
    # isolated validation, not as the target of an operating cron.
    software=p.ROOT/ANREL/UNPACK/"software"
    env=dict(p.ENV,RPCSYSTEM=f"mingo0{station}",RPCRUNMODE="oneRun",
             MINGO_HLD_STAGED_EXPORT="1",MINGO_HLD_SELECTED=hld.name,
             MINGO_HLD_SOURCE_MAT=name+".mat",MINGO_HLD_WORKSPACE=str(workspace),
             MINGO_HLD_EXPORT_POLICY=settings["export_policy"] if exporter!=exact else "")
    provenance={"mode":"native_HLD","hld_sha256":m.digest_file(hld),"lookup_sha256":hashes,
                "exporter":exporter,"legacy_common_export":exporter!=exact}
    record(f"MINGO0{station}: HLD decode using {exporter}; legacy common serialization={exporter!=exact}")
    rc,_=run("native-hld-s"+station,["octave","--quiet","--no-gui","unpackingContinuous.m"],record,cwd=software,env=env)
    require(rc==0,"Actual native HLD decoder failed")
    var=workspace/"system/devices/TRB3"/f"mingo0{station}"/"data/daqData"
    mats=list((var/"varData"/f"tmp_{name}").glob("*.mat"))
    require(len(mats)==1 and mats[0].name==name+".mat","Native MAT identity mismatch")
    output=var/"asci"
    stage=output/f".{name}.dat.hld-stage";dat=output/(name+".dat")
    hld_export_publish.publish(stage,dat,hld.name,name+".mat")
    require(m.digest_file(hld)==provenance["hld_sha256"],"Private HLD changed")
    return dat,provenance

def preserve_s3(root,record):
    expected={"mi0326326135319","mi0326326131759","mi0326326121753","mi0326326121703"}
    with g.station_lock(root) as acquired:
        require(acquired,"MINGO03 writer active")
        working=root/"working"
        entries=list(working.iterdir())
        if not entries:return
        require({x.name for x in entries}==expected,"Unrecognized Station3 working state")
        oldlog=p.WORK/"scratch/P096/run_001/pooled-s3.log"
        require(p.ordinary(oldlog) and b"Empty coincidence acquisition has no reconstructible calibration population" in oldlog.read_bytes(),
                "Missing exact prior Station3 failure evidence")
        require(not any((root/"inbox").iterdir()),"Unexpected Station3 inbox")
        for work in entries:
            require(work.is_dir() and not work.is_symlink() and p.ordinary(work/(work.name+".dat"))
                    and p.ordinary(work/"task1"/f"cleaned_{work.name}.parquet"),"Unexpected old work")
            require(not any((work/f"task{n}").exists() for n in (2,3,4)),"Unexpected old Task2–4 data")
            require(not (root/"metadata"/f"calibration_{work.name}.json").exists(),"Unexpected old calibration")
            for _,target in g.task_lake_products(root,work.name):
                require(not target.exists() and not target.is_symlink(),"Unexpected published old data")
        destination=STATE/"station3-P096-failed-working"
        require(not destination.exists() and working.stat().st_dev==STATE.stat().st_dev,"Invalid evidence destination")
        # Preserve the entire old working tree. A missing working directory
        # after an interruption fails closed until an explicit review.
        working.rename(destination)
        g.sync_directory(STATE);g.sync_directory(root)
        working.mkdir();g.sync_directory(working);g.sync_directory(root)
        g.validate_completed_lake(root,"3")
    record("Preserved entire failed P096 working tree; old task metadata unchanged")

def process(station,root,config,name,dat,attempt,record):
    with lock(q.LOCK/f"guide_raw_to_corrected_s{station}.lock"):
        if not root.exists():
            g.prepare_root(root,station,initialize=True)
        if station=="3":preserve_s3(root,record)
        g.validate_completed_lake(root,station)
        require(not any((root/"inbox").iterdir()),"Existing station inbox")
        digest=m.digest_file(dat)
        # Keep the exported source and its receipt; transfer only a separate copy.
        private=attempt/"sealed";private.mkdir()
        copy=private/dat.name
        shutil.copyfile(dat,copy)
        require(m.digest_file(copy)==digest,"Private DAT copy mismatch")
        target=ingest_step1.deliver_sealed_dat(copy,root,station,p.RESERVE,run_config=config)
        require(m.digest_file(target)==digest,"Delivered DAT differs")
        r.atomic_write(attempt/"delivery.json",(json.dumps({"acquisition":name,"station":station,"dat_sha256":digest})+"\n").encode())
        rc,lines=run("reconstruct-database-s"+station,["/bin/bash",str(q.GUIDE),"--station",station,"--root",str(root),
                  "--run-config",str(config),"--step1-config",str(p.STEP1),"--minimum-free-bytes",str(p.RESERVE),"--max-files","1"],record)
        if rc:
            # Do not let a known empty/disconnected single-file calibration
            # block later work; preserve all bytes and negative task metadata.
            reason=support_failure(lines)
            work=root/"working"/name
            if reason:
                with g.station_lock(root) as acquired:
                    require(acquired and set((root/"working").iterdir())=={work},"Unexpected interrupted work")
                    require(m.digest_file(work/(name+".dat"))==digest,"Failed DAT differs")
                    require(p.ordinary(work/"task1"/f"cleaned_{name}.parquet"),"Missing failed Task1 evidence")
                    require(not any((work/f"task{n}").exists() for n in (2,3,4)) and
                            not (root/"metadata"/f"calibration_{name}.json").exists(),"Partial scientific outputs; review")
                    for _,product in g.task_lake_products(root,name):require(not product.exists(),"Unexpected published products")
                    deferred=root/"deferred";deferred.mkdir(exist_ok=True)
                    require(deferred.is_dir() and not deferred.is_symlink() and not (deferred/name).exists(),"Invalid deferral")
                    r.atomic_write(work/"deferral.json",(json.dumps({"reason":reason,"source":"database","acquisition":name})+"\n").encode())
                    guard=root/"working"/".deferring";guard.mkdir();g.sync_directory(guard.parent)
                    work.rename(deferred/name)
                    g.sync_directory(deferred);g.sync_directory(guard.parent)
                    guard.rmdir();g.sync_directory(guard.parent)
                    g.validate_completed_lake(root,station)
                record("Known support failure preserved: "+reason)
            raise RuntimeError("Database reconstruction failed; original and actual traceback retained")
        m.verify(root,station,name)
        require(m.digest_file(root/"completed"/name/(name+".dat"))==digest,"Completed DAT differs")
        record(f"MINGO0{station}: real database acquisition {name}; Tasks0–4 and 8/8 scientific links verified")

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    m.RUN=RUN;q.RUN=RUN
    status=2;verified={}
    started=time.monotonic()
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            original=p.cron()
            require(original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron drift")
            require(not (m.CRON/"maintenance-hold").exists(),"Maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(any(b"# mingo-physical-archive-1" in l for l in active),"Expected P100 station1 route")
            require(not any(b"/legacy/COIN_TRIGGER/" in l or b"guide_raw_to_corrected.sh" in l for l in active),"Legacy reconstruction route")
            settings=m.yaml.safe_load((p.ROOT/ANREL/CONFIG/"config_database_delivery.yaml").read_text())
            require(settings["stations"]==[1,2,3,4] and 1<=settings["lookback_days"]<=90 and
                    settings["allow_legacy_replay"] is True,"Invalid explicit database replay policy")
            base=m.yaml.safe_load((p.AN/CONFIG/"STEP_0/config_step_0.yaml").read_text())["prepare_reprocessing_metadata"]
            remote=base["remote_user"]+"@"+base["remote_host"];remote_root=base["remote_directory_root"]
            require(re.fullmatch(r"[a-zA-Z0-9_.-]+@[a-zA-Z0-9_.-]+",remote) and Path(remote_root).is_absolute(),"Invalid existing backup route")
            require(not STATE.exists() and not STATE.is_symlink(),"Existing P101 state; preserve")
            STATE.mkdir(mode=0o700)
            r.atomic_write(STATE/"config_database_delivery.yaml",m.yaml.safe_dump(settings,sort_keys=False).encode())
            status=1
            for n in settings["stations"]:
                station=str(n)
                try:
                    root=m.BASE/f"MINGO0{station}"
                    config=p.AN/f"SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_{station}/input_file_mingo0{station}.csv"
                    require(p.ordinary(config),"Missing physical run dictionary")
                    names=candidate_names(station,root,config,settings,record)
                    if station=="1":
                        record("MINGO01 database inventory qualified; existing direct archive route retained, no duplicate producer")
                        continue
                    require(bool(names),"No recent eligible database acquisitions")
                    remote_dir=Path(remote_root)/f"MINGO0{station}"
                    name,filename=remote_file(station,names,remote,remote_dir,settings)
                    config_sha=m.digest_file(config)
                    g.require_free_space(STATE,p.RESERVE,4*settings["max_expanded_hld_bytes"])
                    attempt=STATE/f"MINGO0{station}"/name
                    attempt.mkdir(parents=True,mode=0o700)
                    source=attempt/filename
                    digest=copy_remote(remote,remote_dir/filename,source,settings)
                    record(f"MINGO0{station}: verified backup transfer {filename}; bytes={source.stat().st_size}; SHA256={digest}")
                    dat,provenance=decode(station,name,source,attempt,settings,record)
                    require(m.digest_file(source)==digest and m.digest_file(config)==config_sha,"Source/config changed")
                    receipt=dict(provenance,backup_filename=filename,backup_sha256=digest,run_config_sha256=config_sha,
                                 station=station,acquisition=name,dat_sha256=m.digest_file(dat),
                                 source_closure="stable historical backup bytes; remote original writer closure not independently attested")
                    r.atomic_write(attempt/"provenance.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
                    process(station,root,config,name,dat,attempt,record)
                    verified[station]=name
                except Exception as exc:
                    record(f"MINGO0{station} blocked: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            expected={"1":"mi0126350235321","2":"mi0226299081755",**verified}
            fresh=m.dashboard(expected,record)
            if not fresh:
                q.dashboard_refresh(p.cron(),record)
                fresh=m.dashboard(expected,record)
            require(p.cron()==original,"Schedule changed unexpectedly")
            if len(verified)==3 and fresh:status=0
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record("New database acquisitions verified: "+json.dumps(verified,sort_keys=True))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no remote deletion, legacy queue removal or recurring source activation.")
    return status
if __name__=="__main__":raise SystemExit(main())
