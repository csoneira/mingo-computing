#!/usr/bin/env python3
"""Create independent, recursive snapshots for configured pipeline groups."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[5]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.execution_logger import start_timer

start_timer(__file__)

DEFAULT_CONFIG_PATH = (
    REPO_ROOT / "CONTEXTUAL" / "CONFIG" / "CONTENTS" / "version_control" / "config_snapshots.yaml"
)
LOCK_ROOT = REPO_ROOT / "CONTEXTUAL" / "OPERATIONS" / "OPERATIONS_RUNTIME" / "LOCKS" / "config_snapshots"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = yaml.safe_load(handle) or {}
    if not isinstance(value, dict):
        raise ValueError(f"Snapshot configuration must be a YAML mapping: {path}")
    return value


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _group_files(roots: list[str], extensions: set[str]) -> list[tuple[Path, str, str]]:
    files: dict[str, tuple[Path, str, str]] = {}
    for raw_root in roots:
        root = Path(raw_root).expanduser()
        if not root.is_absolute():
            root = REPO_ROOT / root
        root = root.resolve()
        if not root.exists():
            raise FileNotFoundError(f"Configured snapshot root does not exist: {root}")
        if root.is_file():
            candidates = [root]
            root_dir = root.parent
        else:
            candidates = sorted(path for path in root.rglob("*") if path.is_file())
            root_dir = root
        for path in candidates:
            if path.suffix.lower() not in extensions:
                continue
            try:
                relative = path.relative_to(root_dir).as_posix()
            except ValueError:
                relative = path.name
            key = path.as_posix()
            files[key] = (path, str(raw_root), relative)
    if not files:
        raise ValueError("No files matched the configured snapshot roots/extensions.")
    return [files[key] for key in sorted(files)]


def _fingerprint(
    files: list[tuple[Path, str, str]],
    *,
    roots: list[str],
    extensions: set[str],
) -> tuple[str, list[dict[str, Any]]]:
    digest = hashlib.sha256()
    scope = {
        "roots": roots,
        "extensions": sorted(extensions),
    }
    digest.update(json.dumps(scope, sort_keys=True).encode("utf-8"))
    digest.update(b"\n")
    entries: list[dict[str, Any]] = []
    for path, root, relative in files:
        file_digest = _sha256_file(path)
        try:
            source = path.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            source = path.as_posix()
        digest.update(source.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_digest.encode("ascii"))
        digest.update(b"\n")
        entries.append(
            {
                "source_path": source,
                "root": root,
                "relative_path": relative,
                "sha256": file_digest,
                "size_bytes": path.stat().st_size,
            }
        )
    return digest.hexdigest(), entries


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def snapshot_group(
    group_name: str,
    group: dict[str, Any],
    *,
    snapshot_root: Path,
    extensions: set[str],
) -> bool:
    roots = group.get("roots")
    if not isinstance(roots, list) or not roots:
        raise ValueError(f"Snapshot group {group_name!r} must define a non-empty roots list.")
    files = _group_files([str(root) for root in roots], extensions)
    fingerprint, entries = _fingerprint(files, roots=roots, extensions=extensions)

    group_root = snapshot_root / group_name
    snapshots_root = group_root / "SNAPSHOTS"
    current_path = group_root / "CURRENT.json"
    lock_path = LOCK_ROOT / f"{group_name}.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        current: dict[str, Any] = {}
        if current_path.exists():
            try:
                current = json.loads(current_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                current = {}
        if current.get("fingerprint") == fingerprint and current.get("snapshot_id"):
            print(
                f"snapshot group={group_name} status=unchanged "
                f"snapshot_id={current['snapshot_id']} files={len(entries)}"
            )
            return False

        created_at = _utc_now().isoformat(timespec="seconds").replace("+00:00", "Z")
        timestamp = _utc_now().strftime("%Y%m%dT%H%M%SZ")
        id_prefix = str(group.get("id_prefix") or group_name.upper()).strip().upper()
        snapshot_id = f"{id_prefix}-{timestamp}-{fingerprint[:12]}"
        destination = snapshots_root / snapshot_id
        snapshots_root.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f".{snapshot_id}.", dir=snapshots_root))
        try:
            copied_files = staging / "FILES"
            for path, root, relative in files:
                root_label = hashlib.sha1(root.encode("utf-8")).hexdigest()[:10]
                target = copied_files / root_label / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
            manifest = {
                "snapshot_id": snapshot_id,
                "group": group_name,
                "created_at_utc": created_at,
                "fingerprint": fingerprint,
                "file_count": len(entries),
                "roots": roots,
                "files": entries,
            }
            _atomic_json(staging / "manifest.json", manifest)
            os.replace(staging, destination)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise

        _atomic_json(
            current_path,
            {
                "snapshot_id": snapshot_id,
                "group": group_name,
                "created_at_utc": created_at,
                "fingerprint": fingerprint,
                "manifest_path": str((destination / "manifest.json").relative_to(REPO_ROOT)),
            },
        )
        print(
            f"snapshot group={group_name} status=created snapshot_id={snapshot_id} "
            f"files={len(entries)} path={destination}"
        )
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--group", action="append", help="Process only this group; repeatable.")
    args = parser.parse_args()

    config_path = args.config.expanduser()
    if not config_path.is_absolute():
        config_path = REPO_ROOT / config_path
    config = _read_yaml(config_path)
    snapshot_root = Path(str(config.get("snapshot_root", "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CONFIG_FILES")))
    if not snapshot_root.is_absolute():
        snapshot_root = REPO_ROOT / snapshot_root
    extensions = {
        str(extension).lower() if str(extension).startswith(".") else f".{str(extension).lower()}"
        for extension in config.get("file_extensions", [])
    }
    if not extensions:
        raise ValueError("Snapshot configuration file_extensions must not be empty.")
    groups = config.get("groups")
    if not isinstance(groups, dict) or not groups:
        raise ValueError("Snapshot configuration must define at least one group.")
    selected = args.group or list(groups)
    unknown = sorted(set(selected) - set(groups))
    if unknown:
        raise ValueError(f"Unknown snapshot group(s): {', '.join(unknown)}")

    failures = 0
    for group_name in selected:
        try:
            snapshot_group(
                group_name,
                groups[group_name],
                snapshot_root=snapshot_root,
                extensions=extensions,
            )
        except Exception as exc:
            failures += 1
            print(f"snapshot group={group_name} status=failed error={exc}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
