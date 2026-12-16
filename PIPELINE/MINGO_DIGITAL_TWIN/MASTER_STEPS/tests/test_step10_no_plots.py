"""Headless STEP 10 execution must not access optional diagnostic inputs."""
import sys
import pandas as pd
import pytest

from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_10 import (
    step_10_triggered_to_jitter as step10,
)


@pytest.mark.parametrize("chunk_rows", [2, None])
def test_step10_no_plots_does_not_load_diagnostic_data(tmp_path, monkeypatch, chunk_rows):
    inputs = tmp_path / "input"
    inputs.mkdir()
    source = inputs / "sample.pkl"
    source.touch()
    output = tmp_path / "out"
    frame = pd.DataFrame({"event_id": [1, 2], "Q_front_1_s1": [10., 20.],
                          "T_front_1_s1": [-100., -110.]})
    physics = {"jitter_width_ns": 10., "tdc_sigma_ns": 0.016, "seed": 42}
    runtime = {"input_dir": str(inputs), "output_dir": str(output),
               "input_glob": "*.pkl", "input_sim_run": "latest",
               "chunk_rows": chunk_rows, "output_format": "pkl",
               "plot_sample_rows": 1}
    upstream = {"step": "STEP_9"}
    monkeypatch.setattr(step10, "load_step_configs", lambda *a: (physics, runtime, {**physics, **runtime}, None))
    monkeypatch.setattr(step10, "iter_input_frames", lambda *a: (iter([frame.copy()]), upstream, 2))
    monkeypatch.setattr(step10, "load_with_metadata", lambda *a: (frame.copy(), upstream))
    monkeypatch.setattr(step10, "extract_step_id_chain", lambda *a: ["001"] * 9)
    monkeypatch.setattr(step10, "select_next_step_id", lambda *a, **k: "001")
    monkeypatch.setattr(step10, "sim_run_has_data", lambda *a: False)
    monkeypatch.setattr(step10, "register_sim_run",
                        lambda *a: ("run", output / "run", "config", "upstream", False))
    monkeypatch.setattr(step10, "reset_dir", lambda path: path.mkdir(parents=True, exist_ok=True))
    def unexpected(*a, **k):
        pytest.fail("No plotting input may be read in --no-plots mode")
    monkeypatch.setattr(step10, "resolve_upstream_chain", unexpected)
    monkeypatch.setattr(step10, "load_sample_df", unexpected)
    monkeypatch.setattr(step10, "plot_jitter_summary", unexpected)
    monkeypatch.setattr(step10.yaml, "safe_load", unexpected)
    results = []
    def write_chunks(frames, directory, stem, fmt, size, metadata):
        results.extend(frames)
        return directory / "manifest.json", results[-1], sum(map(len, results))
    def save(frame, *args):
        results.append(frame)
    monkeypatch.setattr(step10, "write_chunked_output", write_chunks)
    monkeypatch.setattr(step10, "save_with_metadata", save)
    monkeypatch.setattr(sys, "argv", ["step10", "--no-plots"])
    step10.main()
    assert len(results) == 1
    assert results[0]["event_id"].tolist() == [1, 2]
    assert "daq_jitter_ns" in results[0]
