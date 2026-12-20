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
    if name not in FILES:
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
    return {"name": name, "file": str(FILES[name]), "source_sha256": source["sha256"],
            "source_text": raw.decode("utf-8"), "draft_text": draft["text"] if draft else None,
            "draft_sha256": sha(draft["text"].encode()) if draft else None,
            "draft_base_current": draft["base_sha256"] == source["sha256"] if draft else None,
            "active": False}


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
        if any(None in row or any(value is None for value in row.values()) for row in right):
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
