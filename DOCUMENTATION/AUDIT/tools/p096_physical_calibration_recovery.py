"""P096: recover Station 3 with real compatible pooled calibration, preserve evidence."""
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time
import p095_physical_recovery as m

p=m.p
q=m.q
r=m.r
g=m.g
RUN=p.WORK/"scratch/P096/run_001"
ROOT=m.BASE/"MINGO03"
ANCHOR="mi0326326135319"
EXPECTED_SHA="f3c8919b7268e5379626148efda2a7c4dda20c919661f398ba29c942ee9530f9"
ARCHIVE=m.LEGACY/"MINGO03/STAGE_1/EVENT_DATA/STEP_1/TASK_0/INPUT_FILES/COMPLETED_DIRECTORY"
CONFIG=p.AN/"SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_3/input_file_mingo03.csv"
EVIDENCE=m.BASE/".physical-recovery-P096"
PROFILE=m.BASE/"station3-operations.yaml"
SETTINGS=m.BASE/"station3-step1.yaml"
MAX_TOTAL=512*1024**2
require=p.require

REMOTE=r'''
import json,os,re,stat,time
from pathlib import Path
roots=[Path("/media/externalDisk/gate/system/devices/TRB3/data/daqData/asci"),
       Path("/home/rpcuser/gate/system/devices/TRB3/data/daqData/asci")]
roots=sorted({str(p.resolve()) for p in roots if p.is_dir()})
result={"roots_present":len(roots),"directories":[],"daq_processes":0,"fd_inventory_errors":0,
        "open_daq_files":[],"publication_receipts_observed":0}
pat=re.compile(r"mi01[0-9]{11}\.dat(?:\.tar\.gz)?$")
for root in roots:
    names=[];archives=[];count=0;truncated=False
    for entry in os.scandir(root):
        count+=1
        if count>30000:
            truncated=True;break
        if not entry.is_file(follow_symlinks=False):continue
        if pat.fullmatch(entry.name):
            (archives if entry.name.endswith(".tar.gz") else names).append(entry.name)
        if entry.name.endswith((".closed.json",".receipt.json",".ready.json")):
            result["publication_receipts_observed"]+=1
    def latest(items):
        out=[]
        for name in sorted(items,reverse=True)[:3]:
            s=os.stat(os.path.join(root,name),follow_symlinks=False)
            out.append({"name":name,"size":s.st_size,"age_seconds":round(time.time()-s.st_mtime)})
        return out
    result["directories"].append({"entries_examined":min(count,30000),"truncated":truncated,
          "raw_count":len(names),"archive_count":len(archives),
          "latest_raw":latest(names),"latest_archives":latest(archives)})
for proc in Path("/proc").iterdir():
    if not proc.name.isdigit():continue
    try:
        comm=(proc/"comm").read_text().strip()
        if comm!="dabc_exe":continue
        result["daq_processes"]+=1
        for fd in (proc/"fd").iterdir():
            try:
                target=os.readlink(fd)
                if not any(target.startswith(root+"/") for root in roots):continue
                basename=Path(target).name
                if not pat.fullmatch(basename):continue
                flags=next(line.split()[1] for line in (proc/"fdinfo"/fd.name).read_text().splitlines() if line.startswith("flags:"))
                result["open_daq_files"].append({"name":basename,"writable":(int(flags,8)&os.O_ACCMODE)!=os.O_RDONLY})
            except (OSError,StopIteration,ValueError):
                result["fd_inventory_errors"]+=1
    except (OSError,UnicodeError):
        continue
print(json.dumps(result,sort_keys=True))
'''

def remote_writer(record):
    config=Path.home()/".ssh/dataflow.conf"
    require(config.is_file() and not config.is_symlink(),"Missing existing authenticated SSH config")
    argv=["ssh","-F",str(config),"-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
          "-o","UpdateHostKeys=no","-o","ConnectTimeout=5","-o","ConnectionAttempts=1",
          "-o","ControlMaster=no","-o","ControlPath=none","-o","ClearAllForwardings=yes",
          "-o","ForwardAgent=no","-o","ForwardX11=no","-o","PermitLocalCommand=no",
          "-o","RequestTTY=no","mingo01","python3 -"]
    result=subprocess.run(argv,input=REMOTE,text=True,capture_output=True,timeout=25)
    (RUN/"mingo01-writer.stdout").write_text(result.stdout)
    (RUN/"mingo01-writer.stderr").write_text(result.stderr)
    record(f"MINGO01 authenticated writer observation: exit={result.returncode}")
    if result.returncode:
        return
    obs=json.loads(result.stdout)
    record("MINGO01 writer inventory: "+json.dumps(obs,sort_keys=True)[:5000])
    table=m.pd.read_csv(p.AN/"SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv",skiprows=1)
    for directory in obs["directories"]:
        for item in directory["latest_raw"][:1]+directory["latest_archives"][:1]:
            acquisition=item["name"].split(".dat")[0]
            try:
                compatible=g.compatible_run_group(table,[acquisition],"1")
            except (ValueError,TypeError,KeyError):
                compatible=False
            record("MINGO01 current local run configuration covers "+acquisition+": "+str(compatible))
    record("Writer observation is not a producer closure receipt; no raw file was retrieved or modified.")

