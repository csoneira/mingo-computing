"""Scientific tests for the essential Task 0 and mixed-granularity rules."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    measurement_filter_mask, reconstruction_input_activity, validate_task0,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS, measurement_activity, project_activity,
)


def test_all_64_raw_bits_and_range_bounds():
    values = np.eye(64, dtype=float) * 1000
    values[0, 0] = -1000
    data = pd.DataFrame(values, columns=MEASUREMENT_COLUMNS)
    bounds = {"q": [-1000, 1000], "t": [-1000, 1000]}
    pre = measurement_activity(data)
    expected = np.left_shift(np.uint64(1), np.arange(64, dtype=np.uint64))
    np.testing.assert_array_equal(pre, expected)
    passed = measurement_filter_mask(data, bounds)
    np.testing.assert_array_equal(pre & passed, expected)
    data["pre_column_activity"], data["passes_task_0"], data["pos_column_activity"] = pre, passed, pre & passed
    validate_task0(data, bounds)


def test_independent_filters_and_missing_measurements():
    data = pd.DataFrame(np.zeros((1, 64)), columns=MEASUREMENT_COLUMNS)
    data.iloc[0, :8] = [1001, -999, -1001, 100, np.nan, np.inf, 0, -1000]
    bounds = {"q": [-1000, 1000], "t": [-1000, 0]}
    pre = measurement_activity(data)
    passed = measurement_filter_mask(data, bounds)
    assert int(pre[0]) == 0b10001111
    assert int((pre & passed)[0]) == 0b10000010
    assert int(passed[0]) & (1 << 6)  # zero passes range, never establishes presence
    data["pre_column_activity"], data["passes_task_0"], data["pos_column_activity"] = pre, passed, pre & passed
    validate_task0(data, bounds)
    data["pos_column_activity"] = pre
    with pytest.raises(ValueError, match="pre AND filter"):
        validate_task0(data, bounds)


def test_reconstruction_is_not_occupancy():
    raw = np.array([0, 1, 2, 3, 0x303], dtype=np.uint64)
    channels = reconstruction_input_activity(raw, 1)
    assert channels.tolist() == [0, 0, 0, 1, 17]
    assert project_activity(raw, 0, 1).tolist() == [0, 1, 1, 1, 17]
    strips = reconstruction_input_activity(channels, 2)
    assert strips.tolist() == [0, 0, 0, 0, 1]
    planes = reconstruction_input_activity(strips, 3)
    assert planes.tolist() == [0, 0, 0, 0, 1]
    assert reconstruction_input_activity(planes, 4).tolist() == [0, 0, 0, 0, 1]


def test_empty_and_high_bit():
    data = pd.DataFrame(columns=MEASUREMENT_COLUMNS, dtype=float)
    bounds = {"q": [-1000, 1000], "t": [-1000, 1000]}
    assert measurement_filter_mask(data, bounds).dtype == np.uint64
    raw = np.array([0xC000000000000000], dtype=np.uint64)
    assert reconstruction_input_activity(raw, 1).tolist() == [1 << 31]


@pytest.mark.parametrize("bounds", [
    {"q": [0, 1]}, {"q": [1, 0], "t": [0, 1]},
    {"q": [0, float("inf")], "t": [0, 1]},
])
def test_bad_configuration_fails(bounds):
    data = pd.DataFrame(np.zeros((1, 64)), columns=MEASUREMENT_COLUMNS)
    with pytest.raises(ValueError):
        measurement_filter_mask(data, bounds)


@pytest.mark.parametrize("include_self", [False, True])
def test_essential_task0_cli(tmp_path, include_self):
    import json
    import os
    from pathlib import Path
    import subprocess
    import sys

    scripts = Path(__file__).resolve().parents[3]
    checkout = scripts.parents[2]
    script = scripts / "STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py"
    source = tmp_path / "mi0126317171353.dat"
    # Raw mapping: p1_s1_ef_t is acquisition column 55, q is column 63.
    rows = []
    for second, trigger in enumerate([1, 7] + ([2] if include_self else [])):
        raw = [2026, 12, 7, 12, 0, second, trigger] + [0] * 64
        raw[55], raw[63] = -1000, 1001
        raw[56], raw[64] = -100, 100
        rows.append(" ".join(map(str, raw)))
    source.write_text("\n".join(rows) + "\n", encoding="utf-8")
    original = source.read_bytes()
    output = tmp_path / "experimental"
    paths = tmp_path / "paths.yaml"
    paths.write_text(json.dumps({"repo_root": str(checkout)}), encoding="utf-8")
    env = {**os.environ, "DATAFLOW_PATHS_CONFIG": str(paths)}
    command = [sys.executable, str(script), "1", "--input-file", str(source),
               "--output-dir", str(output)]
    result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert source.read_bytes() == original
    manifest = json.loads((output / "complete.json").read_text())
    assert manifest["rows"] == {"coincidence": 1, "selftrigger": int(include_self), "auxiliary": 1}
    frames = {}
    for population, prefix in [("coincidence", "raw"), ("selftrigger", "selftrigger_raw"),
                               ("auxiliary", "auxiliary")]:
        frame = pd.read_parquet(output / f"{prefix}_{source.stem}.parquet")
        frames[population] = frame
        assert frame.shape[1] == 81
        assert frame.attrs["essential_reconstruction_contract"] == "essential-step1-v1"
        assert frame.attrs["reconstruction_provenance"]["0"]["generation_id"] == manifest["generation_id"]
        assert frame.attrs["acquisition_intervals_utc"]
        assert frame["pos_column_activity"].dtype == np.uint64
        assert frame["pre_column_activity"].tolist() == [15] * len(frame)
        assert frame["pos_column_activity"].tolist() == [14] * len(frame)
        assert frame["raw_channel_activity_and"].tolist() == [3] * len(frame)
        assert frame["raw_channel_activity_or"].tolist() == [3] * len(frame)
        assert frame["raw_strip_activity_and_and"].tolist() == [0] * len(frame)
        assert frame["raw_strip_activity_or_or"].tolist() == [3] * len(frame)
        assert frame["raw_plane_activity_and_and_or"].tolist() == [0] * len(frame)
        assert frame["raw_plane_activity_or_or_or"].tolist() == [1] * len(frame)
        assert frame["raw_plane_activity_and_and_and"].tolist() == [0] * len(frame)
        assert manifest["local_filter_impact"][population]["rejected_bits"] == len(frame)
        assert manifest["raw_activation"][population]["raw_plane_activity_or_or_or"]["plane_combination_counts"][1] == len(frame)
        assert frame["p1_s1_ef_q"].tolist() == [1001.] * len(frame)
        assert frame["p1_s1_ef_t"].tolist() == [-1000.] * len(frame)
        assert frame["acquisition_type"].tolist() == [dict(coincidence=1, selftrigger=2, auxiliary=7)[population]] * len(frame)
    assert frames["coincidence"]["event_id"].tolist() == [1]
    assert frames["auxiliary"]["event_id"].tolist() == [2]
    assert frames["selftrigger"]["event_id"].tolist() == ([3] if include_self else [])
    retry = subprocess.run(command, env=env, capture_output=True, text=True, timeout=60)
    assert retry.returncode != 0  # refuses to overwrite an existing output
    assert source.read_bytes() == original

    task1 = scripts / "STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_1/script_1_raw_to_clean.py"
    cleaned = tmp_path / "cleaned"
    task1_command = [sys.executable, str(task1), "1", "--input-file",
                     str(output / f"raw_{source.stem}.parquet"), "--output-dir", str(cleaned)]
    result = subprocess.run(task1_command, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    product = pd.read_parquet(cleaned / f"cleaned_{source.stem}.parquet")
    assert product.shape == (1, 84)
    pd.testing.assert_frame_equal(product.loc[:, frames["coincidence"].columns], frames["coincidence"])
    assert product["pre_channel_activity"].tolist() == [2]
    assert product["pos_channel_activity"].tolist() == [2]
    assert product["passes_task_1"].dtype == np.uint32
    assert product.attrs["reconstruction_provenance"]["0"] == frames["coincidence"].attrs["reconstruction_provenance"]["0"]
    task1_manifest = json.loads((cleaned / "complete.json").read_text())
    assert task1_manifest["local_filter_impact"]["rejected_bits"] == 0
    assert task1_manifest["upstream_generation_id"] == manifest["generation_id"]
    assert task1_manifest["generation_id"] == product.attrs["reconstruction_provenance"]["1"]["generation_id"]

    # A stale/mismatched completion manifest must fail before publication.
    manifest["generation_id"] = "wrong"
    (output / "complete.json").write_text(json.dumps(manifest), encoding="utf-8")
    invalid_output = tmp_path / "invalid"
    result = subprocess.run(task1_command[:-1] + [str(invalid_output)], env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode != 0
    assert "generation mismatch" in result.stderr
    assert not (invalid_output / "complete.json").exists()
