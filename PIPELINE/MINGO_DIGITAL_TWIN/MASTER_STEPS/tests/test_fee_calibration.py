"""Regression tests for the shared FEE response and its use in STEP 8."""

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

MASTER_STEPS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MASTER_STEPS))

from STEP_8 import step_8_uncalibrated_to_threshold as step8  # noqa: E402


def test_actual_calibration_round_trips_and_remains_monotone():
    path = step8.default_tot_charge_calibration_path(step8.REPO_ROOT)
    calibration = step8.TotChargeCalibration.from_csv(path)
    charges = np.unique(np.r_[
        np.geomspace(1e-4, 10000, 3000), calibration.charges_fc,
        [0, 10, 60, 100, 150, 200, 300, 500, 4000, 5000, 10000],
    ])
    widths = calibration.charge_fc_to_width_ns(charges)
    assert np.all(np.diff(widths) > 0)
    np.testing.assert_allclose(calibration.width_ns_to_charge_fc(widths), charges, rtol=1e-9, atol=1e-10)
    np.testing.assert_array_equal(
        calibration.charge_fc_to_width_ns(calibration.charges_fc), calibration.widths_ns,
    )


def test_calibration_rejects_non_monotone_knots(tmp_path):
    path = tmp_path / "calibration.csv"
    path.write_text("Width,Fast_Charge\n1,10\n2,9\n")
    with pytest.raises(ValueError, match="strictly increasing"):
        step8.TotChargeCalibration.from_csv(path)


def test_step8_missing_calibration_does_not_fall_back(tmp_path, monkeypatch):
    cfg = tmp_path / "step_physics.yaml"
    missing = tmp_path / "missing.csv"
    cfg.write_text(f"charge_conversion_model: tot_curve_inverse\ntot_to_charge_calibration_path: {missing}\n")
    out = tmp_path / "out"
    (tmp_path / "step_runtime.yaml").write_text(f"input_dir: {tmp_path / 'in'}\noutput_dir: {out}\n")
    monkeypatch.setattr(sys, "argv", ["step8", "--config", str(cfg), "--no-plots"])
    with pytest.raises(FileNotFoundError, match="missing.csv"):
        step8.main()
    assert not list(out.glob("SIM_RUN_*"))


def test_step8_threshold_uses_the_same_curve_as_signal_conversion():
    calibration = step8.TotChargeCalibration.from_csv(
        step8.default_tot_charge_calibration_path(step8.REPO_ROOT)
    )
    frame = pd.DataFrame({"Q_front_1_s1": [59.99, 60.0, 60.01, 10000.0]})
    offsets = [[0] * 4] * 4
    converted = step8.apply_fee(
        frame, 0, 0, "tot_curve_inverse", 1.0, calibration,
        offsets, offsets, np.random.default_rng(42),
    )
    cut = step8.apply_threshold(converted, float(calibration.charge_fc_to_width_ns(60.0)))
    assert cut["Q_front_1_s1"].gt(0).tolist() == [False, True, True, True]


def test_step8_records_resolved_threshold_and_calibration(tmp_path, monkeypatch):
    import json

    source = tmp_path / "in"
    source.mkdir()
    chunk = source / "part.pkl"
    pd.DataFrame({"Q_front_1_s1": [59.99, 60.0, 60.01, 10000.0]}).to_pickle(chunk)
    metadata = {f"step_{index}_id": "001" for index in range(1, 8)}
    (source / "step_7_chunks.chunks.json").write_text(
        json.dumps({"metadata": metadata, "chunks": [str(chunk)]})
    )
    table = step8.default_tot_charge_calibration_path(step8.REPO_ROOT)
    cfg = tmp_path / "step_physics.yaml"
    cfg.write_text(
        f"charge_conversion_model: tot_curve_inverse\ntot_to_charge_calibration_path: {table}\n"
        'charge_threshold_fc: 60\nstep_8_id: "001"\nq_fee_sigma_ns: 0\n'
    )
    out = tmp_path / "out"
    (tmp_path / "step_runtime.yaml").write_text(
        f"input_dir: {source}\noutput_dir: {out}\nchunk_rows: 10\n"
    )
    monkeypatch.setattr(sys, "argv", ["step8", "--config", str(cfg), "--no-plots"])
    step8.main()
    manifest_path, = out.glob("SIM_RUN_*/*.chunks.json")
    manifest = json.loads(manifest_path.read_text())
    physics = manifest["metadata"]["config"]
    calibration = step8.TotChargeCalibration.from_csv(table)
    assert physics["tot_calibration_sha256"] == calibration.sha256
    assert physics["charge_conversion_model"] == "tot_curve_inverse"
    assert physics["resolved_charge_threshold_ns"] == pytest.approx(
        float(calibration.charge_fc_to_width_ns(60))
    )
    events = pd.read_pickle(manifest["chunks"][0])
    assert events["Q_front_1_s1"].gt(0).tolist() == [False, True, True, True]
