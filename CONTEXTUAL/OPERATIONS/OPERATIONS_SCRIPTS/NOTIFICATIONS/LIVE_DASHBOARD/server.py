"""Local-only HTTP server: serves precomputed summaries, never source Parquet."""
import argparse
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
from threading import Lock
from urllib.parse import urlsplit, parse_qs

STATIC=Path(__file__).resolve().parent
if str(STATIC) not in sys.path:
    sys.path.insert(0,str(STATIC))
from metadata_explorer import catalog as metadata_catalog, plot as metadata_plot, quality as metadata_quality, search_columns as metadata_columns, filter_snapshots
from control_view import operations as control_operations, inventory as stage0_inventory, inventory_timeline as stage0_timeline, filter_settings, task2_gate, read_regular
from acquisition_view import detail as acquisition_detail
from copernicus_view import LOCATIONS as COPERNICUS_LOCATIONS, result as copernicus_result
from log_view import catalog as log_catalog, detail as log_detail
from queue_intake import authorized as queue_authorized, status as queue_status, submit as queue_submit
from config_editor import load as config_load, update as config_update, history as config_history
from task_config_drafts import list_files as task_config_list, load as task_config_load, change as task_config_change, change_fields as task_config_change_fields
PRINCIPAL=Path("/home/mingo/mingo-computing")
SUMMARY=PRINCIPAL/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/SEARCH_FOR_ERRORS/ERROR_SUMMARIES/operational_summary.txt"
LOG_ROOT=PRINCIPAL/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS"
LOGS={
    "stage0_queue":"ANCILLARY/DASHBOARD_STAGE0_QUEUE/queue.log",
    "database_2":"MAIN_ANALYSIS/STAGE_0/REPROCESSING/database_delivery_2.log",
    "database_4":"MAIN_ANALYSIS/STAGE_0/REPROCESSING/database_delivery_4.log",
    "reconstruction_0":"MAIN_ANALYSIS/STAGE_1/EVENT_DATA/guide_raw_to_corrected_0.log",
    "reconstruction_1":"MAIN_ANALYSIS/STAGE_1/EVENT_DATA/guide_raw_to_corrected_1.log",
    "reconstruction_2":"MAIN_ANALYSIS/STAGE_1/EVENT_DATA/guide_raw_to_corrected_2.log",
    "reconstruction_3":"MAIN_ANALYSIS/STAGE_1/EVENT_DATA/guide_raw_to_corrected_3.log",
}
DIAGNOSTIC=re.compile(r"\b(?:error|warn(?:ing)?|failed|exception|traceback|fatal)\b",re.I)
SENSITIVE=re.compile(r"password|passwd|secret|credential|bearer|authorization|api[_ -]?key|token|private.key|cookie|https?://|@",re.I)


def diagnostic_summary():
    if SUMMARY.is_symlink() or not SUMMARY.is_file() or SUMMARY.stat().st_size>32768:
        raise OSError("Compact Error Finder summary unavailable")
    lines=SUMMARY.read_text(errors="replace").splitlines()
    safe="\n".join("[sensitive line omitted]" if SENSITIVE.search(line) else line for line in lines)+"\n"
    return {"updated_unix":SUMMARY.stat().st_mtime,"summary":safe,
            "logs":list(LOGS)}


def diagnostic_tail(key):
    if key not in LOGS:
        raise KeyError(key)
    path=LOG_ROOT/LOGS[key]
    if path.is_symlink() or not path.is_file():
        raise OSError("Selected cron log unavailable")
    with path.open("rb") as stream:
        stream.seek(max(0,path.stat().st_size-65536))
        lines=stream.read(65536).decode(errors="replace").splitlines()
    result=[]
    for line in lines:
        if not DIAGNOSTIC.search(line):
            continue
        if SENSITIVE.search(line):
            result.append("[sensitive line omitted]")
            continue
        line=re.sub(r"/[^\s'\"<>]+","<PATH>",line)
        result.append(" ".join(line.split())[:300])
    status_path=LOG_ROOT.parent/"CRON_STATUS"/Path(LOGS[key]).with_suffix(".csv")
    latest_status=None
    if status_path.is_file() and not status_path.is_symlink():
        raw,_=read_regular(status_path,4096)
        records=list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
        if len(records)==1 and {"started_at_utc","finished_at_utc","exit_code","status"} <= set(records[0]):
            latest_status={name:records[0][name] for name in ("started_at_utc","finished_at_utc","exit_code","status")}
    return {"key":key,"updated_unix":path.stat().st_mtime,"latest_status":latest_status,"lines":result[-60:]}


