"""The comparison gate must use calibration widths bound to its input artifact."""

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_SIMULATION.ANGULAR_SKY_COVERAGE import (
    task5_cluster_gate as gate,
    analyze_angular_sky_coverage as angular,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_metadata import (
    GENERATION_FIELD, POLICY_FIELD, WRITE_IF_ENABLED, NO_NEW_MEASUREMENTS,
    NO_ACCEPTED_CHANNELS, EMPTY_POPULATION, CONFIGURED_SELFTRIGGER,
)

NAME = "mi0126317171353"


def width_field(plane, strip, side, generic=False):
    family = ("Q_crosstalk_width_10_90" if generic
              else "Q_width_crosstalk_sigmoid_3strip_10_90")
    return f"P{plane}_s{strip}_{family}_{side}"


def widths(value):
    return {width_field(p, s, side): value
            for p in range(1, 5) for s in range(1, 5)
            for side in ("front", "back")}


def artifact(embedded=None, *, policy=WRITE_IF_ENABLED):
    frame = pd.DataFrame({"event_id": [7]})
    frame.attrs = {
        "reconstruction_provenance": {"2": {"generation_id": "current"}},
        "acquisition_envelope": {"acquisition": NAME, "trigger_population": "coincidence"},
        POLICY_FIELD: policy,
    }
    if embedded is not None:
        frame.attrs["task2_crosstalk_widths"] = embedded
    return frame


def test_embedded_widths_preserve_historical_side_precedence_and_formula(monkeypatch):
    values = widths(10.)
    values[width_field(1, 1, "front")] = 12.
    values[width_field(1, 1, "front", generic=True)] = 100.
    values[width_field(1, 1, "back")] = 20.
    values[width_field(1, 2, "front")] = float("nan")
    values[width_field(1, 2, "front", generic=True)] = 6.
    values.pop(width_field(1, 3, "back"))
    values[width_field(1, 3, "front")] = 8.
    frame = artifact(values, policy=NO_NEW_MEASUREMENTS)
    # Embedded widths predate the new CSV policy; allow these when generation-bound.
    frame.attrs.pop(POLICY_FIELD)
    def unexpected_csv(*args, **kwargs):
        pytest.fail("Embedded widths must not read the CSV")
    monkeypatch.setattr(gate, "task2_metadata_path", unexpected_csv)
    result, count = gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)
    expected = np.full((4, 4), 5.)
    expected[0, :3] = [8., 4., 4.]
    np.testing.assert_array_equal(result, expected)
    assert count == 16


def test_explicit_missing_embedded_widths_cannot_borrow_csv(monkeypatch):
    frame = artifact({})
    monkeypatch.setattr(gate, "task2_metadata_path",
                        lambda *_: pytest.fail("Empty embedded mapping is authoritative"))
    with pytest.raises(ValueError, match="thresholds incomplete"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)
    # The comparison formula never used a pooled-only width as a fallback.
    values = widths(10.)
    for side in ("front", "back"):
        values.pop(width_field(1, 1, side))
    values["P1_s1_Q_width_crosstalk_sigmoid_3strip_10_90_pooled"] = 20.
    frame.attrs["task2_crosstalk_widths"] = values
    with pytest.raises(ValueError, match="P1s1"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)


def test_csv_selection_requires_exact_generation_not_latest(tmp_path, monkeypatch):
    path = tmp_path / "calibration.csv"
    monkeypatch.setattr(gate, "task2_metadata_path", lambda _: path)
    rows = [
        {"filename_base": NAME, "execution_timestamp": "later", **widths(100.)},
        {"filename_base": NAME, GENERATION_FIELD: "current", POLICY_FIELD: WRITE_IF_ENABLED,
         "execution_timestamp": "earlier", **widths(10.)},
        {"filename_base": NAME, GENERATION_FIELD: "newer", POLICY_FIELD: WRITE_IF_ENABLED,
         "execution_timestamp": "latest", **widths(200.)},
    ]
    pd.DataFrame(rows).to_csv(path, index=False)
    frame = artifact()
    values, count = gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)
    np.testing.assert_array_equal(values, np.full((4, 4), 5.))
    assert count == 16
    pd.DataFrame([rows[0], rows[2]]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="no exact-generation"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)
    pd.DataFrame([rows[1], rows[1]]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="ambiguous"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)


