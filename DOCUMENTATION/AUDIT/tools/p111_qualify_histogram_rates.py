"""P111: qualify rate-density summaries from completed real and simulated acquisitions."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD import refresh as d
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.recorded_exposure import parse_recorded_exposure
import p105_observe_recurring as observation

RUN=observation.p.WORK/"scratch/P111/run_001"
ROOT=observation.p.ROOT
MOD="CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD"
EXAMPLES=((0,"mi0015274000000"),(1,"mi0126350235321"))
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    status=1
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):print(s,file=out,flush=True)
        try:
            # Brief observation of the three changed schedules, not a second manual run.
            for label in ("simulation","archive1","database2","database4"):
                observation.log_report(label,observation.LOGS[label],record)
            for station in ("0","1","2","4"):
                observation.observe_station(station,record)
            result=subprocess.run([sys.executable,"-B","-m","unittest",MOD+".tests.test_dashboard"],cwd=ROOT,
                                  capture_output=True,text=True,timeout=120)
            record("Dashboard tests: "+result.stderr[-3500:])
            require(result.returncode==0,"Dashboard tests failed")
            html=(ROOT/MOD.replace(".","/")/"index.html").read_text()
            script="\n".join(re.findall(r"<script[^>]*>(.*?)</script>",html,re.S))
            require(bool(script) and "h.counts[i]/(h.n_valid" not in script,"Legacy normalization present")
            (RUN/"dashboard.js").write_text(script)
            subprocess.run(["node","--check",str(RUN/"dashboard.js")],check=True)
            record("JavaScript syntax passed; rendered browser qualification still pending.")
            start=time.monotonic()
            total=0
            for station,name in EXAMPLES:
                root=observation.m.BASE/f"MINGO0{station}"
                dat=root/"completed"/name/(name+".dat")
                parsed,evidence=parse_recorded_exposure(dat,station)
                seconds=evidence["exposure_seconds"]
                del parsed
                memo={}
                for product in d.PRODUCTS:
                    view=d.PublishedProduct(root,station,name,product,exposure_cache=memo)
                    summary=d.summarize(view,product,100)
                    exp=summary["exposure"]
                    require(exp["exposure_seconds"]==seconds,f"{station}/{product}: unavailable or inconsistent exposure: {exp['unavailable_reason']}")
                    require(exp["exposure_is_measured_live_time"] is False,"Incorrect measured live-time claim")
                    for variable,recorded in summary["histograms"].items():
                        for population,h in recorded["populations"].items():
                            count=sum(h["counts"])
                            require(count==h["n_valid"],"Count conservation")
                            target=count/seconds
                            actual=sum(h["category_rate_hz"]) if h["kind"]=="discrete" else sum(x*w for x,w in zip(h["rate_density"],h["bin_widths"]))
                            require(math.isclose(actual,target,rel_tol=1e-12,abs_tol=1e-12),"Rate integral mismatch")
                            require(math.isclose(h["selected_rate_hz"],target,rel_tol=1e-12,abs_tol=1e-12),"Selected rate mismatch")
                            total+=1
                    view.verify_unchanged()
                    d.write_json(RUN/f"{station}_{product}.json",summary)
                    record(f"Station {station} {product}: rows={summary['n_rows']}, exposure={seconds}s, basis={exp['exposure_basis']}, variables={len(summary['histograms'])}")
            record(f"Verified {total} population histograms, 14 summaries, unchanged sources, elapsed {time.monotonic()-start:.3f}s")
            status=0
        except Exception as exc:
            record("Stop: "+type(exc).__name__+": "+str(exc)[:500])
        record("No installed dashboard update, cache deletion, scientific rerun, cron edit or station SSH.")
    return status
if __name__=="__main__":raise SystemExit(main())
