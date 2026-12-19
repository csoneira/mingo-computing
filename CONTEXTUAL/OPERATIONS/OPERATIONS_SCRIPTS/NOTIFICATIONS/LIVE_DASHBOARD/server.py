"""Local-only HTTP server: serves precomputed summaries, never source Parquet."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit, parse_qs

STATIC=Path(__file__).resolve().parent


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
            stat=path.stat()
            identity=(stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)
            if identity!=snapshot_identity:
                if path.is_symlink():
                    raise OSError("Invalid snapshot")
                value=json.loads(path.read_bytes())
                if path.stat().st_mtime_ns!=stat.st_mtime_ns:
                    raise OSError("Snapshot changed while reading")
                snapshot_value=value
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
            except (OSError,ValueError,KeyError):
                self.send_error(503,"Snapshot unavailable; run refresh")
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
