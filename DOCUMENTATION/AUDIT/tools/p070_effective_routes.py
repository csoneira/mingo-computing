"""P070: compare effective branch/runtime/data routes without activating jobs."""
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import time
from itertools import islice
from p059_physical_replay import REPO, WORKSPACE

PROD=Path("/home/mingo/mingo-computing")
APP=Path("/home/mingo/.local/share/mingo-dashboard")
RUN=WORKSPACE/"development/scratch/P070/run_001"
ROOT=Path("/home/data/mingo/ESSENTIAL_STEP1_V3")
SIM="PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
STATIONS="PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
RUNTIME="CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME"
MAX=512*1024
KEYS=("DATAFLOW_ROOT","MASTER_STAGE_ROOT","PYTHON_BIN","DATAFLOW_PATHS_CONFIG","STEP1_OPERATIONS_CONFIG","MINGO_STEP1_OPERATIONS_CONFIG")
PATTERNS={"generation":("run_main_simulation_cycle","run_step_final_cron"),
          "ingress":("ingest_simulated_station_data",),
          "reconstruction":("guide_raw_to_corrected","guide_step1.py"),
          "dashboard":("mingo-dashboard-refresh",)}


def regular(path,limit=MAX):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:
        raise ValueError("File unavailable or outside read bound")
    with path.open("rb") as stream:
        raw=stream.read(limit+1)
    if len(raw)>limit:
        raise ValueError("Read bound exceeded")
    return raw


def info(path):
    if not path.exists():
        return {"present":False,"symlink":path.is_symlink()}
    s=path.stat()
    return dict(present=True,resolved=str(path.resolve()),symlink=path.is_symlink(),
                directory=path.is_dir(),bytes=s.st_size,
                mtime=datetime.fromtimestamp(s.st_mtime,timezone.utc).isoformat())


def git(path,*args):
    p=subprocess.run(["git","-C",str(path),*args],capture_output=True,timeout=5,
                     env=dict(os.environ,GIT_OPTIONAL_LOCKS="0"),check=False)
    return p.stdout.decode().strip() if p.returncode==0 else None


def route(path):
    p=Path(path).expanduser().resolve()
    for label,root in (("development",REPO.resolve()),("principal",PROD.resolve()),("canonical external",ROOT.resolve()),("private dashboard",APP.resolve())):
        if p==root or root in p.parents:
            return label
    return "other external"


def yaml_config(path):
    import yaml
    doc=yaml.safe_load(regular(path))
    if not isinstance(doc,dict):
        raise ValueError("Expected configuration mapping")
    return doc


def path_config(root,path):
    doc=yaml_config(path)
    chosen=Path(str(doc.get("repo_root") or root)).expanduser()
    if not chosen.is_absolute():
        chosen=root/chosen
    return {"path":str(path),"repo_root":str(chosen.resolve()),"route":route(chosen),
            "override_present":bool(doc.get("repo_root"))}


def cron_summary(raw):
    lines=raw.decode("utf-8",errors="replace").splitlines()
    active=[x for x in lines if x.strip() and not x.lstrip().startswith("#")]
    values={}
    for line in active:
        m=re.fullmatch(r"\s*("+ "|".join(KEYS)+r")\s*=\s*[\"']?(/[A-Za-z0-9_./-]+)[\"']?\s*",line)
        if m:
            values[m[1]]=m[2]
    counts={}
    for kind,needles in PATTERNS.items():
        subset=[line for line in active if any(n in line for n in needles)]
        counts[kind]={"active":len(subset),
            "principal_literal":sum(str(PROD) in x for x in subset),
            "development_literal":sum(str(REPO) in x for x in subset),
            "root_variable":sum("$DATAFLOW_ROOT" in x or "$MASTER_STAGE_ROOT" in x for x in subset),
            "gated":sum("run-job.sh" in x for x in subset),
            "canonical":sum("--canonical-" in x or "STEP1_OPERATIONS_CONFIG" in x for x in subset)}
    return {"literal_path_assignments":values,"jobs":counts,
            "note":"No shell evaluation; unresolved variables not assumed."}