def group_candidates(record,table,anchor,hours):
    anchor_stamp=g.acquisition_timestamp(anchor.stem,"3")
    candidates=[]
    for path in ARCHIVE.iterdir():
        if path==anchor or path.suffix!=".dat" or path.is_symlink() or not path.is_file():
            continue
        try: stamp=g.acquisition_timestamp(path.stem,"3")
        except ValueError: continue
        if abs((stamp-anchor_stamp).total_seconds())>hours*3600:continue
        size=path.stat().st_size
        if not 0<size<=MAX_TOTAL:continue
        candidates.append((size,stamp,path))
    chosen=[anchor]
    total=anchor.stat().st_size
    stamps=[anchor_stamp]
    for size,stamp,path in sorted(candidates,key=lambda x:(-x[0],x[1],x[2].name)):
        if len(chosen)>=4:break
        if stamp in stamps or total+size>MAX_TOTAL:continue
        if (max(stamps+[stamp])-min(stamps+[stamp])).total_seconds()>hours*3600:continue
        try:
            if not g.compatible_run_group(table,[x.stem for x in chosen]+[path.stem],"3"):
                continue
        except (ValueError,TypeError,KeyError):continue
        chosen.append(path);stamps.append(stamp);total+=size
    require(len(chosen)>=2,"No second compatible archived acquisition within original time tolerance")
    record("Station 3 pooled group: "+json.dumps({"members":[x.name for x in chosen],"bytes":total,
           "span_seconds":(max(stamps)-min(stamps)).total_seconds(),"original_tolerance_hours":hours}))
    return chosen,total

