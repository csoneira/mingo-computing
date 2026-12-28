"""Private, validated drafts of active Task 0–4 configuration files."""
from __future__ import annotations

import csv
import difflib
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import math
from datetime import datetime, timezone

import yaml

try:
    from .control_view import PRINCIPAL, STEP1, read_regular
except ImportError:
    from control_view import PRINCIPAL, STEP1, read_regular

APP = Path("/home/mingo/.local/share/mingo-dashboard")
DRAFTS = APP / "task-config-drafts"
MAX_BYTES = 131072


def catalog() -> dict[str, Path]:
    files = {"step1": Path("config_step_1.yaml")}
    for task in range(5):
        root = Path(f"TASK_{task}")
        files[f"task_{task}_settings"] = root / f"config_task_{task}.yaml"
        files[f"task_{task}_parameters"] = root / f"config_parameters_task_{task}.csv"
        files[f"task_{task}_final_plots"] = root / f"config_final_plots_task_{task}.yaml"
        if task:
            files[f"task_{task}_filters"] = root / f"config_filter_parameters_task_{task}.csv"
            files[f"task_{task}_plots"] = root / f"config_plots_task_{task}.yaml"
    files["task_2_calibration_subsample"] = Path("TASK_2/config_calibration_subsample_task_2.yaml")
    return files


FILES = catalog()


def path_for(name: str, *, principal: Path = PRINCIPAL) -> Path:
    if type(name) is not str or name not in FILES:
        raise ValueError("Unknown task configuration")
    return principal / STEP1.relative_to(PRINCIPAL) / FILES[name]


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def draft_path(name: str, drafts: Path) -> Path:
    if name not in FILES:
        raise ValueError("Unknown task configuration")
    return drafts / f"{name}.json"


