"""Scientific tests for the shared deferred calibration boundary."""

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_application import (
    apply_timing_offsets_to_components, materialize_charge_columns,
    materialize_timing_columns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import positive_calibrated_strip
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_strip_filtering import (
    apply_task2_final_calibrated_strip_gate,
)


def component_frame():
    return pd.DataFrame({
        f"p{p}_s{s}_{kind}": np.array(values, dtype=np.float32)
        for p in range(1, 5) for s in range(1, 5)
        for kind, values in (
            ("qsum", [20., 20., 20., 0., 0., np.nan]),
            ("qdif", [2., np.nan, 0., 0., np.nan, 1.]),
            ("tsum", [-100., -100., np.nan, 0., np.nan, -100.]),
            ("tdif", [0., np.nan, .25, 0., np.inf, .25]),
        )
    }, index=pd.Index([91, 4, 33, 2, 6, 8], name="event"))


@pytest.mark.parametrize("family,sign", [("tdif", -1), ("tsum", 1)])
@pytest.mark.parametrize("active_only", [True, False])
def test_timing_materialization_retains_missing_values_and_real_zero(family, sign, active_only):
    frame = component_frame()
    original = frame.copy(deep=True)
    offsets = np.full((4, 4), .125)
    config = {"active_strip": active_only}
    result = pd.DataFrame(materialize_timing_columns(
        frame, family=family, offsets=offsets, application_config=config,
    ), index=frame.index)
    mask = np.array([True, True, True, False, False, False]) if active_only else np.ones(6, dtype=bool)
    expected = original[f"p1_s1_{family}"].to_numpy(copy=True)
    expected[mask] = expected[mask].astype(float) + sign * .125
    np.testing.assert_array_equal(result[f"p1_s1_{family}_cal"], expected)
    assert result.dtypes.eq(np.dtype("float32")).all()
    assert result.index.equals(frame.index)
    pd.testing.assert_frame_equal(frame, original)
    apply_timing_offsets_to_components(frame, offsets, config, family=family)
    np.testing.assert_array_equal(frame[f"p1_s1_{family}"], expected)


@pytest.mark.parametrize("active_only", [True, False])
def test_charge_materialization_preserves_missing_charge_and_pedestal_signs(active_only):
    frame = component_frame()
    original = frame.copy(deep=True)
    result = pd.DataFrame(materialize_charge_columns(
        frame, np.full((4, 4), 2.), np.full((4, 4), 4.), {"active_strip": active_only},
    ), index=frame.index)
    mask = np.array([True, True, True, False, False, False]) if active_only else np.ones(6, dtype=bool)
    for family, offset in (("qsum", 3.), ("qdif", 1.)):
        expected = original[f"p1_s1_{family}"].to_numpy(copy=True)
        expected[mask] -= offset
        np.testing.assert_array_equal(result[f"p1_s1_{family}_cal"], expected)
    assert result.dtypes.eq(np.dtype("float32")).all()
    pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize("enabled", [True, False])
def test_unavailable_measurements_are_not_converted_to_acceptable_strip_values(enabled):
    frame = component_frame()
    config = {"active_strip": True}
    offsets = np.full((4, 4), .125)
    calibrated = {}
    for family in ("tdif", "tsum"):
        calibrated.update(materialize_timing_columns(
            frame, family=family, offsets=offsets, application_config=config,
        ))
    calibrated.update(materialize_charge_columns(
        frame, np.full((4, 4), 2.), np.full((4, 4), 4.), config,
    ))
    result = pd.DataFrame(calibrated, index=frame.index)
    gate = {"enabled": enabled, "limits": {
        family: {"min": -150., "max": 150.} for family in ("qsum", "qdif", "tsum", "tdif")
    }}
    candidates = np.array([1, 1, 1, 0, 0, 1], dtype=np.uint16)
    summary = apply_task2_final_calibrated_strip_gate(result, gate, candidate_activity=candidates)
    if enabled:
        assert summary["strip_blocks_tested"] == 4
        assert summary["strip_blocks_zeroed"] == 3
        assert result["filter_task2_calibrated_strip_P1_s1_pass"].tolist() == [True, False, False, True, True, False]
    # The independent finite/positive local criterion in the entry point
    # must reject these rows even when the configurable range gate is off.
    values = result[[f"p1_s1_{family}_cal" for family in ("qsum", "qdif", "tsum", "tdif")]].to_numpy()
    passes_finite = positive_calibrated_strip(values)
    assert passes_finite.tolist() == [True, False, False, False, False, False]
    assert result.index.equals(frame.index)
