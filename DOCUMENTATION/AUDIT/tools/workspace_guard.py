"""Read-only pre/postflight guard for a dedicated MINGO development clone.

This is a lifecycle guard, not an OS sandbox. It creates/deletes nothing.
Use before and after an authorized test packet, with the same revision.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path


class GuardError(RuntimeError):
    pass


# Environment overrides can redirect Git to an unrelated repository or index.
FORBIDDEN_GIT_ENV = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE", "GIT_QUARANTINE_PATH", "GIT_CONFIG", "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS", "GIT_PREFIX", "GIT_CEILING_DIRECTORIES",
}


def ordinary_directory(path: Path) -> Path:
    if not path.is_absolute() or path != path.resolve(strict=True) or not path.is_dir():
        raise GuardError(f"Expected an existing absolute nonsymlink directory: {path}")
    return path


def git(repo: Path, *args: str) -> bytes:
    if FORBIDDEN_GIT_ENV.intersection(os.environ):
        raise GuardError("Git environment redirection is not permitted")
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(
        ["git", "-C", str(repo), "-c", "gc.auto=0", "-c",
         "maintenance.auto=false", "-c", "core.fsmonitor=false", *args],
        env=env, stderr=subprocess.PIPE, timeout=30,
    )


def assert_clean_workspace(workspace: Path, branch: str, revision: str) -> None:
    workspace = ordinary_directory(workspace)
    repo = ordinary_directory(workspace / "development" / "repository")
    ordinary_directory(workspace / "development" / "scratch")
    git_dir = ordinary_directory(repo / ".git")
    ordinary_directory(git_dir / "objects")
    if any((git_dir / "objects" / "info" / name).exists() or
           (git_dir / "objects" / "info" / name).is_symlink()
           for name in ("alternates", "http-alternates")):
        raise GuardError("Shared Git object alternates are not permitted")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise GuardError("An exact SHA-1 revision is required")
    for key, expected in (("--show-toplevel", repo), ("--git-common-dir", git_dir),
                          ("--git-dir", git_dir)):
        actual = Path(os.fsdecode(git(repo, "rev-parse", "--path-format=absolute", key).rstrip(b"\n")))
        if actual != expected:
            raise GuardError(f"Unexpected Git directory for {key}")
    if git(repo, "rev-parse", "HEAD").decode().strip() != revision:
        raise GuardError("HEAD differs from the authorized revision")
    if git(repo, "symbolic-ref", "-q", "HEAD").decode().strip() != f"refs/heads/{branch}":
        raise GuardError("Branch differs from the authorized branch")
    worktrees = [os.fsdecode(row[len(b"worktree "):])
                 for row in git(repo, "worktree", "list", "--porcelain", "-z").split(b"\0")
                 if row.startswith(b"worktree ")]
    if worktrees != [str(repo)]:
        raise GuardError("Unexpected registered worktrees; one independent checkout required")
    # Reject index flags which can hide ordinary worktree changes from status.
    for row in git(repo, "ls-files", "-v", "-z").split(b"\0"):
        if row and row[:1] != b"H":
            raise GuardError("Nonstandard index flags or entries require explicit review")
    # Include ignored products, not just normal untracked or modified files.
    state = git(repo, "status", "--porcelain=v1", "-z", "--no-renames",
                "--untracked-files=all", "--ignored=matching", "--ignore-submodules=none")
    if state:
        count = len([row for row in state.split(b"\0") if row])
        raise GuardError(f"Checkout has {count} status entries, including ignored files; preserve and review")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    try:
        assert_clean_workspace(args.workspace, args.branch, args.revision)
    except (GuardError, OSError, subprocess.SubprocessError) as exc:
        # Avoid dumping Git subprocess output or private paths from status.
        print(f"BLOCKED: {exc if isinstance(exc, GuardError) else type(exc).__name__}")
        return 1
    print("PASS: authorized revision, independent checkout, one registration, clean including ignored files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
