"""Shared local/CI runner for the frozen Step 1 non-plot regression selection."""
import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.dont_write_bytecode = True
from workspace_guard import FORBIDDEN_GIT_ENV, assert_clean_workspace

SELECTION = "DOCUMENTATION/AUDIT/STEP1_RELEASE_SELECTION.json"
LOCK = "CONTEXTUAL/CONFIG/CONTENTS/packages/python-lock.txt"
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLAS_NUM_THREADS")


def git(repo, *args):
    if FORBIDDEN_GIT_ENV.intersection(os.environ):
        raise ValueError("Git environment redirection")
    return subprocess.check_output(["git", "-C", str(repo), "-c", "core.fsmonitor=false", *args],
                                   env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1"), timeout=30)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selection(repo):
    spec = json.loads((repo / SELECTION).read_text())
    paths = spec["nonplot_test_paths"]
    if spec["version"] != 3 or len(paths) != 21 or len(set(paths)) != 21:
        raise ValueError("Expected version 3 and 21 distinct reviewed modules")
    for name in paths:
        p = repo / name
        if Path(name).is_absolute() or ".." in Path(name).parts or name.startswith("-") or p.resolve() != p or not p.is_file():
            raise ValueError(f"Invalid test path: {name}")
    git(repo, "ls-files", "--error-unmatch", "--", *paths)
    return paths


def snapshot(repo, revision):
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or git(repo, "rev-parse", "HEAD").decode().strip() != revision:
        raise ValueError("Unexpected source revision")
    if git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip() != str(repo / ".git"):
        raise ValueError("Expected standalone checkout")
    if [r for r in git(repo, "worktree", "list", "--porcelain", "-z").split(b"\0") if r.startswith(b"worktree ")] != [os.fsencode(f"worktree {repo}")]:
        raise ValueError("Extra worktree")
    if git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching", "--ignore-submodules=none"):
        raise ValueError("Checkout is not clean, including ignored files")
    if any(row and row[:1] != b"H" for row in git(repo, "ls-files", "-v", "-z").split(b"\0")):
        raise ValueError("Unexpected index flags")
    if any(os.path.lexists(repo / ".git/objects/info" / name) for name in ("alternates", "http-alternates")):
        raise ValueError("Unexpected shared object store")
    for name in (".git", ".git/HEAD", ".git/index", ".git/config"):
        if (repo / name).is_symlink():
            raise ValueError("Symlinked Git metadata")
    def walk_error(exc):
        raise exc
    names = []
    for parent, dirs, files in os.walk(repo, followlinks=False, onerror=walk_error):
        if Path(parent) == repo:
            dirs.remove(".git")
        names.extend(str((Path(parent) / name).relative_to(repo)) for name in dirs + files)
    return (git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
            digest(repo / ".git/index"), tuple(sorted(names)),
            (repo / ".git/HEAD").read_bytes(), digest(repo / ".git/config"))


@contextmanager
def runner_lock(allowed_root):
    """Cooperative lock for this runner; never delete the lock inode."""
    fd = os.open(allowed_root / ".step1-runner.lock",
                 os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError("Unsafe runner lock file")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another Step 1 runner is active") from exc
        yield
    finally:
        os.close(fd)


def run(repo, revision, run_dir, allowed_root):
    if not allowed_root.is_absolute() or allowed_root.resolve(strict=True) != allowed_root or not allowed_root.is_dir():
        raise ValueError("Expected an existing nonsymlink run root")
    if not run_dir.is_absolute() or run_dir.resolve() != run_dir or not run_dir.is_relative_to(allowed_root) or run_dir == allowed_root or run_dir.is_relative_to(repo):
        raise ValueError("Run directory must be a fresh external path inside the allowed root")
    with runner_lock(allowed_root):
        if shutil.disk_usage(allowed_root).free < 1024**3:
            raise ValueError("Less than 1 GiB available for the test run")
        return _run(repo, revision, run_dir)


def _run(repo, revision, run_dir):
    before = snapshot(repo, revision)
    paths = selection(repo)
    manifest = {"revision": revision, "selection_version": 3, "selection_sha256": digest(repo / SELECTION),
                "lock_sha256": digest(repo / LOCK), "tests": paths, "python": sys.version,
                "packages": sorted((d.metadata.get("Name", ""), d.version) for d in importlib.metadata.distributions()),
                "timeout_seconds": 60, "status": "RUNNING"}
    run_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in ("tmp", "home", "cache", "mpl"):
        (run_dir / name).mkdir(mode=0o700)
    env = dict(os.environ)
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    env.update({key: "1" for key in THREADS})
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", GIT_OPTIONAL_LOCKS="0",
               HOME=str(run_dir / "home"), TMPDIR=str(run_dir / "tmp"), XDG_CACHE_HOME=str(run_dir / "cache"),
               MPLCONFIGDIR=str(run_dir / "mpl"))
    command = [sys.executable, "-B", "-m", "pytest", "-q", "-ra", "-p", "no:cacheprovider", "--basetemp", str(run_dir / "pytest"), *paths]
    manifest["command"] = command
    report = run_dir / "run.json"
    report.write_text(json.dumps(manifest, indent=2) + "\n")
    started = time.monotonic()
    code = 1
    try:
        with (run_dir / "pytest.log").open("xb") as output:
            with subprocess.Popen(command, cwd=repo, env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True) as proc:
                try:
                    code = proc.wait(timeout=60)
                except BaseException:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
                    raise
    except subprocess.TimeoutExpired:
        code = 124
    finally:
        manifest.update(pytest_exit_code=code, elapsed_seconds=time.monotonic() - started, status="BLOCKED")
        try:
            if snapshot(repo, revision) != before:
                raise ValueError("Checkout paths, refs, HEAD, config or index changed")
            manifest["postflight"] = "PASS"
            manifest["status"] = "PASS" if code == 0 else "FAILED"
        except Exception as exc:
            manifest["postflight"] = f"BLOCKED: {type(exc).__name__}"
            code = 1
        manifest["exit_code"] = code
        report.write_text(json.dumps(manifest, indent=2) + "\n")
    with (run_dir / "pytest.log").open("rb") as output:
        output.seek(max(0, output.seek(0, os.SEEK_END) - 20000))
        print(output.read().decode(errors="replace"))
    print(f"{manifest['status']}: {report}")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--workspace", type=Path)
    mode.add_argument("--ci", action="store_true")
    parser.add_argument("--branch")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    if args.ci:
        if os.environ.get("GITHUB_ACTIONS") != "true" or repo != Path(os.environ["GITHUB_WORKSPACE"]).resolve():
            parser.error("--ci requires the GitHub Actions checkout")
        allowed = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    else:
        if not args.branch or repo != args.workspace / "development/repository":
            parser.error("Use the authorized independent checkout and branch")
        assert_clean_workspace(args.workspace, args.branch, args.revision)
        allowed = args.workspace / "development/scratch"
    return run(repo, args.revision, args.run_dir, allowed)


if __name__ == "__main__":
    raise SystemExit(main())
