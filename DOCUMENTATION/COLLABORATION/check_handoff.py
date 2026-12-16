"""Validate collaboration v2 handovers; Python 3.10+, standard library only."""
import argparse
from datetime import datetime
import posixpath
from pathlib import Path, PurePosixPath
import re
import subprocess
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

FIELDS = ("Sequence", "Status", "Owner", "Packet", "Base", "Evidence",
          "Summary", "Next", "Handoff")
TRANSITIONS = {
    "READY": ("CHATGPT", "CODEX"),
    "RUNNING": ("CODEX", "CODEX"),
    "EXECUTED": ("CODEX", "CHATGPT"),
    "PARTIAL": ("CODEX", "CHATGPT"),
    "BLOCKED": ("CODEX", "CHATGPT"),
    "INTERRUPTED": ("CODEX", "CHATGPT"),
    "SUPERSEDED": ("CHATGPT", "CHATGPT"),
    "IDLE": ("CHATGPT", "USER"),
}
SHA = re.compile(r"[0-9a-f]{40}")
LINK = re.compile(r"\[[^\]\n]+\]\(([^()\s]+)\)")
STAMP = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}) \| "
    r"(CHATGPT|CODEX) -> (CHATGPT|CODEX|USER)"
)


def parse(text):
    errors = []
    if len(text.split()) > 100:
        errors.append("Handover exceeds 100 words")
    if len(text.encode("utf-8")) > 2000:
        errors.append("Handover exceeds 2000 UTF-8 bytes")
    lines = text.splitlines()
    if not lines or lines[0] != "# Current handover":
        errors.append("Missing exact handover heading")
    if len(lines) != len(FIELDS) + 1:
        return {}, errors + ["Expected exact nine fields, one per line"]
    values = {}
    for key, line in zip(FIELDS, lines[1:]):
        prefix = key + ": "
        if not line.startswith(prefix) or not line[len(prefix):].strip():
            errors.append(f"Missing or misplaced {key}")
        else:
            values[key] = line[len(prefix):]
    return values, errors


def link_path(value, handover_path):
    match = LINK.fullmatch(value)
    if not match:
        raise ValueError("Expected one relative Markdown file link")
    path = match[1]
    if path.startswith("/") or ":" in path or "\\" in path or "#" in path or "?" in path:
        raise ValueError("Link must be a relative repository file path")
    target = posixpath.normpath(posixpath.join(posixpath.dirname(handover_path), path))
    if target in (".", "..") or target.startswith("../") or PurePosixPath(target).is_absolute():
        raise ValueError("Link escapes repository")
    return target


def validate(text, *, handover_path="CONTINUATION.md", exists=None,
             previous=None, expected_base=None, timezone="Europe/Bucharest"):
    values, errors = parse(text)
    if len(values) != len(FIELDS):
        return errors
    sequence = values["Sequence"]
    if not re.fullmatch(r"[1-9][0-9]*", sequence):
        errors.append("Sequence must be positive integer")
    if not SHA.fullmatch(values["Base"]):
        errors.append("Base must be full lowercase Git SHA")
    if expected_base is not None and values["Base"] != expected_base:
        errors.append("Base differs from expected remote parent")
    transition = TRANSITIONS.get(values["Status"])
    if transition is None or values["Owner"] != transition[1]:
        errors.append("Invalid status/owner")
    match = STAMP.fullmatch(values["Handoff"])
    if not match:
        errors.append("Handoff requires ISO time, author and owner")
    else:
        try:
            dt = datetime.fromisoformat(match[1])
            if dt.utcoffset() != dt.astimezone(ZoneInfo(timezone)).utcoffset():
                errors.append("Timestamp offset differs from configured timezone")
        except (ValueError, ZoneInfoNotFoundError):
            errors.append("Invalid timestamp or unavailable timezone data")
        if transition != (match[2], match[3]):
            errors.append("Handoff author/recipient conflicts with state")
    for field in ("Packet", "Evidence"):
        if field == "Packet" and values["Status"] == "IDLE":
            if values[field] != "NONE":
                errors.append("IDLE requires Packet: NONE")
            continue
        try:
            target = link_path(values[field], handover_path)
            if exists is not None and not exists(target):
                errors.append(f"{field} linked file absent: {target}")
        except ValueError as exc:
            errors.append(f"{field}: {exc}")
    if previous is not None:
        old, old_errors = parse(previous)
        if old_errors or not re.fullmatch(r"[1-9][0-9]*", old.get("Sequence", "")):
            errors.append("Previous handover invalid; migration requires explicit initialization")
        elif re.fullmatch(r"[1-9][0-9]*", sequence) and int(sequence) != int(old["Sequence"]) + 1:
            errors.append("Sequence must advance exactly one")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--handover-path", required=True, help="Repository-relative live handover path")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--tree", help="Proposed Git tree SHA; checks links against committed blobs")
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--expected-base")
    parser.add_argument("--timezone", default="Europe/Bucharest")
    args = parser.parse_args()
    root = args.repo_root.resolve()
    if args.tree and not SHA.fullmatch(args.tree):
        parser.error("--tree requires full SHA")
    def exists(path):
        if args.tree:
            result = subprocess.run(["git", "-C", str(root), "cat-file", "-t",
                                     f"{args.tree}:{path}"], capture_output=True, text=True)
            return result.returncode == 0 and result.stdout.strip() == "blob"
        target = (root / path).resolve()
        return target.is_relative_to(root) and target.is_file()
    text = args.file.read_text(encoding="utf-8")
    errors = validate(text, handover_path=args.handover_path, exists=exists,
                      previous=args.previous.read_text(encoding="utf-8") if args.previous else None,
                      expected_base=args.expected_base, timezone=args.timezone)
    for error in errors:
        print(error)
    if not errors:
        print(f"Handoff contract PASS ({len(text.split())} words, {len(text.encode('utf-8'))} bytes)")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
