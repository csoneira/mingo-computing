"""P112: read-only rendered-browser qualification using P111 cache evidence."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import threading
import time
from http.server import ThreadingHTTPServer

from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.server import handler

WORK=Path("/home/mingo/mingo-workspace/development/scratch")
RUN=WORK/"P112/run_001"
SOURCE=WORK/"P111/run_001"
PRODUCTS=("raw","cleaned","calibrated","listed","fitted","selftrigger_raw","fitted_science")
NAMES={0:"mi0015274000000",1:"mi0126350235321"}
STAMP="2026-12-17T13:08:25Z"

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def write(path,data):
    path.write_text(json.dumps(data,allow_nan=False),encoding="utf-8")

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s): print(s,file=out,flush=True)
        status=1
        http=None
        worker=None
        try:
            from playwright.sync_api import sync_playwright
            cache=RUN/"cache"
            cache.mkdir()
            entries=[]
            source_hashes={}
            summaries={}
            for station in (0,1):
                for product in PRODUCTS:
                    src=SOURCE/f"{station}_{product}.json"
                    raw=src.read_bytes()
                    source_hashes[src]=hashlib.sha256(raw).hexdigest()
                    summary=json.loads(raw)
                    require(summary["normalization"]=="rate_density_v1","Unexpected P111 cache version")
                    key=f"{station}_{product}_archive"
                    (cache/(key+".json")).write_bytes(raw)
                    summaries[(station,product)]=summary
                    entries.append(dict(key=key,station=station,product=product,acquisition=NAMES[station],
                                        acquisition_time=STAMP,execution_time=STAMP))
            def fixture(kind):
                h=dict(kind="density",edges=[0,1,3],counts=[20,10],n_valid=30,n_inactive=0,n_nonfinite=0,
                       mean=1,median=1,normalization="rate_density_v1",bin_widths=[1,2],
                       rate_density=[2,.5],selected_rate_hz=3,ordinate_unit="Hz/ns")
                s=dict(normalization="rate_density_v1",param_hashes=[],exposure=dict(exposure_seconds=10,
                       exposure_basis="task0_parsed_acquisition_span",exposure_is_measured_live_time=False,
                       unavailable_reason=None),histograms={"fixture_tot":dict(unit="ns",populations={"POS":h})})
                if kind=="missing":
                    s["exposure"].update(exposure_seconds=None,unavailable_reason="Fixture missing exposure")
                    h.update(rate_density=None,selected_rate_hz=None)
                if kind=="legacy":
                    s["normalization"]="legacy"
                if kind=="discrete":
                    h.update(kind="discrete",categories=[1,3],category_rate_hz=[2,1],ordinate_unit="Hz")
                    s["histograms"]["fixture_tot"]["unit"]="unit"
                return s
            for i,kind in enumerate(("density","missing","legacy","discrete"),90):
                key=f"fixture_{kind}"
                write(cache/(key+".json"),fixture(kind))
                entries.append(dict(key=key,station=i,product="fixture",acquisition=kind,
                                    acquisition_time=STAMP,execution_time=STAMP))
            write(cache/"index.json",dict(index=entries,updated=STAMP,errors=[],execution=[],calibration=[],
                                         simulation=[],parameters=[],built=len(entries),reused=0))
            http=ThreadingHTTPServer(("127.0.0.1",0),handler(cache))
            worker=threading.Thread(target=http.serve_forever,daemon=True)
            worker.start()
            url=f"http://127.0.0.1:{http.server_port}"
            with sync_playwright() as pw:
                executable=Path(pw.chromium.executable_path)
                fallback=next((x for x in (shutil.which("chromium"),shutil.which("chromium-browser"),
                                            shutil.which("google-chrome")) if x),None)
                require(executable.is_file() or fallback,"No existing Chromium executable; no installation authorized")
                kwargs={} if executable.is_file() else {"executable_path":fallback}
                browser=pw.chromium.launch(headless=True,timeout=15000,**kwargs)
                try:
                    record("Browser: "+browser.version)
                    page=browser.new_page(viewport={"width":1440,"height":1000})
                    page.set_default_timeout(5000)
                    errors=[]
                    external=[]
                    page.on("pageerror",lambda e: errors.append(str(e)))
                    def route(request_route):
                        if request_route.request.url.startswith(url+"/"):
                            request_route.continue_()
                        else:
                            external.append(request_route.request.url)
                            request_route.abort()
                    page.route("**/*",route)
                    page.goto(url+"/",wait_until="domcontentloaded")
                    page.wait_for_function("document.querySelector('#station').options.length > 1")
                    page.get_by_role("button",name="Histograms",exact=True).click()
                    panel=page.locator("#main .panel")
                    controls=page.locator("#main .controls select")
                    def ready():
                        page.wait_for_function("document.querySelector('#main .panel')?.textContent.includes('Rates use original recorded exposure')")
                    def station(value):
                        page.locator("#station").select_option(str(value))
                        ready()
                    def cells():
                        return panel.locator("table tr").nth(1).locator("td").all_text_contents()
                    def check_real(st,product):
                        summary=summaries[(st,product)]
                        options=[(v,p,h,rec) for v,rec in summary["histograms"].items()
                                 for p,h in rec["populations"].items()]
                        # Prefer a nonempty finite spectrum; the simulated self-trigger may be empty.
                        v,p,h,rec=next((x for x in options if x[2]["n_valid"]>0),options[0])
                        controls.nth(0).select_option(product)
                        ready()
                        controls.nth(3).select_option(v)
                        controls.nth(4).select_option(p)
                        row=cells()
                        require(int(row[0])==st and int(row[2])==h["n_valid"],"Wrong rendered population")
                        require(float(row[5])==summary["exposure"]["exposure_seconds"],"Wrong rendered exposure")
                        require(row[6]==summary["exposure"]["exposure_basis"] and row[7]=="false",
                                "Wrong exposure provenance")
                        require(math.isclose(float(row[8]),h["selected_rate_hz"],rel_tol=1e-12,abs_tol=1e-12)
                                and row[9]=="available","Wrong selected rate")
                        if h["n_valid"]:
                            label=("Rate" if h["kind"]=="discrete" else "Rate density")+" ["+h["ordinate_unit"]+"]"
                            require(label in panel.locator("svg text").all_text_contents(),"Wrong rendered unit")
                        record(f"Archive station {st} {product}: {v}/{p}, n={h['n_valid']}, exposure={row[5]}, rate={row[8]}")
                    for st in (0,1):
                        station(st)
                        for product in PRODUCTS:
                            check_real(st,product)
                    station(90)
                    require("Rate density [Hz/ns]" in panel.locator("svg text").all_text_contents(),"Density label")
                    require(cells()[8:10]==["3","available"],"Fixture selected rate")
                    path=panel.locator("svg g path").get_attribute("d")
                    xy=[float(x) for x in re.findall(r"[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?",path,re.I)]
                    expected=[78,24,362,24,362,284,930,284]
                    require(len(xy)==len(expected) and all(math.isclose(a,b,abs_tol=1e-7) for a,b in zip(xy,expected)),
                            "Rendered SVG does not match independent unequal-width fixture")
                    page.screenshot(path=str(RUN/"density.png"))
                    controls.nth(5).select_option("log")
                    require(panel.locator("svg g path").count()==1,"Log spectrum unavailable")
                    panel.locator(".legend input").uncheck()
                    require(panel.locator("svg g").evaluate("(e)=>getComputedStyle(e).display")=="none","Legend toggle failed")
                    for st,reason in ((91,"Fixture missing exposure"),(92,"Old summary; rate cache rebuild required")):
                        station(st)
                        require(panel.locator("svg").count()==0 and cells()[8]=="—" and cells()[9]==reason,
                                "Unavailable/legacy rate incorrectly plotted")
                    station(93)
                    require("Rate [Hz]" in panel.locator("svg text").all_text_contents(),"Discrete rate label")
                    require(panel.locator("svg g circle").count()==2,"Discrete categories not rendered")
                    page.screenshot(path=str(RUN/"discrete.png"))
                    require(not errors and not external,f"Browser errors={errors}; external requests={external}")
                    record("Fixture tests passed: unequal widths and SVG coordinates; log scale; legend; missing exposure; legacy cache; discrete categories.")
                finally:
                    browser.close()
            require(all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in source_hashes.items()),
                    "P111 source evidence changed")
            record("14 archive views and four controlled fixtures rendered; P111 evidence unchanged.")
            status=0
        except Exception as exc:
            record("Stop: "+type(exc).__name__+": "+str(exc)[:700])
        finally:
            if http:
                http.shutdown()
                http.server_close()
            if worker:
                worker.join(timeout=3)
            record(f"Elapsed {time.monotonic()-start:.3f}s. No package install, installed dashboard/cache update, live refresh, cron edit or scientific rerun.")
        return status

if __name__=="__main__":
    raise SystemExit(main())
