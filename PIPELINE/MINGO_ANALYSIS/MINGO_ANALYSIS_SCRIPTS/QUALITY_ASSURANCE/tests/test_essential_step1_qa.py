"""Non-plot tests of the explicit essential QA source boundary."""
import csv
import fcntl
import json
import os
import shutil

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.qa_core import essential_step1 as qa
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE import orchestrate_quality_assurance as orchestrator
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import (
    ACTIVITY_OWNED, output_columns, science_columns,
)

A = "mi0126317171353"
DATE = "2026-12-10T12:00:00+00:00"


def completed(tmp_path, *, wrong_identity=False):
    root = qa.guide.prepare_root(tmp_path / "station", "1", True)
    (root / ".step1.lock").touch()
    archive = root / "completed" / A
    archive.mkdir()
    (archive / f"{A}.dat").write_bytes(b"fixture")
    for task, dtype in enumerate((np.uint64, np.uint32, np.uint16, np.uint8, np.uint8)):
        columns = output_columns(task)
        frame = pd.DataFrame({key: [np.nan] for key in columns})
        frame["event_id"] = np.array([int(wrong_identity and task == 1)], dtype=np.int64)
        frame["datetime"] = pd.to_datetime(["2026-11-13"])
        frame["acquisition_type"] = np.array([1], dtype=np.int64)
        frame["param_hash"] = ""
        for key in ACTIVITY_OWNED[task]:
            frame[key] = np.array([0], dtype=dtype)
        if task >= 2:
            for key, value in zip(qa.Z_COLUMNS, [0., 90., 190., 420.]):
                frame[key] = value
        if task == 4:
            frame["track_fit_accepted"] = False
        for relative, target in qa.guide.task_lake_products(root, A):
            if relative.parent.name != f"task{task}":
                continue
            path = archive / relative
            path.parent.mkdir(exist_ok=True)
            if relative.name.startswith(("selftrigger_raw_", "auxiliary_")):
                product = frame.iloc[:0]
            elif relative.name.startswith("fitted_science_"):
                product = pd.DataFrame({key: [np.nan] for key in science_columns()})
                product["event_id"] = np.array([0], dtype=np.int64)
            else:
                product = frame
            product.to_parquet(path, index=False)
            os.link(path, target)
        qa.guide.record_status(root, task, A, DATE, 0.)
        qa.guide.record_status(root, task, A, DATE, 1.)
    record = {"station": "1", "acquisitions": [A], "configuration": "17", "mode": "make",
              "geometry": {"z_mm": [0., 90., 190., 420.]},
              "calibration": {"charge_difference_convention": "back_minus_front",
                              **{key: np.ones((4, 4)).tolist() for key in
                                 ("qf_pedestal", "qb_pedestal", "tdif_offset_ns", "tsum_offset_ns")}}}
    (root / "metadata" / f"calibration_{A}.json").write_text(json.dumps(record))
    return root


def test_explicit_essential_qa_uses_actual_completed_products(tmp_path, monkeypatch):
    root = completed(tmp_path)
    output = tmp_path / "qa"
    def forbidden(*args, **kwargs):
        raise AssertionError("Essential QA entered legacy QA or publication")
    for name in ("_publish_stage1_product_metadata", "rotate_previous_outputs",
                 "run_step", "build_total_summary", "build_from_file"):
        monkeypatch.setattr(orchestrator, name, forbidden)
    assert orchestrator.main(["--mode", "often", "--stations", "1",
                              "--essential-root", str(root),
                              "--essential-output-dir", str(output)]) == 0
    manifest = json.loads((output / "qa_manifest.json").read_text())
    assert manifest["acquisitions"] == 1
    assert manifest["reprocessing_authority"] is False
    assert manifest["statistical_quality"] == "not_evaluated"
    assert len(manifest["tables"]) == 11
    for task in range(5):
        row = pd.read_csv(output / f"task_{task}_metadata_activity.csv").iloc[0]
        assert row.filename_base == A and row.event_rows == 1
        assert row.pre_components == row.pos_components == 0
        assert pd.isna(row.component_retention_fraction)
        status = pd.read_csv(output / f"task_{task}_metadata_status.csv").iloc[0]
        assert status.completion_fraction == 1.0
    cal = pd.read_csv(output / "task_2_metadata_calibration.csv").iloc[0]
    assert cal.group_size == 1 and cal.p4_s4_tdif_offset_ns == 1
    assert pd.read_csv(output / "task_4_metadata_activity.csv").iloc[0].track_accepted_events == 0


