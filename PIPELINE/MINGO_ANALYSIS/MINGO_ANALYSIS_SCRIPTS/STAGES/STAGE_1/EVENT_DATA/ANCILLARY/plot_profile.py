"""Strict task-local plot selection, independent of reconstruction settings."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import yaml

GROUPS = {
    0: ("activity_before_after", "raw_endpoint_charge", "raw_endpoint_time"),
    1: ("activity_before_after", "channel_q", "channel_t"),
    2: ("activity_before_after", "plane_combinations", "strip_qsum", "strip_qdif",
        "strip_tsum", "strip_tdif", "element_correlations", "pattern_correlations",
        "element_pattern_correlations"),
    3: ("activity_before_after", "plane_combinations", "plane_charge_and_hit_maps",
        "element_correlations", "pattern_correlations", "element_pattern_correlations"),
    4: ("activity_before_after", "track_distributions", "track_quality", "timtrack_res",
        "timtrack_ext_res", "track_correlations", "by_plane_combination"),
}
BASELINE = {
    0: {"activity_before_after", "raw_endpoint_charge", "raw_endpoint_time"},
    1: {"activity_before_after", "channel_q", "channel_t"},
    2: {"activity_before_after", "plane_combinations", "strip_qsum", "strip_qdif", "strip_tsum", "strip_tdif"},
    3: {"activity_before_after", "plane_combinations", "plane_charge_and_hit_maps"},
    4: {"activity_before_after", "track_distributions", "track_quality", "timtrack_res", "timtrack_ext_res"},
}


@dataclass(frozen=True)
class PlotProfile:
    task: int
    mode: str
    groups: frozenset[str]
    formats: tuple[str, ...]
    population: str = "raw"


def default_path(task: int) -> Path:
    if task not in GROUPS:
        raise ValueError("Unknown reconstruction task")
    scripts = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
    return scripts / f"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_{task}/config_final_plots_task_{task}.yaml"


def load_profile(task: int, path: Path | None = None) -> PlotProfile:
    return parse_profile(task,(default_path(task) if path is None else Path(path)).read_bytes())


def parse_profile(task: int, content: bytes) -> PlotProfile:
    """Parse the same immutable bytes that the dispatcher will pass to its child."""
    if task not in GROUPS:
        raise ValueError("Unknown reconstruction task")
    config = yaml.safe_load(content)
    allowed = {"plot_mode", "save_png", "save_pdf", "plots"} | ({"population"} if task == 0 else set())
    if not isinstance(config, dict) or set(config) != allowed:
        raise ValueError("Invalid plot configuration keys")
    if config["plot_mode"] not in ("none", "latest_completed"):
        raise ValueError("Invalid plot mode")
    if type(config["save_png"]) is not bool or type(config["save_pdf"]) is not bool:
        raise ValueError("Plot format switches must be Boolean")
    plots = config["plots"]
    if not isinstance(plots, dict) or set(plots) != set(GROUPS[task]) or any(type(v) is not bool for v in plots.values()):
        raise ValueError("Unknown, missing or non-Boolean plot group")
    population = config.get("population", "raw")
    if task == 0 and population not in ("raw", "selftrigger_raw", "auxiliary"):
        raise ValueError("Invalid Task 0 population")
    groups = frozenset(k for k, enabled in plots.items() if enabled)
    formats = tuple(k for k, enabled in (("png", config["save_png"]), ("pdf", config["save_pdf"])) if enabled)
    if config["plot_mode"] == "latest_completed" and groups and not formats:
        raise ValueError("Enabled plots require PNG or PDF")
    if "by_plane_combination" in groups and "track_correlations" not in groups:
        raise ValueError("Plane combination plots require track correlations")
    return PlotProfile(task, config["plot_mode"], groups, formats, population)
