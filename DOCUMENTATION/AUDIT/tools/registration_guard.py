"""Read-only exact-set checks for sequential Git worktree retirement."""
import os
import subprocess


def registrations(repo):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    raw = subprocess.check_output(
        ["git", "-C", str(repo), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
         "worktree", "list", "--porcelain", "-z"], env=env, timeout=30)
    result = {}
    for record in raw.split(b"\0\0"):
        fields = tuple(record.strip(b"\0").split(b"\0"))
        if fields == (b"",):
            continue
        if not fields[0].startswith(b"worktree "):
            raise ValueError("Invalid worktree record")
        path = os.fsdecode(fields[0][len(b"worktree "):])
        if path in result:
            raise ValueError("Duplicate worktree path")
        result[path] = fields[1:]
    return result


def expect_removed(before, after, path):
    """Return next expected state only if exactly this registration vanished."""
    if path not in before:
        raise ValueError("Selected registration not in baseline")
    expected = {key: value for key, value in before.items() if key != path}
    if after != expected:
        raise ValueError("Unexpected worktree registration delta")
    return expected
