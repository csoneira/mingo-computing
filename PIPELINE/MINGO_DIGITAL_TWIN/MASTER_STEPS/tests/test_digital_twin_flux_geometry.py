"""DT002: independent generation, acceptance and validation closure tests."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

MASTER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MASTER))
sys.path.insert(0, str(MASTER.parent))

from STEP_1 import step_1_blank_to_generated as step1
from STEP_2 import step_2_generated_to_crossing as step2
from STEP_SHARED.sim_utils_geometry import RectBounds
from VALIDATION.validators import validate_step1_muons, validate_step2_crossings
from VALIDATION.validators.common_io import StepArtifact


@pytest.mark.parametrize("exponent", [0., 2., 4.])
def test_angular_sampling_matches_horizontal_plane_distribution(exponent):
    n = 40000
    events = step1.generate_muon_sample(n, 100., 80., 100., exponent, 42)
    # Probability integral transform must be uniform under the declared law.
    u = np.cos(events.Theta_gen.to_numpy()) ** (exponent + 1)
    ordered = np.sort(u)
    grid = np.arange(1, n + 1) / n
    ks = max(np.max(grid - ordered), np.max(ordered - grid + 1 / n))
    assert ks < 2.5 / np.sqrt(n)
    assert abs(np.mean(events.X_gen)) < 6 * 100 / np.sqrt(3 * n)
    assert abs(np.mean(events.Y_gen)) < 6 * 80 / np.sqrt(3 * n)
    assert abs(np.mean(np.exp(1j * events.Phi_gen))) < 5 / np.sqrt(n)


def test_poisson_counts_include_empty_seconds():
    rate, duration = 0.4, 1000
    events = step1.generate_muon_sample(1500, 10., 10., 0., 2., 42, rate, True)
    assert events.T_thick_s.max() >= duration
    counts = np.bincount(events.T_thick_s.astype(int), minlength=duration)[:duration]
    assert (counts == 0).any()
    assert abs(counts.mean() - rate) < 6 * np.sqrt(rate / duration)
    assert abs(counts.var(ddof=1) - rate) < 6 * np.sqrt((rate + 2 * rate**2) / duration)
    p0 = np.exp(-rate)
    assert abs(np.mean(counts == 0) - p0) < 6 * np.sqrt(p0 * (1 - p0) / duration)


@pytest.mark.parametrize("key, value", [("xlim", 0), ("ylim", -1), ("xlim", np.inf),
                                         ("z_plane", np.nan), ("n_tracks", -1),
                                         ("n_tracks", 2.5)])
def test_invalid_generation_geometry_fails_in_both_paths(key, value):
    kwargs = dict(n_tracks=5, xlim=10., ylim=10., z_plane=10., cos_n=2.,
                  seed=42, thick_rate_hz=1., drop_last_second=False, batch_size=3)
    kwargs[key] = value
    with pytest.raises(ValueError):
        step1.generate_muon_sample(**kwargs)
    with pytest.raises(ValueError):
        list(step1.generate_muon_batches(**kwargs))


def test_rectangular_overlap_acceptance_and_tof():
    # Direction x/z = 1/2, y/z = 0. Four identical planes at z=0,20,40,60.
    # Their intersection in generation coordinates is [-50,20] x [-50,50].
    x, y = np.meshgrid(np.arange(-99, 100, 2), np.arange(-99, 100, 2))
    theta = np.arctan(0.5)
    frame = pd.DataFrame(dict(X_gen=x.ravel(), Y_gen=y.ravel(), Z_gen=0.,
                              Theta_gen=theta, Phi_gen=0.))
    c = 299.792458
    out = step2.calculate_intersections(frame, [0., 20., 40., 60.],
                                        RectBounds(-50., 50., -50., 50.), c)
    full = out.crossing_mask == 15
    assert full.sum() == 1750
    np.testing.assert_allclose(out.loc[full, "T_sum_4_ns"], 60 / (c * np.cos(theta)))
    times = out[[f"T_sum_{i}_ns" for i in range(1, 5)]]
    np.testing.assert_allclose(times.loc[out.crossing_mask > 0].min(axis=1), 0.)


def test_forward_ray_does_not_cross_behind_or_horizontal_plane():
    frame = pd.DataFrame(dict(X_gen=[0., 0.], Y_gen=0., Z_gen=-10.,
                              Theta_gen=[0., np.pi / 2], Phi_gen=0.))
    out = step2.calculate_intersections(frame, [0., 10., 20., 30.],
                                        RectBounds(-50., 50., -50., 50.), 299.792458)
    assert out.crossing_mask.tolist() == [14, 0]
    assert out.loc[0, "T_sum_2_ns"] == 0
    assert out.loc[1, [f"T_sum_{i}_ns" for i in range(1, 5)]].isna().all()


@pytest.mark.parametrize("speed", [0., -1., np.nan, np.inf])
def test_invalid_propagation_speed_rejected(speed):
    frame = pd.DataFrame(dict(X_gen=[0.], Y_gen=0., Z_gen=0., Theta_gen=0., Phi_gen=0.))
    with pytest.raises(ValueError, match="c_mm_per_ns"):
        step2.calculate_intersections(frame, [0., 10., 20., 30.],
                                      RectBounds(-50., 50., -50., 50.), speed)


def _artifact(tmp_path, key, frame, meta):
    path = tmp_path / f"step{key}.pkl"
    frame.to_pickle(path)
    return StepArtifact(key, f"STEP_{key}", tmp_path, tmp_path, path, None,
                        meta, "SIM_RUN_test", None, None, len(frame))


def test_step2_validator_uses_effective_geometry_and_rejects_bad_fields(tmp_path):
    source = pd.DataFrame(dict(event_id=[0], X_gen=0., Y_gen=0., Z_gen=10.,
                               Theta_gen=0., Phi_gen=0.))
    out = step2.calculate_intersections(source, [0., 20., 40., 60.],
                                        RectBounds(-50., 50., -50., 50.), 299.792458)
    meta = {"config": {"z_positions": [100., 120., 140., 160.]},
            "z_positions_mm": [0., 20., 40., 60.]}
    def report(frame):
        art = _artifact(tmp_path, "2", frame, meta)
        return validate_step2_crossings.run({"2": art}, "test", tmp_path).set_index("test_id")
    assert report(out).loc["step2_z_plane_residual", "status"] == "PASS"
    corrupt = out.copy()
    corrupt["crossing_mask"] = 15.5
    corrupt["tt_crossing"] = "1234x"
    assert report(corrupt).loc["step2_crossing_mask_consistency", "status"] == "FAIL"
    assert report(corrupt).loc["step2_tt_consistency", "status"] == "FAIL"
    corrupt["T_sum_1_ns"] = np.inf
    assert report(corrupt).loc["step2_plane_fields_consistency", "status"] == "FAIL"


def test_step1_validator_rejects_nonfinite_positions_and_bad_seconds(tmp_path):
    frame = step1.generate_muon_sample(5, 10., 10., 10., 2., 42)
    frame.loc[0, "X_gen"] = np.nan
    frame.loc[1, "Z_gen"] = np.nan
    frame.loc[2, "T_thick_s"] = 0.5
    frame.loc[3, "T_thick_s"] = np.inf
    art = _artifact(tmp_path, "1", frame, {"config": {"xlim_mm": 10., "ylim_mm": 10.,
                                                    "z_plane_mm": 10., "cos_n": 2.}})
    report = validate_step1_muons.run({"1": art}, "test", tmp_path).set_index("test_id")
    assert report.loc["step1_x_bounds", "status"] == "FAIL"
    assert report.loc["step1_z_plane", "status"] == "FAIL"
    assert report.loc["step1_t_thick_integer", "metric_value"] == 2
