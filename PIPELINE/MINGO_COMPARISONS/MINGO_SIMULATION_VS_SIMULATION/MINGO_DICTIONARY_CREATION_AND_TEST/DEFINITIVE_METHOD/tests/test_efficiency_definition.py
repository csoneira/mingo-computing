"""Test that observed and intrinsic efficiency coordinates remain separate."""

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from simple_common import (  # noqa: E402
    EFFICIENCY_DEFINITION_COLUMN,
    lut_efficiency_definition,
    require_efficiency_definition,
    resolve_lut_efficiency_source,
)
from step_0_load_inputs import _add_trigger_ratio_efficiencies  # noqa: E402


def test_observed_default_and_lut_provenance(tmp_path):
    config = {"efficiency": {"metadata_relative_path": "task4.csv", "columns": ["e1", "e2", "e3", "e4"]}}
    assert resolve_lut_efficiency_source(config) == "observed"
    expected = lut_efficiency_definition(config, "observed")
    frame = pd.DataFrame({EFFICIENCY_DEFINITION_COLUMN: [expected]})
    require_efficiency_definition(frame, expected, tmp_path / "lut.csv")
    with pytest.raises(ValueError, match="incompatible efficiency"):
        require_efficiency_definition(frame, "intrinsic_rpc", tmp_path / "lut.csv")
    with pytest.raises(ValueError, match="incompatible efficiency"):
        require_efficiency_definition(frame.drop(columns=EFFICIENCY_DEFINITION_COLUMN), expected, tmp_path / "lut.csv")


def test_missing_observed_efficiency_is_preserved():
    frame = pd.DataFrame({"eff_empirical_1": [np.nan, 0.8], "four": [3.0, 3.0], "three": [1.0, 1.0]})
    rates = [
        {"rate_column": "tt_task5_post_1234_rate_hz", "canonical_rate_column": "four"},
        {"rate_column": "tt_task5_post_234_rate_hz", "canonical_rate_column": "three"},
    ]
    values = _add_trigger_ratio_efficiencies(frame, rates)
    assert values["eff_trigger_ratio_1"].tolist() == [0.75, 0.75]
    pd.testing.assert_series_equal(values["eff_empirical_1"], frame["eff_empirical_1"])


def test_training_joins_each_acquisition_even_when_parameter_hashes_match(tmp_path, monkeypatch):
    import step_0_load_inputs as training

    sim_params = tmp_path / "params.csv"
    pd.DataFrame({
        "file_name": ["mi00first.dat", "mi00second.dat"],
        "param_hash": ["same-physics", "same-physics"],
        "file_id": ["file-a", "file-b"],
        "flux_cm2_min": [1.0, 1.0],
        "selected_rows": [100, 200],
        "efficiencies": ["[0.9,0.9,0.9,0.9]"] * 2,
        **{f"z_plane_{idx}": [(idx - 1) * 10] * 2 for idx in range(1, 5)},
    }).to_csv(sim_params, index=False)

    def metadata_bundle(config, **kwargs):
        assert kwargs["join_key"] == "filename_base"
        return pd.DataFrame({
            "filename_base": ["mi00second", "mi00first"],
            **{f"eff_empirical_{idx}": [0.8, 0.7] for idx in range(1, 5)},
            "observed_rate": [19.0, 7.0],
        }), {}

    monkeypatch.setattr(training, "_build_metadata_bundle", metadata_bundle)
    spec = {"metadata_relative_path": "task4.csv", "columns": ["e1", "e2", "e3", "e4"]}
    config = {"_config_dir": str(tmp_path), "training": {"simulation_params_csv": str(sim_params)}, "efficiency": spec}
    frame, _ = training._build_training_dataframe(
        config,
        eff_spec=spec,
        rate_specs=[{"name": "sample", "rate_column": "sample", "canonical_rate_column": "observed_rate"}],
        selected_z_vector=(0, 10, 20, 30),
        lower_limits={},
        upper_limits={},
    )
    assert frame["file_id"].tolist() == ["file-a", "file-b"]
    assert frame["observed_rate"].tolist() == [7.0, 19.0]
    assert frame["eff_lut_1"].tolist() == [0.7, 0.8]


def test_post_task5_efficiency_ratio_requires_finite_nonnegative_rates():
    frame = pd.DataFrame({"n": [0., 4., 4., 4., np.inf, 0.],
                          "m": [4., 0., -1., np.inf, 2., 0.]})
    specs = [
        {"rate_column": "tt_task5_post_1234_rate_hz", "canonical_rate_column": "n"},
        {"rate_column": "tt_task5_post_234_rate_hz", "canonical_rate_column": "m"},
    ]
    result = _add_trigger_ratio_efficiencies(frame, specs)["eff_trigger_ratio_1"]
    assert result.iloc[:2].tolist() == [0., 1.]
    assert result.iloc[2:].isna().all()