def read_draft(name: str, drafts: Path) -> dict | None:
    path = draft_path(name, drafts)
    if path.is_symlink():
        raise ValueError("Aliased task draft")
    if not path.exists():
        return None
    raw, _ = read_regular(path, MAX_BYTES * 2)
    value = json.loads(raw)
    if (not isinstance(value, dict) or value.get("name") != name or
        not isinstance(value.get("base_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", value["base_sha256"]) or
        not isinstance(value.get("text"), str) or len(value["text"].encode()) > MAX_BYTES):
        raise ValueError("Invalid task draft")
    return value


def list_files(*, principal: Path = PRINCIPAL, drafts: Path = DRAFTS) -> list[dict]:
    return [{"name": name, "file": str(relative), "has_draft": read_draft(name, drafts) is not None}
            for name, relative in FILES.items() if path_for(name, principal=principal).is_file()]


def load(name: str, *, principal: Path = PRINCIPAL, drafts: Path = DRAFTS) -> dict:
    raw, source = read_regular(path_for(name, principal=principal), MAX_BYTES)
    draft = read_draft(name, drafts)
    text = draft["text"] if draft else raw.decode("utf-8")
    return {"name": name, "file": str(FILES[name]), "source_sha256": source["sha256"],
            "source_text": raw.decode("utf-8"), "draft_text": draft["text"] if draft else None,
            "draft_sha256": sha(draft["text"].encode()) if draft else None,
            "draft_base_current": draft["base_sha256"] == source["sha256"] if draft else None,
            "fields": discover(name, text),
            "active": False}


def discover(name: str, text: str) -> list[dict]:
    """Find editable scalar leaves in the selected YAML or CSV draft."""
    if type(name) is not str or name not in FILES:
        raise ValueError("Unknown task configuration")
    fields = []
    if FILES[name].suffix == ".csv":
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("Invalid CSV columns")
        for row_number, row in enumerate(reader):
            if None in row:
                raise ValueError("Malformed CSV row")
            for column in reader.fieldnames[1:]:
                fields.append({"path": [row_number, column], "label": f"{row[reader.fieldnames[0]]} / {column}",
                               "kind": "string", "value": row[column] or ""})
        return fields
    value = yaml.safe_load(text)
    root = yaml.compose(text)
    if not isinstance(value, dict) or root is None:
        raise ValueError("Invalid YAML settings")

    def walk(node, current, path):
        if isinstance(node, yaml.MappingNode):
            for key, child in node.value:
                if not isinstance(key, yaml.ScalarNode) or key.value not in current:
                    continue
                walk(child, current[key.value], path + [key.value])
        elif isinstance(node, yaml.SequenceNode):
            for index, child in enumerate(node.value):
                walk(child, current[index], path + [index])
        elif isinstance(node, yaml.ScalarNode) and "\n" not in node.value:
            kind = "null" if current is None else "boolean" if type(current) is bool else "integer" if type(current) is int else "number" if type(current) is float else "string" if type(current) is str else None
            if kind:
                fields.append({"path": path, "label": " / ".join(map(str, path)), "kind": kind,
                               "value": current})
    walk(root, value, [])
    return fields


def apply_fields(name: str, text: str, edits: list[dict]) -> str:
    """Patch discovered fields while retaining YAML comments and untouched lines."""
    if type(edits) is not list or len(edits) > 128:
        raise ValueError("Invalid field edits")
    available = {tuple(field["path"]): field for field in discover(name, text)}
    changes = {}
    for edit in edits:
        if type(edit) is not dict or set(edit) != {"path", "value"} or type(edit["path"]) is not list:
            raise ValueError("Invalid field edit")
        if len(edit["path"]) > 32 or any(type(part) not in (str, int) for part in edit["path"]):
            raise ValueError("Invalid field path")
        path = tuple(edit["path"])
        if path not in available or path in changes:
            raise ValueError("Unknown or duplicate field")
        field, value = available[path], edit["value"]
        if field["kind"] == "boolean":
            if type(value) is not bool: raise ValueError("Expected a switch")
        elif field["kind"] in ("integer", "number"):
            if type(value) is not str: raise ValueError("Expected a number")
            try: value = int(value) if field["kind"] == "integer" else float(value)
            except ValueError as exc: raise ValueError("Invalid number") from exc
            if type(value) is float and not math.isfinite(value): raise ValueError("Nonfinite number")
        elif field["kind"] == "null":
            if type(value) is not str: raise ValueError("Expected text")
            value = None if value == "" else value
        elif type(value) is not str:
            raise ValueError("Expected text")
        changes[path] = value
    if FILES[name].suffix == ".csv":
        if not changes:
            return text
        lines = text.splitlines(keepends=True)
        reader = csv.reader(io.StringIO(text, newline=""))
        columns = next(reader)
        start = reader.line_num
        replacements = []
        for row_number, row in enumerate(reader):
            end = reader.line_num
            selected = {column: value for (index, column), value in changes.items() if index == row_number}
            if selected:
                if len(row) > len(columns): raise ValueError("Malformed CSV row")
                row.extend([""] * (len(columns) - len(row)))
                for column, value in selected.items(): row[columns.index(column)] = value
                original = "".join(lines[start:end])
                ending = "\r\n" if original.endswith("\r\n") else "\n" if original.endswith("\n") else ""
                output = io.StringIO(newline="")
                csv.writer(output, lineterminator=ending or "\n").writerow(row)
                encoded = output.getvalue()
                replacements.append((start, end, encoded if ending else encoded.rstrip("\n")))
            start = end
        for start, end, encoded in reversed(replacements):
            lines[start:end] = [encoded]
        return "".join(lines)
    replacements = []
    def walk(node, path):
        if isinstance(node, yaml.MappingNode):
            for key, child in node.value: walk(child, path + [key.value])
        elif isinstance(node, yaml.SequenceNode):
            for index, child in enumerate(node.value): walk(child, path + [index])
        elif tuple(path) in changes:
            value = changes[tuple(path)]
            encoded = "null" if value is None else "true" if value is True else "false" if value is False else str(value) if type(value) in (int, float) else json.dumps(value, ensure_ascii=False)
            replacements.append((node.start_mark.index, node.end_mark.index, encoded))
    walk(yaml.compose(text), [])
    for start, end, encoded in sorted(replacements, reverse=True):
        text = text[:start] + encoded + text[end:]
    return text


def change_fields(name: str, base_sha256: str, expected_draft_sha256: str | None,
                  edits: list[dict], *, save: bool = False, principal: Path = PRINCIPAL,
                  drafts: Path = DRAFTS) -> dict:
    source = load(name, principal=principal, drafts=drafts)
    if source["source_sha256"] != base_sha256 or source["draft_sha256"] != expected_draft_sha256:
        raise ValueError("Task config changed; reload")
    text = apply_fields(name, source["draft_text"] or source["source_text"], edits)
    return change(name, base_sha256, expected_draft_sha256, text, save=save,
                  principal=principal, drafts=drafts)


def validate(name: str, old: str, text: str) -> None:
    if name not in FILES or type(text) is not str or not text or len(text.encode()) > MAX_BYTES or "\0" in text:
        raise ValueError("Invalid task draft text")
    if not text.endswith("\n"):
        raise ValueError("End task config with a newline")
    if FILES[name].suffix == ".yaml":
        try:
            before, after = yaml.safe_load(old), yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise ValueError("Invalid YAML syntax") from exc
        if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
            raise ValueError("Preserve top-level YAML settings")
    else:
        before, after = csv.DictReader(io.StringIO(old)), csv.DictReader(io.StringIO(text))
        if before.fieldnames != after.fieldnames or not before.fieldnames:
            raise ValueError("Preserve CSV columns")
        left, right = list(before), list(after)
        key = before.fieldnames[0]
        if len(left) != len(right) or [row[key] for row in left] != [row[key] for row in right]:
            raise ValueError("Preserve CSV parameter rows and order")
        if any(None in row for row in right):
            raise ValueError("Malformed CSV row")


def change(name: str, base_sha256: str, expected_draft_sha256: str | None, text: str,
           *, save: bool = False, principal: Path = PRINCIPAL, drafts: Path = DRAFTS) -> dict:
    if type(base_sha256) is not str or not re.fullmatch(r"[a-f0-9]{64}", base_sha256) or type(save) is not bool:
        raise ValueError("Invalid source reference")
    if expected_draft_sha256 is not None and (type(expected_draft_sha256) is not str or not re.fullmatch(r"[a-f0-9]{64}", expected_draft_sha256)):
        raise ValueError("Invalid draft reference")
    raw, _ = read_regular(path_for(name, principal=principal), MAX_BYTES)
    if sha(raw) != base_sha256:
        raise ValueError("Active task config changed; reload")
    old = raw.decode("utf-8")
    validate(name, old, text)
    diff = list(difflib.unified_diff(old.splitlines(), text.splitlines(), fromfile="active", tofile="draft", lineterm=""))
    result = {"changed": old != text, "saved": False, "diff": "\n".join(diff[:100]), "diff_truncated": len(diff) > 100}
    if not save:
        return result
    drafts.mkdir(mode=0o700, parents=True, exist_ok=True)
    if drafts.is_symlink() or drafts.stat().st_uid != os.getuid() or drafts.stat().st_mode & 0o077:
        raise ValueError("Unsafe draft directory")
    lock_fd = os.open(drafts / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        existing = read_draft(name, drafts)
        actual = sha(existing["text"].encode()) if existing else None
        if actual != expected_draft_sha256:
            raise ValueError("Draft changed; reload")
        if not result["changed"]:
            raise ValueError("Draft matches active task config")
        value = {"name": name, "base_sha256": base_sha256, "text": text,
                 "updated_at": datetime.now(timezone.utc).isoformat()}
        fd, temporary = tempfile.mkstemp(prefix=".draft-", dir=drafts)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(value, stream, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, draft_path(name, drafts))
        finally:
            if os.path.exists(temporary): os.unlink(temporary)
    finally:
        os.close(lock_fd)
    result["saved"] = True
    result["draft_sha256"] = sha(text.encode())
    return result
