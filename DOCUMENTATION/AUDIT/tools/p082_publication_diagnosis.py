"""P082: bounded read-only diagnosis of STEP_FINAL publication artifacts."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time
from datetime import datetime, timezone

WORK = Path("/home/mingo/mingo-workspace/development")
ROOT = WORK / "repository"
SOURCE = Path("/home/mingo/mingo-computing/PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA")
STAGE = Path("/home/data/mingo-computing-products/.staging-P078/SIMULATED_DATA")
NAMES = (".step-final-publication.lock", ".step_final_simulation_params.csv.r7eibvip.tmp",
         ".step-final-publication.json", "step_final_simulation_params.csv")
LIMIT = 64 * 1024 * 1024

def inspect_file(p):
    try:
        s = p.lstat()
    except FileNotFoundError:
        return {"exists": False}
    d = {"exists": True, "regular": stat.S_ISREG(s.st_mode), "size": s.st_size,
         "device": s.st_dev, "inode": s.st_ino,
         "mtime_utc": datetime.fromtimestamp(s.st_mtime, timezone.utc).isoformat()}
    if not d["regular"]:
        return d
    if s.st_size <= LIMIT:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            a = os.fstat(f.fileno())
            if not stat.S_ISREG(a.st_mode) or (a.st_dev, a.st_ino) != (s.st_dev, s.st_ino):
                raise RuntimeError("Artifact identity changed")
            raw = f.read(LIMIT + 1)
            b = os.fstat(f.fileno())
        d["stable_read"] = (a.st_size, a.st_mtime_ns, a.st_ctime_ns) == (b.st_size, b.st_mtime_ns, b.st_ctime_ns) and len(raw) == b.st_size and len(raw) <= LIMIT
        if d["stable_read"]:
            d["sha256"] = hashlib.sha256(raw).hexdigest()
            if p.name == ".step-final-publication.json":
                try:
                    record = json.loads(raw)
                    state = record.get("state")
                    d["journal_state"] = state if state in ("ready", "preparing") else "unknown"
                    d["journal_target_count"] = len(record["targets"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    d["journal_state"] = "unparseable"
    return d

def observe(root):
    if root.resolve(strict=True) != root or not root.is_dir():
        raise RuntimeError("Unexpected root identity")
    names = set(NAMES)
    for p in root.iterdir():
        if p.name.startswith(".") and ("publication" in p.name or p.name.endswith((".tmp", ".step-final-staged"))):
            names.add(p.name)
            if len(names) > 100:
                raise RuntimeError("More than 100 root-level artifacts")
    return {name: inspect_file(root / name) for name in sorted(names)}

def locks(files):
    try:
        rows = Path("/proc/locks").read_text().splitlines()
    except OSError:
        return {"available": False}
    result = {"available": True}
    for label, d in files.items():
        if not d.get("regular"):
            continue
        key = (os.major(d["device"]), os.minor(d["device"]), d["inode"])
        count = 0
        for line in rows:
            for word in line.split():
                parts = word.split(":")
                if len(parts) != 3:
                    continue
                try:
                    if (int(parts[0], 16), int(parts[1], 16), int(parts[2])) == key:
                        count += 1
                except ValueError:
                    pass
        result[label] = count
    return result

def main():
    report_dir = WORK / "scratch/P082/run_001"
    report_dir.mkdir(parents=True, exist_ok=False)
    report = report_dir / "report.md"
    started = time.monotonic()
    status = 0
    lines = ["# P082 publication-artifact diagnosis", "", "Read-only; no migration, recovery, deletion or schedule edit."]
    try:
        sha = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        installed = subprocess.check_output(["git", "-C", "/home/mingo/mingo-computing", "rev-parse", "HEAD"], text=True).strip()
        lines += ["Source revision: " + sha, "Installed revision: " + installed]
        if installed != "4663655fe618ccc4a6bfd42ccaab60e7e9ce538c":
            raise RuntimeError("Installed revision changed")
        before = {label: observe(root) for label, root in (("source", SOURCE), ("stage", STAGE))}
        candidates = {label + "/" + name: d for label, entries in before.items() for name, d in entries.items() if name.startswith(".")}
        lock_counts = locks(candidates)
        after = {label: observe(root) for label, root in (("source", SOURCE), ("stage", STAGE))}
        lines += ["", "Artifact metadata (no scientific rows):", "```json", json.dumps(before, indent=2, sort_keys=True), "```",
                  "Kernel lock observation (instantaneous; namespace visibility limited): " + json.dumps(lock_counts, sort_keys=True),
                  "Two observations identical: " + str(before == after)]
        if before != after or not lock_counts["available"] or any(d.get("stable_read") is False for entries in before.values() for d in entries.values()):
            status = 1
        lines += ["", "No lock observation proves global quiescence. Root-level inspection only; a subsequent cutover must establish the full exclusive boundary and verify staged equivalence. No artifact disposition authorized."]
    except Exception as exc:
        status = 1
        lines += ["Diagnostic incomplete: " + type(exc).__name__]
    lines += ["Elapsed seconds: %.3f" % (time.monotonic() - started), "Diagnostic exit: " + str(status)]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(report)
    return status

if __name__ == "__main__":
    raise SystemExit(main())
