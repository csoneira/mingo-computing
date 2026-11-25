"""Small helpers for recording code and configuration snapshot provenance."""

from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=8)
def code_commit_id(repo_root: str | Path) -> str:
    """Return the full Git commit ID for the checkout, or an empty value."""
    root = Path(repo_root).expanduser().resolve()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()


def config_snapshot_id(repo_root: str | Path, group: str) -> str:
    """Read the active snapshot ID for a tracking group."""
    root = Path(repo_root).expanduser().resolve()
    current_path = (
        root
        / "CONTEXTUAL"
        / "OPERATIONS"
        / "OPERATIONS_RUNTIME"
        / "CONFIG_FILES"
        / group
        / "CURRENT.json"
    )
    try:
        payload = json.loads(current_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    return str(payload.get("snapshot_id", "")).strip()


def execution_provenance(repo_root: str | Path, snapshot_group: str) -> dict[str, str]:
    return {
        "code_commit_id": code_commit_id(repo_root),
        "config_snapshot_id": config_snapshot_id(repo_root, snapshot_group),
    }