@pytest.mark.parametrize("rows", [
    [(A, DATE, "0.0")],
    [(A, DATE, "1.0")],
    [(A, DATE, "0.0"), (A, DATE, "-1.0")],
    [(A, DATE, "0.0"), (A, DATE, "1.0"), (A, DATE, "1.0")],
    [(A, DATE, "0.0"), (A, "2026-12-10T12:00:01+00:00", "1.0")],
    [("mi0126317172949", DATE, "0.0"), (A, DATE, "1.0")],
])
def test_bad_status_does_not_publish(tmp_path, rows):
    root = completed(tmp_path)
    with (root / "metadata" / "task_2.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(qa.guide.STATUS_FIELDS)
        writer.writerows(rows)
    with pytest.raises(ValueError):
        qa.publish_metadata(root, "1", tmp_path / "qa")
    assert not (tmp_path / "qa").exists()


def test_interrupted_or_busy_station_does_not_publish(tmp_path):
    root = completed(tmp_path)
    with (root / ".step1.lock").open("r") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(RuntimeError, match="writer is active"):
            qa.publish_metadata(root, "1", tmp_path / "qa")
    (root / "working" / ".publishing").mkdir()
    with pytest.raises(RuntimeError, match="Interrupted processing"):
        qa.publish_metadata(root, "1", tmp_path / "qa")
    assert not (tmp_path / "qa").exists()


def test_identity_mismatch_fails_before_output(tmp_path):
    root = completed(tmp_path, wrong_identity=True)
    with pytest.raises(ValueError, match="identity/order"):
        qa.publish_metadata(root, "1", tmp_path / "qa")
    assert not (tmp_path / "qa").exists()


def test_counts_use_packed_masks_and_exact_denominator():
    frame = pd.DataFrame({"pre_column_activity": np.array([2**64-1, 0], dtype=np.uint64),
                          "pos_column_activity": np.array([2**63, 0], dtype=np.uint64)})
    row = qa.activity_observation(frame, 0)
    assert row["pre_components"] == 64 and row["pos_components"] == 1
    assert row["rejected_components"] == 63
    assert row["component_retention_fraction"] == 1 / 64


def test_root_symlink_and_nested_output_are_refused(tmp_path):
    root = completed(tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError, match="Symlink station root"):
        qa.publish_metadata(alias, "1", tmp_path / "qa")
    with pytest.raises(ValueError, match="separate trees"):
        qa.publish_metadata(root, "1", root / "qa")
    assert not (tmp_path / "qa").exists()


def test_joined_calibration_group_is_one_observation(tmp_path):
    root = completed(tmp_path)
    other = "mi0126317172949"
    original = root / "completed" / A
    second = root / "completed" / other
    second.mkdir()
    (second / f"{other}.dat").write_bytes(b"fixture")
    for relative, target in qa.guide.task_lake_products(root, other):
        destination = second / relative
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(original / str(relative).replace(other, A), destination)
        os.link(destination, target)
    for task in range(5):
        qa.guide.record_status(root, task, other, DATE, 0.)
        qa.guide.record_status(root, task, other, DATE, 1.)
    first_record = root / "metadata" / f"calibration_{A}.json"
    second_record = root / "metadata" / f"calibration_{other}.json"
    record = json.loads(first_record.read_text())
    record["acquisitions"] = [A, other]
    for path in (first_record, second_record):
        path.write_text(json.dumps(record))
    tables = qa.collect_metadata(root, "1")
    rows = tables["task_2_metadata_calibration.csv"]
    assert len(rows) == 1 and rows[0]["group_size"] == 2
    assert len(tables["task_2_metadata_activity.csv"]) == 2
    record["calibration"]["qf_pedestal"][0][0] = 2.
    second_record.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Joined calibration records disagree"):
        qa.collect_metadata(root, "1")
