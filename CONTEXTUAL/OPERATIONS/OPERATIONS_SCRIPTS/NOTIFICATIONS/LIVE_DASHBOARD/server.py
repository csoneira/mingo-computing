"""Local-only HTTP server: serves precomputed summaries, never source Parquet."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

STATIC=Path(__file__).resolve().parent


def handler(cache):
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
                    data=(cache/"index.json").read_bytes()
                    mime="application/json"
                elif url.path=="/api/summary":
                    key=parse_qs(url.query).get("key",[""])[0]
                    index=json.loads((cache/"index.json").read_bytes())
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
