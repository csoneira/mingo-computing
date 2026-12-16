"""Sealed DAT delivery, reserve, no-clobber and interrupted ownership tests."""
import fcntl
import os

import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import ingest_step1 as ingest

guide=ingest.guide
A="mi0126317171353"
B="mi0126317172949"


def fixture(tmp_path,name=A):
    root=guide.prepare_root(tmp_path/"station","1",True)
    directory=tmp_path/"sealed"
    directory.mkdir()
    source=directory/f"{name}.dat"
    source.write_bytes(b"sealed data fixture\n")
    (directory/"run.csv").write_text("test dictionary\nconf,start,end,P1,P2,P3,P4\n17,2026-01-01,2026-12-31,0,90,190,420\n")
    return root,source


def deliver(source,root,station,reserve):
    return ingest.deliver_sealed_dat(source,root,station,reserve,run_config=source.parent/"run.csv")


@pytest.mark.parametrize("copy",[False,True])
def test_delivery_same_device_and_copy_path(tmp_path,monkeypatch,copy):
    root,source=fixture(tmp_path)
    original=source.stat()
    if copy:
        monkeypatch.setattr(ingest,"_same_device",lambda info,inbox:False)
    target=deliver(source,root,"1",1)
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
        deliver(source,root,"1",1)
    assert other.read_bytes()==b"existing"
    assert source.is_file()
    assert not list((root/"working").iterdir())


def test_busy_writer_refuses_delivery(tmp_path):
    root,source=fixture(tmp_path)
    with (root/".step1.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError,match="busy"):
            deliver(source,root,"1",1)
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
        deliver(source,root,"1",1)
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
        deliver(source,root,"1",1)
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
        deliver(source,root,"1",1)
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
        deliver(source,root,"1",1)
    assert source.is_file() and not (root/"inbox"/source.name).exists()
    assert (root/"working"/f".ingress-{A}").is_dir()


def test_source_symlink_and_wrong_station_refused(tmp_path):
    root,source=fixture(tmp_path)
    alias=source.parent/f"{B}.dat"
    alias.symlink_to(source)
    with pytest.raises(ValueError,match="Symlink"):
        deliver(alias,root,"1",1)
    wrong=source.parent/"mi0226307211752.dat"
    wrong.write_bytes(b"station 2")
    with pytest.raises(ValueError,match="Wrong station"):
        deliver(wrong,root,"1",1)
    assert not list((root/"inbox").iterdir())
    assert not list((root/"working").iterdir())


def test_unresolved_physical_run_regime_refuses_delivery(tmp_path):
    root,source=fixture(tmp_path)
    (source.parent/"run.csv").write_text("test dictionary\nconf,start,end,P1,P2,P3,P4\n17,2025-01-01,2025-12-31,0,90,190,420\n")
    with pytest.raises(ValueError,match="No exact configured run regime"):
        deliver(source,root,"1",1)
    assert source.is_file()
    assert not list((root/"inbox").iterdir()) and not list((root/"working").iterdir())


def test_simulation_header_conflict_refused_before_claim(tmp_path):
    root=guide.prepare_root(tmp_path/"station0","0",True)
    directory=tmp_path/"sealed"
    directory.mkdir()
    source=directory/"mi0000001000000.dat"
    source.write_text("# param_hash=unexpected\n")
    registry=directory/"registry.csv"
    registry.write_text("file_name,param_hash,z_plane_1,z_plane_2,z_plane_3,z_plane_4\n"+source.name+",expected,0,90,190,420\n")
    with pytest.raises(ValueError,match="DAT/hash conflict"):
        ingest.deliver_sealed_dat(source,root,"0",1,simulation_registry=registry)
    assert source.is_file() and not list((root/"working").iterdir())
    source.write_text("# param_hash=expected\n")
    target=ingest.deliver_sealed_dat(source,root,"0",1,simulation_registry=registry)
    assert target.read_text()=="# param_hash=expected\n"
    assert not source.exists()


def test_source_from_another_v3_root_is_not_consumed(tmp_path):
    root,source=fixture(tmp_path)
    other=guide.prepare_root(tmp_path/"other","1",True)
    prior=other/"inbox"/source.name
    prior.write_bytes(b"existing queued acquisition")
    with pytest.raises(ValueError,match="existing essential station root"):
        ingest.deliver_sealed_dat(prior,root,"1",1,run_config=source.parent/"run.csv")
    assert prior.read_bytes()==b"existing queued acquisition"
    assert not list((root/"inbox").iterdir())


def test_already_linked_source_refused(tmp_path):
    root,source=fixture(tmp_path)
    alias=source.parent/"preserved.dat"
    os.link(source,alias)
    with pytest.raises(ValueError,match="one hard link"):
        deliver(source,root,"1",1)
    assert source.samefile(alias)
    assert not list((root/"inbox").iterdir())


def test_completed_acquisition_identity_cannot_be_requeued(tmp_path):
    root,source=fixture(tmp_path)
    alias=A.replace("mi01","mi0I")
    archive=root/"completed"/alias
    archive.mkdir()
    (archive/f"{alias}.dat").write_bytes(b"earlier acquisition")
    for relative,target in guide.task_lake_products(root,alias):
        product=archive/relative
        product.parent.mkdir(exist_ok=True)
        product.write_bytes(b"opaque complete fixture")
        os.link(product,target)
    with pytest.raises(FileExistsError,match="identity"):
        deliver(source,root,"1",1)
    assert source.is_file()
    assert not list((root/"inbox").iterdir()) and not list((root/"working").iterdir())


def test_deferred_identity_rejected_before_delivery(tmp_path):
    root,source=fixture(tmp_path)
    name=A.replace("mi01","mi0I")
    work=root/"deferred"/name
    work.mkdir(parents=True)
    (work/f"{name}.dat").write_bytes(b"deferred acquisition")
    (work/"deferral.json").write_text("{}")
    with pytest.raises(FileExistsError,match="identity"):
        deliver(source,root,"1",1)
    assert source.is_file()
    assert not list((root/"inbox").iterdir())
