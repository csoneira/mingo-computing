"""R38: nonlinear forward-response calibration and inversion closure."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flux_response import (
    EFF_COLS, MATCHED_FLUX, LINEAR_RESPONSE, build_matched_flux_response,
    apply_matched_flux_response, invert_reference_response, resolve_response_model,
)
from step_1_build_lut import _fit_reference_polynomial
from simple_common import CANONICAL_EFF_COLUMNS

RAW = CANONICAL_EFF_COLUMNS
BINS = [f"{c}__bin" for c in RAW]


def cells(specs):
    return pd.DataFrame([
        {**dict(zip(EFF_COLS, [eff]*4)), "flux_median": f, "rate_median": r}
        for eff, flux, rate in specs for f, r in zip(flux, rate)
    ])


def build(specs, **kwargs):
    return build_matched_flux_response(cells(specs),
        reference_mode=kwargs.get("reference_mode", "median_top_k_closest"),
        top_k=kwargs.get("top_k", 1), degree=1, fit_reference=_fit_reference_polynomial)


def query(rates, eff=.8):
    return pd.DataFrame({"rate_hz": rates, **{c: eff for c in RAW+BINS}})


def apply(frame, lut, ref, **kwargs):
    return apply_matched_flux_response(frame, lut, ref, raw_columns=RAW,
        query_columns=BINS, match_mode=kwargs.get("mode", "nearest"), k=2, power=2.,
        max_distance=kwargs.get("distance", .3))


def test_nonlinear_matched_flux_closure_and_changing_scale_factor():
    lut, ref, _ = build([(1., [1,2,3], [12,20,25]), (.8,[1,2,3],[5,13,16])])
    out = apply(query([5.,13.,14.5,16.]), lut, ref)
    np.testing.assert_allclose(out.inferred_flux_cm2_min, [1,2,2.5,3])
    np.testing.assert_allclose(out.corrected_rate_to_perfect_hz, [12,20,22.5,25])
    np.testing.assert_allclose(out.lut_scale_factor, [12/5,20/13,22.5/14.5,25/16])
    recovered, _ = invert_reference_response(out.corrected_rate_to_perfect_hz, ref)
    np.testing.assert_allclose(recovered, out.inferred_flux_cm2_min)


def test_different_flux_knots_and_no_extrapolation():
    lut, ref, _ = build([(1.,[1,2,4],[10,18,28]), (.8,[1.5,3,4.5],[6,12,16])])
    out = apply(query([12.,5.,16.]), lut, ref)
    assert out.inferred_flux_cm2_min.iloc[0] == pytest.approx(3.)
    assert out.corrected_rate_to_perfect_hz.iloc[0] == pytest.approx(23.)
    assert out.lut_match_method.tolist() == ["exact","outside_rate_support","outside_rate_support"]
    assert out.inferred_flux_cm2_min.iloc[1:].isna().all()


def test_interpolate_forward_curves_at_same_flux():
    lut, ref, _ = build([(1.,[1,2,3],[12,20,25]), (.7,[1,2,3],[4,8,11]),
                         (.9,[1,2,3],[8,16,19])])
    # At .8 the two selected efficiency coordinates are equidistant;
    # distance to the reference cell is larger.
    out = apply(query([12.], .8), lut, ref, mode="interpolate")
    assert out.lut_match_method.iloc[0] == "interpolated"
    assert out.inferred_flux_cm2_min.iloc[0] == pytest.approx(2.)
    assert out.corrected_rate_to_perfect_hz.iloc[0] == pytest.approx(20.)


def test_noninvertible_cells_and_unsupported_queries():
    lut, ref, meta = build([(1.,[1,2,3],[10,18,24]), (.8,[1,2,3],[5,9,8]), (.7,[2],[5])])
    assert meta["rejected_efficiency_cells"] == {"insufficient_flux_support":1,"noninvertible_response":1}
    out = apply(query([9.]),lut,ref,distance=.05)
    assert out.lut_match_method.iloc[0] == "outside_efficiency_support"
    assert np.isnan(out.inferred_flux_cm2_min.iloc[0])
    with pytest.raises(ValueError,match="no common flux"):
        build([(0.9,[1,2],[5,8]),(.8,[3,4],[10,12])],top_k=2)


def test_reference_at_common_flux_not_reference_bin_center():
    lut, ref, _ = build([(.95,[1,2,4],[9,17,27]),(.9,[1.5,3,4.5],[7,13,17])],top_k=2)
    assert ref.reference_flux.iloc[0] == 1.5
    assert ref.reference_flux.iloc[-1] == 4.
    assert ref.reference_rate_median.iloc[0] == pytest.approx((13+7)/2)


def test_explicit_linear_mode_and_generation_identity():
    assert resolve_response_model({}) == MATCHED_FLUX
    with pytest.raises(ValueError,match="validated"):
        resolve_response_model({"lut":{"flux_response_mode":"linear"}})
    assert resolve_response_model({"lut":{"flux_response_mode":"linear","linear_response_validated":True}}) == LINEAR_RESPONSE
    lut, ref, _ = build([(1.,[1,2],[10,18]),(.8,[1,2],[5,9])])
    _, other_ref, _ = build([(1.,[1,2],[10,19]),(.8,[1,2],[5,9])])
    with pytest.raises(ValueError,match="identities"):
        apply(query([5.]),lut,other_ref)


def test_step1_step2_step3_pipeline_closure(tmp_path, monkeypatch):
    import step_1_build_lut as step1
    import step_2_apply_lut as step2
    import step_3_rate_to_flux as step3
    from simple_common import lut_efficiency_definition, EFFICIENCY_DEFINITION_COLUMN
    cfg = {"paths":{"output_root":str(tmp_path)}, "case_name":"closure",
           "efficiency":{"metadata_relative_path":"eff.csv","columns":["e1","e2","e3","e4"]},
           "rates":[{"name":"rate","metadata_relative_path":"rate.csv","rate_column":"rate"}],
           "lut":{"flux_bin_count":3,"reference_curve_mode":"median_top_k_closest"}}
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg))
    files = tmp_path / "closure" / "FILES"
    files.mkdir(parents=True)
    tag = lut_efficiency_definition(cfg,"observed")
    train = pd.DataFrame({"sim_flux_cm2_min":[1,2,3,1,2,3],
        "rate_hz__rate":[12,20,25,5,13,16],
        **{c:[1.]*3+[.8]*3 for c in RAW}, EFFICIENCY_DEFINITION_COLUMN:tag})
    train.to_csv(files/"step0_training_selected.csv",index=False)
    real = pd.DataFrame({"filename_base":["a","b","c","d"],"rate_hz__rate":[5.,13.,14.5,100.],
                         **{c:.8 for c in RAW}, EFFICIENCY_DEFINITION_COLUMN:tag})
    real.to_csv(files/"step0_real_selected.csv",index=False)
    # Exercise actual I/O and numerical stages, not expensive diagnostic plots.
    for name in ("_plot_real_rate_correction","_plot_real_correction_diagnostics",
                 "_plot_lut_vs_real_efficiency_coverage","_plot_real_rate_vs_efficiencies_2x2"):
        monkeypatch.setattr(step2,name,lambda *a,**kw:"file")
    for name in ("_plot_rate_to_flux_calibration","_plot_flux_time_series","_plot_all_rate_case_summary"):
        monkeypatch.setattr(step3,name,lambda *a,**kw:"file")
    assert step1.run(path).name == "step1_combined_response_lut.csv"
    step2.run(path)
    out = pd.read_csv(step3.run(path))
    np.testing.assert_allclose(out.corrected_flux_cm2_min.iloc[:3],[1,2,2.5])
    assert np.isnan(out.corrected_flux_cm2_min.iloc[3])
    assert out.corrected_flux_assignment_method.iloc[3] == "outside_rate_support"


def test_r48_paired_nonlinear_knots_do_not_invent_median_coordinate():
    from flux_response import paired_response_knots
    data = pd.DataFrame({"sim_flux_cm2_min":[1.,3.,3.], "rate_hz":[1.,8.,10.],
                         **{c:.8 for c in EFF_COLS}})
    knots = paired_response_knots(data)
    assert knots.flux_median.tolist() == [1.,3.]
    assert knots.rate_median.tolist() == [1.,9.]
    assert knots.support_rows.tolist() == [1,2]


def test_r49_zero_count_is_observation_not_missing():
    from step_1_build_lut import _build_case_inputs
    from step_2_apply_lut import _prepare_case_real_dataframe
    spec = {"name":"rate", "canonical_rate_column":"rate"}
    data = pd.DataFrame({"rate":[0.,5.,np.nan], **{c:.8 for c in RAW+EFF_COLS}})
    assert _build_case_inputs(data,spec,.05).rate_hz.tolist() == [0.,5.]
    prepared, meta = _prepare_case_real_dataframe(data,spec,efficiency_bin_width=.05)
    assert prepared.rate_hz.tolist() == [0.,5.]
    assert meta["zero_rate_row_count"] == 1
    lut, ref, _ = build([(1.,[1,2,3],[10,18,24]),(.8,[1,2,3],[0,5,8])])
    out = apply(query([0.]),lut,ref)
    assert out.inferred_flux_cm2_min.iloc[0] == 1.
    assert out.corrected_rate_to_perfect_hz.iloc[0] == 10.
    assert np.isnan(out.lut_scale_factor.iloc[0])
    lut, ref, _ = build([(1.,[1,2,3],[10,18,24]),(.8,[1,2,3],[2,5,8])])
    out = apply(query([0.]),lut,ref)
    assert out.lut_match_method.iloc[0] == "outside_rate_support"
    assert np.isnan(out.inferred_flux_cm2_min.iloc[0])
