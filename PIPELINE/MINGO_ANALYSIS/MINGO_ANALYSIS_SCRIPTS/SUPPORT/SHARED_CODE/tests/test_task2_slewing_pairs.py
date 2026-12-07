"""Analytical regressions for the extracted pair-fit calibration solver."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_slewing_pairs import (
    _index_existing_pair_slewing_fits,
    _solve_slewing_mean_zero_values,
    evaluate_existing_pair_slewing_fit,
    solve_pair_slewing_events,
)


def test_pair_polynomial_interval_boundaries():
    fits = pd.DataFrame([
        {"label1": "P1s1", "label2": "P2s1", "qsum1_left": 0.,
         "qsum1_right": 10., "qsum1_closed": "right", "coeff_power_0": 1., "coeff_power_1": 2.},
        {"label1": "P1s1", "label2": "P2s1", "qsum1_left": 10.,
         "qsum1_right": 20., "qsum1_closed": "right", "coeff_power_0": 5., "coeff_power_1": 3.},
    ])
    records = _index_existing_pair_slewing_fits(fits)[("P1s1", "P2s1")]
    assert evaluate_existing_pair_slewing_fit(records, qsum1=0., qsum2=2.) is None
    assert evaluate_existing_pair_slewing_fit(records, qsum1=10., qsum2=2.) == 5.
    assert evaluate_existing_pair_slewing_fit(records, qsum1=11., qsum2=2.) == 11.
    assert evaluate_existing_pair_slewing_fit(records, qsum1=21., qsum2=2.) is None
    assert evaluate_existing_pair_slewing_fit(records, qsum1=10., qsum2=np.nan) is None


def test_mean_zero_graph_recovers_relative_offsets():
    labels = ["P1s1", "P2s1", "P3s1"]
    a, b, c = labels
    result = _solve_slewing_mean_zero_values(labels, {(a, b): 3., (b, a): -3., (b, c): -3.})
    assert result == pytest.approx({a: 1., b: -2., c: 1.})
    assert _solve_slewing_mean_zero_values(labels, {(a, b): 3.}) == {}


def test_event_solver_preserves_pair_table_and_reports_support():
    pairs = pd.DataFrame({
        "row_index": [7, 9], "label1": ["P1s1", "P1s1"],
        "label2": ["P2s1", "P2s1"], "Q_sum_1": [5., 25.],
        "Q_sum_2": [4., 4.], "T_sum_1": [1., 1.], "T_sum_2": [2., 2.],
    })
    fits = pd.DataFrame([{
        "label1": "P1s1", "label2": "P2s1", "qsum1_left": 0.,
        "qsum1_right": 10., "qsum1_closed": "right", "coeff_power_0": 2.,
    }])
    diagnostics = dict.fromkeys((
        "events_with_valid_pair_correction", "events_with_successful_mean_zero_solution",
        "skipped_pairs_zero_charge", "skipped_pairs_missing_fit",
    ), 0)
    original = pairs.copy(deep=True)
    solutions, counts, returned = solve_pair_slewing_events(
        pairs, fits, q_fit_1_column="Q_sum_1", q_fit_2_column="Q_sum_2",
        diagnostics=diagnostics,
    )
    assert set(solutions) == {7}
    assert solutions[7] == pytest.approx({"P1s1": 1., "P2s1": -1.})
    assert counts["events_with_valid_pair_correction"] == 1
    assert counts["events_with_successful_mean_zero_solution"] == 1
    assert counts["skipped_pairs_missing_fit"] == 1
    assert counts["per_strip_counts"] == {"P1s1": 1, "P2s1": 1}
    assert returned is pairs
    pd.testing.assert_frame_equal(pairs, original, check_exact=True)
