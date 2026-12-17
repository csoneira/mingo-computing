#!/usr/bin/env python3

"""Scan cron logs and job status records for Tracebacks and operational issues."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
import re
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set, Tuple

def resolve_project_root() -> Path:
    dataflow_root = os.environ.get("DATAFLOW_ROOT")
    if dataflow_root:
        candidate = Path(dataflow_root).expanduser()
        if (candidate / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME").is_dir():
            return candidate

    script_path = Path(__file__).resolve()
    for candidate in script_path.parents:
        if (candidate / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME").is_dir() and (candidate / "PIPELINE" / "MINGO_DIGITAL_TWIN").is_dir():
            return candidate

    parents = script_path.parents
    return parents[3] if len(parents) > 3 else script_path.parent


PROJECT_ROOT = resolve_project_root()
SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SCRIPT_DIR / "error_finder_config.conf"
OUTPUT_DIR = SCRIPT_DIR / "ERROR_SUMMARIES"
OUTPUT_FILE = OUTPUT_DIR / "cron_tracebacks.log"
STATE_FILE = OUTPUT_DIR / "error_finder_state.json"
TRACEBACK_CATALOG_FILE = OUTPUT_DIR / "traceback_catalog.json"
ISSUE_CATALOG_FILE = OUTPUT_DIR / "issue_catalog.json"
ISSUE_REPORT_FILE = OUTPUT_DIR / "cron_issue_typologies.log"

ENTRY_DIVIDER = "# --------------------"
MARKER_PREFIX = "### REVISED BY ERROR_FINDER AT "
TRACEBACK_TRIGGER = "Traceback (most recent call last):"
CRON_OUTPUT_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z \[CRON_OUTPUT\] ?")
TIMESTAMP_PATTERNS = [
    re.compile(r"^\[?\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}"),
    re.compile(r"^[A-Z][a-z]{2} [A-Z][a-z]{2}\s+\d{1,2} \d{2}:\d{2}:\d{2}"),
]
ISSUE_TRIGGER_PATTERNS = [
    re.compile(r"\[(warn|warning|error|err|critical|fatal|panic)\]", re.IGNORECASE),
    re.compile(r"\bwarning\b", re.IGNORECASE),
    re.compile(r"\berror\b", re.IGNORECASE),
    re.compile(r"\bfailed\b", re.IGNORECASE),
    re.compile(
        r"\b(exception|fatal|panic|segmentation fault|permission denied|timed out?|"
        r"runtimeerror|valueerror|keyerror|filenotfounderror|oserror)\b",
        re.IGNORECASE,
    ),
]
CONNECTIVITY_PATTERN = re.compile(
    r"\b(?:unable to establish (?:an? )?ssh connection|"
    r"could not resolve hostname|temporary failure in name resolution|"
    r"network is unreachable|no route to host|"
    r"connection (?:refused|reset|aborted|unexpectedly closed|timed out)|"
    r"connection(?:refused|reset|aborted)error)\b",
    re.IGNORECASE,
)
ISSUE_EXCLUDE_PATTERNS = [
    re.compile(r"\bno (?:new )?tracebacks found\b", re.IGNORECASE),
    re.compile(r"\bno new tracebacks\b", re.IGNORECASE),
    re.compile(r"^-->\s+Cleaning\s+.*/(?:ERROR|ERROR_DIRECTORY)\b", re.IGNORECASE),
    re.compile(r"^Completed/Error directories cleaned:", re.IGNORECASE),
    re.compile(r"^\s*-\s+completed/error directories:", re.IGNORECASE),
]
PATH_PATTERN = re.compile(r"/[^\s'\"]+")
LEVEL_TOKEN_PATTERN = re.compile(
    r"\[(trace|debug|info|notice|warn|warning|error|err|critical|fatal|panic)\]",
    re.IGNORECASE,
)


def is_timestamp_line(line: str) -> bool:
    return any(pattern.match(line) for pattern in TIMESTAMP_PATTERNS)


def load_known_hashes(state_path: Path) -> Set[str]:
    if not state_path.exists():
        return set()
    try:
        with state_path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, dict):
        return set()
    hashes = data.get("known_hashes", [])
    if not isinstance(hashes, list):
        return set()
    return {value for value in hashes if isinstance(value, str)}


def load_state_mapping(state_path: Path, key: str) -> Dict[str, object]:
    if not state_path.exists():
        return {}
    try:
        with state_path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
    except (OSError, json.JSONDecodeError):
        return {}
    value = data.get(key, {}) if isinstance(data, dict) else {}
    return value if isinstance(value, dict) else {}


def save_known_hashes(
    state_path: Path,
    hashes: Set[str],
    *,
    jsonl_offsets: Dict[str, object] | None = None,
    cron_status_events: Dict[str, object] | None = None,
) -> None:
    payload: dict[str, object] = {"known_hashes": sorted(hashes)}
    if jsonl_offsets is not None:
        payload["jsonl_offsets"] = jsonl_offsets
    if cron_status_events is not None:
        payload["cron_status_events"] = cron_status_events
    temporary_path = state_path.with_name(f"{state_path.name}.tmp")
    temporary_path.write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(state_path)


def load_traceback_catalog(catalog_path: Path) -> Dict[str, Dict[str, str]]:
    if not catalog_path.exists():
        return {}
    try:
        with catalog_path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        key: value
        for key, value in data.items()
        if isinstance(key, str) and isinstance(value, dict)
    }


def save_traceback_catalog(catalog_path: Path, catalog: Dict[str, Dict[str, str]]) -> None:
    catalog_path.write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_issue_catalog(catalog_path: Path) -> Dict[str, Dict[str, object]]:
    if not catalog_path.exists():
        return {}
    try:
        with catalog_path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        key: value
        for key, value in data.items()
        if isinstance(key, str) and isinstance(value, dict)
    }


def save_issue_catalog(catalog_path: Path, catalog: Dict[str, Dict[str, object]]) -> None:
    catalog_path.write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def read_lines_after_last_marker(log_path: Path, *, full_scan: bool = False) -> Tuple[List[str], bool]:
    try:
        raw_text = log_path.read_text(encoding="utf-8", errors="ignore")
    except FileNotFoundError:
        return [], False
    lines = raw_text.splitlines()
    if full_scan:
        return lines, False
    last_marker_index = -1
    for idx, line in enumerate(lines):
        if line.startswith(MARKER_PREFIX):
            last_marker_index = idx
    start_index = last_marker_index + 1
    if start_index >= len(lines):
        return [], False
    return lines[start_index:], True


def extract_traceback_ranges(lines: Sequence[str]) -> List[Tuple[int, int]]:
    ranges: List[Tuple[int, int]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if TRACEBACK_TRIGGER in line:
            j = i + 1
            seen_exception_line = False
            while j < len(lines):
                current = lines[j]
                if current.startswith(MARKER_PREFIX):
                    break
                if TRACEBACK_TRIGGER in current:
                    break
                cron_output = CRON_OUTPUT_PREFIX.match(current)
                if is_timestamp_line(current) and not cron_output:
                    break
                payload = current[cron_output.end():] if cron_output else current
                if not payload.strip():
                    j += 1
                    break
                is_indented = payload.startswith((" ", "\t"))
                if not is_indented and seen_exception_line:
                    break
                if not is_indented:
                    seen_exception_line = True
                j += 1
            ranges.append((i, j))
            i = j
        else:
            i += 1
    return ranges


def extract_tracebacks(lines: Sequence[str]) -> List[str]:
    tracebacks: List[str] = []
    for start, end in extract_traceback_ranges(lines):
        block = lines[start:end]
        tracebacks.append("\n".join(block).strip())
    return tracebacks


def should_keep_issue_line(line: str) -> bool:
    lowered = line.strip()
    if not lowered:
        return False
    if lowered.startswith(MARKER_PREFIX):
        return False
    for pattern in ISSUE_EXCLUDE_PATTERNS:
        if pattern.search(lowered):
            return False
    return bool(CONNECTIVITY_PATTERN.search(lowered)) or any(
        pattern.search(lowered) for pattern in ISSUE_TRIGGER_PATTERNS
    )


def normalize_issue_signature(line: str) -> str:
    out = line.strip()
    out = re.sub(r"\b\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:Z| UTC)?\b", "<TS>", out)
    out = PATH_PATTERN.sub("<PATH>", out)
    out = re.sub(r"\b\d+\b", "<N>", out)
    out = re.sub(r"\s+", " ", out)
    return out


def classify_issue_category(text: str) -> str:
    return "connectivity" if CONNECTIVITY_PATTERN.search(text) else "unclassified"


def classify_issue_severity(text: str) -> str:
    if classify_issue_category(text) == "connectivity":
        return "WARN"
    lowered = text.lower()

    # Prefer explicit structured log levels from the line itself.
    levels = [match.group(1).lower() for match in LEVEL_TOKEN_PATTERN.finditer(text)]
    if levels:
        if any(level in {"error", "err", "critical", "fatal", "panic"} for level in levels):
            return "ERROR"
        if any(level in {"warn", "warning"} for level in levels):
            return "WARN"

    if "warning" in lowered:
        return "WARN"
    if any(token in lowered for token in ("error", "failed", "exception", "fatal", "panic")):
        return "ERROR"
    return "WARN"


def extract_issue_lines(lines: Sequence[str]) -> List[str]:
    ranges = extract_traceback_ranges(lines)
    covered = [False] * len(lines)
    for start, end in ranges:
        for idx in range(start, min(end, len(lines))):
            covered[idx] = True

    issues: List[str] = []
    for idx, line in enumerate(lines):
        if covered[idx]:
            continue
        if should_keep_issue_line(line):
            issues.append(line.strip())
    return issues


def extract_structured_issue_lines(lines: Sequence[str]) -> List[str]:
    """Extract warning/error levels from JSONL as well as error text in messages."""
    issues: List[str] = []
    for line in lines:
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            if should_keep_issue_line(line):
                issues.append(line.strip())
            continue
        if not isinstance(payload, dict):
            continue
        level = str(payload.get("level", "")).upper()
        timestamp = str(payload.get("timestamp_utc", ""))
        logger = str(payload.get("logger", ""))
        message = str(payload.get("message", ""))
        rendered = f"{timestamp} [{level}] {logger}: {message}".strip()
        if level in {"WARN", "WARNING", "ERROR", "CRITICAL", "FATAL", "PANIC"}:
            issues.append(rendered)
        elif should_keep_issue_line(rendered):
            issues.append(rendered)
    return issues


def traceback_terminal_line(traceback_text: str) -> str:
    parts = [line.strip() for line in traceback_text.splitlines() if line.strip()]
    if not parts:
        return traceback_text.strip()
    for line in reversed(parts):
        if line == "^":
            continue
        if re.search(r"(error|exception|failed|fatal|panic)", line, re.IGNORECASE):
            return line
    for line in reversed(parts):
        if line != "^":
            return line
    return parts[-1]


def append_marker(log_path: Path, timestamp: str) -> None:
    try:
        with log_path.open("a", encoding="utf-8") as fp:
            fp.write(f"\n{MARKER_PREFIX}{timestamp} ###\n")
    except OSError:
        # Keep scanning resilient even if one log file cannot be written.
        return


def append_entries(entries: Iterable[Tuple[str, str, str, str]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("a", encoding="utf-8") as fp:
        for timestamp, log_name, digest, traceback_text in entries:
            fp.write(f"{ENTRY_DIVIDER}\n")
            fp.write(f"{timestamp} | {log_name} | HASH {digest}\n")
            fp.write(f"{traceback_text}\n\n")


def append_issue_entries(entries: Iterable[Tuple[str, str, str, str, str, str]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with ISSUE_REPORT_FILE.open("a", encoding="utf-8") as fp:
        for timestamp, log_name, severity, digest, signature, sample in entries:
            fp.write(f"{ENTRY_DIVIDER}\n")
            fp.write(f"{timestamp} | {severity} | {log_name} | HASH {digest}\n")
            fp.write(f"CATEGORY: {classify_issue_category(sample)}\n")
            fp.write(f"SIGNATURE: {signature}\n")
            fp.write(f"SAMPLE: {sample}\n\n")


def append_no_error_entry(timestamp: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("a", encoding="utf-8") as fp:
        fp.write(f"{ENTRY_DIVIDER}\n")
        fp.write(f"{timestamp} | NO TRACEBACKS FOUND\n\n")


def append_pending_entry(timestamp: str, pending_counts: Counter) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    total_occurrences = sum(pending_counts.values())
    unique = len(pending_counts)
    with OUTPUT_FILE.open("a", encoding="utf-8") as fp:
        fp.write(f"{ENTRY_DIVIDER}\n")
        fp.write(
            f"{timestamp} | NO NEW TRACEBACKS, BUT STILL THESE TRACEBACKS PENDING: "
            f"{total_occurrences} occurrences across {unique} traceback types\n"
        )
        for digest, count in pending_counts.most_common():
            fp.write(f"  - {digest}: {count} occurrences (see {TRACEBACK_CATALOG_FILE.name})\n")
        fp.write("\n")


def process_log(log_path: Path, *, full_scan: bool = False) -> Tuple[List[str], List[str], bool]:
    lines, has_new_section = read_lines_after_last_marker(log_path, full_scan=full_scan)
    if not lines:
        return [], [], has_new_section
    tracebacks = extract_tracebacks(lines)
    issue_lines = extract_issue_lines(lines)
    return tracebacks, issue_lines, has_new_section


def iter_log_files(log_dir: Path) -> List[Path]:
    """Return all plain and structured cron logs recursively, in stable order."""
    return sorted(
        path
        for pattern in ("*.log", "*.jsonl")
        for path in log_dir.rglob(pattern)
        if path.is_file()
    )


def load_scan_roots(config_path: Path, project_root: Path) -> Tuple[List[Path], List[Path]]:
    """Load recursive log and status directory roots from a small config file."""
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read error-finder config {config_path}: {exc}") from exc
    if not isinstance(config, dict):
        raise SystemExit(f"Error-finder config must be a JSON object: {config_path}")

    def resolve_roots(key: str) -> List[Path]:
        values = config.get(key)
        if not isinstance(values, list) or not values or not all(
            isinstance(value, str) and value.strip() for value in values
        ):
            raise SystemExit(f"Config key '{key}' must be a non-empty list of directory paths")
        roots: List[Path] = []
        for value in values:
            candidate = Path(value).expanduser()
            if not candidate.is_absolute():
                candidate = project_root / candidate
            candidate = candidate.resolve()
            if not candidate.is_dir():
                raise SystemExit(f"Configured {key} directory does not exist: {candidate}")
            if candidate not in roots:
                roots.append(candidate)
        return roots

    return resolve_roots("log_roots"), resolve_roots("status_roots")


def read_jsonl_after_offset(
    path: Path,
    *,
    log_root: Path,
    offsets: Dict[str, object],
    full_scan: bool = False,
) -> Tuple[List[str], Dict[str, object]]:
    """Read complete appended JSONL records without modifying the source log."""
    key = str(path.relative_to(log_root))
    previous = offsets.get(key, {})
    previous = previous if isinstance(previous, dict) else {}
    try:
        with path.open("rb") as handle:
            initial_stat = os.fstat(handle.fileno())
            offset = 0 if full_scan else int(previous.get("offset", 0))
            if previous.get("inode") != initial_stat.st_ino or initial_stat.st_size < offset:
                offset = 0
            handle.seek(offset)
            raw = handle.read()
            complete_end = raw.rfind(b"\n") + 1
            complete = raw[:complete_end]
            new_record = {
                "inode": initial_stat.st_ino,
                "offset": offset + len(complete),
            }
    except (OSError, TypeError, ValueError):
        return [], previous
    lines = complete.decode("utf-8", errors="ignore").splitlines()
    return lines, new_record


def iter_status_files(status_dir: Path) -> List[Path]:
    """Return cron-run CSVs only (identified by their status schema)."""
    files: List[Path] = []
    if not status_dir.is_dir():
        return files
    for path in sorted(status_dir.rglob("*.csv")):
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                header = next(csv.reader(handle), [])
        except (OSError, csv.Error, UnicodeError):
            continue
        if {"started_at_utc", "finished_at_utc", "exit_code", "status"}.issubset(header):
            files.append(path)
    return files


def format_log_label(log_path: Path, root: Path) -> str:
    """Use CRON_LOGS-relative path for unambiguous source identification."""
    try:
        return str(log_path.relative_to(root))
    except ValueError:
        return log_path.name


def update_issue_catalog(
    *,
    catalog: Dict[str, Dict[str, object]],
    now: str,
    log_label: str,
    severity: str,
    signature: str,
    sample: str,
    new_entries: List[Tuple[str, str, str, str, str, str]],
) -> bool:
    digest = hashlib.sha1(signature.encode("utf-8")).hexdigest()
    entry = catalog.get(digest)
    if entry is None:
        catalog[digest] = {
            "severity": severity,
            "category": classify_issue_category(sample),
            "signature": signature,
            "sample": sample,
            "first_seen": now,
            "last_seen": now,
            "first_source_log": log_label,
            "occurrences": 1,
            "source_counts": {log_label: 1},
        }
        new_entries.append((now, log_label, severity, digest, signature, sample))
        return True

    entry["last_seen"] = now
    entry["occurrences"] = int(entry.get("occurrences", 0)) + 1
    src_counts = entry.get("source_counts")
    if not isinstance(src_counts, dict):
        src_counts = {}
    src_counts[log_label] = int(src_counts.get(log_label, 0)) + 1
    entry["source_counts"] = src_counts
    if entry.get("severity") == "WARN" and severity == "ERROR":
        entry["severity"] = "ERROR"
    return True



def compact_family(signature: str) -> str:
    """Presentation grouping only; retain exact catalog keys and samples."""
    value = normalize_issue_signature(signature)
    value = re.sub(r"\bmi0[0-4]\d{8,}\b", "<ACQUISITION>", value, flags=re.I)
    value = re.sub(r"\b[0-9a-f]{24,}\b", "<ID>", value, flags=re.I)
    value = re.sub(r"<N>(?:\.<N>)+", "<N>", value)
    value = re.sub(r"\s+", " ", value).strip()
    if "Cannot resolve STEP <N> trigger lineage" in value:
        if "not found in param_mesh.csv" in value:
            return "STEP 9 trigger lineage: mesh row missing"
        if "selected mesh row has param_set_id" in value:
            return "STEP 9 trigger lineage: parameter-set mismatch"
    if "selected mesh row has param_set_id" in value:
        return "STEP 9 trigger lineage: parameter-set mismatch"
    return value


def _report_text(value, limit=240):
    text = " ".join(str(value).split())
    if re.search(r"password|passwd|secret|credential|bearer|authorization|api[_ -]?key|token|private.key|cookie|https?://|@", text, re.I):
        return "[sensitive text omitted]"
    return text if len(text) <= limit else text[:limit - 3] + "..."


def compact_report(issues, tracebacks, statuses, now, *, limit=12):
    """Bounded current-view report; no catalog mutation or raw samples.

    Counts are historical catalog counts. Last seen is scanner observation,
    not proof that a job is still failing. Traceback catalog has first_seen
    only; do not describe these entries as current incidents.
    """
    from datetime import timedelta
    cutoff = (datetime.strptime(now, "%Y-%m-%d %H:%M:%S UTC")
              - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S UTC")
    groups = {}
    for entry in issues.values():
        if not isinstance(entry, dict):
            continue
        severity = str(entry.get("severity", "unknown"))
        if severity not in ("ERROR", "WARN"):
            continue
        last = str(entry.get("last_seen", ""))
        if last < cutoff:
            continue
        # Do not let generic wrapper/status duplicates obscure root causes.
        signature = str(entry.get("signature", ""))
        if "cron job status failed:" in signature or "[CRON_RUN] status=failed" in signature:
            continue
        family = compact_family(signature)
        key = (severity, family)
        group = groups.setdefault(key, {"last": "", "count": 0, "sources": Counter(), "variants": 0})
        group["last"] = max(group["last"], last)
        group["count"] += int(entry.get("occurrences", 0))
        group["variants"] += 1
        counts = entry.get("source_counts", {})
        if isinstance(counts, dict):
            group["sources"].update({str(k): int(v) for k,v in counts.items()})
    lines = ["MINGO Error Finder | " + now,
             f"Historical catalog: {len(issues)} issue signatures; {len(tracebacks)} traceback signatures.",
             "Issue families observed within 48 h; counts are lifetime counts of included signatures.",
             "Cron wrapper/status duplicates excluded here; latest failed job statuses listed separately."]
    for severity in ("ERROR", "WARN"):
        selected = [(family, group) for (level, family), group in groups.items() if level == severity]
        selected.sort(key=lambda pair: (pair[1]["last"], pair[1]["count"], pair[0]), reverse=True)
        lines.append(f"\n{severity}: {len(selected)} recent families; showing {min(limit,len(selected))}")
        for family, group in selected[:limit]:
            jobs = ", ".join(_report_text(Path(p).name, 70) for p,_ in group["sources"].most_common(2))
            lines.append(f"- {group['last']} | {group['count']} observations / {group['variants']} signatures | {jobs} | {_report_text(family)}")
    failed = []
    for job,event in statuses.items():
        fields = str(event).rsplit("|", 2)
        if len(fields) == 3 and fields[1] == "failed":
            failed.append((fields[0], str(job), fields[2]))
    failed.sort(reverse=True)
    lines.append(f"\nLatest recorded failed cron jobs: {len(failed)}; showing {min(limit,len(failed))} (may be historical).")
    for finished, job, code in failed[:limit]:
        lines.append(f"- {_report_text(finished, 40)} | {_report_text(Path(job).name, 100)} | exit {_report_text(code, 20)}")
    families = {}
    for entry in tracebacks.values():
        if not isinstance(entry, dict):
            continue
        first = str(entry.get("first_seen", ""))
        tb = str(entry.get("traceback", ""))
        family = compact_family(traceback_terminal_line(tb))
        source = str(entry.get("source_log", ""))
        key = (source, family)
        item = families.setdefault(key, {"first": "", "variants": 0})
        item["first"] = max(item["first"], first)
        item["variants"] += 1
    recent = sorted(families.items(), key=lambda pair: (pair[1]["first"],pair[1]["variants"],pair[0]), reverse=True)
    lines.append(f"\nHistorical traceback families: {len(families)}; showing {min(limit,len(recent))} by newest first observation.")
    for (job,family), item in recent[:limit]:
        lines.append(f"- {item['first']} | {item['variants']} signatures | {_report_text(Path(job).name, 80)} | {_report_text(family)}")
    lines.append("\nFull evidence retained in issue_catalog.json, traceback_catalog.json and historical logs.")
    return "\n".join(lines) + "\n"


def write_compact_report(path, issues, tracebacks, statuses, now):
    import tempfile
    report = compact_report(issues, tracebacks, statuses, now)
    # Unique same-directory temp file and atomic replacement for readers.
    fd, temporary = tempfile.mkstemp(prefix=".operational-summary-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(report)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Scan plain/structured cron logs and cron exit-status CSVs for "
            "tracebacks, warnings, and failures."
        ),
    )
    parser.add_argument(
        "--full-scan",
        action="store_true",
        help="Re-scan the complete cron logs, ignoring previous markers and state.",
    )
    parser.add_argument("--summary-only", action="store_true", help="Render existing catalogs without scanning logs.")
    parser.add_argument("--catalog-dir", type=Path, help="Existing catalog directory; summary-only.")
    parser.add_argument("--summary-output", type=Path, help="Explicit summary destination; summary-only.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.summary_only:
        if args.full_scan:
            raise SystemExit("--summary-only and --full-scan are mutually exclusive")
        root = args.catalog_dir or OUTPUT_DIR
        destination = args.summary_output or OUTPUT_DIR / "operational_summary.txt"
        required = (root / ISSUE_CATALOG_FILE.name, root / TRACEBACK_CATALOG_FILE.name, root / STATE_FILE.name)
        if not all(p.is_file() for p in required):
            raise SystemExit("Required summary catalog or state file is missing")
        # Fail on corrupt input rather than silently presenting an empty report.
        issues, traces, state = (json.loads(p.read_text(encoding="utf-8")) for p in required)
        if not all(isinstance(v, dict) for v in (issues, traces, state)):
            raise SystemExit("Invalid summary input")
        statuses = state.get("cron_status_events", {})
        if not isinstance(statuses, dict):
            raise SystemExit("Invalid cron status state")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        destination.parent.mkdir(parents=True, exist_ok=True)
        write_compact_report(destination, issues, traces, statuses, now)
        return
    if args.catalog_dir or args.summary_output:
        raise SystemExit("Explicit summary paths require --summary-only")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    log_roots, status_roots = load_scan_roots(CONFIG_FILE, PROJECT_ROOT)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    known_hashes = set() if args.full_scan else load_known_hashes(STATE_FILE)
    jsonl_offsets = (
        {} if args.full_scan else load_state_mapping(STATE_FILE, "jsonl_offsets")
    )
    cron_status_events = (
        {} if args.full_scan else load_state_mapping(STATE_FILE, "cron_status_events")
    )
    catalog = load_traceback_catalog(TRACEBACK_CATALOG_FILE)
    issue_catalog = {} if args.full_scan else load_issue_catalog(ISSUE_CATALOG_FILE)
    catalog_modified = False
    issue_catalog_modified = False
    # Migrate the earlier path-normalized aggregate status issue. It combined
    # unrelated cron jobs into one record; each current failed status is added
    # below with its own source-file identity.
    for digest, entry in list(issue_catalog.items()):
        signature = str(entry.get("signature", ""))
        if "cron job status failed" in signature and "[status_file=" not in signature:
            del issue_catalog[digest]
            issue_catalog_modified = True
        elif "category" not in entry:
            category = classify_issue_category(str(entry.get("sample", "")))
            entry["category"] = category
            if category == "connectivity":
                entry["severity"] = "WARN"
            issue_catalog_modified = True
    entries_to_write: List[Tuple[str, str, str, str]] = []
    issue_entries_to_write: List[Tuple[str, str, str, str, str, str]] = []
    pending_counts: Counter = Counter()
    encountered_hashes: Set[str] = set()
    state_modified = args.full_scan

    seen_logs: Set[Path] = set()
    for log_root in log_roots:
        for log_path in iter_log_files(log_root):
            resolved_log_path = log_path.resolve()
            if resolved_log_path in seen_logs:
                continue
            seen_logs.add(resolved_log_path)
            log_label = format_log_label(log_path, log_root)
            if log_path.suffix.lower() == ".jsonl":
                lines, offset_record = read_jsonl_after_offset(
                    log_path,
                    log_root=log_root,
                    offsets=jsonl_offsets,
                    full_scan=args.full_scan,
                )
                if jsonl_offsets.get(log_label) != offset_record:
                    jsonl_offsets[log_label] = offset_record
                    state_modified = True
                tracebacks = extract_tracebacks(lines)
                issue_lines = extract_structured_issue_lines(lines)
                has_new_content = False
            else:
                tracebacks, issue_lines, has_new_content = process_log(
                    log_path, full_scan=args.full_scan
                )
            for tb in tracebacks:
                digest = hashlib.sha1(tb.encode("utf-8")).hexdigest()
                encountered_hashes.add(digest)
                existing_entry = catalog.get(digest)
                if existing_entry:
                    if existing_entry.get("traceback") != tb:
                        existing_entry["traceback"] = tb
                        catalog_modified = True
                else:
                    catalog[digest] = {
                        "traceback": tb,
                        "first_seen": now,
                        "source_log": log_label,
                    }
                    catalog_modified = True
                if digest in known_hashes:
                    pending_counts[digest] += 1
                    continue
                known_hashes.add(digest)
                state_modified = True
                entries_to_write.append((now, log_label, digest, tb))

                terminal = traceback_terminal_line(tb)
                signature = normalize_issue_signature(terminal)
                severity = classify_issue_severity(terminal)
                issue_catalog_modified |= update_issue_catalog(
                    catalog=issue_catalog,
                    now=now,
                    log_label=log_label,
                    severity=severity,
                    signature=signature,
                    sample=terminal,
                    new_entries=issue_entries_to_write,
                )

            for issue_line in issue_lines:
                signature = normalize_issue_signature(issue_line)
                severity = classify_issue_severity(issue_line)
                issue_catalog_modified |= update_issue_catalog(
                    catalog=issue_catalog,
                    now=now,
                    log_label=log_label,
                    severity=severity,
                    signature=signature,
                    sample=issue_line,
                    new_entries=issue_entries_to_write,
                )
            if has_new_content and not args.full_scan and log_path.suffix.lower() == ".log":
                append_marker(log_path, now)

    seen_status_files: Set[Path] = set()
    status_files: List[Path] = []
    for status_root in status_roots:
        for status_path in iter_status_files(status_root):
            resolved_status_path = status_path.resolve()
            if resolved_status_path in seen_status_files:
                continue
            seen_status_files.add(resolved_status_path)
            status_files.append(status_path)
    for status_path in status_files:
        try:
            with status_path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except (OSError, csv.Error, UnicodeError):
            continue
        if not rows:
            continue
        row = rows[-1]
        status = str(row.get("status", "")).strip().lower()
        finished = str(row.get("finished_at_utc", "")).strip()
        exit_code = str(row.get("exit_code", "")).strip()
        source_label = format_log_label(status_path, PROJECT_ROOT)
        event_key = f"{finished}|{status}|{exit_code}"
        prior_event = cron_status_events.get(source_label)
        if prior_event != event_key:
            cron_status_events[source_label] = event_key
            state_modified = True
        if status != "failed":
            continue
        started = str(row.get("started_at_utc", "")).strip()
        issue_line = (
            f"{finished} [ERROR] cron job status failed: {source_label}; "
            f"exit_code={exit_code}; started_at_utc={started}"
        )
        # Keep one report entry per job; path normalization otherwise folds
        # different CRON_STATUS files into the same generic issue signature.
        signature = (
            normalize_issue_signature(issue_line)
            + f" [status_file={source_label.replace('/', '|')}]"
        )
        signature_digest = hashlib.sha1(signature.encode("utf-8")).hexdigest()
        if prior_event == event_key and signature_digest in issue_catalog:
            continue
        issue_catalog_modified |= update_issue_catalog(
            catalog=issue_catalog,
            now=now,
            log_label=source_label,
            severity="ERROR",
            signature=signature,
            sample=issue_line,
            new_entries=issue_entries_to_write,
        )

    # Only treat hashes as resolved when performing a full scan. During the normal
    # incremental runs we only inspect the portion of the log written after our
    # previous marker, so the absence of a digest does not mean the error stopped
    # occurring. Deleting hashes in that situation caused the same traceback to be
    # reported repeatedly.
    if args.full_scan:
        resolved_hashes = {digest for digest in known_hashes if digest not in encountered_hashes}
        if resolved_hashes:
            known_hashes.difference_update(resolved_hashes)
            state_modified = True
            for digest in resolved_hashes:
                if digest in catalog:
                    del catalog[digest]
                    catalog_modified = True

    if entries_to_write:
        append_entries(entries_to_write)
    else:
        if pending_counts:
            append_pending_entry(now, pending_counts)
        else:
            append_no_error_entry(now)
    if state_modified:
        save_known_hashes(
            STATE_FILE,
            known_hashes,
            jsonl_offsets=jsonl_offsets,
            cron_status_events=cron_status_events,
        )
    if catalog_modified:
        save_traceback_catalog(TRACEBACK_CATALOG_FILE, catalog)
    if issue_entries_to_write:
        append_issue_entries(issue_entries_to_write)
    if issue_catalog_modified:
        save_issue_catalog(ISSUE_CATALOG_FILE, issue_catalog)
    write_compact_report(OUTPUT_DIR / "operational_summary.txt", issue_catalog, catalog, cron_status_events, now)


if __name__ == "__main__":
    main()
