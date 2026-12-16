"""One-file opt-in Station 0 delivery from STEP_FINAL's published FILES directory.

Called only by the existing simulation ingester while it holds its ownership
lock. This module never scans a legacy queue or repairs interrupted delivery.
"""
from __future__ import annotations

import csv
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import simulation_products_paths
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations import station_arguments
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_simulation_config import simulation_geometry
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import acquisition_timestamp
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_producer_handoff import deliver_closed_output


def _digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_new_json(path: Path, payload: dict) -> None:
    """Publish a durable no-clobber JSON record beside the destination."""
    descriptor, name = tempfile.mkstemp(prefix=".canonical-delivery-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path, follow_symlinks=False)
        _sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def _regular(path: Path) -> os.stat_result:
    if path.is_symlink():
        raise ValueError(f"Symlink not accepted: {path}")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size == 0:
        raise ValueError(f"Require nonempty singly linked regular file: {path}")
    return info


def _identity(info: os.stat_result) -> tuple[int, int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _reconciled(registry: Path, source: Path) -> str:
    """Require exactly one generator row and an identical DAT parameter hash."""
    _regular(registry)
    with registry.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not {"file_name", "param_hash", *(f"z_plane_{n}" for n in range(1, 5))} <= set(fields):
            raise ValueError("Incomplete STEP_FINAL geometry registry")
        rows = [row for row in reader if row["file_name"] == source.name]
    if len(rows) != 1:
        raise ValueError("Missing or ambiguous STEP_FINAL file configuration")
    param_hash = rows[0]["param_hash"].strip()
    if not param_hash:
        raise ValueError("Missing STEP_FINAL parameter hash")
    with source.open("rb") as handle:
        header = handle.readline(256).decode("ascii", errors="strict").strip()
    if header != f"# param_hash={param_hash}":
        raise ValueError("DAT header and STEP_FINAL configuration disagree")
    simulation_geometry(registry, source.stem, param_hash=param_hash, dat_path=source)
    return param_hash


def deliver(repo_root: Path, source_dir: Path, source: Path, profile: Path, *,
            historical_names: set[str], retired_names: set[str],
            expected_arguments: list[str] | None = None,
            selected_identity: tuple[int, ...] | None = None) -> Path:
    """Deliver one explicitly selected output, or leave it for manual review.

    Caller holds ``.ingest_simulated_station_data.lock``. Lock order is
    ingester, generator publication (shared/nonblocking), v3 station ingress.
    STEP_FINAL never acquires the ingester lock.
    """
    repo_root = Path(repo_root).resolve(strict=True)
    source_dir = Path(source_dir)
    source = Path(source)
    if source_dir.is_symlink() or source.is_symlink():
        raise ValueError("Symlink producer path")
    source_dir = source_dir.resolve(strict=True)
    expected, _ = simulation_products_paths(repo_root)
    if source_dir != expected or source.parent != source_dir or source.suffix != ".dat":
        raise ValueError("Require one explicit STEP_FINAL FILES DAT")
    acquisition_timestamp(source.stem, "0")
    station_root = repo_root / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00"
    stage01 = station_root / "STAGE_0_TO_1" / source.name
    state_dir = station_root / "STAGE_0/SIMULATION/canonical_delivery"
    registry = source_dir.parent / "step_final_simulation_params.csv"
    lock_path = source_dir.parent / ".step-final-publication.lock"
    journal = source_dir.parent / ".step-final-publication.json"
    if not lock_path.is_file() or lock_path.is_symlink() or lock_path.stat().st_nlink != 1:
        raise ValueError("Missing regular STEP_FINAL publication lock")
    if source.stem.casefold() in {name.casefold() for name in historical_names | retired_names}:
        raise FileExistsError("Simulation acquisition already historical or retired")
    if not state_dir.is_dir() or state_dir.is_symlink():
        raise ValueError("Require initialized external canonical delivery state")
    intent = state_dir / f"{source.stem}.intent.json"
    receipt = state_dir / f"{source.stem}.receipt.json"
    if any(path.exists() or path.is_symlink() for path in (intent, receipt)):
        raise FileExistsError("Existing canonical intent or receipt requires review")
    if stage01.exists() or stage01.is_symlink():
        raise FileExistsError("Acquisition already present in legacy queue")
    arguments = station_arguments(profile, "0")
    if arguments is None:
        raise BlockingIOError("Canonical simulation route paused by operational profile")
    if expected_arguments is not None and tuple(arguments) != tuple(expected_arguments):
        raise RuntimeError("Canonical operational route changed after owner validation")
    options = dict(zip(arguments[::2], arguments[1::2], strict=True))
    if Path(options["--simulation-registry"]) != registry:
        raise ValueError("Operational geometry registry is not STEP_FINAL registry")
    v3_root = Path(options["--root"])
    if v3_root == repo_root or v3_root in repo_root.parents or repo_root in v3_root.parents:
        raise ValueError("Canonical root must be separate from legacy repository")
    with lock_path.open("rb") as lock_handle:
        try:
            fcntl.flock(lock_handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BlockingIOError("STEP_FINAL publication busy; source retained") from exc
        try:
            if journal.exists() or journal.is_symlink():
                raise RuntimeError("Pending STEP_FINAL publication journal")
            staged = source_dir / f".{source.name}.step-final-staged"
            if staged.exists() or staged.is_symlink():
                raise RuntimeError("Staged STEP_FINAL DAT requires review")
            info = _regular(source)
            if selected_identity is not None and _identity(info) != selected_identity:
                raise RuntimeError("Selected STEP_FINAL DAT changed before delivery")
            param_hash = _reconciled(registry, source)
            source_hash = _digest(source)
            registry_hash = _digest(registry)
            if _identity(source.stat()) != _identity(info):
                raise RuntimeError("STEP_FINAL DAT changed during preflight")
            record = {"source": str(source), "source_sha256": source_hash,
                      "source_size": info.st_size, "registry": str(registry),
                      "registry_sha256": registry_hash, "param_hash": param_hash,
                      "target_root": str(v3_root), "legacy_destination": str(stage01)}
            def before_transfer(target):
                if target != v3_root / "inbox" / source.name:
                    raise RuntimeError("Canonical delivery target identity mismatch")
                if _identity(source.stat()) != _identity(info) or _digest(registry) != registry_hash:
                    raise RuntimeError("STEP_FINAL input changed before transfer")
                _write_new_json(intent, {**record, "state": "intent"})

            def after_transfer(target):
                # The guide must not claim this inbox file before the receipt.
                # A failure here leaves both the ingress guard and the intent.
                if _digest(target) != source_hash:
                    raise RuntimeError("Canonical delivery target identity mismatch")
                if _digest(registry) != registry_hash:
                    raise RuntimeError("STEP_FINAL configuration changed during delivery")
                _write_new_json(receipt, {**record, "state": "delivered", "target": str(target)})

            target = deliver_closed_output(profile, "0", source, producer="simulation",
                closed=True, exclusive=True, legacy_reconciled=True,
                legacy_destination=stage01, expected_arguments=arguments,
                before_transfer=before_transfer, after_transfer=after_transfer)
            intent.unlink()
            _sync_directory(state_dir)
            return target
        finally:
            fcntl.flock(lock_handle, fcntl.LOCK_UN)
