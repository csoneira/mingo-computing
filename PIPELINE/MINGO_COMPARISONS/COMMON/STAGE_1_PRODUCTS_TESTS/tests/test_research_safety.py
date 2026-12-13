"""Focused regressions for research identity and non-destructive outputs."""
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_COMPARISONS.COMMON.event_identity import coerce_event_id
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.TASK_BY_TASK_COMPARISON import compare_task_outputs as engine
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.TASK_BY_TASK_COMPARISON import generate_position_region_reports as region
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_SIMULATION import compare_sidecar_with_simulated_data as truth


@pytest.mark.parametrize("ids", [[1.1, 1.9], [True, False], [float(2**53)],
                                [2**63], [-1], ["1", "01"], [None], [np.inf],
                                np.array([2**24], dtype=np.float32)])
def test_invalid_or_lossy_event_identity(ids):
    with pytest.raises(ValueError, match="event_id"):
        coerce_event_id(pd.DataFrame({"event_id": ids}), "fixture")


def test_exact_large_integer_ids_and_shared_alignment():
    source = pd.DataFrame({"event_id": [str(2**53), str(2**53 + 1)]})
    assert coerce_event_id(source, "fixture")["event_id"].tolist() == [2**53, 2**53 + 1]
    assert truth.coerce_event_id is engine.coerce_event_id is coerce_event_id


def test_nonfinite_values_never_pass_a_not_equal_cut():
    frames = {1: pd.DataFrame({"event_id": [1, 2, 3, 4], "x": [np.nan, np.inf, 0, 1]})}
    cut = {"task": 1, "column": "x", "op": "ne", "value": 0}
    assert engine.cut_event_ids(frames, [cut]) == {4}
    cut["value"] = np.inf
    with pytest.raises(ValueError, match="Nonfinite"):
        engine.cut_event_ids(frames, [cut])


def test_fresh_output_preserves_previous_and_refuses_source_tree(tmp_path, monkeypatch):
    repo = tmp_path / "source"
    repo.mkdir()
    out = tmp_path / "output"
    out.mkdir()
    monkeypatch.setattr(engine, "ROOT", repo)
    monkeypatch.setattr(engine, "STATIONS", repo / "stations")
    monkeypatch.setattr(engine, "SIM_ROOT", repo / "sim")
    old = out / "MINGO01"
    old.mkdir()
    marker = old / "original.csv"
    marker.write_text("original")
    first = engine.new_run_directory(out, "MINGO01")
    second = engine.new_run_directory(out, "MINGO01")
    assert first != second and marker.read_text() == "original"
    with pytest.raises(ValueError, match="overlaps"):
        engine.new_run_directory(repo, "MINGO01")


@pytest.mark.parametrize("values", [[0, 1, 0.3, np.nan], [0, 1, 0.3, 1.1], [1, 2]])
def test_efficiency_requires_same_finite_estimator(values):
    with pytest.raises(ValueError, match="robust_xyphi"):
        engine.efficiency_vector(values)
