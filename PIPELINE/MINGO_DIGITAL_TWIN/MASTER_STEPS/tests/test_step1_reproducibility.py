#!/usr/bin/env python3

"""Test deterministic generation of Stage-1 simulation outputs."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def _load_step1_module():
    root = Path(__file__).resolve().parents[1]
    module_path = root / "STEP_1" / "step_1_blank_to_generated.py"
    spec = importlib.util.spec_from_file_location("step1_module", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_generate_muon_sample_is_reproducible_with_seed():
    step1 = _load_step1_module()
    params = dict(
        n_tracks=2000,
        xlim=100.0,
        ylim=100.0,
        z_plane=120.0,
        cos_n=2.0,
        seed=12345,
        thick_rate_hz=80.0,
        drop_last_second=False,
        batch_size=500,
    )
    df_a = step1.generate_muon_sample(**params)
    df_b = step1.generate_muon_sample(**params)
    assert len(df_a) == len(df_b) == 2000
    assert np.array_equal(df_a["event_id"].to_numpy(), df_b["event_id"].to_numpy())
    assert np.allclose(df_a["X_gen"].to_numpy(), df_b["X_gen"].to_numpy())
    assert np.allclose(df_a["Y_gen"].to_numpy(), df_b["Y_gen"].to_numpy())
    assert np.allclose(df_a["Theta_gen"].to_numpy(), df_b["Theta_gen"].to_numpy())
    assert np.allclose(df_a["Phi_gen"].to_numpy(), df_b["Phi_gen"].to_numpy())
    # Regression guard for the dedicated time RNG path.
    assert np.allclose(df_a["T_thick_s"].to_numpy(), df_b["T_thick_s"].to_numpy())


def test_generate_muon_sample_changes_when_seed_changes():
    step1 = _load_step1_module()
    common = dict(
        n_tracks=1000,
        xlim=100.0,
        ylim=100.0,
        z_plane=120.0,
        cos_n=2.0,
        thick_rate_hz=50.0,
        drop_last_second=False,
        batch_size=500,
    )
    df_a = step1.generate_muon_sample(seed=1, **common)
    df_b = step1.generate_muon_sample(seed=2, **common)
    assert not np.allclose(df_a["T_thick_s"].to_numpy(), df_b["T_thick_s"].to_numpy())


@pytest.mark.parametrize(
    ("rate_hz", "batch_size", "drop_last_second"),
    [(80.0, 7, True), (80.0, 1999, True), (80.0, 2000, True),
     (80.0, 7, False), (5000.0, 7, True), (None, 7, False)],
)
def test_muon_batches_match_non_streaming_generation(rate_hz, batch_size, drop_last_second):
    step1 = _load_step1_module()
    params = dict(
        n_tracks=2000,
        xlim=100.0,
        ylim=100.0,
        z_plane=120.0,
        cos_n=2.0,
        seed=12345,
        thick_rate_hz=rate_hz,
        drop_last_second=drop_last_second,
    )
    expected = step1.generate_muon_sample(**params)
    batches = list(step1.generate_muon_batches(**params, batch_size=batch_size))
    for batch in batches:
        assert len(batch) <= batch_size
        assert batch.index.equals(pd.RangeIndex(len(batch)))
    streamed = pd.concat(batches, ignore_index=True)
    pd.testing.assert_frame_equal(streamed, expected, check_exact=True)


@pytest.mark.parametrize("rate_hz", [0.0, -1.0, float("nan"), float("inf"), None])
def test_final_second_cut_requires_positive_rate(rate_hz):
    step1 = _load_step1_module()
    params = dict(
        n_tracks=20,
        xlim=100.0,
        ylim=100.0,
        z_plane=120.0,
        cos_n=2.0,
        seed=12345,
        thick_rate_hz=rate_hz,
        drop_last_second=True,
        batch_size=7,
    )
    with pytest.raises(ValueError, match="thick_rate_hz must be finite and positive"):
        step1.generate_muon_sample(**params)
    with pytest.raises(ValueError, match="thick_rate_hz must be finite and positive"):
        list(step1.generate_muon_batches(**params))


@pytest.mark.parametrize("flux", [0.0, -1.0, [1.0, 0.0], float("nan"), float("inf")])
def test_invalid_configured_flux_is_rejected(flux):
    step1 = _load_step1_module()
    with pytest.raises(ValueError, match="flux_cm2_min must be finite and positive"):
        step1.normalize_flux_values(flux)
