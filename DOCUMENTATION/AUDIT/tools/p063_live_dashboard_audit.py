"""P063: bounded read-only central-host dashboard and processing-route inventory.

No source execution, cron changes, station SSH, queue traversal or source-data reads.
One loopback HTTP request per endpoint may produce ordinary server access logs.
Only the private scratch report is written.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from datetime import datetime, timezone
from urllib.request import build_opener, ProxyHandler

from p059_physical_replay import REPO, WORKSPACE

PROD=Path("/home/mingo/mingo-computing")
APP=Path("/home/mingo/.local/share/mingo-dashboard")
STATION_BASE=Path("/home/data/mingo/ESSENTIAL_STEP1_V3")
RUN=WORKSPACE/"development/scratch/P063/run_001"
D="CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/"
ERRORS=PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/SEARCH_FOR_ERRORS/ERROR_SUMMARIES"
MAX_JSON=16*1024*1024


def command(*args):
    return subprocess.run(args,capture_output=True,timeout=8,check=False,
                          env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",LC_ALL="C"))


def git(root,*args):
    result=command("git","-C",str(root),*args)
    if result.returncode:
        return None
    return result.stdout.decode("utf-8").strip()


def bounded(path,limit=MAX_JSON):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or nonregular file")
    with path.open("rb") as stream:
        data=stream.read(limit+1)
    if len(data)>limit:
        raise ValueError("File exceeds audit bound")
    return data


def file_info(path):
    if path.is_symlink():
        return {"state":"symlink"}
    if not path.is_file():
        return {"state":"missing"}
    s=path.stat()
    return {"state":"regular","bytes":s.st_size,
            "age_seconds":round(time.time()-s.st_mtime,1)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def matches_ref(path,source,ref):
    if not ref:
        return None
    result=command("git","-C",str(REPO),"show",ref+":"+source)
    if result.returncode:
        return None
    return bounded(path)==result.stdout


def snapshot_info(data,expected_scope):
    snap=json.loads(data)
    updated=datetime.fromisoformat(snap["updated"].replace("Z","+00:00"))
    if updated.tzinfo is None:
        raise ValueError("Snapshot timestamp lacks offset")
    fields=("index","execution","execution_latest","execution_sources","calibration","simulation","parameters")
    counts={k:len(snap[k]) if isinstance(snap.get(k),list) else None for k in fields}
    coverage={}
    for station in range(5):
        coverage[str(station)]={k:sum(1 for row in snap[k] if row.get("station")==station)
          for k in ("index","execution","execution_latest","calibration") if isinstance(snap.get(k),list)}
    return {"updated":updated.isoformat(),"age_seconds":round((datetime.now(timezone.utc)-updated).total_seconds(),1),
            "mode":snap.get("mode"),"scope_matches_fixed_marked_roots":snap.get("source_scope")==expected_scope,
            "counts":counts,"coverage":coverage,"error_count":len(snap.get("errors",[])),
            "stale_stations":snap.get("stale_stations",[]),
            "unavailable_source_keys":[k for k in snap.get("unavailable",[]) if k in ("simulation_times","registry","mesh")],
            "execution_source_states":[{"station":x.get("station"),"task":x.get("task"),"state":x.get("state")} for x in snap.get("execution_sources",[])],
            "latest_incomplete":sum(1 for x in snap.get("execution_latest",[]) if isinstance(x.get("completion"),(int,float)) and 0<=x["completion"]<1),
            "latest_legacy_failure":sum(1 for x in snap.get("execution_latest",[]) if x.get("completion")==-1)}


def literal_profiles(cron):
    # Inspect literal absolute values only. Never source or evaluate cron text.
    values=set(re.findall(r'(?:MINGO_STEP1_OPERATIONS_CONFIG|STEP1_OPERATIONS_CONFIG)\s*=\s*["\']?(/[A-Za-z0-9_./-]+)',cron))
    return sorted(values)


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    report=RUN/"report.md"
    incomplete=False
    with report.open("x",encoding="utf-8") as stream:
        def record(key,value):
            line=key+": "+json.dumps(value,sort_keys=True,default=str)
            print(line,flush=True)
            print(line,file=stream,flush=True)

        def observe(key,fn):
            nonlocal incomplete
            try:
                value=fn()
                record(key,value)
                return value
            except Exception as exc:
                incomplete=True
                # Avoid publishing exception messages containing local private data.
                record(key,{"unavailable":type(exc).__name__})
                return None

        record("audit",{"utc":datetime.now(timezone.utc).isoformat(),"revision":git(REPO,"rev-parse","HEAD"),
                        "scope":"read-only central host; no production changes; no station SSH"})
        # Error Finder first; no raw messages or full traceback contents in report.
        for name in ("cron_issue_typologies.log","cron_tracebacks.log","issue_catalog.json","traceback_catalog.json"):
            path=ERRORS/name
            def error_summary():
                out=file_info(path)
                if name.endswith(".json") and out["state"]=="regular" and out["bytes"]<=4*1024*1024:
                    catalog=json.loads(bounded(path,4*1024*1024))
                    out["top_level_entries"]=len(catalog) if isinstance(catalog,(dict,list)) else None
                    if isinstance(catalog,dict):
                        out["collection_sizes"]={k:len(v) for k,v in catalog.items()
                           if k in ("issues","tracebacks","records","entries","sources") and isinstance(v,(dict,list))}
                return out
            observe("Error Finder "+name,error_summary)

        refs={branch:git(REPO,"rev-parse","refs/remotes/origin/"+branch) for branch in ("develop","test","main")}
        record("fetched refs",refs)
        def checkout(root):
            return {"exists":root.is_dir(),"resolved":str(root.resolve()),
                    "toplevel":git(root,"rev-parse","--show-toplevel"),
                    "branch":git(root,"branch","--show-current"),
                    "head":git(root,"rev-parse","HEAD"),
                    "git_common_dir":git(root,"rev-parse","--path-format=absolute","--git-common-dir")}
        production=observe("production checkout",lambda:checkout(PROD))
        development=observe("independent checkout",lambda:checkout(REPO))
        record("checkout isolation",{
            "separate_paths":not (PROD.resolve()==REPO.resolve() or PROD.resolve() in REPO.resolve().parents or REPO.resolve() in PROD.resolve().parents),
            "separate_git_dirs":bool(production and development and production["git_common_dir"] and development["git_common_dir"] and production["git_common_dir"]!=development["git_common_dir"]),
            "production_matches_remote_main":bool(production and production["head"] and production["head"]==refs["main"]),
            "development_matches_remote_develop":bool(development and development["head"] and development["head"]==refs["develop"]),
            "test_role":"remote ref only; no dedicated runtime verified"})
        for a,b in (("main","test"),("test","develop")):
            result=command("git","-C",str(REPO),"merge-base","--is-ancestor",refs[a],refs[b]) if refs[a] and refs[b] else None
            record("ancestry "+a+" -> "+b,None if result is None or result.returncode not in (0,1) else result.returncode==0)

        cron_result=observe("cron availability",lambda:{"exit":command("crontab","-l").returncode})
        cron=""
        if cron_result and cron_result["exit"]==0:
            res=command("crontab","-l")
            if res.returncode==0:
                cron=res.stdout.decode("utf-8",errors="replace")
        active=[x for x in cron.splitlines() if x.strip() and not x.lstrip().startswith("#")]
        worker_lines=[x for x in active if "mingo-dashboard-refresh" in x]
        watchdog_lines=[x for x in active if "mingo-dashboard-watchdog" in x]
        recon=[x for x in active if "guide_raw_to_corrected" in x or "guide_step1.py" in x or ".step1_operations" in x]
        pin=sorted(set(re.findall(r"worker-src-([a-f0-9]{40})","\n".join(worker_lines))))
        record("scheduler",{"available":bool(cron_result and cron_result["exit"]==0),
            "refresh_entries":len(worker_lines),"watchdog_entries":len(watchdog_lines),"worker_revision_candidates":pin,
            "reconstruction_entries":len(recon),"reconstruction_mentions_development":sum(str(REPO) in x or "mingo-workspace/development" in x for x in recon),
            "reconstruction_mentions_production":sum(str(PROD) in x for x in recon),
            "literal_station_selectors":sorted({int(v) for x in recon for v in re.findall(r"(?:--station|-s)\s+([0-4])(?:\s|$)",x)}),
            "note":"Unresolved variables are not evaluated; counts are not proof of actual route."})
        marked={}
        for station in range(5):
            root=STATION_BASE/f"MINGO0{station}"
            marker=root/f".essential-step1-v3-station-{station}"
            def station_info():
                valid=root.is_dir() and not root.is_symlink() and marker.is_file() and not marker.is_symlink()
                if valid:
                    marked[station]=str(root.resolve())
                return {"root_present":root.is_dir(),"root_symlink":root.is_symlink(),"marker_valid":valid,
                        "metadata":[file_info(root/"metadata"/f"task_{task}.csv") for task in range(5)] if valid else []}
            observe(f"fixed dashboard station {station}",station_info)
        scope=digest(json.dumps(marked,sort_keys=True).encode())
        for i,path in enumerate(literal_profiles(cron)[:5]):
            def profile_info():
                import yaml
                raw=yaml.safe_load(bounded(Path(path),256*1024))
                stations=raw.get("stations",{})
                routes={}
                for label,row in stations.items():
                    if str(label) not in tuple(str(n) for n in range(5)) or not isinstance(row,dict):
                        continue
                    enabled=row.get("enabled")
                    item={"enabled":enabled}
                    if enabled is True and isinstance(row.get("root"),str):
                        root=Path(row["root"])
                        item.update(root_absolute=root.is_absolute(),root_exists=root.is_dir(),
                            matches_dashboard_root=root.is_absolute() and root.resolve()==(STATION_BASE/f"MINGO0{label}").resolve(),
                            overlaps_development=root.is_absolute() and (root.resolve()==WORKSPACE.resolve() or WORKSPACE.resolve() in root.resolve().parents or root.resolve() in WORKSPACE.resolve().parents))
                    routes[str(label)]=item
                return {"activation_enabled":raw.get("activation_enabled"),"routes":routes}
            observe(f"literal operational profile {i+1}",profile_info)

        for name in ("server.py","index.html","watchdog.py"):
            def installed():
                path=APP/name
                out=file_info(path)
                if out["state"]=="regular":
                    out["sha256"]=digest(bounded(path,1024*1024))
                    out["matches"]={k:matches_ref(path,D+name,v) for k,v in refs.items()}
                return out
            observe("installed "+name,installed)
        if len(pin)==1:
            for name in ("refresh.py","live_worker.py"):
                def worker_file():
                    path=APP/("worker-src-"+pin[0])/(D+name)
                    out=file_info(path)
                    if out["state"]=="regular":
                        out["matches_pin"]=matches_ref(path,D+name,pin[0])
                        out["matches_develop"]=matches_ref(path,D+name,refs["develop"])
                    return out
                observe("installed worker "+name,worker_file)
            def config_info():
                cfg=json.loads(bounded(APP/("worker-src-"+pin[0])/"live-config.json",256*1024))
                return {k:{"configured":bool(cfg.get(k)),"regular":bool(isinstance(cfg.get(k),str) and Path(cfg[k]).is_file())}
                        for k in ("simulation_times","registry","mesh")}
            observe("worker configured sources",config_info)
        observe("installed cache",lambda:snapshot_info(bounded(APP/"cache/index.json"),scope))
        def listener():
            res=command("ss","-H","-ltn","sport = :8765")
            if res.returncode:
                raise RuntimeError("Socket inventory unavailable")
            return {"listeners":[x.split()[3] for x in res.stdout.decode().splitlines() if len(x.split())>=5]}
        observe("dashboard listener",listener)
        opener=build_opener(ProxyHandler({}))
        def http(endpoint,limit):
            with opener.open("http://127.0.0.1:8765"+endpoint,timeout=3) as response:
                data=response.read(limit+1)
                if response.status!=200 or len(data)>limit:
                    raise RuntimeError("Unexpected response")
                return data
        def page():
            data=http("/",1024*1024)
            return {"title_present":b"MINGO Live Dashboard" in data,
                    "matches_installed":data==bounded(APP/"index.html",1024*1024),
                    "progress_ui":b"latest task progress" in data,
                    "automatic_overview_poll":b"setInterval" in data,"sha256":digest(data)}
        observe("served HTML",page)
        observe("served index",lambda:snapshot_info(http("/api/index",MAX_JSON),scope))
        record("limitations",["No queue traversal, process mutation, source Parquet reads, SSH, browser rendering or installer execution.",
            "Live service can change during observation. HTTP requests may append ordinary access logs.",
            "Root marker and cron text are evidence of configuration only, not proof of successful station delivery or branch isolation.",
            "Absent sources and unresolved variables require subsequent targeted review. No raw cron lines, profile contents or error messages published."])
        record("elapsed_seconds",round(time.monotonic()-start,3))
    return 2 if incomplete else 0


if __name__=="__main__":
    raise SystemExit(main())
