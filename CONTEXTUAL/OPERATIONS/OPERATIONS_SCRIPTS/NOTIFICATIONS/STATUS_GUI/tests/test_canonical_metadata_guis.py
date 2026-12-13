"""Headless tests: GUI loaders consume only canonical metadata, not event products."""
from datetime import datetime, timedelta
import json
import pytest
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.STATUS_GUI.step1_status_timeline_gui import load_status_events, station_roots
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.STATUS_GUI.task2_calibration_timeline_gui import load_calibration_points, FAMILIES

NAME = "mi0126317171353"

def test_execution_metadata_only(tmp_path):
    metadata = tmp_path / "metadata"
    metadata.mkdir()
    (metadata/"task_0.csv").write_text("acquisition,execution_date,completion_fraction\n"
        f"{NAME},2026-11-13T17:13:53+00:00,0\n{NAME},2026-11-13T17:13:53+00:00,-1\n")
    (metadata/"task_5.csv").write_text("not a supported task")
    (metadata/f"calibration_{NAME}.json").write_text("must not be read")
    (tmp_path/"lake").symlink_to(tmp_path/"absent")
    roots = station_roots([f"1={tmp_path}"])
    rows = load_status_events(roots, now=datetime(2026,11,13,18), lookback=timedelta(hours=2))
    assert [(r.task,r.filename_base,r.completion) for r in rows] == [(0,NAME,0),(0,NAME,-1)]
    with pytest.raises(ValueError, match="station mismatch"):
        load_status_events({2:tmp_path},now=datetime(2026,11,13,18),lookback=timedelta(hours=2))

def test_calibration_metadata_only(tmp_path):
    metadata = tmp_path/"metadata"
    metadata.mkdir()
    (metadata/"task_0.csv").write_text("must not be read")
    record = {"station":"1","acquisitions":[NAME],"configuration":"17","mode":"file",
              "calibration":{
                  "qf_pedestal":[[0]],"qb_pedestal":[[2]],"tdif_offset_ns":[[3]],
                  "qfb_coefficients":{"P1s1":[4,5]},"qtdif_coefficients":{"P1s1":[6]},
                  "tsum_offset_ns":[[7]],"slewing_model":{"degree":1,"coefficients":{"P1s1":[8]}},
                  "pedestal_fit":{},"tdif_fit":{},"qfb_fit":{},"qtdif_fit":{},
                  "tsum_fit":{"pairs":{}},"slewing_fit":{}}}
    path = metadata/f"calibration_{NAME}.json"
    path.write_text(json.dumps(record))
    points = load_calibration_points({1:tmp_path})
    assert {p.family for p in points} == set(FAMILIES)
    zero = next(p for p in points if p.family=="qf_pedestal" and p.element=="P1s1")
    assert zero.value==0 and zero.status=="present" and zero.mode=="file"
    assert zero.acquisition==NAME and zero.time==datetime(2026,11,13,17,13,53)
    assert any(p.status=="missing" for p in points)
    assert {p.coefficient for p in points if p.family=="qfb_coefficients" and p.element=="P1s1"}=={"0","1"}
    with pytest.raises(ValueError,match="station mismatch"):
        load_calibration_points({2:tmp_path})