@pytest.mark.parametrize("policy", [NO_ACCEPTED_CHANNELS, EMPTY_POPULATION, CONFIGURED_SELFTRIGGER])
def test_bypass_and_selftrigger_cannot_use_even_present_widths(policy):
    frame = artifact(widths(10.), policy=policy)
    with pytest.raises(ValueError, match="no coincidence crosstalk calibration"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)


def test_unbound_and_mismatched_artifacts_fail():
    frame = artifact(widths(10.))
    frame.attrs["reconstruction_provenance"] = {}
    with pytest.raises(ValueError, match="generation unavailable"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)
    frame = artifact(widths(10.))
    with pytest.raises(ValueError, match="incompatible acquisition envelope"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", "different", frame)
    frame = artifact(policy=NO_NEW_MEASUREMENTS)
    with pytest.raises(ValueError, match="no generation-bound"):
        gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, frame)


def test_comparison_gate_keeps_existing_numerical_selection():
    frame = pd.DataFrame({
        f"p{p}_s{s}_qsum_cal": np.zeros(5)
        for p in range(1, 5) for s in range(1, 5)
    })
    # zero, one, two contiguous, two separated, three contiguous strips.
    frame["p1_s1_qsum_cal"] = [0., 6., 6., 6., 6.]
    frame["p1_s2_qsum_cal"] = [0., 5., 6., 0., 6.]
    frame["p1_s3_qsum_cal"] = [0., 0., 0., 6., 6.]
    mask = gate.task5_cluster_1_or_2_mask(frame, np.full((4, 4), 5.))
    np.testing.assert_array_equal(mask, [True, True, True, False, False])


def test_simulation_join_retains_fitted_not_truth_provenance(tmp_path, monkeypatch):
    side = pd.DataFrame({"event_id": [7], "X_gen": [0.], "Y_gen": [0.],
                         "Theta_gen": [0.1], "Phi_gen": [0.]})
    side.attrs = {"truth_only": True, "reconstruction_provenance": {"2": {"generation_id": "wrong"}}}
    fit = artifact(widths(10.))
    for name in ("event_theta", "event_phi", "event_x", "event_y"):
        fit[name] = 0.1
    fit["tt_task0_acq"] = 1234
    for p in range(1, 5):
        for s in range(1, 5):
            fit[f"p{p}_s{s}_qsum_cal"] = 6.
    side.to_parquet(tmp_path / f"sidecar_{NAME}.parquet", index=False)
    fit.to_parquet(tmp_path / f"fitted_{NAME}.parquet", index=False)
    params = tmp_path / "params.csv"
    pd.DataFrame([{"file_name": f"{NAME}.dat", "param_set_id": 1,
                   "efficiencies": "[1, 1, 1, 1]",
                   **{f"z_plane_{p}": float(p - 1) * 100 for p in range(1, 5)}}]).to_csv(params, index=False)
    monkeypatch.setattr(angular, "SIDECARS", tmp_path)
    monkeypatch.setattr(angular, "FITTED", tmp_path)
    monkeypatch.setattr(angular, "PARAMS", params)
    monkeypatch.setattr(angular, "read_yaml", lambda path:
                        {"z_plane_mm": 0.} if path == angular.STEP1_CONFIG else
                        {"active_area_bounds_mm": {"x_min": -100., "x_max": 100.,
                                                   "y_min": -100., "y_max": 100.}})
    merged, _ = angular.load_and_join(NAME)
    assert merged.attrs == fit.attrs
    result, _ = gate.load_artifact_crosstalk_thresholds("MINGO01", NAME, merged)
    np.testing.assert_array_equal(result, np.full((4, 4), 5.))
