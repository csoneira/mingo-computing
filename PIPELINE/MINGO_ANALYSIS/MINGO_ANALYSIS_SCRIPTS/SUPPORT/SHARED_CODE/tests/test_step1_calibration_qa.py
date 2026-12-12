"""Task 2 metadata QA never decodes event products or gives a cut decision."""
import json
from pathlib import Path
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration import collect, read_record


NAMES = ("mi0126317171353", "mi0126317171453")


def fixture(tmp_path):
    root = tmp_path / "station"
    for subdir in ("working", "metadata", "lake/PARQUET_LAKE"):
        (root / subdir).mkdir(parents=True)
    (root / ".essential-step1-v3-station-1").touch()
    products = ((0, "raw"), (0, "selftrigger_raw"), (0, "auxiliary"),
                (1, "cleaned"), (2, "calibrated"), (3, "listed"),
                (4, "fitted"), (4, "fitted_science"))
    for name in NAMES:
        for task, product in products:
            archive = root / "completed" / name / f"task{task}"
            archive.mkdir(parents=True, exist_ok=True)
            folder = root / "lake/PARQUET_LAKE" / f"TASK_{task}"
            if product == "fitted_science":
                folder = folder / "SCIENCE"
            folder.mkdir(parents=True, exist_ok=True)
            lake = folder / f"{product}_{name}.parquet"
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


@pytest.mark.parametrize("relative", [
    "lake/PARQUET_LAKE/TASK_2/calibrated_{name}.parquet",
    "lake/PARQUET_LAKE/TASK_4/SCIENCE/fitted_science_{name}.parquet",
    "completed/{name}/task0/auxiliary_{name}.parquet",
])
def test_missing_nonterminal_product_is_not_complete(tmp_path, relative):
    root = fixture(tmp_path)
    (root / relative.format(name=NAMES[1])).unlink()
    with pytest.raises(ValueError, match="completely published"):
        collect(root, "1")


def test_symlinked_product_parent_is_not_accepted(tmp_path):
    root = fixture(tmp_path)
    folder = root / "lake/PARQUET_LAKE/TASK_2"
    moved = tmp_path / "other"
    folder.rename(moved)
    folder.symlink_to(moved, target_is_directory=True)
    with pytest.raises(ValueError, match="completely published"):
        collect(root, "1")


@pytest.mark.parametrize("missing", [True, False])
def test_pooled_member_record_must_exist_and_agree(tmp_path, missing):
    root = fixture(tmp_path)
    path = root / "metadata" / f"calibration_{NAMES[1]}.json"
    if missing:
        path.unlink()
    else:
        record = json.loads(path.read_text())
        record["configuration"] = "different"
        path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Missing or conflicting pooled"):
        collect(root, "1")


def test_file_mode_is_an_application_not_an_independent_fit(tmp_path):
    root = fixture(tmp_path)
    for name in NAMES:
        path = root / "metadata" / f"calibration_{name}.json"
        record = json.loads(path.read_text())
        record["mode"] = "file"
        # Separate applications of saved calibration with identical coefficients.
        record["acquisitions"] = [name]
        path.write_text(json.dumps(record))
    result = collect(root, "1")
    assert result["fit_groups"] == []
    assert len(result["application_groups"]) == 2
    assert all(item["fit_origin"] == "reused_fit_origin_unresolved"
               for item in result["application_groups"])
    assert all(item["fit_group_id"] is None for item in result["associations"])


def test_calibration_inventory_never_decodes_parquets(tmp_path, monkeypatch):
    root = fixture(tmp_path)
    import pandas as pd
    def forbidden(*args, **kwargs):
        raise AssertionError("QA must never decode event Parquets")
    monkeypatch.setattr(pd, "read_parquet", forbidden)
    assert len(collect(root, "1")["fit_groups"]) == 1
