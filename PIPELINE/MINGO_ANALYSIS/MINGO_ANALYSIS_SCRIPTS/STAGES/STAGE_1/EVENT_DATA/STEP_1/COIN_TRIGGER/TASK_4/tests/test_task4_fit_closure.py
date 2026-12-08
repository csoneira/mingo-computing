"""Exercise the actual Task 4 fit equations with noiseless synthetic tracks."""

import ast
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def kernels():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import task4_fit_kernels
    names = {
        "_accumulate_mk_va", "_build_mk_va_base", "_accumulate_mk_va_dynamic_g1",
        "_build_loo_single_step_system", "_detached_vectorized", "combine_fit_estimates",
        "_solve_scaled_normal_system", "solve_and_covdiag", "solve_only", "fmahd", "timtrack_solution_converged",
    }
    # Import the production kernels; only the legacy event normalizer still
    # lives in the executable script and requires isolated AST extraction.
    namespace = {name: getattr(task4_fit_kernels, name) for name in names}
    namespace.update(
        np=np, pd=pd, math=math, lenx=300.0, ss=0.006,
        TASK4_EVENT_ATOMIC_COLUMNS=("event_charge", "x", "y", "s", "theta", "phi"),
    )
    path = Path(__file__).resolve().parents[1] / "script_4_list_to_fit_legacy.py"
    node = next(node for node in ast.parse(path.read_text()).body
                if isinstance(node, ast.FunctionDef)
                and node.name == "normalize_task4_event_component_blocks")
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
    return namespace


@pytest.mark.parametrize("theta_deg", [0.0, 30.0, 45.0, 60.0])
@pytest.mark.parametrize("fixed", [False, True])
def test_timtrack_closure_on_all_linearization_paths(kernels, theta_deg, fixed):
    z = np.array([45.0, 110.0, 175.0, 240.0])
    ss, length, slowness = 0.006, 300.0, 1 / 299.792458
    xp = np.tan(np.deg2rad(theta_deg)) * 0.8
    yp = np.tan(np.deg2rad(theta_deg)) * 0.6
    x0, y0, t0 = 0.0, -11.0, 12.5
    k = np.sqrt(1 + xp**2 + yp**2)
    y = y0 + yp * z
    td = ss * (x0 + xp * z)
    ts = t0 + length * ss / 2 + slowness * k * z
    planes = np.arange(4)
    weights = np.array([0.1, 25.0, 25.0])
    npar = 5 if fixed else 6
    truth = np.array([x0, xp, y0, yp, t0] + ([] if fixed else [slowness]))
    initial = np.zeros(npar)
    if not fixed:
        initial[5] = slowness

    for dynamic in (False, True):
        estimate = initial.copy()
        for _ in range(10):
            mk = np.zeros((npar, npar))
            va = np.zeros(npar)
            if dynamic:
                kernels["_build_mk_va_base"](planes, y, td, z, weights, ss, mk, va)
                kernels["_accumulate_mk_va_dynamic_g1"](
                    estimate, planes, ts, z, weights[1], length * ss / 2,
                    slowness, fixed, mk, va,
                )
            else:
                for i in planes:
                    kernels["_accumulate_mk_va"](
                        npar, estimate, y[i], ts[i], td[i], z[i], weights,
                        ss, length, slowness, fixed, mk, va,
                    )
            estimate, _ = kernels["solve_and_covdiag"](mk, va)
        np.testing.assert_allclose(estimate, truth, atol=1e-10)

    for i in planes:
        mk = np.zeros((npar, npar))
        va = np.zeros(npar)
        kernels["_build_loo_single_step_system"](
            truth, planes, i, y, ts, td, z, weights, ss, length * ss / 2,
            slowness, fixed, mk, va,
        )
        expected = truth.copy()
        expected[0] += xp * z[i]
        expected[2] += yp * z[i]
        expected[4] += slowness * k * z[i]
        np.testing.assert_allclose(kernels["solve_only"](mk, va), expected, atol=1e-10)


def test_detached_intercept_uses_same_origin_and_translates_with_event_time(kernels):
    z = np.array([50.0, 115.0, 180.0, 245.0])
    t0, slowness, xp, yp = 8.0, 1 / 299.792458, 0.7, 0.5
    ss, length = kernels["ss"], kernels["lenx"]
    times = t0 + length * ss / 2 + slowness * np.sqrt(1 + xp**2 + yp**2) * z
    fitted = ["det_x", "det_y", "det_theta", "det_phi", "det_chi2_pos"]
    fitted += [f"det_res_{metric}_{i}" for metric in ("tdif", "ystr") for i in range(1, 5)]
    slow = ["det_s", "det_s_ordinate", "det_chi2_tsum"] + [f"det_res_tsum_{i}" for i in range(1, 5)]
    for shift in (0.0, 10.0):
        fit_results = {name: np.full(1, np.nan) for name in fitted}
        slow_results = {name: np.full(1, np.nan) for name in slow}
        extra = [np.full((1, 4), np.nan) for _ in range(3)]
        kernels["_detached_vectorized"](
            np.ones((1, 4)), (xp * z * ss)[None, :], (yp * z)[None, :],
            (times + shift)[None, :], z, 1 / ss, 1.0, 1.0, 1.0, 1.0,
            1, 4, fit_results, slow_results, *extra, lenx=length, ss=ss,
        )
        assert slow_results["det_s"][0] == pytest.approx(slowness)
        assert slow_results["det_s_ordinate"][0] == pytest.approx(t0 + shift)
        np.testing.assert_allclose([slow_results[f"det_res_tsum_{i}"][0] for i in range(1, 5)], 0, atol=1e-10)
        np.testing.assert_allclose(np.concatenate(extra), 0, atol=1e-10)


