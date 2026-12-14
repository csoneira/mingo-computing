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

def test_step1_effective_track_count_is_realization_metadata(tmp_path, monkeypatch):
    """The mesh overrides the configured sample size without altering physics keys."""
    import json
    import sys

    step1 = _load_step1_module()
    physics = {"xlim_mm": 1250, "ylim_mm": 1250, "z_plane_mm": 100,
               "seed": 42, "c_mm_per_ns": 299.792458,
               "cos_n": "random", "flux_cm2_min": "random"}
    runtime = {"output_format": "pkl", "output_basename": "muon_sample",
               "output_dir": str(tmp_path / "output"),
               "param_mesh_dir": str(tmp_path / "mesh"),
               "param_mesh_sim_run": "none", "chunk_rows": None,
               "plot_sample_rows": False, "n_tracks": 8000}
    row = pd.DataFrame([{"done": 0, "step_1_id": "001", "n_tracks": 3000,
                         "cos_n": 2.0, "flux_cm2_min": 1.5}])
    monkeypatch.setattr(step1, "load_step_configs",
                        lambda *args: (physics, runtime, {**physics, **runtime}, None))
    monkeypatch.setattr(step1, "resolve_param_mesh",
                        lambda *args: (row, tmp_path / "mesh" / "param_mesh.csv"))
    monkeypatch.setattr(sys, "argv", ["step1", "--no-plots"])
    step1.main()
    path = tmp_path / "output" / "SIM_RUN_001" / "muon_sample_3000.pkl.meta.json"
    meta = json.loads(path.read_text())
    assert meta["n_tracks"] == 3000
    assert meta["runtime_config"]["n_tracks"] == 8000
    assert meta["config"] == {**physics, "cos_n": 2.0, "flux_cm2_min": 1.5,
                              "step_1_id": "001"}


@pytest.mark.parametrize("rate,n_tracks,batch_size", [
    (10000000., 2000, 3),  # all events lie in the removed final second
    (1000., 2000, 7),      # the trailing second spans many chunks
    (1.5, 120, 11),        # intervening empty seconds
    (80., 0, 7),           # preserve schema for an empty request
])
def test_bounded_generation_preserves_final_second_cut(rate, n_tracks, batch_size):
    step1 = _load_step1_module()
    params = dict(n_tracks=n_tracks, xlim=100., ylim=100., z_plane=120.,
                  cos_n=2., seed=12345, thick_rate_hz=rate, drop_last_second=True)
    expected = step1.generate_muon_sample(**params)
    chunks = list(step1.generate_muon_batches(**params, batch_size=batch_size))
    assert chunks
    assert all(len(chunk) <= batch_size for chunk in chunks)
    pd.testing.assert_frame_equal(pd.concat(chunks, ignore_index=True), expected, check_exact=True)


def test_cut_counts_complete_last_second_and_empty_seconds():
    step1 = _load_step1_module()
    class Counts:
        def __init__(self):
            self.counts = iter([0, 3, 0, 2])
        def poisson(self, rate):
            return next(self.counts)
    assert step1._retained_track_count(5, 2., Counts()) == 3


def test_discarded_final_second_is_not_generated(monkeypatch):
    step1 = _load_step1_module()
    # With all 20,000 events in the discarded second, no nonempty
    # coordinate arrays or DataFrames should ever be generated.
    monkeypatch.setattr(step1, "_retained_track_count", lambda *args: 0)
    original = step1.pd.DataFrame
    calls = []
    def capture(data, *args, **kwargs):
        calls.append(len(data["event_id"]))
        return original(data, *args, **kwargs)
    monkeypatch.setattr(step1.pd, "DataFrame", capture)
    chunks = list(step1.generate_muon_batches(
        20000, 100., 100., 120., 2., 42, 10000000., True, 7))
    assert len(chunks) == 1 and chunks[0].empty
    assert calls == [0]
