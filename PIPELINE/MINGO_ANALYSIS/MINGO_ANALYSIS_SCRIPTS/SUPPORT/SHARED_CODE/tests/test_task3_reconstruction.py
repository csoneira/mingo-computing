"""Independent numerical regression tests for the Task 3 reconstruction kernels."""

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task3_plane_observables import (
    aggregate_plane_observables, reconstruct_plane_y, reference_plane_times,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task3_plane_filtering import (
    apply_task3_plane_combination_filter,
)


@pytest.mark.parametrize("weighted,expected", [
    (True, [0., -15., -10., 0.]),
    (False, [0., -15., -15., -20.]),
])
def test_transverse_position_respects_accepted_strips_and_deterministic_uniform(weighted, expected):
    centers = np.array([-20., 0., 20., 50.])
    widths = np.array([20., 20., 20., 40.])
    charges = np.array([
        [999., 999., 999., 999.],
        [10., 999., 999., 999.],
        [10., 10., 999., 999.],
        [1., 0., 1., 999.],
    ])
    active = np.array([
        [0, 0, 0, 0],
        [1, 0, 0, 0],
        [1, 1, 0, 0],
        [1, 0, 1, 0],
    ], dtype=np.uint8)
    uniform = np.array([.9, .75, .75, .5])
    before = charges.copy()
    result = reconstruct_plane_y(charges, active, centers, widths, uniform, charge_weighted=weighted)
    np.testing.assert_array_equal(result, expected)
    np.testing.assert_array_equal(charges, before)
    # Permuting the recorded events together with their supplied variates
    # cannot change an event's reconstructed position.
    order = [3, 0, 2, 1]
    np.testing.assert_array_equal(
        reconstruct_plane_y(charges[order], active[order], centers, widths,
                            uniform[order], charge_weighted=weighted),
        result[order],
    )


def test_plane_time_reference_preserves_ordinary_values_and_physical_zero():
    times = np.array([[10., 12., 0., 9.], [99., 0., 3., 0.], [0., 0., 0., 0.]])
    charges = np.array([[1., 2., 0., 3.], [0., 2., 4., 0.], [0., 0., 0., 0.]])
    np.testing.assert_array_equal(reference_plane_times(times, charges), [
        [1., 3., 0., 0.], [0., 1., 4., 0.], [0., 0., 0., 0.],
    ])


def test_invalid_aggregate_cannot_define_time_origin_or_become_a_valid_measurement():
    t_sum, t_dif, q_sum, _ = aggregate_plane_observables(
        np.array([[np.nan, 0., 0., 0.]]),
        np.array([[2., 0., 0., 0.]]),
        np.array([[20., 0., 0., 0.]]),
        np.array([[0., 0., 0., 0.]]),
        np.array([[1, 0, 0, 0]], dtype=np.uint8),
        weighted=True,
    )
    assert np.isnan(t_sum[0]) and np.isnan(t_dif[0]) and q_sum[0] == 20.
    times = np.array([[t_sum[0], 10., 12., np.inf], [np.nan, np.inf, 9., 7.]])
    charges = np.array([[20., 20., 20., 20.], [20., 20., 0., 0.]])
    np.testing.assert_array_equal(reference_plane_times(times, charges), [
        [np.nan, 1., 3., np.nan], [np.nan, np.nan, 0., 0.],
    ])
    assert reference_plane_times(np.empty((0, 4)), np.empty((0, 4))).shape == (0, 4)


def test_plane_selection_forced_offender_pair_cover_and_zero_observables():
    # Row 0: P2 is outside its local charge bound; its incident failed
    # edges must not force another rejection. Row 1: a single inconsistent
    # P1-P2 pair requires exactly one rejection. Row 2: inactive P2/P3/P4
    # must not participate even with nonzero stored measurements.
    frame = pd.DataFrame({
        **{f"p{p}_{key}": np.zeros(3) for p in range(1, 5)
           for key in ("qsum", "qdif", "tsum", "tdif", "ypos")},
        "p1_qsum": [20., 10., 20.],
        "p2_qsum": [200., 40., 999.],
        "p3_qsum": [20., 999., 999.],
        "p4_qsum": [999., 999., 999.],
    }, index=[91, 13, 50])
    before = frame.copy(deep=True)
    summary = apply_task3_plane_combination_filter(
        frame,
        plane_q_sum_sum_left=1., plane_q_sum_sum_right=100.,
        plane_q_dif_sum_threshold=10.,
        plane_t_sum_sum_left=-10., plane_t_sum_sum_right=10.,
        plane_t_dif_sum_threshold=10.,
        plane_y_sum_left=-100., plane_y_sum_right=100.,
        detector_q_sum_sum_left=1., detector_q_sum_sum_right=100.,
        detector_q_sum_dif_threshold=10.,
        detector_q_dif_sum_threshold=10., detector_q_dif_dif_threshold=10.,
        detector_t_sum_sum_left=-10., detector_t_sum_sum_right=10.,
        detector_t_sum_dif_threshold=10.,
        detector_t_dif_sum_threshold=10., detector_t_dif_dif_threshold=10.,
        detector_y_sum_left=-100., detector_y_sum_right=100.,
        detector_y_dif_threshold=100.,
        apply_changes=False,
        eligible_planes=np.array([7, 3, 1], dtype=np.uint8),
    )
    masks = summary["selected_offender_mask_by_plane"]
    assert summary["valid_pair_observations"] == 4
    assert summary["plane_candidate_observations"]["t_dif_sum"] == 6
    assert summary["selected_offender_count_by_row"].tolist() == [1, 1, 0]
    assert masks[2].iloc[0] and not masks[1].iloc[0] and not masks[3].iloc[0]
    assert bool(masks[1].iloc[1]) != bool(masks[2].iloc[1])
    assert not masks[3].any() and not masks[4].any()
    assert summary["resolution_exact_by_row"].all()
    pd.testing.assert_frame_equal(frame, before)
