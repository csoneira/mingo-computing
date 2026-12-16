"""P084: recover the actual Error Finder evidence after P083's size-limit failure."""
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
RUN = WORK / "scratch/P084/run_001"
LIMIT = 64 * 1024 * 1024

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

def route_readiness():
    station_base = Path("/home/data/mingo/ESSENTIAL_STEP1_V3")
    stations = {}
    for n in range(5):
        root = station_base / ("MINGO0" + str(n))
        marker = root / (".essential-step1-v3-station-" + str(n))
        stations[str(n)] = {"root_exists": root.is_dir(), "marker_exists": marker.is_file(),
                            "marker_regular": marker.is_file() and not marker.is_symlink(),
                            "root_symlink": root.is_symlink()}
    support = PROD / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES"
    sim = PROD / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
    cron = command("crontab", "-l").stdout.decode(errors="replace").splitlines()
    active = [v for v in cron if v.strip() and not v.lstrip().startswith("#")]
    patterns = {"simulation_cycle": "run_main_simulation_cycle.sh", "step_final": "run_step_final_cron.sh",
                "simulation_ingest": "ingest_simulated_station_data", "reconstruction": "guide_raw_to_corrected",
                "physical_ingest": "ingest_station_data"}
    schedule = {key: {"active": sum(pat in v for v in active),
                      "commented": sum(pat in v and v.lstrip().startswith("#") for v in cron)}
                for key, pat in patterns.items()}
    return {"stations": stations, "schedule": schedule,
            "step1_config": metadata(support / "STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml"),
            "simulation_registry": metadata(sim / "step_final_simulation_params.csv"),
            "simulation_files_directory": (sim / "FILES").is_dir(),
            "publication_journal_exists": (sim / ".step-final-publication.json").exists(),
            "principal_python_available": (PROD / ".venv/bin/python3").is_file()}

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = RUN / "report.md"
    incomplete = False
    with report.open("x", encoding="utf-8") as stream:
        def record(key, value):
            print(key + ": " + json.dumps(value, ensure_ascii=True, sort_keys=True), file=stream, flush=True)
        for key, fn in (("error_finder", errors), ("activation_prerequisites", route_readiness)):
            try:
                record(key, fn())
            except Exception as exc:
                record(key, {"unavailable": type(exc).__name__})
                incomplete = True
        record("elapsed_seconds", round(time.monotonic() - started, 3))
        record("limitations", "No production changes. Catalog observations are not proof of currently active errors. Schedule counts are literal matches, not a system-wide writer exclusion.")
    print(report)
    return int(incomplete)

if __name__ == "__main__":
    raise SystemExit(main())
