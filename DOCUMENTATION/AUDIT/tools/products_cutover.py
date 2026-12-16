"""Reversible storage relocation primitives.

No host paths, CLI, automatic recovery, scheduling or writer activation.
Caller must hold a verified exclusive operational boundary throughout apply
and rollback. A persisted intent without a completion record requires review.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
import json
import os
from pathlib import Path
import stat


def _identity(path: Path):
    info=path.lstat()
    return (info.st_dev,info.st_ino,stat.S_IFMT(info.st_mode))


def _sync_dir(path: Path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _rename_new(source: Path,target: Path):
    # Linux atomic no-clobber rename. No fallback to overwrite-capable rename.
    libc=ctypes.CDLL(None,use_errno=True)
    rename=libc.renameat2
    rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    rename.restype=ctypes.c_int
    if rename(-100,os.fsencode(source),-100,os.fsencode(target),1):
        err=ctypes.get_errno()
        raise OSError(err,os.strerror(err),str(source),str(target))


@dataclass(frozen=True)
class Unit:
    source: Path
    target: Path
    staged: Path|None=None
    backup: Path|None=None


def _ordinary(path: Path):
    if not path.is_absolute() or path.resolve(strict=True)!=path:
        raise ValueError(f"Require ordinary absolute path: {path}")
    if not (path.is_dir() or path.is_file()):
        raise ValueError(f"Require regular file or directory: {path}")


def _fresh(path: Path):
    if not path.is_absolute() or path.parent.resolve(strict=True)!=path.parent:
        raise ValueError(f"Require ordinary target parent: {path}")
    if os.path.lexists(path):
        raise FileExistsError(path)


def validate(units,verify_copy):
    """Check all units before changing any path; verify_copy checks staged bytes/metadata."""
    seen=[]
    for unit in units:
        src,dst=unit.source,unit.target
        _ordinary(src)
        _fresh(dst)
        if (unit.staged is None)!=(unit.backup is None):
            raise ValueError("Staged copy requires an explicit original backup")
        paths=[src,dst]
        if unit.staged is None:
            if src.stat().st_dev!=dst.parent.stat().st_dev:
                raise ValueError("Direct move must remain on one filesystem")
        else:
            stage,backup=unit.staged,unit.backup
            _ordinary(stage)
            _fresh(backup)
            if src.is_dir()!=stage.is_dir() or stage.stat().st_dev!=dst.parent.stat().st_dev or src.stat().st_dev!=backup.parent.stat().st_dev:
                raise ValueError("Invalid staged or backup filesystem/type")
            if _identity(src)==_identity(stage):
                raise ValueError("Staged copy cannot be the original")
            if verify_copy(unit) is not True:
                raise ValueError("Staged source comparison failed")
            paths.extend((stage,backup))
        for path in paths:
            if any(path==other or path in other.parents or other in path.parents for other in seen):
                raise ValueError("Overlapping migration paths")
            seen.append(path)


class Transaction:
    """Durably record operations; rollback explicitly before any writer resumes."""
    def __init__(self,journal: Path):
        _fresh(journal)
        self.stream=journal.open("x",encoding="utf-8")
        self.journal=journal
        self.actions=[]
        self.uncertain=False
        _sync_dir(journal.parent)

    def record(self,event,**fields):
        self.stream.write(json.dumps({"event":event,**fields},sort_keys=True)+"\n")
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def close(self):
        self.stream.close()

    def rename(self,source,target):
        ident=_identity(source)
        self.record("rename-intent",source=str(source),target=str(target),identity=ident)
        self.uncertain=True
        _rename_new(source,target)
        self.actions.append(("rename",source,target,ident))
        _sync_dir(source.parent)
        _sync_dir(target.parent)
        self.record("rename-done",source=str(source),target=str(target),identity=ident)
        self.uncertain=False

    def link(self,source,target):
        self.record("link-intent",source=str(source),target=str(target))
        self.uncertain=True
        os.symlink(str(target),source)
        ident=_identity(source)
        self.actions.append(("link",source,target,ident))
        _sync_dir(source.parent)
        self.record("link-done",source=str(source),target=str(target),identity=ident)
        self.uncertain=False

    def apply(self,units,verify_copy):
        validate(units,verify_copy)
        self.record("validated",units=len(units))
        for unit in units:
            if unit.staged is None:
                self.rename(unit.source,unit.target)
            else:
                self.rename(unit.staged,unit.target)
                self.rename(unit.source,unit.backup)
            self.link(unit.source,unit.target)
            if unit.source.resolve(strict=True)!=unit.target or _identity(unit.source.resolve())!=_identity(unit.target):
                raise RuntimeError("Compatibility alias verification failed")
        self.record("applied")

    def rollback(self):
        if self.uncertain:
            raise RuntimeError("Uncertain operation; preserve journal and inspect manually")
        # No automatic rollback after process restart or writer resumption.
        while self.actions:
            kind,source,target,ident=self.actions[-1]
            if kind=="link":
                if not source.is_symlink() or os.readlink(source)!=str(target) or _identity(source)!=ident:
                    raise RuntimeError("Alias identity changed; preserve evidence")
                self.record("rollback-link-intent",source=str(source),identity=ident)
                self.uncertain=True
                source.unlink()
                _sync_dir(source.parent)
            else:
                if _identity(target)!=ident or os.path.lexists(source):
                    raise RuntimeError("Rename identity changed; preserve evidence")
                self.record("rollback-rename-intent",source=str(source),target=str(target),identity=ident)
                self.uncertain=True
                _rename_new(target,source)
                _sync_dir(source.parent)
                _sync_dir(target.parent)
            self.actions.pop()
            self.record("rollback-done",kind=kind,source=str(source),target=str(target))
            self.uncertain=False
        self.record("rolled-back")