def recover(record):
    provenance=json.loads((m.REPLAY/"MINGO03/replay-provenance.json").read_text())
    require(provenance["sha256"]==EXPECTED_SHA and provenance["station"]=="3","P095 provenance mismatch")
    require(m.digest_file(CONFIG)==provenance["run_config_sha256"],"Run dictionary changed since failed replay")
    anchor=ARCHIVE/(ANCHOR+".dat")
    require(p.ordinary(anchor) and anchor.resolve()==Path(provenance["source"]) and
            m.digest_file(anchor)==EXPECTED_SHA,"Original archived acquisition mismatch")
    failed=ROOT/"working"/ANCHOR
    require(g.prepare_root(ROOT,"3")==ROOT,"Station root mismatch")
    require(not EVIDENCE.exists() and not EVIDENCE.is_symlink(),"Prior P096 state exists; inspect")
    require(not SETTINGS.exists() and not SETTINGS.is_symlink() and not PROFILE.exists() and not PROFILE.is_symlink(),
            "Existing station configuration; preserve")
    oldlog=p.WORK/"scratch/P095/run_001/reconstruct-s3.log"
    require(p.ordinary(oldlog) and b"Tsum calibration has 16 disconnected strip groups" in oldlog.read_bytes(),
            "Exact prior Task 2 failure not verified")
    original_settings=m.yaml.safe_load(p.STEP1.read_text())
    hours=original_settings["joined_analysis_time_tolerance_hours"]
    require(type(hours) in (float,int) and 0<hours<=24,"Invalid configured time tolerance")
    table=m.pd.read_csv(CONFIG,skiprows=1)
    chosen,total=group_candidates(record,table,anchor,hours)
    g.require_free_space(ROOT,p.RESERVE,total*6)
    EVIDENCE.mkdir(mode=0o700)
    stage=EVIDENCE/"sealed-copies"
    stage.mkdir(mode=0o700)
    copies={}
    for source in chosen:
        initial,digest=m.copy_archive(source,stage/source.name)
        copies[source.name]=(source,initial,digest)
    record("All historical originals copied and verified")
    manifest={"purpose":"P096 pooled calibration replay; no original source removed",
              "previous_failed_acquisition":ANCHOR,"run_config_sha256":m.digest_file(CONFIG),
              "members":[{"source":str(x.resolve()),"sha256":d,"bytes":i.st_size} for x,i,d in copies.values()]}
    r.atomic_write(EVIDENCE/"replay-provenance.json",(json.dumps(manifest,indent=2)+"\n").encode())
    settings=dict(original_settings,joined_analysis_files=len(chosen))
    r.atomic_write(SETTINGS,m.yaml.safe_dump(settings,sort_keys=False).encode())
    with g.station_lock(ROOT) as acquired:
        require(acquired,"Station 3 writer active")
        require(set((ROOT/"working").iterdir())=={failed} and failed.is_dir() and not failed.is_symlink(),
                "Unexpected interrupted Station 3 work")
        require(not any((ROOT/"completed").iterdir()) and not any((ROOT/"inbox").iterdir()),
                "Unexpected existing station acquisitions")
        require(m.digest_file(failed/(ANCHOR+".dat"))==EXPECTED_SHA,"Failed work input differs")
        require(p.ordinary(failed/"task1"/("cleaned_"+ANCHOR+".parquet")),"Missing prior Task 1 evidence")
        require(not (ROOT/"metadata"/f"calibration_{ANCHOR}.json").exists(),"Unexpected prior calibration output")
        for task in range(5):
            directory=ROOT/"lake/PARQUET_LAKE"/f"TASK_{task}"
            require(not any(x.name!="SCIENCE" for x in directory.iterdir()),"Unexpected published scientific data")
        require(not any((ROOT/"lake/PARQUET_LAKE/TASK_4/SCIENCE").iterdir()),"Unexpected published science")
        require(failed.stat().st_dev==EVIDENCE.stat().st_dev,"Evidence rename would cross devices")
        destination=EVIDENCE/"failed-P095-working"
        require(not destination.exists(),"Failed work evidence destination exists")
        # Preserve the entire failed group, its data and the original metadata history.
        failed.rename(destination)
        g.sync_directory(ROOT/"working")
        g.sync_directory(EVIDENCE)
        g.validate_completed_lake(ROOT,"3")
    record("Prior failed work preserved intact; previous execution metadata retained")
    ingest=p.AN/"STAGES/STAGE_1/EVENT_DATA/ingest_step1.py"
    for filename in copies:
        m.run("ingest-s3-"+filename[:-4],[str(p.PY),"-B",str(ingest),"--sealed-dat",str(stage/filename),
            "--station","3","--root",str(ROOT),"--minimum-free-bytes",str(p.RESERVE),
            "--run-config",str(CONFIG),"--confirm-exclusive-source"],record)
    require(set(x.name for x in (ROOT/"inbox").iterdir())==set(copies),"Unexpected ready group")
    require(m.digest_file(CONFIG)==manifest["run_config_sha256"],"Run configuration changed")
    args=["/bin/bash",str(q.GUIDE),"--station","3","--root",str(ROOT),"--run-config",str(CONFIG),
          "--minimum-free-bytes",str(p.RESERVE),"--step1-config",str(SETTINGS),"--max-files",str(len(chosen))]
    m.run("pooled-s3",["/bin/bash",str(q.GATE),"--tag","step1_physical_pooled_s3","--skip-exit-code","75","--",*args],record)
    require(m.digest_file(CONFIG)==manifest["run_config_sha256"],"Run configuration changed during processing")
    for filename,(source,initial,digest) in copies.items():
        name=filename[:-4]
        require(m.signature(source.lstat())==m.signature(initial) and m.digest_file(source)==digest,"Original archive changed")
        require(m.digest_file(ROOT/"completed"/name/filename)==digest,"Archived input differs")
        m.verify(ROOT,"3",name)
        record("MINGO03 "+name+": Tasks 0–4 and all eight product links verified")
    require(m.digest_file(EVIDENCE/"failed-P095-working"/(ANCHOR+".dat"))==EXPECTED_SHA,"Failed-work evidence changed")
    return [x.stem for x in chosen],len(chosen)

