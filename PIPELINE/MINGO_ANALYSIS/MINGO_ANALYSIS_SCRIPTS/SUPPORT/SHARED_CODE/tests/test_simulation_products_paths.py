"""Configured producer and timing routes, isolated fixture data only."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import yaml
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import path_config

REPO = Path(__file__).resolve().parents[6]
HELPER = Path(path_config.__file__).resolve()
RUN_STEP = REPO / "PIPELINE/MINGO_DIGITAL_TWIN/ORCHESTRATOR/core/run_step.sh"


@pytest.fixture
def layout(tmp_path):
    repo = tmp_path / "checkout"
    repo.mkdir()
    root = tmp_path / "mingo-computing-products"
    root.mkdir()
    config = repo / "CONTEXTUAL/CONFIG/config_paths.yaml"
    config.parent.mkdir(parents=True)
    data = {"home_path": "~", "operational_repository": str(repo),
            "products_root": str(root), "products_layout": "products",
            "dashboard_sources": None}
    config.write_text(yaml.safe_dump(data))
    return repo, root, config, data


def test_products_paths_do_not_create_directories(layout):
    repo, root, config, data = layout
    files, timing = path_config.simulation_products_paths(repo)
    assert files == root / "SIMULATED_DATA/FILES"
    assert timing == root / "SIMULATION_TIME/simulation_execution_times.csv"
    assert not list(root.iterdir())


def test_existing_layout_and_old_config(layout):
    repo, root, config, data = layout
    data["products_layout"] = "existing"
    config.write_text(yaml.safe_dump(data))
    expected = (repo / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/FILES",
                repo / "PIPELINE/MINGO_DIGITAL_TWIN/PLOTTERS/EXECUTION/SIMULATION_TIME/simulation_execution_times.csv")
    assert path_config.simulation_products_paths(repo) == expected
    config.unlink()
    assert path_config.simulation_products_paths(repo) == expected


def test_products_reject_symlink_and_invalid_layout(layout, tmp_path):
    repo, root, config, data = layout
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "SIMULATED_DATA").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlinks"):
        path_config.simulation_products_paths(repo)
    data["products_layout"] = "invalid"
    config.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="Unknown"):
        path_config.simulation_products_paths(repo)


def run_timing(repo, tmp_path):
    # Exercise exact sourced functions; never invoke orchestrator or simulation.
    relative = HELPER.relative_to(REPO)
    helper = repo / relative
    helper.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HELPER, helper)
    scripts = RUN_STEP.read_text()
    functions = scripts[scripts.index("simulation_time_csv_path() {"):
                        scripts.index("elapsed_seconds_between() {")]
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    python = bin_dir / "python3"
    if not python.exists():
        python.symlink_to(sys.executable)
    env = dict(os.environ, DATAFLOW_ROOT=str(repo),
               PATH=str(bin_dir) + ":" + os.environ["PATH"],
               PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(["bash", "-c", "set -euo pipefail\n"
        "log_error(){ echo \"$*\" >&2; }\nlog_info(){ :; }\nlog_warn(){ :; }\n"
        "log_ts(){ echo 2026-01-01T00:01:00Z; }\n" + functions
        + "\nappend_simulation_time_row 2.5 3"], env=env, capture_output=True, text=True)


def test_timing_header_upgrade_writes_physical_csv(layout, tmp_path):
    repo, root, _, _ = layout
    _, timing = path_config.simulation_products_paths(repo)
    timing.parent.mkdir()
    timing.write_text("1.2,2,2026-01-01T00:00:00Z\n")
    alias = repo / "PIPELINE/MINGO_DIGITAL_TWIN/PLOTTERS/EXECUTION/SIMULATION_TIME/simulation_execution_times.csv"
    alias.parent.mkdir(parents=True)
    alias.symlink_to(timing)
    result = run_timing(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    assert alias.is_symlink()
    assert timing.read_text() == ("exec_time_s,step,timestamp_utc\n"
        "1.2,2,2026-01-01T00:00:00Z\n2.5,3,2026-01-01T00:01:00Z\n")


def test_existing_timing_refuses_file_symlink(layout, tmp_path):
    repo, root, config, data = layout
    data["products_layout"] = "existing"
    config.write_text(yaml.safe_dump(data))
    _, timing = path_config.simulation_products_paths(repo)
    timing.parent.mkdir(parents=True)
    target = tmp_path / "old.csv"
    target.write_text("1.2,2,2026-01-01T00:00:00Z\n")
    timing.symlink_to(target)
    result = run_timing(repo, tmp_path)
    assert result.returncode != 0
    assert timing.is_symlink() and target.read_text() == "1.2,2,2026-01-01T00:00:00Z\n"
