"""Regression tests for the shared Digital Twin configuration contracts."""

from pathlib import Path
import sys

import pytest

MASTER_STEPS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MASTER_STEPS))

from STEP_SHARED.sim_utils_config import load_step_configs  # noqa: E402


@pytest.mark.parametrize(
    ("key", "yaml_value", "step"),
    [
        ("flux_cm2_min", "[1, 0]", 0),
        ("cos_n", "-1", 1),
        ("efficiencies", "[0, 0.5, 1, 1.1]", 3),
        ("efficiencies", "[0.5, 1]", 3),
        ("efficiencies", "[1, 0.5]", 0),
        ("avalanche_gap_mm", "0", 3),
        ("jitter_width_ns", "-0.1", 10),
        ("tdc_sigma_ns", ".nan", 10),
        ("chunk_rows", "0", 2),
        ("chunk_rows", "2.5", 2),
        ("chunk_rows", "true", 2),
        ("z_positions", "[0, 1, 2]", 2),
        ("z_positions", "[0, 1, 2, .inf]", 2),
        ("readout_geometry_mm", "{planes: {1: {}}}", 4),
        ("active_area_bounds_mm", "{x_min: 1, x_max: 0, y_min: 0, y_max: 1}", 2),
        ("trigger_combinations", '["12", ""]', 9),
    ],
)
def test_step_loader_rejects_invalid_values(tmp_path, key, yaml_value, step):
    physics = tmp_path / "custom_physics.yaml"
    runtime = tmp_path / "custom_runtime.yaml"
    physics.write_text(f"{key}: {yaml_value}\n")
    runtime.write_text("{}\n")
    with pytest.raises(ValueError, match=key) as error:
        load_step_configs(physics, step=step)
    assert str(physics) in str(error.value)


def test_checked_in_step_configuration_pairs_pass_validation():
    for physics in MASTER_STEPS.glob("STEP_*/config_step_*_physics.yaml"):
        step = physics.parent.name.removeprefix("STEP_")
        load_step_configs(physics, step=int(step) if step.isdigit() else None)


def test_inclusive_efficiency_and_jitter_limits_pass(tmp_path):
    physics = tmp_path / "custom_physics.yaml"
    runtime = tmp_path / "custom_runtime.yaml"
    physics.write_text("efficiencies: [0, 0.5, 1, 1]\ntdc_sigma_ns: 0\njitter_width_ns: 0\n")
    runtime.write_text("chunk_rows: null\n")
    load_step_configs(physics, step=3)
