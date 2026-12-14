"""Focused regressions for research identity and non-destructive outputs."""
from pathlib import Path
import sys
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_COMPARISONS.COMMON.event_identity import coerce_event_id
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.TASK_BY_TASK_COMPARISON import compare_task_outputs as engine
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.TASK_BY_TASK_COMPARISON import generate_position_region_reports as region
from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_SIMULATION import compare_sidecar_with_simulated_data as truth
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mingo00_product_selection import select_mingo00_products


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


def test_mingo00_rejects_duplicate_products_and_registry_rows(tmp_path):
    lake = tmp_path / "lake"
    lake.mkdir()
    params = tmp_path / "params.csv"
    params.write_text("file_name,param_set_id,execution_time,cos_n\n")
    first = lake / "one.parquet"
    second = lake / "two.parquet"
    first.touch()
    second.touch()
    options = dict(product_factory=lambda *args: None,
                   acquisition_time=lambda name: name, params_path=params)
    with pytest.raises(ValueError, match="Multiple products"):
        select_mingo00_products(lake, 1, ["cos_n"],
                                parquet_basename=lambda path: "same", **options)

    second.unlink()
    params.write_text("file_name,param_set_id,execution_time,cos_n\n"
                      "one.dat,1,2026-01-01T00:00:00Z,2\n"
                      "one.dat,2,2026-01-02T00:00:00Z,2\n")
    with pytest.raises(ValueError, match="Ambiguous multiple simulation parameter records"):
        select_mingo00_products(lake, 1, ["cos_n"],
                                parquet_basename=lambda path: path.stem, **options)


def test_pdf_filter_uses_new_output_and_preserves_original(tmp_path, monkeypatch):
    source = tmp_path / "source"
    position = source / "TASK_4" / "ANGLE_POSITION"
    position.mkdir(parents=True)
    original = position / "130_angle_position_complete.pdf"
    original.write_bytes(b"existing report placeholder")
    (source / "TASK_4" / "127_position_variable_shape_metrics.csv").write_text(
        "gate,trigger,variable,component\n")
    output = tmp_path / "derived"
    output.mkdir()
    monkeypatch.setattr(engine, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(engine, "STATIONS", tmp_path / "stations")
    monkeypatch.setattr(engine, "SIM_ROOT", tmp_path / "sim")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout="Pages: 5\n")

    monkeypatch.setattr(region.subprocess, "run", fake_run)
    region.remove_charge_rows_from_existing_pdf(
        {"output_dir": str(source), "triggers": ["12"]},
        tmp_path / "profile.json", "MINGO01", output)
    assert [command[0] for command in calls] == ["pdfinfo", "pdfseparate", "pdfunite"]
    assert Path(calls[-1][-1]).parent.parent == output
    assert Path(calls[-1][-1]).name == "130_angle_position_complete_charge_free.pdf"
    assert original.read_bytes() == b"existing report placeholder"