def test_fit_combination_respects_method_validity_and_keeps_real_zero(kernels):
    detached = np.array([80.0, 0.0, 15.0, 10.0])
    timtrack = np.array([0.0, 42.0, 15.0, 15.0])
    result, errors = kernels["combine_fit_estimates"](
        detached, timtrack, np.array([True, True, True, False]), np.array([False, False, True, False])
    )
    np.testing.assert_allclose(result, [80.0, 0.0, 15.0, np.nan])
    np.testing.assert_allclose(errors, [np.nan, np.nan, 0.0, np.nan])


def test_zero_coordinates_and_angles_are_not_missing_components(kernels):
    frame = pd.DataFrame({
        "event_charge": [2.0, 2.0, 0.0], "s": [0.003, 0.003, 0.003],
        "x": [0.0, np.nan, 0.0], "y": [0.0, 0.0, 0.0],
        "theta": [0.0, 0.0, 0.0], "phi": [0.0, 0.0, 0.0],
    })
    kernels["normalize_task4_event_component_blocks"](frame, apply_changes=True)
    assert frame["event_charge"].tolist() == [2.0, 0.0, 0.0]
    assert frame["s"].tolist() == [0.003, 0.0, 0.0]


def test_convergence_requires_a_finite_solution_within_cut(kernels):
    converged = kernels["timtrack_solution_converged"]
    assert converged(np.zeros(6), 0.1, 25, 0.1)
    assert not converged(np.zeros(6), 0.2, 25, 0.1)
    assert not converged(np.zeros(6), 0, 0, 0.1)
    assert not converged(np.full(6, np.nan), 0.01, 2, 0.1)


def test_input_completion_follows_fitted_output_publication():
    """Guard against the old duplicate premature completion block."""
    path = Path(__file__).resolve().parents[1] / "script_4_list_to_fit_legacy.py"
    tree = ast.parse(path.read_text())
    moves = [
        node.lineno for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "safe_move" and len(node.args) >= 2
        and isinstance(node.args[1], ast.Name)
        and node.args[1].id in {"completed_file_path", "joined_completed_path"}
    ]
    writes = [
        node.lineno for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "atomic_write_parquet" and node.args
        and isinstance(node.args[0], ast.Name)
        and node.args[0].id in {"output_df", "joined_output_df"}
    ]
    assert len(writes) == 2
    assert len(moves) == 1
    assert min(moves) > max(writes)


def test_scaled_normal_solver_rejects_near_singular_and_indefinite_systems(kernels):
    for matrix in (np.array([[1., 1.], [1., 1.]]),
                   np.array([[1., 1. - 1e-14], [1. - 1e-14, 1.]]),
                   np.array([[1., 2.], [2., 1.]])):
        result, variance = kernels["solve_and_covdiag"](matrix, np.ones(2))
        assert np.isnan(result).all() and np.isnan(variance).all()
        assert np.isnan(kernels["solve_only"](matrix, np.ones(2))).all()


def test_scaled_normal_solver_handles_different_parameter_units(kernels):
    matrix = np.diag([1e-12, 1e12])
    expected = np.array([3., 4.])
    result, variance = kernels["solve_and_covdiag"](matrix, matrix @ expected)
    np.testing.assert_allclose(result, expected)
    np.testing.assert_allclose(variance, [1e12, 1e-12])


def test_timtrack_x_observation_preserves_normal_equations(kernels):
    ss = 0.006
    params = np.array([4.0, 0.25, 3.0, -0.5, 1.0, 0.0033])
    timing_weights = np.array([0.1, 25.0, 16.0])
    spatial_weights = timing_weights * np.array([1.0, 1.0, ss ** 2])
    timing_mk, spatial_mk = np.zeros((6, 6)), np.zeros((6, 6))
    timing_va, spatial_va = np.zeros(6), np.zeros(6)
    for z, x in ((10.0, 12.0), (50.0, 23.0), (100.0, 41.0)):
        kernels["_accumulate_mk_va"](
            6, params, 15.0, 2.0, x * ss, z, timing_weights, ss, 300.0,
            params[-1], False, timing_mk, timing_va,
        )
        kernels["_accumulate_mk_va"](
            6, params, 15.0, 2.0, x, z, spatial_weights, ss, 300.0,
            params[-1], False, spatial_mk, spatial_va, x_observation=True,
        )
    np.testing.assert_allclose(spatial_mk, timing_mk)
    np.testing.assert_allclose(spatial_va, timing_va)

