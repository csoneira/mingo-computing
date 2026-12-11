#!/usr/bin/env python3
"""Remove regular *.parquet files older than a fixed age under a root.

Default is a dry run.  --apply unlinks only regular files whose mtime is older
than the cutoff captured at startup.  It never follows symlinks and never
deletes or edits non-Parquet files (including separate metadata files).
"""

import argparse
import json
import os
import stat
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def scan(root, cutoff_ns):
    candidates = []
    errors = []
    symlink_parquets = 0

    def onerror(exc):
        errors.append((getattr(exc, "filename", None), str(exc)))

    for parent, dirs, names in os.walk(root, topdown=True, followlinks=False, onerror=onerror):
        dirs[:] = [name for name in dirs if not os.path.islink(os.path.join(parent, name))]
        for name in names:
            if not name.lower().endswith(".parquet"):
                continue
            path = os.path.join(parent, name)
            try:
                info = os.stat(path, follow_symlinks=False)
            except FileNotFoundError:
                continue
            except OSError as exc:
                errors.append((path, str(exc)))
                continue
            if stat.S_ISLNK(info.st_mode):
                symlink_parquets += 1
            elif stat.S_ISREG(info.st_mode) and info.st_mtime_ns < cutoff_ns:
                candidates.append({
                    "path": path,
                    "dev": info.st_dev,
                    "ino": info.st_ino,
                    "size": info.st_size,
                    "blocks": info.st_blocks,
                    "mtime_ns": info.st_mtime_ns,
                })
    return candidates, errors, symlink_parquets


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/home/data"))
    parser.add_argument("--age-hours", type=float, default=2.0)
    parser.add_argument("--apply", action="store_true", help="actually unlink the listed files")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not root.is_dir() or args.age_hours <= 0:
        parser.error("root must be a directory and age-hours must be positive")

    started_ns = time.time_ns()
    cutoff_ns = started_ns - int(args.age_hours * 3600 * 1_000_000_000)
    scratch = Path("/home/mingo") / (
        "parquet_cleanup_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"_{os.getpid()}"
    )
    scratch.mkdir(mode=0o700)
    os.chmod(scratch, 0o700)
    plan_path = scratch / "plan.jsonl"
    journal_path = scratch / "journal.jsonl"

    candidates, errors, symlink_count = scan(root, cutoff_ns)
    header = {
        "root": str(root), "cutoff_utc": datetime.fromtimestamp(cutoff_ns / 1e9, timezone.utc).isoformat(),
        "started_utc": utc_now(), "age_hours": args.age_hours,
        "candidate_count": len(candidates), "apply": args.apply,
    }
    with plan_path.open("x") as out:
        out.write(json.dumps({"type": "header", **header}) + "\n")
        for item in candidates:
            out.write(json.dumps({"type": "candidate", **item}, separators=(",", ":")) + "\n")
        out.flush()
        os.fsync(out.fileno())
    sync_dir(scratch)

    logical_total = sum(item["size"] for item in candidates)
    allocated_total = sum(item["blocks"] * 512 for item in candidates)
    print(f"root={root}")
    print(f"cutoff_utc={header['cutoff_utc']} age_hours={args.age_hours}")
    print(f"candidates={len(candidates)} logical_bytes={logical_total} allocated_bytes={allocated_total}")
    print(f"skipped_symlink_parquet_paths={symlink_count}")
    print(f"plan={plan_path}")
    if errors:
        print(f"scan_errors={len(errors)}; refusing deletion; first={errors[:5]}", file=sys.stderr)
        return 2
    if not args.apply:
        print("dry_run=true; rerun with --apply to unlink this age-filtered set")
        return 0

    groups = defaultdict(list)
    for item in candidates:
        groups[os.path.dirname(item["path"])].append(item)
    removed = skipped = failed = removed_logical = removed_allocated = 0
    with journal_path.open("x") as journal:
        journal.write(json.dumps({"type": "header", **header}) + "\n")
        journal.flush()
        os.fsync(journal.fileno())
        for parent, items in groups.items():
            outcomes = []
            try:
                dfd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            except OSError as exc:
                for item in items:
                    outcomes.append((item["path"], "error:" + str(exc)))
                    failed += 1
            else:
                try:
                    for item in items:
                        name = os.path.basename(item["path"])
                        try:
                            info = os.stat(name, dir_fd=dfd, follow_symlinks=False)
                            identity = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
                            expected = (item["dev"], item["ino"], item["size"], item["mtime_ns"])
                            if (not stat.S_ISREG(info.st_mode) or identity != expected
                                    or info.st_mtime_ns >= cutoff_ns):
                                outcomes.append((item["path"], "skipped_changed_or_newer"))
                                skipped += 1
                                continue
                            os.unlink(name, dir_fd=dfd)
                            outcomes.append((item["path"], "unlinked"))
                            removed += 1
                            removed_logical += info.st_size
                            removed_allocated += info.st_blocks * 512
                        except FileNotFoundError:
                            outcomes.append((item["path"], "already_missing"))
                            skipped += 1
                        except OSError as exc:
                            outcomes.append((item["path"], "error:" + str(exc)))
                            failed += 1
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            for path, outcome in outcomes:
                journal.write(json.dumps({"path": path, "outcome": outcome}) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
            print(f"processed_directory={parent} entries={len(items)}", flush=True)
    sync_dir(scratch)

    remaining, final_errors, final_symlinks = scan(root, cutoff_ns)
    summary = {
        **header, "removed_paths": removed, "skipped_paths": skipped, "failed_paths": failed,
        "removed_logical_bytes": removed_logical, "removed_allocated_bytes": removed_allocated,
        "remaining_old_regular_parquets": len(remaining), "final_scan_errors": final_errors[:5],
        "final_symlink_parquet_paths": final_symlinks,
        "available_bytes_after": os.statvfs(root).f_bavail * os.statvfs(root).f_frsize,
        "journal": str(journal_path),
    }
    summary_path = scratch / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    with summary_path.open("rb") as out:
        os.fsync(out.fileno())
    sync_dir(scratch)
    print(json.dumps(summary, indent=2))
    return 1 if failed or final_errors or remaining else 0


if __name__ == "__main__":
    raise SystemExit(main())
