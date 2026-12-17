"""P118: upgrade the existing dashboard on 8765, with its existing worker and reconciler."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"CONTEXTUAL/CONFIG/SETUP"))
import reconcile_cron as r
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD import upgrade_live_dashboard as u
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.runtime_sources import load_config

RUN=Path("/home/mingo/mingo-workspace/development/scratch/P118/run_001")
STATE=Path("/home/mingo/mingo-computing/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/cron-reconcile")
OLD="29c711da0832efc458a75e4deb9b8c4e0884322e"
NEW="48b49afd299901ed98e4e99d5fd63bbac6a164a8"
OLD_HTML="48554f349d5a5c3162f075e607957ceb2f03615c0592b04681fbf3e7978629b8"
D=u.D
# P067 worker inventory predates runtime_sources.py; P069 changed HTML only.
OLD_FILES=tuple(name for name in u.FILES if name!=D+"runtime_sources.py")
SHARED="PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/"
FILES=tuple(dict.fromkeys((*u.FILES,D+"recorded_exposure.py",SHARED+"histogram_rates.py",
                           SHARED+"reconstruction_raw_parser.py",SHARED+"reconstruction_artifact.py")))

def require(cond,msg):
    if not cond: raise RuntimeError(msg)

def cron_state():
    return (r.read_cron(),r.private_read(STATE/r.DESIRED),r.private_read(STATE/r.APPLIED))

def lock(path):
    fd=os.open(path,os.O_NOFOLLOW|os.O_RDWR|os.O_NONBLOCK)
    try:
        require(os.fstat(fd).st_uid==os.getuid(),"Lock owner differs")
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return os.fdopen(fd,"r+b")
    except BaseException:
        os.close(fd);raise

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    status=1
    with (RUN/"report.md").open("x") as out:
        def log(s): print(s,file=out,flush=True)
        try:
            require(os.getuid()!=0 and Path.home()==u.HOME,"Require existing MINGO user")
            require(sys.executable.startswith(str(u.HOME/"mingo-workspace/development/environment/venv/")),"Require existing interpreter")
            for path in (u.APP,u.APP/"cache",STATE): u.private_dir(path)
            old=u.APP/("worker-src-"+OLD);target=u.APP/("worker-src-"+NEW)
            u.private_dir(old)
            require(not target.exists() and not target.is_symlink(),"Candidate worker already exists; preserve")
            env=u.runtime_env()
            for name in ("server.py","watchdog.py"):
                require(u.regular_bytes(u.APP/name)==u.source_bytes(NEW,D+name),"Existing HTTP service differs from qualified code")
            html0=u.regular_bytes(u.APP/"index.html",1024*1024)
            served=u.http("/",1024*1024)
            log("Current installed HTML SHA256="+u.sha(html0)+"; served SHA256="+u.sha(served))
            require(u.sha(html0)==OLD_HTML and served==html0,"Existing served HTML differs from verified P069; no overwrite")
            for name in OLD_FILES:
                require(u.regular_bytes(old/name)==u.source_bytes(OLD,name),"Old pinned worker differs from P067")
            log("Verified existing P069 HTML and P067 worker inventory")
            config=u.regular_bytes(old/"live-config.json",256*1024)
            load_config(old/"live-config.json")
            require(shutil.disk_usage(u.APP).free>=5368709120,"Dashboard disk reserve insufficient")
            require(u.regular_bytes(STATE/"reconcile_cron.py",1024*1024)==(ROOT/"CONTEXTUAL/CONFIG/SETUP/reconcile_cron.py").read_bytes(),"Installed reconciler differs")
            with lock(STATE/"reconcile.lock"):
                require(not (STATE/"maintenance-hold").exists() and not (STATE/"maintenance-hold").is_symlink(),"Existing maintenance hold")
                original,desired,applied=cron_state()
                require(original==desired==applied,"Existing dashboard schedule has drift")
                candidate=r.validate(u.replacement_cron(original,u.cron_line(old,env),u.cron_line(target,env)))
                u.write_new(RUN/"crontab.original",original)
                u.write_new(RUN/"crontab.candidate",candidate)
                u.write_new(RUN/"index.html.original",html0)
                target.mkdir(mode=0o700)
                for name in FILES:
                    dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True)
                    u.write_new(dest,u.source_bytes(NEW,name))
                u.write_new(target/"live-config.json",config)
                check=subprocess.run([sys.executable,"-B","-c","from "+u.MOD+".live_worker import refresh; assert callable(refresh)"],
                     cwd=target,env=env,capture_output=True,timeout=30)
                u.write_new(RUN/"import.log",check.stdout+check.stderr)
                require(check.returncode==0,"Candidate worker import failed; private log retained")
                from datetime import datetime, timezone
                original_html=u.source_bytes(NEW,D+"index.html")
                marker=b'<small id="fresh">'
                require(original_html.count(marker)==1,"Unexpected HTML anchor")
                label=('<small id="deployment">Dashboard source '+NEW[:12]+' · installation UTC '+datetime.now(timezone.utc).isoformat()+'</small><br>').encode()
                html=original_html.replace(marker,label+marker,1)
                u.write_new(RUN/"index.html.candidate",html)
                changed=False
                try:
                    with lock(u.APP/"cache/.refresh.lock"):
                        u.no_old_worker(old)
                        require(cron_state()==(original,)*3 and u.regular_bytes(u.APP/"index.html")==html0,"Installation changed during staging")
                        u.write_new(RUN/"index.json.original",u.regular_bytes(u.APP/"cache/index.json"))
                        r.atomic_write(STATE/r.DESIRED,candidate)
                        changed=True
                        require(r.reconcile(STATE)=="installed" and cron_state()==(candidate,)*3,"Dashboard cron reconciliation failed")
                    u.no_old_worker(old)
                    # Same low-priority worker, cache, source config and per-minute schedule.
                    # Do not terminate an active writer to meet an agent time budget.
                    with (RUN/"refresh.log").open("xb") as stream:
                        rc=subprocess.run(u.worker_command(target)+["--initial"],cwd=target,env=env,stdout=stream,stderr=subprocess.STDOUT).returncode
                    log("Existing dashboard initial refresh exit="+str(rc))
                    require(rc==0,"Initial refresh failed; private log retained")
                    snapshot=json.loads(u.http("/api/index",u.MAX_INDEX))
                    require(snapshot.get("version")==2 and isinstance(snapshot.get("index"),list) and snapshot["index"],"Rate-aware cache not published")
                    require(not snapshot.get("errors"),"Initial snapshot reports errors")
                    verified=0
                    available=0
                    for entry in snapshot["index"][:12]:
                        summary=json.loads(u.http("/api/summary?"+urlencode({"key":entry["key"]}),u.MAX_INDEX))
                        require(summary.get("normalization")=="rate_density_v1","Sampled summary lacks rate normalization")
                        verified+=1
                        if (summary.get("exposure") or {}).get("exposure_seconds"):
                            available+=1
                    require(verified and available,"No sampled summary with verified recorded exposure")
                    require(cron_state()==(candidate,)*3 and u.regular_bytes(u.APP/"index.html")==html0,"Installation changed before HTML publication")
                    u.atomic_replace(u.APP/"index.html",html)
                    require(u.http("/",1024*1024)==html,"Updated HTML not served")
                    require(cron_state()==(candidate,)*3,"Unexpected cron change")
                    log("Verified served revision="+NEW+"; HTML SHA256="+u.sha(html))
                    log("Rate-aware index rows="+str(len(snapshot["index"]))+"; sampled summaries="+str(verified)+"; exposure available="+str(available))
                    log("Same localhost:8765; server/watchdog unchanged; same cache/config/cadence; only dashboard worker pin updated")
                    status=0
                except BaseException:
                    if u.regular_bytes(u.APP/"index.html")==html:
                        u.atomic_replace(u.APP/"index.html",html0)
                        log("Restored original HTML")
                    elif u.regular_bytes(u.APP/"index.html")!=html0:
                        log("Unexpected external HTML change; not overwritten")
                    if changed:
                        current,desired,applied=cron_state()
                        if (current,desired,applied)==(candidate,)*3:
                            r.atomic_write(STATE/r.DESIRED,original)
                            require(r.reconcile(STATE)=="installed" and cron_state()==(original,)*3,"Dashboard schedule rollback unresolved")
                            log("Restored original dashboard schedule")
                        elif (current,desired,applied)==(original,candidate,original):
                            r.atomic_write(STATE/r.DESIRED,original)
                            require(cron_state()==(original,)*3,"Dashboard desired rollback unresolved")
                            log("Restored original desired schedule")
                        elif (current,desired,applied)!=(original,)*3:
                            log("Unexpected external cron state; no overwrite; manual review required")
                    log("Cache products and private backup retained; original worker can republish on its usual tick")
                    raise
        except Exception as exc:
            log("Stop: "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
        finally:
            log(f"Elapsed {time.monotonic()-started:.3f}s; no browser installation, alternative server, reconstruction or DAQ change.")
    return status

if __name__=="__main__": raise SystemExit(main())
