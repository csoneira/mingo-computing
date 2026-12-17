"""Opt-in durable publication of one checked, closed Octave HLD DAT stage.

This publisher does not establish historical queue ownership or deliver to
Step 1. Its receipt binds the caller-supplied HLD/MAT names to exact output
bytes; the wrapper must independently prove that the selected HLD produced
that MAT before treating the receipt as an ingress authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_receipt(path: Path, payload: dict) -> None:
    descriptor, name = tempfile.mkstemp(prefix=".hld-receipt-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path, follow_symlinks=False)
        _sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def verify_retained_mat(var_root: Path, name: str) -> Path:
    """Verify the exact MAT retained after successful native export.

    unpackingContinuous.m checks the temporary MAT before export, then
    moves it into varData and removes the temporary directory.
    """
    if not re.fullmatch(r"mi0[1-4]\d{11}", name):
        raise ValueError("Invalid acquisition identity")
    directory = Path(var_root) / "varData"
    expected = directory / f"{name}.mat"
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Missing or aliased retained MAT directory")
    mats = list(directory.glob("*.mat"))
    if mats != [expected] or expected.is_symlink():
        raise RuntimeError("Native retained MAT identity mismatch")
    info = expected.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size <= 0 or info.st_nlink != 1:
        raise RuntimeError("Native retained MAT is not an exclusive nonempty regular file")
    return expected


def publish(stage: Path, final: Path, selected_hld: str, source_mat: str) -> Path:
    """Publish exact staged bytes without overwrite; retain evidence on failure."""
    stage, final = Path(stage), Path(final)
    if not stage.is_absolute() or not final.is_absolute() or stage.parent != final.parent:
        raise ValueError("HLD stage and final must share one absolute directory")
    if not re.fullmatch(r"mi0[1-4]\d{11}\.dat", final.name):
        raise ValueError("Require canonical physical DAT name")
    if stage.name != f".{final.name}.hld-stage" or source_mat != f"{final.stem}.mat":
        raise ValueError("HLD stage/MAT output identity mismatch")
    if not re.fullmatch(r"mi0[1-4]\d{11}\.hld", selected_hld) or selected_hld != f"{final.stem}.hld":
        raise ValueError("Invalid selected HLD identity: require exact HLD/MAT/DAT stem")
    if stage.parent.is_symlink() or stage.is_symlink() or final.is_symlink():
        raise ValueError("Symlink HLD output path")
    receipt = final.with_name(f".{final.name}.receipt.json")
    if final.exists() or receipt.exists() or receipt.is_symlink():
        raise FileExistsError("HLD publication or receipt already exists")
    info = stage.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size == 0 or info.st_nlink != 1:
        raise ValueError("Require nonempty singly linked closed HLD stage")
    digest = hashlib.sha256()
    descriptor = os.open(stage, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
        checked = os.fstat(handle.fileno())
        if ((checked.st_dev, checked.st_ino, checked.st_size, checked.st_mtime_ns)
                != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)):
            raise RuntimeError("HLD stage changed during publication")
        os.fsync(handle.fileno())
    os.link(stage, final, follow_symlinks=False)
    _sync_directory(final.parent)
    published = final.stat()
    if ((published.st_dev, published.st_ino, published.st_size, published.st_mtime_ns)
            != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)):
        raise RuntimeError("HLD stage changed before durable receipt")
    payload = {"selected_hld": selected_hld, "source_mat": source_mat,
               "file_name": final.name, "sha256": digest.hexdigest(),
               "size": info.st_size, "device": info.st_dev, "inode": info.st_ino}
    _write_receipt(receipt, payload)
    stage.unlink()
    _sync_directory(stage.parent)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--final", type=Path, required=True)
    parser.add_argument("--selected-hld", required=True)
    parser.add_argument("--source-mat", required=True)
    args = parser.parse_args()
    print(publish(args.stage, args.final, args.selected_hld, args.source_mat), flush=True)


if __name__ == "__main__":
    main()
