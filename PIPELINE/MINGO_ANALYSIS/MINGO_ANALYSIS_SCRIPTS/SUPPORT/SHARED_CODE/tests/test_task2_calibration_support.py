"""Explicit skip mode and the empty-main-subsample support contract."""

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_support import (
    CALIBRATION_MODES, InsufficientCalibrationSample,
    assess_main_calibration_sample, resolve_station_mode,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_pedestal_application import (
    build_task2_strip_component_columns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_population import (
    build_task2_exact_topology_mask,
)


@pytest.mark.parametrize("raw,station,expected", [
    (None, "01", None),
    ([None, "file"], "00", None),
    (["make", None], "01", None),
    (["make"], "02", "make"),
    ("file", "02", "file"),
    ("make", "02", "make"),
])
def test_explicit_null_is_distinct_from_absent_station(raw, station, expected):
    assert resolve_station_mode(raw, station) == expected


@pytest.mark.parametrize("raw,station", [("null", "00"), ("unknown", "00"), ("make", "-1")])
def test_invalid_mode_fails_before_reconstruction(raw, station):
    with pytest.raises(ValueError):
        resolve_station_mode(raw, station)


def support(**overrides):
    args = {
        "input_rows": 100,
        "accepted_channel_rows": 100,
        "topology_rows": 0,
        "raw_tsum_rows": None,
        "modes": dict.fromkeys(CALIBRATION_MODES),
        "slewing_enabled": False,
        "slewing_diagnostics": False,
        "slewing_application": False,
        "config_path": "calibration.yaml",
    }
    args.update(overrides)
    return assess_main_calibration_sample(**args)


@pytest.mark.parametrize("stage,topology_rows,raw_tsum_rows", [
    ("exact_topology", 0, None), ("exact_topology", 0, 0), ("raw_tsum", 30, 0),
])
def test_empty_sample_allowed_only_with_explicitly_disabled_calibration(stage, topology_rows, raw_tsum_rows):
    result = support(topology_rows=topology_rows, raw_tsum_rows=raw_tsum_rows)
    assert result["status"] == "empty_explicitly_disabled"
    assert result["empty_stage"] == stage
    assert result["input_rows"] == result["accepted_channel_rows"] == 100
    assert result["topology_rows"] == topology_rows
    assert result["raw_tsum_rows"] == raw_tsum_rows


@pytest.mark.parametrize("mode", ["make", "file"])
@pytest.mark.parametrize("name", CALIBRATION_MODES)
def test_empty_sample_never_silently_disables_an_estimator_or_import(name, mode):
    modes = dict.fromkeys(CALIBRATION_MODES)
    modes[name] = mode
    with pytest.raises(InsufficientCalibrationSample, match="exact-topology") as exc:
        support(modes=modes)
    assert exc.value.support["status"] == "insufficient_main_sample"
    assert exc.value.support["accepted_channel_rows"] == 100
    assert exc.value.support["modes"][name] == mode


@pytest.mark.parametrize("flag", ["slewing_enabled", "slewing_diagnostics", "slewing_application"])
def test_empty_sample_rejects_enabled_slewing(flag):
    with pytest.raises(InsufficientCalibrationSample):
        support(**{flag: True})


def test_raw_tsum_failure_is_distinct_and_nonempty_sample_is_not_fit_success():
    modes = dict.fromkeys(CALIBRATION_MODES, "make")
    with pytest.raises(InsufficientCalibrationSample, match="raw T_sum") as exc:
        support(modes=modes, topology_rows=60, raw_tsum_rows=0)
    assert exc.value.support["empty_stage"] == "raw_tsum"
    assert exc.value.support["topology_rows"] == 60
    result = support(modes=modes, topology_rows=60, raw_tsum_rows=20)
    assert result["status"] == "nonempty_main_sample"
    assert result["empty_stage"] is None


def test_invalid_sample_counts_rejected():
    with pytest.raises(ValueError, match="selection count"):
        support(topology_rows=5, raw_tsum_rows=6)
    with pytest.raises(ValueError, match="sample counts"):
        support(accepted_channel_rows=101)


def test_empty_temporary_topology_sample_has_typed_components_and_preserves_input():
    raw = pd.DataFrame({
        f"p{p}_s{s}_e{end}_{quantity}": np.zeros(2, dtype=np.float32)
        for p in range(1, 5) for s in range(1, 5)
        for end in ("f", "b") for quantity in ("q", "t")
    })
    raw["p1_s1_ef_q"] = np.array([4., 6.], dtype=np.float32)
    raw["p1_s1_eb_q"] = np.array([6., 8.], dtype=np.float32)
    raw["p1_s1_ef_t"] = np.array([10., 12.], dtype=np.float32)
    raw["p1_s1_eb_t"] = np.array([12., 16.], dtype=np.float32)
    reference = raw.copy(deep=True)
    mask = build_task2_exact_topology_mask(
        raw, plane_combinations=((1, 2, 3, 4),),
        strip_topologies=("1000",), component_source="raw",
    )
    assert not mask.any()
    temporary = build_task2_strip_component_columns(raw.loc[mask].copy())
    assert temporary.empty
    assert temporary["p1_s1_qsum"].dtype == np.float32
    assert temporary["p1_s1_tdif"].dtype == np.float32
    pd.testing.assert_frame_equal(raw, reference)