def test_scaled_normal_solver_rejects_empty_or_nonvector_rhs(kernels):
    for matrix, rhs in ((np.empty((0, 0)), np.empty(0)),
                        (np.eye(2), np.ones((2, 1)))):
        result, variance = kernels["solve_and_covdiag"](matrix, rhs)
        assert np.isnan(result).all() and np.isnan(variance).all()
        assert np.isnan(kernels["solve_only"](matrix, rhs)).all()


def test_track_fit_state_distinguishes_eligibility_attempt_and_success():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_state import track_fit_state

    eligible = np.array([False, True, True, True, True])
    detached_attempted = np.array([False, False, True, False, False])
    timtrack_iterations = np.array([0, 0, 0, 3, 5])
    values = np.ones((5, 6))
    values[3, 0] = np.nan
    attempted, success = track_fit_state(eligible, detached_attempted, timtrack_iterations, values)
    np.testing.assert_equal(attempted, [False, False, True, True, True])
    np.testing.assert_equal(success, [False, False, True, False, True])
    with pytest.raises(ValueError, match="without eligible"):
        track_fit_state(eligible, detached_attempted, np.array([1, 0, 0, 3, 5]), values)


def test_projection_diagnostic_recovers_slope_anisotropy_without_changing_rows():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_projection_diagnostics import (
        projection_ellipse_diagnostic,
    )

    rng = np.random.default_rng(42)
    size = 10_000
    frame = pd.DataFrame({
        "tim_xp": rng.normal(0.0, 0.30, size),
        "tim_yp": rng.normal(0.0, 0.15, size),
        "xp": np.zeros(size),
        "yp": np.zeros(size),
        "tt_task4_fit": np.full(size, 1234),
    })
    original = frame.copy()
    cfg = {
        "x_min": -2, "x_max": 2, "y_min": -2, "y_max": 2,
        "axis_quantile_min": 0.001, "axis_quantile_max": 0.999,
        "bin_count": 40, "focus_definitive_tt": ["1234", "123"],
        "min_points": 100, "smoothing_sigma_bins": 0.5,
        "contour_fractions": [0.5],
    }

    result = projection_ellipse_diagnostic(frame, cfg, tt_col="tt_task4_fit")

    assert result["projection_source"] == "tim_xp_tim_yp"
    selected = result["tt_results"]["1234"]
    assert selected["available"]
    assert selected["n_points"] == size
    assert selected["fwhm_axis_ratio_major_over_minor"] == pytest.approx(2, rel=0.10)
    assert result["tt_results"]["123"]["reason"] == "insufficient_points"
    pd.testing.assert_frame_equal(frame, original, check_exact=True)


@pytest.mark.parametrize("fail_write", [False, True])
def test_essential_publication_marker_follows_parquet_and_preserves_input(tmp_path, monkeypatch, fail_write):
    """The essential producer never moves input; completion means successful publication."""
    path = Path(__file__).resolve().parents[1] / "script_4_list_to_fit.py"
    spec = importlib.util.spec_from_file_location("essential_task4_publication", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "listed_mi0126317171353.parquet"
    source.write_bytes(b"immutable input")
    output = tmp_path / "output"
    output.mkdir()
    frame = pd.DataFrame({"event_id": [1]})
    inherited = {"reconstruction_provenance": {"3": {"generation_id": "g3"}}}
    monkeypatch.setattr(module, "reconstruction_input_metadata", lambda data: inherited.copy())
    monkeypatch.setattr(module, "stamp_reconstruction_artifact", lambda data, *args, **kwargs: data)

    def write(data, target, **kwargs):
        assert not (output / "complete.json").exists()
        assert source.read_bytes() == b"immutable input"
        assert target == output / "fitted_mi0126317171353.parquet"
        if fail_write:
            raise OSError("injected write failure")
        data.to_parquet(target, **kwargs)

    monkeypatch.setattr(module, "atomic_write_parquet", write)
    if fail_write:
        with pytest.raises(OSError, match="injected write failure"):
            module.save_data(frame, output, source, {}, {})
        assert not (output / "complete.json").exists()
    else:
        module.save_data(frame, output, source, {}, {})
        manifest = json.loads((output / "complete.json").read_text())
        assert manifest["task"] == 4 and manifest["upstream_generation_id"] == "g3"
        assert manifest["rows"]["coincidence"] == 1
        pd.testing.assert_frame_equal(pd.read_parquet(output / manifest["output"]), frame)
    assert source.read_bytes() == b"immutable input"