def handler(cache):
    # The producer keeps one atomic snapshot. Parse it once per replacement;
    # browsers fetch only the section they open.
    snapshot_lock=Lock()
    snapshot_identity=None
    snapshot_value=None
    overview_keys=("version","updated","index","mode","source_scope","deferred",
                   "inventory","stale_stations","unavailable","execution_latest",
                   "execution_sources","station_coverage","station_queue_state","errors","built","reused",
                   "limits","runtime_provenance")
    view_keys={"execution":"execution","calibration":"calibration",
               "simulation":"simulation","parameters":"parameters"}

    def snapshot():
        nonlocal snapshot_identity,snapshot_value
        path=cache/"index.json"
        with snapshot_lock:
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            with os.fdopen(fd,"rb") as stream:
                stat=os.fstat(stream.fileno())
                identity=(stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)
                raw=stream.read() if identity!=snapshot_identity else None
            if identity!=snapshot_identity:
                snapshot_value=json.loads(raw)
                snapshot_identity=identity
            return snapshot_value

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                if self.headers.get("Host","").split(":")[0] not in ("localhost","127.0.0.1"):
                    self.send_error(403); return
                url=urlsplit(self.path)
                if url.path=="/":
                    data=(STATIC/"index.html").read_bytes()
                    mime="text/html; charset=utf-8"
                elif url.path=="/api/index":
                    current=snapshot()
                    data=json.dumps({key:current[key] for key in overview_keys if key in current},
                                    separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/connectivity":
                    path=cache/"connectivity.json"
                    if path.is_symlink():
                        self.send_error(404); return
                    data=path.read_bytes() if path.is_file() else b'{"observed_at_unix":null,"stations":[]}'
                    mime="application/json"
                elif url.path=="/api/diagnostics":
                    data=json.dumps(diagnostic_summary(),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/log-tail":
                    key=parse_qs(url.query).get("key",[""])[0]
                    if key not in LOGS:
                        self.send_error(404); return
                    data=json.dumps(diagnostic_tail(key),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/metadata-catalog":
                    query=parse_qs(url.query)
                    station=query.get("station",[""])[0]
                    task=query.get("task",[""])[0]
                    if station not in {str(i) for i in range(5)} or task not in {str(i) for i in range(6)}:
                        self.send_error(400); return
                    data=json.dumps({"files":metadata_catalog(station=int(station),task=int(task))},separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/metadata-columns":
                    query=parse_qs(url.query,keep_blank_values=True)
                    station=query.get("station",[""])[0]
                    task=query.get("task",[""])[0]
                    if station not in {str(i) for i in range(5)} or task not in {str(i) for i in range(6)}:
                        self.send_error(400); return
                    data=json.dumps(metadata_columns(int(station),int(task),query.get("kind",[""])[0],
                                                     query.get("search",[""])[0]),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/task2-filter-snapshots":
                    query=parse_qs(url.query)
                    station=query.get("station",[""])[0]
                    if station not in {str(i) for i in range(5)}:
                        self.send_error(400); return
                    data=json.dumps(filter_snapshots(int(station),query.get("acquisition",[])),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/metadata-qa":
                    station=parse_qs(url.query).get("station",[""])[0]
                    if station not in {str(i) for i in range(5)}:
                        self.send_error(400); return
                    data=json.dumps(metadata_quality(int(station)),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/operations":
                    data=json.dumps(control_operations(),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/station-locations":
                    data=json.dumps(COPERNICUS_LOCATIONS,separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/copernicus":
                    query=parse_qs(url.query,keep_blank_values=True)
                    station=query.get("station",[""])[0]
                    if station not in {str(i) for i in range(1,5)}:
                        self.send_error(400); return
                    data=json.dumps(copernicus_result(int(station),start=query.get("start",[""])[0],
                                                      end=query.get("end",[""])[0]),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/log-catalog":
                    data=json.dumps(log_catalog(),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/log-detail":
                    query=parse_qs(url.query,keep_blank_values=True)
                    data=json.dumps(log_detail(query.get("key",[""])[0],
                                               search=query.get("search",[""])[0],
                                               errors_only=query.get("errors",["0"])[0]=="1"),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/editable-config":
                    name=parse_qs(url.query).get("name",[""])[0]
                    data=json.dumps(config_load(name),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/config-history":
                    name=parse_qs(url.query).get("name",[""])[0]
                    data=json.dumps(config_history(name),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/task-config-list":
                    data=json.dumps(task_config_list(),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/task-config":
                    name=parse_qs(url.query).get("name",[""])[0]
                    data=json.dumps(task_config_load(name),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/filter-config":
                    query=parse_qs(url.query)
                    station=query.get("station",[""])[0]
                    task=query.get("task",[""])[0]
                    if station not in {str(i) for i in range(5)} or task not in {str(i) for i in range(1,5)}:
                        self.send_error(400); return
                    data=json.dumps(filter_settings(int(station),int(task)),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/task2-gate":
                    station=parse_qs(url.query).get("station",[""])[0]
                    if station not in {str(i) for i in range(5)}:
                        self.send_error(400); return
                    data=json.dumps(task2_gate(int(station)),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/stage0-inventory":
                    query=parse_qs(url.query,keep_blank_values=True)
                    station=query.get("station",[""])[0]
                    page=query.get("page",["1"])[0]
                    limit=query.get("limit",["50"])[0]
                    if station not in {str(i) for i in range(1,5)} or not page.isdecimal() or not limit.isdecimal():
                        self.send_error(400); return
                    value=stage0_inventory(int(station),page=int(page),limit=int(limit),
                                           start=query.get("start",[""])[0],end=query.get("end",[""])[0],
                                           search=query.get("search",[""])[0],state=query.get("state",["all"])[0])
                    data=json.dumps(value,separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/stage0-timeline":
                    station=parse_qs(url.query).get("station",[""])[0]
                    if station not in {str(i) for i in range(1,5)}:
                        self.send_error(400); return
                    data=json.dumps(stage0_timeline(int(station)),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/acquisition-detail":
                    query=parse_qs(url.query)
                    station=query.get("station",[""])[0]
                    if station not in {str(i) for i in range(1,5)}:
                        self.send_error(400); return
                    data=json.dumps(acquisition_detail(int(station),query.get("acquisition",[""])[0]),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/queue-status":
                    station=parse_qs(url.query).get("station",[""])[0]
                    if station not in {str(i) for i in range(1,5)}:
                        self.send_error(400); return
                    data=json.dumps(queue_status(int(station)),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/metadata-plot":
                    query=parse_qs(url.query)
                    station=query.get("station",[""])[0]
                    task=query.get("task",[""])[0]
                    kind=query.get("kind",[""])[0]
                    column=query.get("column",[""])[0]
                    if station not in {str(i) for i in range(5)} or task not in {str(i) for i in range(6)} or len(column)>160:
                        self.send_error(400); return
                    data=json.dumps(metadata_plot(int(station),int(task),kind,column),separators=(",",":")).encode()
                    mime="application/json"
                elif url.path.startswith("/api/view/") and url.path.count("/")==3:
                    name=url.path.rsplit("/",1)[-1]
                    if name not in view_keys:
                        self.send_error(404); return
                    current=snapshot()
                    if name=="calibration":
                        rows=current.get("calibration",[])
                        catalog=sorted({(str(r["station"]),r["family"],r["coefficient"]) for r in rows})
                        query=parse_qs(url.query,keep_blank_values=True)
                        station=query.get("station",["1"])[0]
                        if station not in {str(i) for i in range(5)}:
                            self.send_error(400); return
                        families=sorted({family for s,family,_ in catalog if s==station})
                        family=query.get("family",[""])[0]
                        if family not in families:
                            family=families[0] if families else ""
                        coefficients=sorted({c for s,f,c in catalog if s==station and f==family})
                        coefficient=query.get("coefficient",[""])[0]
                        if coefficient not in coefficients:
                            coefficient=coefficients[0] if coefficients else ""
                        selected=[r for r in rows if str(r["station"])==station and
                                  r["family"]==family and r["coefficient"]==coefficient]
                        value={"updated":current["updated"],"calibration":selected,
                               "catalog":catalog,"selection":{"station":station,"family":family,
                                                         "coefficient":coefficient}}
                    else:
                        value={"updated":current["updated"],name:current.get(view_keys[name],[])}
                    data=json.dumps(value,separators=(",",":")).encode()
                    mime="application/json"
                elif url.path=="/api/summary":
                    key=parse_qs(url.query).get("key",[""])[0]
                    index=snapshot()
                    if key not in {r["key"] for r in index["index"]} or not key.replace("_","").isalnum():
                        self.send_error(404); return
                    path=cache/(key+".json")
                    if path.is_symlink():
                        self.send_error(404); return
                    data=path.read_bytes()
                    mime="application/json"
                else:
                    self.send_error(404); return
                self.send_response(200)
                self.send_header("Content-Type",mime)
                self.send_header("Content-Length",str(len(data)))
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(data)
            except (OSError,ValueError,KeyError,UnicodeError,csv.Error):
                self.send_error(503,"Snapshot unavailable; run refresh")

        def do_POST(self):
            if self.path not in ("/api/queue-one","/api/editable-config","/api/task-config-draft") or self.headers.get("Host","").split(":")[0] not in ("localhost","127.0.0.1"):
                self.send_error(404); return
            origin=self.headers.get("Origin","")
            if origin not in ("http://localhost:8765","http://127.0.0.1:8765") or self.headers.get("Content-Type")!="application/json":
                self.send_error(403); return
            if not queue_authorized(self.headers.get("X-Operator-Key","")):
                self.send_error(403); return
            length=self.headers.get("Content-Length","")
            maximum={"/api/queue-one":256,"/api/editable-config":4096,"/api/task-config-draft":160000}[self.path]
            if not length.isdecimal() or not 1<=int(length)<=maximum:
                self.send_error(400); return
            try:
                body=json.loads(self.rfile.read(int(length)))
                if self.path=="/api/queue-one":
                    if not isinstance(body,dict) or set(body) not in ({"station"},{"station","acquisition"}) or type(body["station"]) is not int or ("acquisition" in body and not isinstance(body["acquisition"],str)):
                        self.send_error(400); return
                    result=queue_submit(body["station"],body.get("acquisition"))
                    code=202 if result["accepted"] else 409
                elif self.path=="/api/editable-config":
                    if not isinstance(body,dict) or set(body)!={"name","sha256","fields","save"}:
                        self.send_error(400); return
                    try:
                        result=config_update(body["name"],body["sha256"],body["fields"],commit=body["save"])
                        code=200
                    except ValueError as exc:
                        result={"error":str(exc)}
                        code=409
                else:
                    if not isinstance(body,dict) or set(body) not in ({"name","base_sha256","draft_sha256","text","save"},{"name","base_sha256","draft_sha256","edits","save"}):
                        self.send_error(400); return
                    try:
                        if "edits" in body:
                            result=task_config_change_fields(body["name"],body["base_sha256"],body["draft_sha256"],body["edits"],save=body["save"])
                        else:
                            result=task_config_change(body["name"],body["base_sha256"],body["draft_sha256"],body["text"],save=body["save"])
                        code=200
                    except ValueError as exc:
                        result={"error":str(exc)}
                        code=409
                data=json.dumps(result,separators=(",",":")).encode()
                self.send_response(code)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(data)))
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.end_headers()
                self.wfile.write(data)
            except (OSError,ValueError,KeyError,UnicodeError,json.JSONDecodeError):
                self.send_error(503,"Queue admission unavailable")
    return Handler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",required=True,type=Path)
    p.add_argument("--port",type=int,default=8765)
    a=p.parse_args()
    if not 1024<=a.port<=65535 or a.cache.is_symlink():
        p.error("Invalid port or cache")
    cache=a.cache.resolve(strict=True)
    if not (cache/"index.json").is_file() or (cache/"index.json").is_symlink():
        p.error("Run refresh before starting server")
    with ThreadingHTTPServer(("127.0.0.1",a.port),handler(cache)) as server:
        print(f"Dashboard: http://127.0.0.1:{a.port}",flush=True)
        server.serve_forever()


if __name__=="__main__":
    main()
