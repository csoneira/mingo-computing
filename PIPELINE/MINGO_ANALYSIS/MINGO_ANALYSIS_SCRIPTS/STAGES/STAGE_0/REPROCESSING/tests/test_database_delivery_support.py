"""Recognize only bounded scientific support failures for safe deferral."""
import sys
from pathlib import Path
import csv
import hashlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import database_delivery as delivery
from database_delivery import support_reason
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as guide


def test_task2_support_reasons_are_specific():
    pedestal=("RuntimeError: No successful three-strip crosstalk centers or configured "
              "historical median for (1, 1, 'F'); cannot calibrate the charge pedestal coherently.")
    timing=("Insufficient timing support: Tsum calibration has 10 disconnected strip groups; "
            "accepted_edges=6")
    no_route=("Insufficient timing support: Tsum calibration has no complete measured itinerary; "
              "accepted_edges=34")
    assert support_reason([pedestal],1)=="insufficient_pedestal_support"
    assert support_reason(["ValueError: Empty main Task 2 calibration support; no fallback authorized"],1)=="empty_calibration_support"
    assert support_reason([timing],76)=="disconnected_timing_graph"
    assert support_reason([no_route],76)=="disconnected_timing_graph"
    assert support_reason([timing],1) is None
    assert support_reason([pedestal,timing],76) is None
    assert support_reason(["RuntimeError: unknown pedestal error"],1) is None


def test_partial_task2_progress_can_be_deferred_without_losing_dat(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","4",True)
    name="mi0425063060048"
    work=root/"working"/name
    work.mkdir()
    source=work/f"{name}.dat"
    source.write_bytes(b"preserved acquisition")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    (work/"task1").mkdir()
    (work/"task1"/f"cleaned_{name}.parquet").write_bytes(b"private cleaned evidence")
    for task,fraction in ((0,1.0),(1,1.0),(2,0.2)):
        with (root/"metadata"/f"task_{task}.csv").open("w",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=("acquisition","completion_fraction"))
            writer.writeheader();writer.writerow({"acquisition":name,"completion_fraction":fraction})
    monkeypatch.setattr(delivery,"g",guide,raising=False)
    delivery.defer(root,"4",name,digest,"insufficient_pedestal_support")
    archived=root/"deferred"/name
    assert archived.is_dir() and not list((root/"working").iterdir())
    assert hashlib.sha256((archived/f"{name}.dat").read_bytes()).hexdigest()==digest
    assert guide.deferred_names(root,"4")==[name]
