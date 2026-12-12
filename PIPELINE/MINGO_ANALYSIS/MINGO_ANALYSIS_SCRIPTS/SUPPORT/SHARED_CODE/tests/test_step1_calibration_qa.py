"""Task 2 metadata QA never decodes event products or gives a cut decision."""
import json
from pathlib import Path
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration import collect, read_record


NAMES = ("mi0126317171353", "mi0126317171453")


def fixture(tmp_path):
    root = tmp_path / "station"
    for subdir in ("working", "metadata", "lake/PARQUET_LAKE/TASK_4"):
        (root / subdir).mkdir(parents=True)
    (root / ".essential-step1-v3-station-1").touch()
    for name in NAMES:
        archive = root / "completed" / name / "task4"
        archive.mkdir(parents=True)
        lake = root / "lake/PARQUET_LAKE/TASK_4" / f"fitted_{name}.parquet"
        lake.write_bytes(b"opaque event payload")
        (archive / lake.name).hardlink_to(lake)
    record = {"station": "1", "acquisitions": list(NAMES), "configuration": "17", "mode": "make",
              "calibration": {
                  "qf_pedestal": [[0]], "qb_pedestal": [[0]],
                  "pedestal_fit": {"P1_s1_F": {"fit_status": "fit_succeeded", "offset": 0, "fit_n": 4}},
                  "tdif_offset_ns": [[0]],
                  "tdif_fit": {"P1_s1": {"status": "missing", "fit_n": None}},
                  "qfb_coefficients": {"P1s1": [0]},
                  "qfb_fit": {"P1_s1": {"status": "invalid", "fit_n_selected": float("nan")}},
                  "qtdif_coefficients": {"P1s1": [0]},
                  "qtdif_fit": {"P1_s1": {"status": "fit_succeeded", "fit_n_selected": 3}},
                  "tsum_offset_ns": [[0]],
                  "tsum_fit": {"pairs": {"P1s1:P3s1": {"offset_ns": 0, "fit_n": 2}}},
                  "slewing_model": {"degree": 1, "coefficients": {"P1s1": [0]}},
                  "slewing_fit": {"status": "fit_succeeded", "fit_n": 7},
              }}
    for name in NAMES:
        (root / "metadata" / f"calibration_{name}.json").write_text(json.dumps(record))
    return root


def test_pooled_fit_is_one_observation_and_zero_is_present(tmp_path):
    root = fixture(tmp_path)
    result = collect(root, "1")
    assert len(result["associations"]) == 2
    assert len(result["fit_groups"]) == 1
    stages = result["fit_groups"][0]["stages"]
    assert set(stages) == {"pedestal", "tdif", "qfb", "qtdif", "tsum", "slewing"}
    assert stages["pedestal"]["observations"][0]["offset"] == {"status": "present", "value": 0}
    assert stages["qfb"]["observations"][0]["fit_n"]["status"] == "nonfinite"
    assert result["assessment"] == "not_assessed"


def test_station_mismatch_and_publication_guard(tmp_path):
    root = fixture(tmp_path)
    path = root / "metadata" / f"calibration_{NAMES[0]}.json"
    with pytest.raises(ValueError, match="station"):
        read_record(path, "2")
    (root / "working/.publishing").touch()
    with pytest.raises(RuntimeError, match="Publication"):
        collect(root, "1")


def test_incomplete_acquisition_is_rejected_without_parquet_decode(tmp_path):
    root = fixture(tmp_path)
    (root / "completed" / NAMES[1] / "task4" / f"fitted_{NAMES[1]}.parquet").unlink()
    with pytest.raises(ValueError, match="completely published"):
        collect(root, "1")
