"""Generation-bound calibration metadata must not borrow historical rows."""

import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_metadata import (
    GENERATION_FIELD, POLICY_FIELD, WRITE_IF_ENABLED, NO_NEW_MEASUREMENTS,
    NO_ACCEPTED_CHANNELS, EMPTY_POPULATION, CONFIGURED_SELFTRIGGER,
    CALIBRATION_IDENTITY_FIELDS, extract_calibration_metadata,
    should_drop_calibration_metadata_field, calibration_generation_fields,
    select_generation_calibration_row,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    atomic_write_parquet, save_metadata, stamp_reconstruction_artifact,
)

NAME = "mi0126317171353"
WIDTH = "P1_s1_Q_width_crosstalk_sigmoid_3strip_10_90_front"


def artifact(generation, policy=WRITE_IF_ENABLED):
    return {"reconstruction_provenance": {"2": {"generation_id": generation}},
            POLICY_FIELD: policy}


def test_exact_generation_not_latest_timestamp():
    metadata = pd.DataFrame([
        {"filename_base": NAME, "execution_timestamp": "2026-01-03", WIDTH: 200.},
        {"filename_base": NAME, "execution_timestamp": "2026-01-01",
         GENERATION_FIELD: "current", POLICY_FIELD: WRITE_IF_ENABLED, WIDTH: 10.},
        {"filename_base": NAME, "execution_timestamp": "2026-01-02",
         GENERATION_FIELD: "other", POLICY_FIELD: WRITE_IF_ENABLED, WIDTH: 100.},
        {"filename_base": "other-file", GENERATION_FIELD: "current",
         POLICY_FIELD: WRITE_IF_ENABLED, WIDTH: 300.},
    ])
    row = select_generation_calibration_row(metadata, basename=NAME, artifact_attrs=artifact("current"))
    assert row[WIDTH] == 10.
    assert select_generation_calibration_row(metadata, basename=NAME,
                                             artifact_attrs=artifact("missing")) is None
    assert select_generation_calibration_row(metadata, basename=NAME, artifact_attrs={}) is None
    assert select_generation_calibration_row(metadata.drop(columns=GENERATION_FIELD),
                                             basename=NAME, artifact_attrs=artifact("current")) is None
    with pytest.raises(ValueError, match="ambiguous"):
        select_generation_calibration_row(pd.concat([metadata, metadata.iloc[[1]]]),
                                          basename=NAME, artifact_attrs=artifact("current"))
    bad = metadata.copy()
    bad.loc[1, POLICY_FIELD] = NO_NEW_MEASUREMENTS
    with pytest.raises(ValueError, match="policy disagrees"):
        select_generation_calibration_row(bad, basename=NAME, artifact_attrs=artifact("current"))


@pytest.mark.parametrize("policy", [
    NO_NEW_MEASUREMENTS, NO_ACCEPTED_CHANNELS, EMPTY_POPULATION, CONFIGURED_SELFTRIGGER,
])
def test_no_metadata_policy_cannot_reuse_old_estimate(policy):
    metadata = pd.DataFrame([{"filename_base": NAME, GENERATION_FIELD: "current",
                              POLICY_FIELD: WRITE_IF_ENABLED, WIDTH: 12.}])
    assert select_generation_calibration_row(metadata, basename=NAME,
                                             artifact_attrs=artifact("current", policy)) is None


def test_generation_link_survives_parquet_and_csv_schema_expansion(tmp_path):
    frame = pd.DataFrame({"event_id": [7]})
    stamp_reconstruction_artifact(frame, {}, task=2, source_path=__file__,
                                  config={}, generation_id="reserved-id")
    frame.attrs[POLICY_FIELD] = WRITE_IF_ENABLED
    destination = tmp_path / "calibrated.parquet"
    atomic_write_parquet(frame, destination, index=False)
    read = pd.read_parquet(destination, columns=[])
    identity = calibration_generation_fields(read.attrs)
    assert identity == {GENERATION_FIELD: "reserved-id", POLICY_FIELD: WRITE_IF_ENABLED}

    path = tmp_path / "task_2_metadata_calibration.csv"
    pd.DataFrame([{"filename_base": NAME, "execution_timestamp": "earlier", WIDTH: 99.}]).to_csv(path, index=False)
    source = {"filename_base": NAME, "execution_timestamp": "now",
              **identity, WIDTH: 11., "unrelated": 42}
    row = extract_calibration_metadata(source)
    assert WIDTH not in source and source["unrelated"] == 42
    assert not should_drop_calibration_metadata_field(GENERATION_FIELD)
    assert not should_drop_calibration_metadata_field(POLICY_FIELD)
    assert should_drop_calibration_metadata_field("unrelated")
    save_metadata(path, row, preferred_fieldnames=CALIBRATION_IDENTITY_FIELDS,
                  drop_field_predicate=should_drop_calibration_metadata_field)
    stored = pd.read_csv(path)
    assert len(stored) == 2
    assert stored.iloc[0][WIDTH] == 99.
    assert pd.isna(stored.iloc[0][GENERATION_FIELD])
    selected = select_generation_calibration_row(stored, basename=NAME, artifact_attrs=read.attrs)
    assert selected[WIDTH] == 11.
    assert selected[GENERATION_FIELD] == "reserved-id"