def install(original,count,record):
    require(p.cron()==original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron changed")
    require(not (m.CRON/"maintenance-hold").exists(),"Maintenance hold")
    spec={"activation_enabled":True,"stations":{str(n):({"enabled":True,"root":str(ROOT),
          "run_config":str(CONFIG),"step1_config":str(SETTINGS),"minimum_free_bytes":p.RESERVE,
          "max_files":count} if n==3 else {"enabled":False}) for n in range(5)}}
    r.atomic_write(PROFILE,m.yaml.safe_dump(spec,sort_keys=False).encode())
    launcher=m.LAUNCH/"reconstruct-s3.sh"
    require(not launcher.exists() and not launcher.is_symlink(),"Existing station 3 launcher")
    lock=q.LOCK/"guide_raw_to_corrected_s3.lock"
    require(not lock.is_symlink() and (not lock.exists() or lock.is_file()),"Invalid station cron lock")
    cmd=["/usr/bin/env","-u","PYTHONPATH","DATAFLOW_ROOT="+str(p.PROD),"PYTHON_BIN="+str(p.PY),
         "PATH="+str(p.PY.parent)+":/usr/local/bin:/usr/bin:/bin","MPLBACKEND=Agg","PYTHONDONTWRITEBYTECODE=1",
         "/bin/bash",str(q.WRAPPER),str(q.LOG/"STAGE_1/EVENT_DATA/guide_raw_to_corrected_3.log"),
         "--","/usr/bin/flock","-n",str(lock),"/bin/bash",str(q.GATE),"--tag","step1_v3_s3",
         "--skip-exit-code","75","--","/bin/bash",str(q.GUIDE),"-s","3","--operations-config",str(PROFILE)]
    r.atomic_write(launcher,("#!/bin/bash\nset -eu\nexec "+shlex.join(cmd)+"\n").encode())
    subprocess.run(["/bin/bash","-n",str(launcher)],check=True)
    m.run("qualified-cron-s3",["/bin/bash",str(launcher)],record)
    require(p.cron()==original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Concurrent cron change")
    candidate=r.validate(original+("* * * * * /bin/bash "+shlex.quote(str(launcher))+" # mingo-physical-step1-3\n").encode())
    (RUN/"crontab.original").write_bytes(original)
    (RUN/"crontab.candidate").write_bytes(candidate)
    r.atomic_write(m.CRON/r.DESIRED,candidate)
    rc=subprocess.run(["/usr/bin/python3","-B",str(m.CRON/"reconcile_cron.py"),"--state",str(m.CRON)],capture_output=True,timeout=30).returncode
    require(rc==0 and p.cron()==candidate==r.private_read(m.CRON/r.APPLIED),"Reconciler installation not verified")
    record("MINGO03 reconstruction schedule installed through add_to_crontab.info")

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    m.RUN=RUN
    q.RUN=RUN
    started=time.monotonic()
    status=2
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            require(p.capture(["git","rev-parse","HEAD"]).decode().strip()==p.INSTALLED,"Principal changed")
            require(not p.capture(["git","status","--porcelain","--untracked-files=no"]).strip(),"Tracked changes")
            original=p.cron()
            require(original==r.private_read(m.CRON/r.DESIRED)==r.private_read(m.CRON/r.APPLIED),"Cron desired/applied/live differ")
            require(not (m.CRON/"maintenance-hold").exists(),"Maintenance hold")
            active=[l for l in original.splitlines() if p.active(l)]
            require(all(sum(marker in l for l in active)==1 for marker in
                        (b"# mingo-physical-step1-1",b"# mingo-physical-step1-2",b"# mingo-bounded-native-cycle")),"Expected recovered schedule")
            require(not any(b"# mingo-physical-step1-3" in l for l in active),"Station3 already scheduled")
            require(not any(p.contains(l,p.SCI+p.MAINT) for l in active),"Unexpected direct science/maintenance route")
            require(not any(b"/legacy/COIN_TRIGGER/TASK_0/" in l for l in p.capture(["ps","-eo","pid=,args="]).splitlines()),"Legacy Task0 writer active")
            try:
                m.probe_stations(record)
                remote_writer(record)
            except Exception as exc:
                record("Remote observation blocked: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
            status=1
            names,count=recover(record)
            install(original,count,record)
            expected={"1":"mi0126343145302","2":"mi0226299081755","3":ANCHOR}
            fresh=m.dashboard(expected,record)
            if not fresh:
                q.dashboard_refresh(p.cron(),record)
                fresh=m.dashboard(expected,record)
            require(fresh,"Dashboard does not yet expose all verified canaries")
            status=0
        except Exception as exc:
            record("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no estimator relaxation, original archive deletion or remote modification.")
    return status

if __name__=="__main__": raise SystemExit(main())
