"""P083: collect actionable current operational errors and served dashboard health."""
import collections
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.request import build_opener, ProxyHandler

WORK = Path("/home/mingo/mingo-workspace/development")
PROD = Path("/home/mingo/mingo-computing")
APP = Path("/home/mingo/.local/share/mingo-dashboard")
ERR = PROD / "CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/SEARCH_FOR_ERRORS/ERROR_SUMMARIES"
RUN = WORK / "scratch/P083/run_001"
LIMIT = 16 * 1024 * 1024

def command(*args):
    return subprocess.run(args, capture_output=True, timeout=8, check=True,
                          env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))

def bounded(path, limit=LIMIT):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or nonregular input")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Input exceeds bound")
    return raw

def metadata(path):
    if not path.is_file() or path.is_symlink():
        return {"available": False}
    s = path.stat()
    return {"bytes": s.st_size, "mtime_utc": datetime.fromtimestamp(s.st_mtime, timezone.utc).isoformat(),
            "age_seconds": round(time.time() - s.st_mtime)}

def sanitized(value):
    """Use normalized diagnostics, not raw log samples, credentials or data rows."""
    s = str(value).replace("\n", " ").replace("\r", " ")
    if re.search(r"password|passwd|secret|credential|bearer|authorization|api[_ -]?key|token|private.key|cookie|https?://|@", s, re.I):
        return "[withheld: potentially sensitive diagnostic]"
    s = re.sub(r"(?<![A-Za-z0-9])/(?:[A-Za-z0-9_.+~-]+/)*[A-Za-z0-9_.+~-]+", "<PATH>", s)
    s = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<IP>", s)
    s = re.sub(r"\b[0-9a-fA-F]{24,}\b", "<ID>", s)
    s = re.sub(r"(['\"])(?:(?!\1).){1,300}\1", "<VALUE>", s)
    return s[:360]

def source_label(value):
    s = str(value)
    # Only a basename of a recognized log/status file, no raw command or path.
    label = s.rsplit("/", 1)[-1]
    if re.fullmatch(r"[A-Za-z0-9_.-]{1,100}\.(?:log|jsonl|csv|txt)", label):
        return label
    return "<source>"

def errors():
    issue = json.loads(bounded(ERR / "issue_catalog.json"))
    trace = json.loads(bounded(ERR / "traceback_catalog.json"))
    if not isinstance(issue, dict) or not isinstance(trace, dict):
        raise ValueError("Unexpected catalog schema")
    rows = [v for v in issue.values() if isinstance(v, dict)]
    rows.sort(key=lambda v: str(v.get("last_seen", "")), reverse=True)
    by_severity = collections.Counter(str(v.get("severity", "unknown")) for v in rows)
    # Select recent ERRORs and recent warnings separately; do not let old frequent
    # connectivity issues obscure newly observed failures.
    selected = []
    for severity in ("ERROR", "WARN"):
        selected.extend(v for v in [r for r in rows if r.get("severity") == severity][:12])
    findings = []
    for v in selected:
        sources = v.get("source_counts", {})
        if not isinstance(sources, dict):
            sources = {}
        findings.append(dict(severity=v.get("severity"), category=sanitized(v.get("category")),
            signature=sanitized(v.get("signature")), first_seen=sanitized(v.get("first_seen")),
            last_seen=sanitized(v.get("last_seen")), occurrences=v.get("occurrences"),
            sources=[{"log": source_label(k), "count": n} for k,n in
                     sorted(sources.items(), key=lambda item: int(item[1]), reverse=True)[:3]]))
    # Tracebacks are historical (first_seen only). Publish repository-relative
    # Python frames and terminal exception class, not source lines or raw values.
    traces = []
    recent = sorted((v for v in trace.values() if isinstance(v, dict)),
                    key=lambda v: str(v.get("first_seen", "")), reverse=True)[:12]
    for v in recent:
        tb = str(v.get("traceback", ""))
        frames = []
        for path, line in re.findall(r'File "([^"\n]+)", line (\d+)', tb):
            match = re.search(r"((?:PIPELINE|CONTEXTUAL)/[A-Za-z0-9_./-]+\.py)$", path)
            if match:
                frames.append({"file": match[1], "line": int(line)})
        terminal = tb.strip().splitlines()[-1] if tb.strip() else ""
        traces.append(dict(first_seen=sanitized(v.get("first_seen")),
                           source=source_label(v.get("source_log")),
                           terminal=sanitized(terminal), frames=frames[-4:]))
    return {"issue_signatures": len(rows), "severity_counts": dict(by_severity),
            "traceback_signatures": len(trace), "recent_issues": findings, "recent_tracebacks": traces}