def profile_summary(path):
    doc=yaml_config(path)
    stations=doc.get("stations",{})
    out={}
    for s,row in stations.items():
        if str(s) not in tuple(str(i) for i in range(5)) or not isinstance(row,dict):
            continue
        result={"enabled":row.get("enabled")}
        for key in ("root","simulation_registry","run_config","step1_config"):
            val=row.get(key)
            if isinstance(val,str) and Path(val).is_absolute():
                result[key]={"path":val,"route":route(val),"present":Path(val).exists()}
        if "root" in result:
            result["matches_dashboard_root"]=Path(result["root"]["path"]).resolve()==(ROOT/f"MINGO0{s}").resolve()
        out[str(s)]=result
    return {"path":str(path),"activation_enabled":doc.get("activation_enabled"),"stations":out}


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    status=0
    with (RUN/"report.md").open("x") as stream:
        def record(key,value):
            line=key+": "+json.dumps(value,sort_keys=True,default=str)
            print(line,flush=True)
            print(line,file=stream,flush=True)
        def observe(key,fn):
            try:
                value=fn()
                record(key,value)
                return value
            except Exception as exc:
                record(key,{"unavailable":type(exc).__name__})
                return None

        for root in (PROD,REPO):
            label=route(root)
            record(label+" checkout",{"path":str(root),"branch":git(root,"branch","--show-current"),
                "revision":git(root,"rev-parse","HEAD"),"toplevel":git(root,"rev-parse","--show-toplevel")})
            observe(label+" path config",lambda:path_config(root,root/"CONTEXTUAL/CONFIG/config_paths.yaml"))
            for name,path in (
                ("production-enabled gate",root/RUNTIME/"SETUP/production-enabled"),
                ("checkout interpreter",root/".venv/bin/python3"),
                ("producer registry",root/SIM/"step_final_simulation_params.csv"),
                ("producer FILES",root/SIM/"FILES"),
                ("simulation owner",root/STATIONS/"MINGO00/STAGE_0/SIMULATION/.canonical-step1-owner.json"),
                ("legacy reconstruction task5 metadata",root/STATIONS/"MINGO00/STAGE_1/EVENT_DATA/STEP_1/TASK_5/METADATA/task_5_metadata_execution.csv")):
                observe(label+" "+name,lambda:info(path))
        record("development interpreter",info(Path(sys.executable)))
        for s in range(5):
            root=ROOT/f"MINGO0{s}"
            record(f"dashboard fixed station {s}",dict(root=str(root),present=root.is_dir(),
                marker=(root/f".essential-step1-v3-station-{s}").is_file()))
        shell_paths={k:v for k in KEYS if (v:=os.environ.get(k)) and Path(v).is_absolute()}
        record("current shell path variables (not cron environment)",shell_paths)
        user_cron=subprocess.run(["crontab","-l"],capture_output=True,timeout=5,check=False)
        user_summary=observe("installed user cron",lambda:cron_summary(user_cron.stdout)) if user_cron.returncode==0 else None
        record("user cron exit",user_cron.returncode)
        # Exact standard system crontab; do not read other users' private spool.
        system_summary=observe("system /etc/crontab",lambda:cron_summary(regular(Path("/etc/crontab"))))
        def cron_d():
            totals={kind:0 for kind in PATTERNS}
            scanned=0
            with os.scandir("/etc/cron.d") as entries:
                for entry in islice(entries,33):
                    scanned+=1
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    if entry.stat(follow_symlinks=False).st_size>MAX:
                        continue
                    summary=cron_summary(regular(Path(entry.path)))
                    for kind in totals:
                        totals[kind]+=summary["jobs"][kind]["active"]
            return {"active_matching_entries":totals,"entries_examined":scanned,"capped":scanned>32}
        observe("system cron.d bounded route counts",cron_d)
        for args in (["systemctl","list-timers","--all","--no-pager","--no-legend"],["systemctl","--user","list-timers","--all","--no-pager","--no-legend"]):
            def timers():
                p=subprocess.run(args,capture_output=True,timeout=5,check=False)
                return {"exit":p.returncode,"matching_lines":sum(any(k in x.lower() for k in (b"mingo",b"dataflow",b"simulation")) for x in p.stdout.splitlines())}
            observe("timer inventory "+("user" if "--user" in args else "system"),timers)
        candidates=dict(shell_paths)
        for summary in (system_summary,user_summary):
            if summary:
                candidates.update(summary["literal_path_assignments"])
        if "DATAFLOW_PATHS_CONFIG" in candidates:
            observe("explicit paths override",lambda:path_config(PROD,Path(candidates["DATAFLOW_PATHS_CONFIG"])))
        profiles={candidates[k] for k in ("STEP1_OPERATIONS_CONFIG","MINGO_STEP1_OPERATIONS_CONFIG") if k in candidates}
        for path in sorted(profiles):
            observe("explicit operational profile",lambda:profile_summary(Path(path)))
        record("explicit profile candidates",len(profiles))
        if user_cron.returncode==0:
            pins=set(re.findall(rb"worker-src-([a-f0-9]{40})",b"\n".join(x for x in user_cron.stdout.splitlines() if b"mingo-dashboard-refresh" in x and not x.lstrip().startswith(b"#"))))
            if len(pins)==1:
                pin=next(iter(pins)).decode()
                def dashboard():
                    cfg=json.loads(regular(APP/("worker-src-"+pin)/"live-config.json"))
                    return {"worker_revision":pin,"inputs":{key:{"path":cfg[key],"route":route(cfg[key]),"present":Path(cfg[key]).is_file()}
                         if isinstance(cfg.get(key),str) and Path(cfg[key]).is_absolute() else {"configured":False}
                         for key in ("simulation_times","registry","mesh")}}
                observe("installed dashboard simulation routes",dashboard)
            else:
                record("dashboard worker pin",{"unique":False,"count":len(pins)})
        record("elapsed_seconds",round(time.monotonic()-start,3))
        record("limits","No activation, sourcing shell config, changing environment, writing config, switching checkouts, reading acquisition payloads or remote SSH. Other users' private crontabs not accessible; unresolved schedules remain unknown.")
    return status


if __name__=="__main__":
    raise SystemExit(main())
