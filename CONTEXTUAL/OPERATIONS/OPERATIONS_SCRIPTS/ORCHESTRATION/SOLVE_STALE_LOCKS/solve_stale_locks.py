#!/usr/bin/env python3
"""Report legacy lock candidates without unlinking or signaling owners.

The installed cron invokes this path with historical force/kill options. No
tracked current writer supplies an ownership contract for the root-level lock
names it once removed. An advisory flock anchor can remain valid indefinitely,
so age cannot justify deleting it. The former /tmp run-step PID directory is
also distinct from the current Digital Twin lock location.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[5]
DEFAULT_LOCK_DIR = ROOT / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/LOCKS"
DEFAULT_LOG_FILE = ROOT / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS/solve_stale_locks.log"
LEGACY_RUN_STEP_LOCK = Path("/tmp/mingo_digital_twin_run_step_continuous.lock")


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock-dir", type=Path, default=DEFAULT_LOCK_DIR)
    parser.add_argument("--log-file", type=Path, default=DEFAULT_LOG_FILE)
    # Preserve the installed invocation; none of these options grants owner proof.
    parser.add_argument("--max-age-minutes", type=int, default=15)
    parser.add_argument("--force-age-minutes", type=int, default=15)
    parser.add_argument("--kill-stale-processes", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def log_message(message: str, *, logfile: Path) -> None:
    formatted = f"[{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z}] {message}"
    print(formatted)
    # The cron wrapper records stdout; do not write an independent log there.
    if os.environ.get("CRON_LOG_PATH"):
        return
    logfile.parent.mkdir(parents=True, exist_ok=True)
    with logfile.open("a", encoding="utf-8") as handle:
        handle.write(formatted + "\n")


def main(argv: Iterable[str] | None = None) -> int:
    args = parse_args(argv)
    locks = sorted(args.lock_dir.glob("*.lock")) if args.lock_dir.is_dir() else []
    for path in locks:
        log_message(f"Retaining unverified lock {path}; age is not ownership evidence", logfile=args.log_file)
    if LEGACY_RUN_STEP_LOCK.exists():
        log_message(f"Retaining unverified legacy run-step lock {LEGACY_RUN_STEP_LOCK}", logfile=args.log_file)
    if not locks and not LEGACY_RUN_STEP_LOCK.exists():
        log_message("No root-level legacy lock candidates found", logfile=args.log_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
