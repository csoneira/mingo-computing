"""Create private archival scaffolding only; no source moves or deletion."""
import argparse
import os
import re
import stat
from pathlib import Path


def require_private(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError(f"Not an owned private directory: {path}")


def prepare(workspace, packet):
    workspace = Path(workspace)
    if not workspace.is_absolute() or workspace.resolve(strict=True) != workspace:
        raise ValueError("Workspace must be an absolute nonsymlink path")
    if not re.fullmatch(r"L[0-9]{3}(?:R[0-9]*)?", packet):
        raise ValueError("Invalid archival packet identifier")
    require_private(workspace)
    archive = workspace / "archive"
    require_private(archive)
    manifests = archive / "manifests"
    states = archive / "worktree-state"
    require_private(manifests)
    require_private(states)
    targets = (manifests / packet.lower(), states / packet)
    if any(os.path.lexists(path) for path in targets):
        raise FileExistsError("Packet destination already exists; reconcile rather than overwrite")
    # Parents already exist and have been checked. Create both batch parents
    # before the caller creates per-tree directories. Never create a files/
    # directory that must later be an absent atomic-rename destination.
    for path in targets:
        path.mkdir(mode=0o700)
        require_private(path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--packet", required=True)
    args = parser.parse_args()
    for path in prepare(args.workspace, args.packet):
        print(path)


if __name__ == "__main__":
    main()
