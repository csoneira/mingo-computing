"""Numerical regressions for R41–R43."""
from pathlib import Path
import ast
import sys
import numpy as np
import pandas as pd
import pytest

MODULES = Path(__file__).resolve().parents[1]
STEPS = MODULES.parent
sys.path.insert(0, str(MODULES))
from uncertainty_lut import true_relative_uncertainty_bounds, require_predictive_uncertainty_definition

def test_missing_validation_errors_not_zero():
    path = STEPS / "STEP_2_INFERENCE/STEP_2_2_VALIDATION/validate_solution.py"
    tree = ast.parse(path.read_text())
    # Execute the actual validation loop, without the plotting and I/O pipeline.
    loop = next(n for n in ast.walk(tree) if isinstance(n, ast.For)
        and isinstance(n.target, ast.Name) and n.target.id == "pname"
        and any(isinstance(x, ast.Name) and x.id == "relerr" for x in ast.walk(n)))
    val = pd.DataFrame({"true_x": [1.,1.,0.,np.nan,1.], "est_x":[1.2,np.nan,.2,.3,1.4]})
    exec(compile(ast.Module(body=[loop], type_ignores=[]), str(path), "exec"),
         {"val":val,"param_names":["x"],"pd":pd,"np":np})
    assert val.relerr_x_pct.isna().tolist() == [False,True,True,True,False]
    assert val.abs_relerr_x_pct.median() == pytest.approx(30.)

def test_predictive_quantiles_keep_large_errors():
    path = STEPS / "STEP_2_INFERENCE/STEP_2_3_UNCERTAINTY/build_uncertainty_lut.py"
    tree = ast.parse(path.read_text())
    names = {"_assign_multidim_bins", "_iqr_outlier_mask", "_safe_percentile", "build_uncertainty_lut"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    ns = {"pd":pd,"np":np}
    exec(compile(ast.Module(body=nodes,type_ignores=[]), str(path), "exec"), ns)
    val = pd.DataFrame({"est_x":[1.]*10, "relerr_x_pct":[0.]*5+[20.]*5})
    lut = ns["build_uncertainty_lut"](val,["x"],{"est_x":np.array([0.,2.])},
        [.68,.95],1,2.5,(-5.,5.),"abs_relerr")
    require_predictive_uncertainty_definition(lut)
    assert lut.sigma_x_p68.iloc[0] == 20.
    assert lut.n_samples_x.iloc[0] == 10
    assert lut.n_outside_diagnostic_window_x.iloc[0] == 5

def test_inverse_relative_error_interval():
    lo, hi, radius = true_relative_uncertainty_bounds([100.,100.,100.,0.],[20.,5.,100.,20.])
    np.testing.assert_allclose(lo[:3],[100/1.2,100/1.05,50.])
    np.testing.assert_allclose(hi[:2],[125.,100/.95])
    assert np.isinf(hi[2]) and np.isnan(radius[2]) and np.isnan(lo[3])
    assert radius[0] == pytest.approx(25.)

def test_obsolete_lut_rejected():
    with pytest.raises(ValueError,match="Rebuild"):
        require_predictive_uncertainty_definition(pd.DataFrame({"sigma_x_p68":[1.]}))


def test_r52_uncertainty_uses_explicit_validation_eligibility():
    path = STEPS / "STEP_2_INFERENCE/STEP_2_3_UNCERTAINTY/build_uncertainty_lut.py"
    tree = ast.parse(path.read_text())
    function = next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                    and n.name == "select_strict_uncertainty_population")
    ns = {"pd":pd}
    exec(compile(ast.Module(body=[function],type_ignores=[]),str(path),"exec"),ns)
    select = ns["select_strict_uncertainty_population"]
    frame = pd.DataFrame({"strict_validation_eligible":[True,False,False,None],
                          "true_is_dictionary_entry":[False,False,True,False],
                          "relerr_x_pct":[20.,0.,0.,0.]})
    assert select(frame).relerr_x_pct.tolist() == [20.]
    assert select(frame.assign(strict_validation_eligible=False)).empty
    with pytest.raises(ValueError,match="eligibility"):
        select(frame.drop(columns="strict_validation_eligible"))
