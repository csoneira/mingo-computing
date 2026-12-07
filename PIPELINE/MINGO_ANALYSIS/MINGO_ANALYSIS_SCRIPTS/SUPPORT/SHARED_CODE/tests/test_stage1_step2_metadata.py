"""QA and ancillary consumers read the authoritative Step 2 product."""
import json

import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_metadata import load_characterization_metadata
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_derived import SCHEMA_VERSION, source_signature


def test_prefer_current_complete_row_and_keep_legacy_history(tmp_path):
    directory = tmp_path / "STAGE_1/EVENT_DATA/STEP_2/ACQUISITIONS"
    directory.mkdir(parents=True)
    lake = tmp_path / "STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
    lake.mkdir(parents=True)
    path = lake / "postprocessed_new.parquet"
    path.write_bytes(b"fixture")
    result = {"schema_version": SCHEMA_VERSION, "source_file": path.name,
              "source_signature": source_signature(path),
              "reconstruction_provenance": {"5": {"generation_id": "abc"}},
              "robust_efficiency": {"filename_base": "new", "eff1_robust": .9}}
    (directory / "postprocessed_new.json").write_text(json.dumps(result))
    legacy = pd.DataFrame({"filename_base": ["old", "new"],
                           "P1_eff_robust": [.5, .6], "legacy_only": [1, 2]})
    merged = load_characterization_metadata(tmp_path, "robust_efficiency", legacy).set_index("filename_base")
    assert merged.loc["old", "metadata_source"] == "legacy_csv"
    assert merged.loc["new", "metadata_source"] == "stage1_step2"
    assert merged.loc["new", "P1_eff_robust"] == .9
    assert pd.isna(merged.loc["new", "legacy_only"])
    # Do not present an older derived generation as current.
    path.write_bytes(b"changed input")
    assert load_characterization_metadata(tmp_path, "robust_efficiency", legacy).iloc[-1]["P1_eff_robust"] == .6
    # Offloaded characterized acquisitions retain their recorded metadata.
    path.unlink()
    assert load_characterization_metadata(tmp_path, "robust_efficiency", legacy).iloc[-1]["P1_eff_robust"] == .9


def test_pre_lake_diagnostic_is_not_a_station_product(tmp_path):
    directory = tmp_path / "STAGE_1/EVENT_DATA/STEP_2/ACQUISITIONS"
    directory.mkdir(parents=True)
    (directory / "postprocessed_x.json").write_text(json.dumps({
        "schema_version": SCHEMA_VERSION, "source_file": "postprocessed_x.parquet",
        "reconstruction_provenance": {"4": {"generation_id": "abc"}},
        "efficiency": {"filename_base": "x"}}))
    assert load_characterization_metadata(tmp_path, "efficiency", pd.DataFrame()).empty

def test_task7_uses_ungated_generation(tmp_path):
    directory = tmp_path / "STAGE_1/EVENT_DATA/STEP_2/TASK_7/METADATA"
    directory.mkdir(parents=True)
    lake = tmp_path / "STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE"
    lake.mkdir(parents=True)
    source = lake / "fitted_x.parquet"
    source.write_bytes(b"fixture")
    record = {"schema_version": SCHEMA_VERSION, "source_file": source.name,
              "source_signature": source_signature(source), "characterization_family": "efficiency",
              "reconstruction_provenance": {"4": {"generation_id": "fit"}},
              "efficiency": {"filename_base": "x", "efficiency_metadata_available": 1},
              "efficiency_status": {"available": True}}
    (directory / "fitted_x.json").write_text(json.dumps(record))
    rows = load_characterization_metadata(tmp_path, "efficiency", pd.DataFrame())
    assert rows["filename_base"].tolist() == ["x"]
    record["reconstruction_provenance"]["5"] = {"generation_id": "gate"}
    (directory / "fitted_x.json").write_text(json.dumps(record))
    assert load_characterization_metadata(tmp_path, "efficiency", pd.DataFrame()).empty


def test_task_owned_csv_preserves_history(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_metadata import load_step2_task_csv
    directory = tmp_path / "STAGE_1/EVENT_DATA/STEP_2/TASK_5/METADATA"
    directory.mkdir(parents=True)
    path = directory / "task_5_metadata_execution.csv"
    pd.DataFrame({"filename_base": ["new"], "seconds": [2]}).to_csv(path, index=False)
    legacy = pd.DataFrame({"filename_base": ["old", "new"], "seconds": [1, 3]})
    merged = load_step2_task_csv(tmp_path, 5, path.name, legacy).set_index("filename_base")
    assert merged.loc["old", "seconds"] == 1
    assert merged.loc["new", "seconds"] == 2
    assert merged.loc["old", "metadata_source"] == "legacy_csv"
    assert merged.loc["new", "metadata_source"] == "stage1_step2"
