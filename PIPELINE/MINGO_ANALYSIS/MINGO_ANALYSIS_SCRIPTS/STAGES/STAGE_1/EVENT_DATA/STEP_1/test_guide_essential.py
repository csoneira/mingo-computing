"""Operational tests of the minimal isolated acquisition runner."""
import csv
import importlib.util
import json
from pathlib import Path
import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("guide_essential",HERE/"guide_essential.py")
guide=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)


def test_claim_and_status_are_minimal_and_idempotent(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    work=guide.choose_work(root,"1")
    assert not dat.exists()
    assert (work/dat.name).read_bytes()==b"ready"
    assert guide.choose_work(root,"1")==work
    guide.record_status(root,0,work.name,0.,"2026-12-08T00:00:00+00:00")
    guide.record_status(root,0,work.name,1.)
    with (root/"metadata/task_0.csv").open() as f:
        rows=list(csv.DictReader(f))
    assert rows==[{"acquisition":work.name,"execution_date":"2026-12-08T00:00:00+00:00","completion_fraction":"1.0"}]
    with pytest.raises(ValueError,match="identity mismatch"):
        guide.prepare_root(root,"0")


def test_failed_task_retains_original_and_records_failure(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    def fail(argv):
        raise RuntimeError("injected failure")
    with pytest.raises(RuntimeError,match="injected failure"):
        guide.process_one(root,"1",None,None,execute=fail)
    work=root/"working"/dat.stem
    assert (work/dat.name).read_bytes()==b"ready"
    assert not list((root/"completed").iterdir())
    with (root/"metadata/task_0.csv").open() as f:
        assert list(csv.DictReader(f))[0]["completion_fraction"]=="-1.0"


def test_incomplete_stage_is_not_replayed(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    work=guide.choose_work(root,"1")
    (work/"task0").mkdir()
    def fail(argv):
        pytest.fail("Incomplete stage must not be silently overwritten")
    with pytest.raises(FileNotFoundError):
        guide.process_one(root,"1",None,None,execute=fail)


def test_empty_queue_and_wrong_station(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    (root/"inbox/mi0226317171353.dat").write_bytes(b"other station")
    assert guide.choose_work(root,"1") is None