def http(endpoint, limit=LIMIT):
    with build_opener(ProxyHandler({})).open("http://127.0.0.1:8765" + endpoint, timeout=5) as response:
        raw = response.read(limit + 1)
        if response.status != 200 or len(raw) > limit:
            raise RuntimeError("Unexpected response")
        return raw

def snapshot(raw):
    s = json.loads(raw)
    updated = datetime.fromisoformat(s["updated"].replace("Z", "+00:00"))
    counts = {k: len(s[k]) if isinstance(s.get(k), list) else None for k in
              ("index", "execution", "execution_latest", "execution_sources", "calibration", "simulation", "parameters")}
    return {"updated": updated.isoformat(), "age_seconds": round((datetime.now(timezone.utc)-updated).total_seconds()),
            "counts": counts, "errors": [sanitized(v) for v in s.get("errors", [])[:8]],
            "unavailable": [k for k in s.get("unavailable", []) if k in ("simulation_times", "registry", "mesh")],
            "coverage": [{"station": v.get("station"), "state": sanitized(v.get("coverage_state"))}
                         for v in s.get("station_coverage", []) if isinstance(v, dict)][:5],
            "execution_sources": [{"station": v.get("station"), "task": v.get("task"), "state": sanitized(v.get("state"))}
                                  for v in s.get("execution_sources", []) if isinstance(v, dict)][:25]}

def scheduler():
    cron = command("crontab", "-l").stdout.decode(errors="replace")
    lines = [v for v in cron.splitlines() if v.strip() and not v.lstrip().startswith("#")]
    worker = [v for v in lines if "mingo-dashboard-refresh" in v]
    return {"active_lines": len(lines), "dashboard_refresh": len(worker),
            "dashboard_watchdog": sum("mingo-dashboard-watchdog" in v for v in lines),
            "dashboard_pin": sorted(set(re.findall(r"worker-src-([a-f0-9]{40})", "\n".join(worker)))),
            "reconstruction_entries": sum(bool(re.search(r"guide_raw_to_corrected|guide_step1\.py|\.step1_operations", v)) for v in lines),
            "simulation_entries": sum(bool(re.search(r"run_step_final_cron|MINGO_DIGITAL_TWIN|run_step\.sh", v)) for v in lines),
            "error_finder_entries": sum("error_finder.py" in v for v in lines)}

def dashboard_tail():
    path = APP / "refresh.log"
    if not path.is_file() or path.is_symlink():
        return {"available": False}
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - 32768))
        lines = stream.read(32768).decode(errors="replace").splitlines()
    matched = [sanitized(v) for v in lines if re.search(r"(?:Error|Exception|Traceback|failed|Permission denied)", v)]
    return {"file": metadata(path), "recent_diagnostic_lines": matched[-8:]}

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    report = RUN / "report.md"
    incomplete = False
    with report.open("x", encoding="utf-8") as stream:
        def record(key, value):
            print(key + ": " + json.dumps(value, ensure_ascii=True, sort_keys=True), file=stream, flush=True)
        def observe(key, fn):
            nonlocal incomplete
            try:
                record(key, fn())
            except Exception as exc:
                record(key, {"unavailable": type(exc).__name__})
                incomplete = True
        record("scope", "Read-only operational triage; existing products layout; no cutover or production writes.")
        observe("installed_revision", lambda: command("git", "-C", str(PROD), "rev-parse", "HEAD").stdout.decode().strip())
        observe("catalog_metadata", lambda: {n: metadata(ERR / n) for n in
                ("issue_catalog.json", "traceback_catalog.json", "cron_issue_typologies.log", "cron_tracebacks.log")})
        observe("error_finder", errors)
        observe("scheduler", scheduler)
        observe("dashboard_http_html", lambda: {"served": True, "bytes": len(http("/", 1024 * 1024))})
        observe("dashboard_served_snapshot", lambda: snapshot(http("/api/index")))
        observe("dashboard_refresh_log", dashboard_tail)
        record("elapsed_seconds", round(time.monotonic() - start, 3))
        record("limitations", "Catalog last_seen reflects scanner observations; no assertion of ongoing failure from old errors alone. HTTP snapshot may be stale. Diagnostic exit measures observation completeness, not production health.")
    print(report)
    return int(incomplete)

if __name__ == "__main__":
    raise SystemExit(main())
