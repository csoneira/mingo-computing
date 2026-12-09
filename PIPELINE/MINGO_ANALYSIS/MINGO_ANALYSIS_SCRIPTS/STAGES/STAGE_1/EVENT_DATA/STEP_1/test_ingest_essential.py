"""Sealed DAT delivery, reserve, no-clobber and interrupted ownership tests."""
import fcntl
import os

import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1 import ingest_essential as ingest

guide=ingest.guide
A="mi0126317171353"
B="mi0126317172949"


def fixture(tmp_path,name=A):
    root=guide.prepare_root(tmp_path/"station","1",True)
    directory=tmp_path/"sealed"
    directory.mkdir()
    source=directory/f"{name}.dat"
    source.write_bytes(b"sealed data fixture\n")
    return root,source


@pytest.mark.parametrize("copy",[False,True])
def test_delivery_same_device_and_copy_path(tmp_path,monkeypatch,copy):
    root,source=fixture(tmp_path)
    original=source.stat()
    if copy:
        monkeypatch.setattr(ingest,"_same_device",lambda info,inbox:False)
    target=ingest.deliver_sealed_dat(source,root,"1",1)
    assert target==root/"inbox"/f"{A}.dat"
    assert target.read_bytes()==b"sealed data fixture\n"
    assert not source.exists()
    assert (target.stat().st_ino==original.st_ino)==(not copy)
    assert not list((root/"working").iterdir())
    assert list((root/"inbox").iterdir())==[target]


@pytest.mark.parametrize("alias",[False,True])
def test_duplicate_identity_never_overwrites(tmp_path,alias):
    root,source=fixture(tmp_path)
    name=A.replace("mi01","mi0I") if alias else A
    other=root/"inbox"/f"{name}.dat"
    other.write_bytes(b"existing")
    with pytest.raises(FileExistsError,match="identity"):
        ingest.deliver_sealed_dat(source,root,"1",1)
    assert other.read_bytes()==b"existing"
    assert source.is_file()
    assert not list((root/"working").iterdir())


def test_busy_writer_refuses_delivery(tmp_path):
    root,source=fixture(tmp_path)
    with (root/".step1.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError,match="busy"):
            ingest.deliver_sealed_dat(source,root,"1",1)
    assert source.is_file() and not list((root/"inbox").iterdir())


def test_full_disk_no_claim_or_copy(tmp_path,monkeypatch):
    root,source=fixture(tmp_path)
    monkeypatch.setattr(ingest,"_same_device",lambda info,inbox:False)
    class Full:
        f_bavail=1
        f_frsize=1
        f_files=10
        f_favail=10
    monkeypatch.setattr(guide.os,"statvfs",lambda path:Full())
    with pytest.raises(OSError,match="Insufficient free space"):
        ingest.deliver_sealed_dat(source,root,"1",1)
    assert source.is_file() and not list((root/"inbox").iterdir())
    assert not list((root/"working").iterdir())


def test_partial_copy_keeps_source_and_guard(tmp_path,monkeypatch):
    root,source=fixture(tmp_path)
    monkeypatch.setattr(ingest,"_same_device",lambda info,inbox:False)
    def fail(inp,out,**kwargs):
        out.write(b"partial")
        raise OSError("injected partial copy")
    monkeypatch.setattr(ingest.shutil,"copyfileobj",fail)
    with pytest.raises(OSError,match="partial copy"):
        ingest.deliver_sealed_dat(source,root,"1",1)
    assert source.read_bytes()==b"sealed data fixture\n"
    assert not (root/"inbox"/source.name).exists()
    assert (root/"working"/f".ingress-{A}").is_dir()
    with pytest.raises(RuntimeError,match="Interrupted processing"):
        guide.validate_completed_lake(root,"1")


def test_post_link_sync_failure_preserves_both_names(tmp_path,monkeypatch):
    root,source=fixture(tmp_path)
    sync=guide.sync_directory
    def fail(path):
        if path==root/"inbox":
            raise OSError("injected directory sync")
        sync(path)
    monkeypatch.setattr(guide,"sync_directory",fail)
    with pytest.raises(OSError,match="directory sync"):
        ingest.deliver_sealed_dat(source,root,"1",1)
    target=root/"inbox"/source.name
    assert source.samefile(target)
    assert (root/"working"/f".ingress-{A}").is_dir()
    with pytest.raises(RuntimeError,match="Interrupted processing"):
        guide.validate_completed_lake(root,"1")


def test_changed_source_during_copy_refused(tmp_path,monkeypatch):
    root,source=fixture(tmp_path)
    monkeypatch.setattr(ingest,"_same_device",lambda info,inbox:False)
    original=ingest.shutil.copyfileobj
    def change(inp,out,**kwargs):
        original(inp,out,**kwargs)
        with source.open("ab") as stream:
            stream.write(b"unexpected change")
    monkeypatch.setattr(ingest.shutil,"copyfileobj",change)
    with pytest.raises(RuntimeError,match="changed during delivery"):
        ingest.deliver_sealed_dat(source,root,"1",1)
    assert source.is_file() and not (root/"inbox"/source.name).exists()
    assert (root/"working"/f".ingress-{A}").is_dir()


def test_source_symlink_and_wrong_station_refused(tmp_path):
    root,source=fixture(tmp_path)
    alias=source.parent/f"{B}.dat"
    alias.symlink_to(source)
    with pytest.raises(ValueError,match="Symlink"):
        ingest.deliver_sealed_dat(alias,root,"1",1)
    wrong=source.parent/"mi0226307211752.dat"
    wrong.write_bytes(b"station 2")
    with pytest.raises(ValueError,match="Wrong station"):
        ingest.deliver_sealed_dat(wrong,root,"1",1)
    assert not list((root/"inbox").iterdir())
    assert not list((root/"working").iterdir())
