"""Focused production-helper tests for the Task 2 pair timing contract."""

import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_tsum import (
    build_tsum_pair_residuals,
    calculate_tsum_calibration,
)


def test_pair_geometry_preserves_original_event_index_and_residual_orientation():
    # 30 mm displacement in x, 40 mm in y and 120 mm in z:
    # distance = 130 mm. Synthetic speed = 260 mm/ns, travel = 0.5 ns.
    frame = pd.DataFrame({
        "p1_s1_qsum": [10.0, -5.0],
        "p2_s2_qsum": [20.0, 15.0],
        "p1_s1_tsum": [5.0, 5.0],
        "p2_s2_tsum": [6.0, 5.25],
        "p1_s1_tdif": [1.0, 1.0],
        "p2_s2_tdif": [2.0, 2.0],
    }, index=[42, 17])
    original = frame.copy(deep=True)
    y_lookup = {1: [0.0] * 4, 2: [40.0] * 4, 3: [0.0] * 4, 4: [0.0] * 4}
    pairs = build_tsum_pair_residuals(
        frame, y_lookup=y_lookup, z_positions=np.array([0., 120., 240., 360.]),
        tdiff_to_x=30., c_mm_ns=260.,
    )
    assert pairs["row_index"].tolist() == [42, 17]
    assert pairs["label1"].tolist() == ["P1s1", "P1s1"]
    assert pairs["label2"].tolist() == ["P2s2", "P2s2"]
    assert pairs["Q_sum_1"].tolist() == [10., -5.]
    np.testing.assert_allclose(pairs["x_diff"], [-30., -30.])
    np.testing.assert_allclose(pairs["travel_time"], [.5, .5])
    np.testing.assert_allclose(pairs["delta_t_corrected"], [.5, -.25])
    pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize("column", [
    "p1_s1_qsum", "p2_s2_qsum", "p1_s1_tsum", "p2_s2_tsum",
    "p1_s1_tdif", "p2_s2_tdif",
])
def test_pair_construction_rejects_nonfinite_components(column):
    columns = [
        f"p{p}_s{s}_{family}"
        for p, s in [(1, 1), (2, 2)] for family in ("qsum", "tsum", "tdif")
    ]
    frame = pd.DataFrame({name: [1., 1., 1., 1., 1.] for name in columns},
                         index=[11, 12, 13, 14, 15])
    frame[column] = [1., np.nan, np.inf, -np.inf, 0.]
    pairs = build_tsum_pair_residuals(
        frame, y_lookup={p: [0.] * 4 for p in range(1, 5)},
        z_positions=np.array([0., 120., 240., 360.]), tdiff_to_x=30., c_mm_ns=260.,
    )
    assert pairs["row_index"].tolist() == [11]
    empty = build_tsum_pair_residuals(
        frame.iloc[1:], y_lookup={p: [0.] * 4 for p in range(1, 5)},
        z_positions=np.array([0., 120., 240., 360.]), tdiff_to_x=30., c_mm_ns=260.,
    )
    assert empty.empty
    assert empty.columns.tolist() == pairs.columns.tolist()


@pytest.mark.parametrize("use_charge_cut", [False, True])
def test_invalid_charge_does_not_bias_uncut_centroid_or_crt(use_charge_cut):
    frame = pd.DataFrame({
        "label1": ["P1s1"] * 6,
        "label2": ["P3s1"] * 6,
        "Q_sum_1": [10., 10., np.nan, 10., 0., 10.],
        "Q_sum_2": [20., 20., 20., np.inf, 20., 0.],
        "delta_t_corrected": [.1, .3, 10., 10., 10., 10.],
    })
    original = frame.copy(deep=True)
    offsets, metadata = {}, {}
    # Only one identifiable edge; the supported diagnostics must survive
    # the expected refusal to produce a global 16-strip matrix.
    with pytest.raises(ValueError, match="disconnected strip groups"):
        calculate_tsum_calibration(
            frame, use_high_common_charge_cut=use_charge_cut,
            q_cut_quantiles=[0.0], min_events_per_pair=2,
            min_events_per_q_cut=2, gaussian_tail_probability=0.0,
            pair_offset_lookup=offsets, metadata=metadata,
        )
    assert offsets == pytest.approx({("P1s1", "P3s1"): .2, ("P3s1", "P1s1"): -.2})
    assert metadata["tsum_calibration_supported_edges"] == 1
    assert metadata["tsum_calibration_connected_components"] == 15
    assert metadata["CRT_valid_pair_count"] == 1
    assert metadata["CRT_avg"] == pytest.approx(100. / np.sqrt(2.))
    pd.testing.assert_frame_equal(frame, original)


def test_deferred_pair_residuals_use_only_calibrated_components():
    columns = [f"p{p}_s{s}_{family}" for p in range(1, 5)
               for s in range(1, 5) for family in ("qsum", "tsum", "tdif")]
    frame = pd.DataFrame({name: [0., 0.] for name in columns}, index=[42, 17])
    for name in columns:
        frame[name + "_cal"] = 0.
    for prefix, q, t, td in [("p1_s1", 10., 5., 1.), ("p2_s2", 20., 6., 2.)]:
        frame[prefix + "_qsum"] = [q + 100., q + 100.]
        frame[prefix + "_tsum"] = [t + 20., t + 20.]
        frame[prefix + "_tdif"] = [td + 3., td + 3.]
        frame[prefix + "_qsum_cal"] = [q, q]
        frame[prefix + "_tsum_cal"] = [t, t]
        frame[prefix + "_tdif_cal"] = [td, td]
    frame.loc[17, "p1_s1_qsum_cal"] = np.nan
    geometry = dict(y_lookup={1: [0.] * 4, 2: [40.] * 4, 3: [0.] * 4, 4: [0.] * 4},
                    z_positions=np.array([0., 120., 240., 360.]),
                    tdiff_to_x=30., c_mm_ns=260.)
    original = frame.copy(deep=True)
    raw = build_tsum_pair_residuals(frame, **geometry)
    calibrated = build_tsum_pair_residuals(frame, component_source="calibrated", **geometry)
    assert raw["row_index"].tolist() == [42, 17]
    assert raw["Q_sum_1"].tolist() == [110., 110.]
    assert calibrated["row_index"].tolist() == [42]
    assert calibrated["Q_sum_1"].tolist() == [10.]
    assert calibrated["Q_sum_2"].tolist() == [20.]
    np.testing.assert_allclose(calibrated["travel_time"], [.5])
    np.testing.assert_allclose(calibrated["delta_t_corrected"], [.5])
    pd.testing.assert_frame_equal(frame, original, check_exact=True)
    with pytest.raises(ValueError, match="p1_s1_qsum_cal"):
        build_tsum_pair_residuals(frame.drop(columns="p1_s1_qsum_cal"),
                                  component_source="calibrated", **geometry)
    with pytest.raises(ValueError, match="Unknown pair component source"):
        build_tsum_pair_residuals(frame, component_source="auto", **geometry)
