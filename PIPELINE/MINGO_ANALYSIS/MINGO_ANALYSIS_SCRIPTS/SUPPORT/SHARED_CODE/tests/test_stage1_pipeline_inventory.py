"""Read-only operational audit of the split Stage 1 task chain."""
import importlib.util
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
SCRIPT = ROOT / "CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/AUDIT_PIPELINE_STATES/audit_pipeline_states.py"
spec = importlib.util.spec_from_file_location("pipeline_state_audit", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_native_lakes_and_task_status_share_acquisition_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "STATIONS_ROOT", tmp_path / "stations")
    monkeypatch.setattr(audit, "PROCESSED_ROOT", tmp_path / "processed")
    station = audit.STATIONS_ROOT / "MINGO01"
    products = station / "STAGE_1_PRODUCTS/EVENT_DATA"
    event = station / "STAGE_1/EVENT_DATA"
    base = "mi0126317171353"

    def write(path, content=""):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    fitted = write(products / f"FITTED_LAKE/fitted_{base}.parquet")
    write(products / "FITTED_LAKE/README.txt")
    gated = write(products / f"PARQUET_LAKE/postprocessed_{base}.parquet")
    for task in (5, 6, 7):
        write(event / f"STEP_2/TASK_{task}/METADATA/task_{task}_metadata_status.csv",
              f"filename_base,execution_date\n{base},2026-12-07 12:00:00\n")
    states, _, _, inventory = audit.collect_station_states("1")
    assert set(states) == {base}
    assert all(states[base][flag] for flag in (
        "t4_output", "t5_output", "step1_to_2_output",
        "t5_status", "t6_status", "t7_status"))
    assert not states[base].get("t5_unprocessed", False)
    paths = {row["path"]: row for row in inventory}
    assert paths[str(fitted.parent)]["count"] == "1"
    assert "/STEP_2/TASK_5/" in paths[str(gated.parent)]["source"]
    assert audit.determine_stage(states[base]) == "Stage 1 Gated Output"


def test_historical_task5_queue_stays_visible(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "STATIONS_ROOT", tmp_path / "stations")
    monkeypatch.setattr(audit, "PROCESSED_ROOT", tmp_path / "processed")
    legacy = audit.STATIONS_ROOT / "MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_5/INPUT_FILES/UNPROCESSED_DIRECTORY"
    legacy.mkdir(parents=True)
    (legacy / "fitted_mi0126317171353.parquet").touch()
    states, _, _, inventory = audit.collect_station_states("1")
    assert states["mi0126317171353"]["t5_unprocessed"]
    assert any(row["path"] == str(legacy) and "Historical" in row["note"]
               for row in inventory)
