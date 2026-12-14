import yaml
import pytest
import subprocess
from pathlib import Path

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_launch_policy import station_enabled


def test_disabled_and_complete_station(tmp_path):
    path = tmp_path / "step1.yaml"
    matrix = {"enabled": False, "mode": "whitelist", "default_tasks": [],
              "stations": {"1": list(range(5)), "3": []}}
    path.write_text(yaml.safe_dump({"event_data_step1_run_matrix": matrix}))
    # Historical semantics: disabled matrix means bypass, even for an empty row.
    assert station_enabled(path, "1") is True
    assert station_enabled(path, "3") is True
    matrix["enabled"] = True
    path.write_text(yaml.safe_dump({"event_data_step1_run_matrix": matrix}))
    assert station_enabled(path, "1") is True
    assert station_enabled(path, "3") is False


def test_partial_or_malformed_matrix_fails_closed(tmp_path):
    path = tmp_path / "step1.yaml"
    matrix = {"enabled": True, "mode": "whitelist", "default_tasks": [],
              "stations": {"1": [0, 1, 2]}}
    path.write_text(yaml.safe_dump({"event_data_step1_run_matrix": matrix}))
    with pytest.raises(ValueError, match="exactly Tasks 0"):
        station_enabled(path, "1")
    path.write_text('event_data_step1_run_matrix: {enabled: "yes"}\n')
    with pytest.raises(ValueError, match="Invalid"):
        station_enabled(path, "1")


def test_explicit_matrix_exclusion_does_not_touch_root(tmp_path):
    script = Path(__file__).resolve().parents[3] / "STAGES/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh"
    root = tmp_path / "absent"
    config = tmp_path / "step1.yaml"
    config.write_text(yaml.safe_dump({"event_data_step1_run_matrix": {
        "enabled": True, "mode": "whitelist", "default_tasks": [], "stations": {"1": []}}}))
    result = subprocess.run(["bash", str(script), "--station", "1", "--root", str(root),
                             "--run-config", str(tmp_path / "absent.csv"), "--step1-config", str(config),
                             "--minimum-free-bytes", "1"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "disabled by run matrix" in result.stdout
    assert not root.exists()
    result = subprocess.run(["bash", str(script), "--self-trigger", "--station", "1",
                             "--root", str(root), "--minimum-free-bytes", "1"],
                            capture_output=True, text=True)
    assert result.returncode == 2
    assert not root.exists()


def test_boolean_task_id_is_not_integer(tmp_path):
    path = tmp_path / "step1.yaml"
    path.write_text(yaml.safe_dump({"event_data_step1_run_matrix": {
        "enabled": True, "mode": "whitelist", "default_tasks": [],
        "stations": {"1": [False, True, 2, 3, 4]}}}))
    with pytest.raises(ValueError, match="exactly Tasks"):
        station_enabled(path, "1")
