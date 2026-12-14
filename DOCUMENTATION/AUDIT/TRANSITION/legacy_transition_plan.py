#!/usr/bin/env python3
"""Read-only verifier and cron candidate renderer for a temporary legacy runtime.

This utility never creates a checkout or installs a schedule. A candidate is
not activation authority. Qualify actual jobs, imports and locks separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

OLD_REVISION = "4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4"
OLD_CRON_SHA = "6490689c9efbde0cc2339bff8d6463547a9cee7f61f9b8574bfe7a7baed69bb8"
STAGE = "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES"
WRAPPER = "CONTEXTUAL/CONFIG/SETUP/run-job.sh"
LOGGER = "CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh"
SNAPSHOT = "CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/VERSION_CONTROL/snapshot_config.py"
ALIASES = (
    ".venv",
    "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS",
    "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS",
    "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME",
    "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY",
)
ENV_LINE = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_]*\s*=")
ROOT_VAR = re.compile(r"\$(?:\{(?P<braced>DATAFLOW_ROOT|MASTER_STAGE_ROOT|PYTHON_BIN)\}|(?P<bare>DATAFLOW_ROOT|MASTER_STAGE_ROOT|PYTHON_BIN)(?![A-Za-z0-9_]))")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _git(root: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return subprocess.run(["git", "-C", str(root), *args], env=env,
                          check=True, capture_output=True, text=True,
                          timeout=15).stdout


def _root(path: Path) -> Path:
    if (not path.is_absolute() or path.is_symlink() or not path.is_dir()
            or path.resolve(strict=True) != path
            or not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(path))):
        raise ValueError(f"Require canonical shell-safe absolute root: {path}")
    return path


def _roots(production: Path, legacy: Path) -> tuple[Path, Path]:
    production, legacy = _root(production), _root(legacy)
    if production == legacy or production in legacy.parents or legacy in production.parents:
        raise ValueError("Production and legacy roots must be disjoint")
    return production, legacy


def verify_runtime(production: Path, legacy: Path, revision: str = OLD_REVISION) -> dict:
    production, legacy = _roots(production, legacy)
    gitdir = legacy / ".git"
    if not gitdir.is_dir() or gitdir.is_symlink() or (gitdir / "objects/info/alternates").exists():
        raise ValueError("Require a standalone checkout without object alternates")
    if _git(legacy, "rev-parse", "--show-toplevel").strip() != str(legacy):
        raise ValueError("Unexpected legacy Git root")
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or _git(legacy, "rev-parse", "HEAD").strip() != revision:
        raise ValueError("Unexpected legacy revision")
    if _git(legacy, "rev-parse", "--abbrev-ref", "HEAD").strip() != "HEAD":
        raise ValueError("Legacy runtime must be detached, not a development branch")
    if _git(legacy, "status", "--porcelain=v1", "--untracked-files=no").strip():
        raise ValueError("Legacy runtime has tracked changes")
    flags = _git(legacy, "ls-files", "-v", "-z").split("\0")
    if any(line.startswith("S ") or line[:1].islower() for line in flags):
        raise ValueError("Hidden index flags in legacy runtime")
    tracked = set(_git(legacy, "ls-files", "-z").split("\0")) - {""}
    extra = set(_git(legacy, "ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    extra.update(_git(legacy, "ls-files", "--others", "--ignored", "--exclude-standard", "-z").split("\0"))
    if extra - set(ALIASES) - {""}:
        raise ValueError("Unexpected local files in legacy runtime; review privately")
    verified = {}
    for rel in ALIASES:
        if any(p == rel or p.startswith(rel + "/") for p in tracked):
            raise ValueError(f"Alias would cover tracked source: {rel}")
        left, right = production / rel, legacy / rel
        if not right.is_symlink() or not left.is_dir() or not right.is_dir():
            raise ValueError(f"Missing shared directory alias: {rel}")
        if not left.samefile(right):
            raise ValueError(f"Shared directory differs: {rel}")
        st = left.stat()
        verified[rel] = {"device": st.st_dev, "inode": st.st_ino, "target": str(left.resolve(strict=True))}
    for rel in (WRAPPER, f"{STAGE}/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh"):
        p = legacy / rel
        if rel not in tracked or not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(legacy):
            raise ValueError(f"Missing pinned legacy source: {rel}")
    return {"legacy_revision": revision, "legacy_root": str(legacy),
            "production_root": str(production), "aliases": verified}


def job_lines(text: str) -> list[tuple[int, str, str]]:
    jobs = []
    for n, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ENV_LINE.match(line):
            continue
        shortcut = stripped.startswith("@")
        fields = stripped.split(None, 1 if shortcut else 5)
        if len(fields) != (2 if shortcut else 6):
            raise ValueError(f"Malformed active cron line {n}")
        if shortcut and fields[0] not in {"@reboot", "@yearly", "@annually", "@monthly", "@weekly", "@daily", "@midnight", "@hourly"}:
            raise ValueError(f"Unknown cron shortcut on line {n}")
        jobs.append((n, " ".join(fields[:-1]), fields[-1]))
    return jobs


def _legacy_command(command: str, production: Path, legacy: Path, *, snapshot: bool = False) -> str:
    root_tokens = (str(production), "$DATAFLOW_ROOT", "$" + "{DATAFLOW_ROOT}")
    wrapped = any(command.startswith(f"/bin/bash {root}/{WRAPPER} -- ") for root in root_tokens)
    logged = any(command.startswith(f"/bin/bash {root}/{LOGGER} ") for root in root_tokens)
    if SNAPSHOT in command:
        if not snapshot or not any(command.endswith(f"{root}/{SNAPSHOT}") for root in root_tokens):
            raise ValueError("Snapshot group ownership requires explicit separate review")
        command += " --group task_scripts --group simulation_scripts"
    elif snapshot:
        raise ValueError("Explicit snapshot action requires the exact snapshot utility")
    if not (wrapped or logged) or (logged and " -- " not in command):
        raise ValueError("Legacy reroute requires exact installed setup or logging wrapper")
    if any(token in command for token in (chr(96), "$(", "<(", ">(", "$" + "{!", "\n", "\r")):
        raise ValueError("Unreviewed shell expansion in managed command")
    if re.search(r"'[^']*\$(?:\{)?(?:DATAFLOW_ROOT|MASTER_STAGE_ROOT|PYTHON_BIN)\b[^']*'", command):
        raise ValueError("Root variable inside single quotes requires manual review")
    if re.search(r"\\\$(?:\{)?(?:DATAFLOW_ROOT|MASTER_STAGE_ROOT|PYTHON_BIN)\b", command):
        raise ValueError("Escaped root variable requires manual review")
    roots = {"DATAFLOW_ROOT": str(legacy), "MASTER_STAGE_ROOT": f"{legacy}/{STAGE}",
             "PYTHON_BIN": f"{legacy}/.venv/bin/python3"}
    rewritten = ROOT_VAR.sub(lambda m: roots[m.group("braced") or m.group("bare")], command)
    rewritten = re.sub(re.escape(str(production)) + r"(?=/|[\s\"']|$)", lambda _: str(legacy), rewritten)
    target = WRAPPER if wrapped else LOGGER
    if not rewritten.startswith(f"/bin/bash {legacy}/{target} "):
        raise ValueError("Failed to select legacy wrapper")
    if ROOT_VAR.search(rewritten) or str(production) in rewritten or "@REPO_ROOT@" in rewritten:
        raise ValueError("Unresolved production-root reference requires review")
    if re.search(r"[;&|<>%\n\r#]", rewritten):
        raise ValueError("Unreviewed shell control operator in managed command")
    # Cron expands argument variables before exec. Isolate both environment
    # and literal source paths, keeping the original resource gates and locks.
    prefix = ["/usr/bin/env", "-u", "PYTHONPATH", "-u", "PYTHONHOME",
              "-u", "DATAFLOW_PATHS_CONFIG", "PYTHONDONTWRITEBYTECODE=1",
              f"DATAFLOW_ROOT={legacy}", f"MASTER_STAGE_ROOT={legacy}/{STAGE}",
              f"PYTHON_BIN={legacy}/.venv/bin/python3", f"VIRTUAL_ENV={legacy}/.venv",
              f"PATH={legacy}/.venv/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"]
    return shlex.join(prefix) + " " + rewritten


def render_candidate(original: bytes, manifest: dict, production: Path, legacy: Path) -> bytes:
    production, legacy = _roots(production, legacy)
    if manifest.get("crontab_sha256") != digest(original):
        raise ValueError("Crontab changed since review")
    text = original.decode("utf-8", errors="strict")
    if "\r" in text:
        raise ValueError("Require LF crontab")
    jobs = job_lines(text)
    decisions = manifest.get("jobs")
    if not isinstance(decisions, dict) or set(decisions) != {str(n) for n, _, _ in jobs}:
        raise ValueError("Every active job requires exactly one explicit decision")
    lines = text.splitlines(keepends=True)
    for n, schedule, command in jobs:
        decision = decisions[str(n)]
        if not isinstance(decision, dict) or set(decision) != {"command_sha256", "action"}:
            raise ValueError(f"Invalid decision for line {n}")
        if decision["command_sha256"] != digest(command.encode()):
            raise ValueError(f"Command changed on line {n}")
        action = decision["action"]
        if action == "canonical":
            continue
        if action in {"hold", "retire"}:
            lines[n - 1] = f"# MINGO TRANSITION {action.upper()} " + lines[n - 1]
        elif action in {"legacy", "legacy_snapshot"}:
            ending = "\n" if lines[n - 1].endswith("\n") else ""
            cmd = _legacy_command(command, production, legacy, snapshot=action == "legacy_snapshot")
            lines[n - 1] = f"{schedule} {cmd}{ending}"
        else:
            raise ValueError(f"Unknown action for line {n}")
    return "".join(lines).encode()


def reviewed_manifest(original: bytes) -> dict:
    """Only the exact historical 50-job P011 rollback schedule is recognized.

    This is a conservative proposed routing, not per-job host qualification.
    Both simulation and legacy reconstruction still use old source initially.
    """
    if digest(original) != OLD_CRON_SHA:
        raise ValueError("Installed crontab differs from reviewed P011 snapshot")
    jobs = job_lines(original.decode("utf-8"))
    if len(jobs) != 50:
        raise ValueError("Expected the exact 50 active historical commands")
    legacy = {19, 21, 24, 25, 26, 27, 28, *range(31, 38), *range(41, 45), 49, 50}
    hold = {9, 11, 12, 15, 16, 17, 18, 20, 22, 23}
    decisions = {}
    for ordinal, (n, _, command) in enumerate(jobs, 1):
        action = ("legacy_snapshot" if ordinal == 7 else "retire" if ordinal == 10
                  else "legacy" if ordinal in legacy else "hold" if ordinal in hold
                  else "canonical")
        decisions[str(n)] = {"command_sha256": digest(command.encode()), "action": action}
    return {"crontab_sha256": digest(original), "jobs": decisions}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", type=Path, required=True)
    parser.add_argument("--legacy", type=Path, required=True)
    parser.add_argument("--crontab", type=Path)
    parser.add_argument("--decisions", type=Path)
    parser.add_argument("--propose-manifest", action="store_true")
    args = parser.parse_args()
    try:
        if args.propose_manifest:
            if not args.crontab or args.decisions:
                raise ValueError("Manifest proposal requires only --crontab")
            print(json.dumps(reviewed_manifest(args.crontab.read_bytes()), indent=2, sort_keys=True))
            return
        if bool(args.crontab) != bool(args.decisions):
            raise ValueError("Provide both crontab and decisions, or neither")
        info = verify_runtime(args.production, args.legacy)
        if args.crontab:
            result = render_candidate(args.crontab.read_bytes(), json.loads(args.decisions.read_text()), args.production, args.legacy)
            print(json.dumps(info, sort_keys=True), file=sys.stderr)
            sys.stdout.buffer.write(result)
        else:
            print(json.dumps(info, indent=2, sort_keys=True))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Preflight rejected: {exc}\n")


if __name__ == "__main__":
    main()
