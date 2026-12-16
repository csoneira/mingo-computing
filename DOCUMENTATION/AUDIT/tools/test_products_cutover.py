from pathlib import Path
import os
import json
import shutil
import pytest
from products_cutover import Unit,Transaction,validate,_identity


def fixture(tmp_path):
    old=tmp_path/"old"
    root=tmp_path/"products"
    stage=tmp_path/"staging"
    for path in (old,root,stage):
        path.mkdir()
    canon=old/"canonical"
    canon.mkdir()
    (canon/"lake").write_bytes(b"scientific product")
    os.link(canon/"lake",canon/"completed")
    producer=old/"producer"
    producer.mkdir()
    (producer/"registry").write_bytes(b"registry")
    staged=stage/"producer"
    shutil.copytree(producer,staged)
    units=[Unit(canon,root/"canonical"),Unit(producer,root/"producer",staged,old/"producer.backup")]
    return old,root,stage,units


def verify(unit):
    return (unit.source/"registry").read_bytes()==(unit.staged/"registry").read_bytes()


def test_apply_and_rollback_preserve_hardlinks_and_originals(tmp_path):
    old,root,stage,units=fixture(tmp_path)
    original=_identity(old/"canonical")
    product=_identity(old/"canonical/lake")
    producer=_identity(old/"producer")
    tx=Transaction(tmp_path/"journal")
    try:
        tx.apply(units,verify)
        assert _identity(root/"canonical")==original
        assert _identity(root/"canonical/lake")==_identity(root/"canonical/completed")==product
        assert _identity(old/"producer.backup")==producer
        assert (old/"producer").resolve()==root/"producer"
        assert (old/"canonical").resolve()==root/"canonical"
        tx.rollback()
        assert _identity(old/"canonical")==original
        assert _identity(old/"producer")==producer
        assert _identity(old/"canonical/lake")==product
        assert (stage/"producer/registry").read_bytes()==b"registry"
        assert not list(root.iterdir())
    finally:
        tx.close()
    records=[json.loads(line) for line in (tmp_path/"journal").read_text().splitlines()]
    assert records[-1]["event"]=="rolled-back"


def test_invalid_staged_copy_refuses_before_mutation(tmp_path):
    old,root,stage,units=fixture(tmp_path)
    (stage/"producer/registry").write_bytes(b"different")
    tx=Transaction(tmp_path/"journal")
    try:
        with pytest.raises(ValueError,match="comparison"):
            tx.apply(units,verify)
        assert not list(root.iterdir())
        assert (old/"canonical").is_dir()
        assert (old/"producer/registry").read_bytes()==b"registry"
    finally:
        tx.close()


def test_collision_and_overlap_rejected(tmp_path):
    old,root,stage,units=fixture(tmp_path)
    (root/"producer").mkdir()
    with pytest.raises(FileExistsError):
        validate(units,verify)
    (root/"producer").rmdir()
    with pytest.raises(ValueError,match="Overlapping"):
        validate([units[0],Unit(old/"canonical/lake",root/"other")],verify)


def test_interrupted_transaction_retains_evidence(tmp_path,monkeypatch):
    old,root,stage,units=fixture(tmp_path)
    tx=Transaction(tmp_path/"journal")
    def fail(source,target):
        raise OSError("injected link failure")
    monkeypatch.setattr(os,"symlink",fail)
    try:
        with pytest.raises(OSError):
            tx.apply(units,verify)
        assert tx.uncertain
        assert (root/"canonical/lake").read_bytes()==b"scientific product"
        with pytest.raises(RuntimeError,match="Uncertain"):
            tx.rollback()
        assert (old/"producer/registry").read_bytes()==b"registry"
    finally:
        tx.close()
    assert json.loads((tmp_path/"journal").read_text().splitlines()[-1])["event"]=="link-intent"


def test_rollback_refuses_changed_alias(tmp_path):
    old,root,stage,units=fixture(tmp_path)
    tx=Transaction(tmp_path/"journal")
    try:
        tx.apply(units,verify)
        (old/"producer").unlink()
        (old/"producer").symlink_to(stage)
        with pytest.raises(RuntimeError,match="Alias identity"):
            tx.rollback()
        assert (old/"producer.backup/registry").read_bytes()==b"registry"
    finally:
        tx.close()


def test_rename_does_not_replace_destination(tmp_path):
    from products_cutover import _rename_new
    a,b=tmp_path/"a",tmp_path/"b"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    with pytest.raises(OSError):
        _rename_new(a,b)
    assert a.read_bytes()==b"a" and b.read_bytes()==b"b"
