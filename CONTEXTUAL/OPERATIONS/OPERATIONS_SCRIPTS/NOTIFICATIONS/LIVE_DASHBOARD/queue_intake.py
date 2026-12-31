"""One-file manual Stage 0 intake, ending at the canonical Step 1 inbox.

The installed database runtime owns selection, SSH verification and HLD decode.
This module supplies a private request queue and replaces only its final
reconstruction call with a sealed DAT handoff. No request-time work runs here.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
from types import SimpleNamespace
import sys
import tempfile

import yaml

try:
    from .control_view import DATA, DB_OPERATIONS, INVENTORY_SETTINGS, PRINCIPAL, SUFFIXES, acquisition_time, inventory, operations, read_yaml
except ImportError:  # standalone installed dashboard server and cron script
    from control_view import DATA, DB_OPERATIONS, INVENTORY_SETTINGS, PRINCIPAL, SUFFIXES, acquisition_time, inventory, operations, read_yaml

APP = Path("/home/mingo/.local/share/mingo-dashboard")
QUEUE = APP / "stage0-queue"
RUNTIME = PRINCIPAL / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/database-delivery"
ALLOWED_STATIONS = (1, 2, 3, 4)
TERMINAL = {"queued", "not_admitted"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def private_directory(path: Path) -> None:
    if path.is_symlink() or not path.is_dir() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError("Invalid private queue directory")


def atomic_json(path: Path, value: dict) -> None:
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    fd, temporary = tempfile.mkstemp(prefix=".queue-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_job(path: Path) -> dict | None:
    if path.is_symlink():
        raise ValueError("Invalid queue record")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Invalid queue record")
    value = json.loads(path.read_bytes())
    if (not isinstance(value, dict) or not isinstance(value.get("id"), str) or
        not re.fullmatch(r"[a-f0-9]{32}", value["id"])
        or value.get("station") not in ALLOWED_STATIONS or
        value.get("status") not in {"pending", "running", "queued", "not_admitted", "failed"} or
        (value.get("requested_acquisition") is not None and
         (not isinstance(value["requested_acquisition"], str) or
          acquisition_time(value["requested_acquisition"], value["station"]) is None))):
        raise ValueError("Invalid queue record")
    return value


@contextmanager
def queue_lock(queue: Path):
    private_directory(queue)
    fd = os.open(queue / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise ValueError("Invalid queue lock")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def current_path(station: int, queue: Path = QUEUE) -> Path:
    if station not in ALLOWED_STATIONS:
        raise ValueError("Invalid physical station")
    return queue / f"station_{station}.json"


def status(station: int, *, queue: Path = QUEUE, data: Path = DATA) -> dict:
    job = read_job(current_path(station, queue))
    if job is None:
        return {"station": station, "status": "idle"}
    if job["station"] != station:
        raise ValueError("Wrong station queue record")
    result = {key: job.get(key) for key in ("id", "station", "status", "created_at", "updated_at", "acquisition", "requested_acquisition", "reason")}
    name = job.get("acquisition")
    if isinstance(name, str) and name.startswith(f"mi0{station}"):
        root = data / f"MINGO0{station}"
        for state in ("completed", "deferred", "working", "inbox"):
            paths = (root / state / name, root / state / f"{name}.dat")
            if any(path.is_symlink() for path in paths):
                result["downstream_state"] = "aliased; review"
                break
            if any(path.exists() for path in paths):
                result["downstream_state"] = state
                break
    return result


def authorized(value: str, *, key_path: Path = APP / "stage0-queue.key") -> bool:
    if not value or len(value) > 256 or key_path.is_symlink() or not key_path.is_file():
        return False
    st = key_path.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077 or st.st_size > 256:
        return False
    return hmac.compare_digest(value, key_path.read_text().strip())


def submit(station: int, requested_acquisition: str | None = None, *, queue: Path = QUEUE, principal: Path = PRINCIPAL,
           data: Path = DATA, crontab: bytes | None = None) -> dict:
    if station not in ALLOWED_STATIONS:
        raise ValueError("Invalid physical station")
    if requested_acquisition is not None and (not isinstance(requested_acquisition, str) or
                                              acquisition_time(requested_acquisition, station) is None):
        raise ValueError("Invalid requested acquisition")
    with queue_lock(queue):
        path = current_path(station, queue)
        existing = read_job(path)
        if existing and existing["station"] != station:
            raise ValueError("Wrong station queue record")
        if existing and existing.get("status") not in TERMINAL:
            return {"accepted": False, "reason": "previous job pending, running or requires review", "job": status(station, queue=queue, data=data)}
        if existing and existing["status"] == "queued" and status(station, queue=queue, data=data).get("downstream_state") not in ("completed", "deferred"):
            return {"accepted": False, "reason": "queued acquisition has no terminal downstream state", "job": status(station, queue=queue, data=data)}
        state = operations(principal=principal, data=data, crontab=crontab)
        row = state["rows"][station]
        if row["one_click_blockers"]:
            return {"accepted": False, "reason": "; ".join(row["one_click_blockers"])}
        listing = inventory(station, page=1, limit=1, data=data)
        settings, _ = read_yaml(data / INVENTORY_SETTINGS.relative_to(DATA))
        observed = listing.get("snapshot_observed_at_unix")
        if not isinstance(observed, (int, float)) or not 0 <= datetime.now(timezone.utc).timestamp() - observed <= (settings["refresh_interval_hours"] + 2) * 3600:
            return {"accepted": False, "reason": "complete backup snapshot stale"}
        if listing["matching_acquisitions"] == 0:
            return {"accepted": False, "reason": "no backup acquisitions in snapshot"}
        if requested_acquisition is not None:
            match = inventory(station, page=1, limit=1, search=requested_acquisition, data=data)
            if not match["rows"] or match["rows"][0]["acquisition"] != requested_acquisition:
                return {"accepted": False, "reason": "requested acquisition absent from complete snapshot"}
        if existing:
            archive = queue / "history"
            private_directory(archive)
            atomic_json(archive / (existing["id"] + ".json"), existing)
        job = {"id": secrets.token_hex(16), "station": station, "status": "pending",
               "created_at": now(), "updated_at": now(), "snapshot_sha256": listing["snapshot_source"]["sha256"],
               "operations_sha256": state["sources"]["database_operations"]["sha256"],
               "settings_sha256": state["sources"]["inventory_settings"]["sha256"]}
        if requested_acquisition is not None:
            job["requested_acquisition"] = requested_acquisition
        atomic_json(path, job)
        return {"accepted": True, "job": status(station, queue=queue, data=data)}


def queue_only_process(db, station, root, config, step1, reserve, name, dat, attempt, record):
    """The only override of the installed cycle: stage a sealed DAT, then stop."""
    digest = db.sha(dat)
    sealed = attempt / "sealed"
    sealed.mkdir()
    copy = sealed / dat.name
    shutil.copyfile(dat, copy)
    if db.sha(copy) != digest:
        raise RuntimeError("Private DAT copy mismatch")
    target = db.ingest_step1.deliver_sealed_dat(copy, root, station, reserve, run_config=config)
    if db.sha(target) != digest:
        raise RuntimeError("Queued DAT differs")
    db.write_json(attempt / "delivery.json", {"acquisition": name, "station": station,
                                              "dat_sha256": digest, "status": "queued"})
    record("QUEUED " + name)
    return "queued", None


def select_exact(original, requested, snapshot, settings, station, parse, compatible,
                 excluded, *, now=None, rng=None, limit=None):
    """Narrow a validated snapshot; retain every installed selector gate."""
    subset = [row for row in snapshot["files"] if any(
        Path(row["path"]).name == requested + suffix for suffix in SUFFIXES)]
    return original({**snapshot, "files": subset}, settings, station, parse, compatible,
                    excluded, now=now, rng=rng, limit=limit)


def execute(station: int, *, queue: Path = QUEUE, principal: Path = PRINCIPAL,
            data: Path = DATA, runtime: Path = RUNTIME) -> dict | None:
    with queue_lock(queue):
        path = current_path(station, queue)
        job = read_job(path)
        if not job or job.get("status") != "pending":
            return None
        if job["station"] != station:
            raise ValueError("Wrong station queue record")
        row = operations(principal=principal, data=data)["rows"][station]
        if row["one_click_blockers"]:
            job.update(status="failed", reason="; ".join(row["one_click_blockers"]), updated_at=now())
            atomic_json(path, job)
            return job
        job.update(status="running", updated_at=now())
        atomic_json(path, job)
    try:
        if runtime.is_symlink() or not runtime.is_dir() or runtime != RUNTIME:
            raise RuntimeError("Unexpected database runtime")
        sys.path.insert(0, str(runtime))
        import database_delivery as db
        if Path(db.__file__).resolve() != runtime / "database_delivery.py":
            raise RuntimeError("Unexpected database module")
        listing = inventory(station, page=1, limit=1, data=data)
        current_sources = operations(principal=principal, data=data)["sources"]
        if (listing["snapshot_source"]["sha256"] != job["snapshot_sha256"] or
            current_sources["database_operations"]["sha256"] != job["operations_sha256"] or
            current_sources["inventory_settings"]["sha256"] != job["settings_sha256"]):
            raise RuntimeError("Queued source changed")
        # The installed cycle verifies its own manifest, principal SHA, locks,
        # current snapshot and all source/decoder fingerprints.
        approved, _ = read_yaml(principal / DB_OPERATIONS.relative_to(PRINCIPAL))
        private_root = queue / "jobs" / job["id"]
        private_root.mkdir(mode=0o700)
        approved["state_root"] = str(private_root / "state")
        operations_path = private_root / "operations.yaml"
        operations_path.write_text(yaml.safe_dump(approved))
        os.chmod(operations_path, 0o600)
        original = db.process
        original_select = db.inv.select
        requested = job.get("requested_acquisition")
        if requested is not None:
            def select_requested(snapshot, settings, selected_station, parse, compatible, excluded, *, now=None, rng=None, limit=None):
                return select_exact(original_select, requested, snapshot, settings, selected_station,
                                    parse, compatible, excluded, now=now, rng=rng, limit=limit)
            db.inv.select = select_requested
        db.process = lambda *args: queue_only_process(db, *args)
        try:
            db.cycle(SimpleNamespace(repo_root=principal, operations=operations_path,
                                     station=str(station)))
        finally:
            db.process = original
            db.inv.select = original_select
        state = private_root / "state" / f"MINGO0{station}"
        receipts = list(state.glob("*/result.json"))
        if len(receipts) == 1:
            receipt = json.loads(receipts[0].read_text())
            if receipt.get("status") != "queued":
                raise RuntimeError("Queue-only receipt missing")
            if requested is not None and receipt.get("acquisition") != requested:
                raise RuntimeError("Requested acquisition mismatch")
            job.update(status="queued", acquisition=receipt["acquisition"], updated_at=now())
        elif not receipts:
            job.update(status="not_admitted", reason="No file admitted; inspect queue log", updated_at=now())
        else:
            raise RuntimeError("Multiple queue receipts")
    except Exception as exc:
        job.update(status="failed", reason=type(exc).__name__, updated_at=now())
    with queue_lock(queue):
        current = read_job(path)
        if current and current.get("id") == job["id"]:
            atomic_json(path, job)
    return job


def main() -> int:
    os.umask(0o077)
    private_directory(QUEUE)
    failed = False
    found = False
    for station in ALLOWED_STATIONS:
        result = execute(station)
        if result is not None:
            found = True
            print(json.dumps({key: result.get(key) for key in ("id", "station", "status", "acquisition", "reason")}))
            failed |= result["status"] == "failed"
    if not found:
        print("IDLE no pending Stage 0 requests")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
