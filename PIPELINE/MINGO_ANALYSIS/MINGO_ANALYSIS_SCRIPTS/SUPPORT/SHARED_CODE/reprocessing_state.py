"""Register explicitly requested Stage 0 reprocessing inputs."""

from __future__ import annotations

import csv
import fcntl
import io
import os
from pathlib import Path
import sys
import tempfile
from datetime import datetime
from typing import Iterable

_REPO_IMPORT_ROOT = Path(__file__).resolve().parents[5]
if str(_REPO_IMPORT_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_IMPORT_ROOT))
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
REPO_ROOT = get_repo_root()
ACTIVE_REGISTRY = (
    REPO_ROOT / "CONTEXTUAL" / "OPERATIONS" / "OPERATIONS_RUNTIME" / "STATE"
    / "REPROCESS_BASENAMES" / "active_reprocessing.csv"
)
REGISTRY_COLUMNS = [
    "station", "basename", "start_task", "requested_at", "stage0_fallback"
]


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def register_active_requests(
    station: str,
    basenames: Iterable[str],
    start_task: int,
    stage0_fallback_basenames: set[str],
    *,
    registry_path: Path = ACTIVE_REGISTRY,
) -> Path:
    """Atomically register requests before their input enters a queue.

    The same lock is used by reconciliation, so concurrent inbox, operator,
    and QA updates cannot overwrite one another.
    """
    requested = sorted(set(basenames))
    if not requested:
        return registry_path
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = Path(f"{registry_path}.lock")
    with lock_path.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        existing: list[dict[str, str]] = []
        if registry_path.is_file():
            with registry_path.open("r", encoding="utf-8", newline="") as source:
                existing = list(csv.DictReader(source))
        replacement_keys = {(station, basename) for basename in requested}
        rows = [
            row for row in existing
            if (str(row.get("station", "")), str(row.get("basename", "")))
            not in replacement_keys
        ]
        requested_at = datetime.now().isoformat(timespec="seconds")
        rows.extend(
            {
                "station": station,
                "basename": basename,
                "start_task": str(start_task),
                "requested_at": requested_at,
                "stage0_fallback": "1" if basename in stage0_fallback_basenames else "0",
            }
            for basename in requested
        )
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=REGISTRY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(
            sorted(rows, key=lambda row: (row.get("station", ""), row.get("basename", "")))
        )
        _atomic_write(registry_path, buffer.getvalue())
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return registry_path

