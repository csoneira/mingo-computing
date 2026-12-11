"""Read-only historical worktree classification; never moves or deletes files."""
import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path


def git(args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false", *args], env=env)


def tree_entries(store, head):
    entries = {}
    for row in git(["--git-dir", str(store), "ls-tree", "-r", "-l", "-z", head]).split(b"\0"):
        if not row:
            continue
        header, name = row.split(b"\t", 1)
        mode, kind, oid, size = header.split()
        if kind != b"blob":
            raise ValueError("unsupported non-blob tree entry")
        entries[os.fsdecode(name)] = (mode.decode(), oid.decode(), int(size))
    return entries


def index_entries(source):
    entries = {}
    for row in git(["-C", str(source), "ls-files", "--stage", "-z"]).split(b"\0"):
        if not row:
            continue
        header, name = row.split(b"\t", 1)
        mode, oid, stage = header.split()
        entries.setdefault(os.fsdecode(name), []).append((mode.decode(), oid.decode(), stage.decode()))
    return entries


def status_paths(source):
    paths = set()
    for row in git(["-C", str(source), "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all"]).split(b"\0"):
        if row:
            if row[2:3] != b" " or b"R" in row[:2] or b"C" in row[:2]:
                raise ValueError("unexpected status format")
            paths.add(os.fsdecode(row[3:]))
    return paths


def identity(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def hashes(path, expected):
    sha = hashlib.sha256()
    blob = hashlib.sha1(f"blob {expected.st_size}\0".encode("ascii"))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if identity(os.fstat(stream.fileno())) != identity(expected):
            raise RuntimeError("file changed before hashing")
        while chunk := stream.read(1024 * 1024):
            sha.update(chunk)
            blob.update(chunk)
        if identity(os.fstat(stream.fileno())) != identity(expected):
            raise RuntimeError("file changed during hashing")
    return sha.hexdigest(), blob.hexdigest()


def classify(entry, index, changed, meta):
    if entry is None or changed or meta["kind"] != "regular":
        return "RETAIN"
    mode, oid, size = entry
    expected_mode = {"100644": 0o644, "100755": 0o755}.get(mode)
    if (expected_mode is not None and index == [(mode, oid, "0")]
            and meta["git_blob"] == oid and meta["size"] == size
            and meta["mode"] == expected_mode and meta["nlink"] == 1
            and meta["normal_owner"] and not meta["xattrs"]):
        return "BASE"
    return "RETAIN"


def build_manifest(source, store, head):
    source, store = Path(source), Path(store)
    if not re.fullmatch(r"[0-9a-f]{40}", head) or source.is_symlink() or store.is_symlink():
        raise ValueError("exact SHA-1 and ordinary paths required")
    if git(["-C", str(source), "rev-parse", "HEAD"]).decode().strip() != head:
        raise ValueError("source HEAD differs")
    root = source.lstat()
    tree, index, changed = tree_entries(store, head), index_entries(source), status_paths(source)
    rows = []

    def walk(directory):
        for path in sorted(directory.iterdir(), key=lambda p: os.fsencode(p.name)):
            name = path.relative_to(source).as_posix()
            s = path.lstat()
            if name == ".git":
                if not stat.S_ISREG(s.st_mode):
                    raise ValueError("expected linked-worktree .git file")
                continue
            if path.name == ".git" or s.st_dev != root.st_dev:
                raise ValueError("nested repository or device boundary")
            attrs = {a: os.getxattr(path, a, follow_symlinks=False).hex()
                     for a in os.listxattr(path, follow_symlinks=False)}
            meta = {"path": name, "mode": stat.S_IMODE(s.st_mode), "uid": s.st_uid,
                    "gid": s.st_gid, "normal_owner": (s.st_uid, s.st_gid) == (root.st_uid, root.st_gid),
                    "size": s.st_size, "blocks": s.st_blocks, "dev": s.st_dev, "ino": s.st_ino,
                    "nlink": s.st_nlink, "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns,
                    "xattrs": attrs}
            if stat.S_ISDIR(s.st_mode):
                meta.update(kind="directory", disposition="DIRECTORY")
                rows.append(meta)
                walk(path)
                continue
            if stat.S_ISREG(s.st_mode):
                digest, blob = hashes(path, s)
                meta.update(kind="regular", sha256=digest, git_blob=blob)
            elif stat.S_ISLNK(s.st_mode):
                meta.update(kind="symlink", target=os.readlink(path))
            else:
                raise ValueError("unsupported special file")
            if identity(path.lstat()) != identity(s):
                raise RuntimeError("file changed during inspection")
            meta["disposition"] = classify(tree.get(name), index.get(name), name in changed, meta)
            if meta["disposition"] == "BASE":
                meta["base_oid"] = tree[name][1]
            rows.append(meta)
    walk(source)
    present = {row["path"] for row in rows}
    if git(["-C", str(source), "rev-parse", "HEAD"]).decode().strip() != head or index_entries(source) != index or status_paths(source) != changed:
        raise RuntimeError("Git state changed during inspection")
    return {"schema": 1, "source": str(source), "store": str(store), "head": head,
            "root": {"mode": stat.S_IMODE(root.st_mode), "uid": root.st_uid, "gid": root.st_gid,
                     "mtime_ns": root.st_mtime_ns},
            "entries": rows, "absent_head_paths": sorted(set(tree) - present)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "store", "head", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if Path(args.output).resolve().is_relative_to(Path(args.source).resolve()):
        raise ValueError("manifest must be outside source")
    payload = json.dumps(build_manifest(args.source, args.store, args.head), ensure_ascii=True, indent=2).encode() + b"\n"
    with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


if __name__ == "__main__":
    main()
