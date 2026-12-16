
"""Resolve repository and pipeline paths from the checkout."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

import os
import yaml


_DEFAULT_CONFIG_REL_PATH = Path("CONTEXTUAL") / "CONFIG" / "config_paths.yaml"


@dataclass(frozen=True)
class RepoPaths:
    home_path: Path
    repo_name: str
    repo_root: Path
    master_config_root: Path
    stations_root: Path
    digital_twin_root: Path
    operations_runtime_root: Path


def discover_repo_root(start_path: str | Path = __file__) -> Path:
    """Find the checkout containing an analysis path utility or script."""
    start = Path(start_path).resolve()
    for parent in (start.parent, *start.parents):
        if (
            (parent / "CONTEXTUAL" / "CONFIG" / "config_paths.yaml").is_file()
            and (parent / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_SCRIPTS").is_dir()
        ):
            return parent
    raise RuntimeError(f"Could not locate repository root from {start}")


def _discover_repo_root() -> Path:
    return discover_repo_root(__file__)


def _resolve_config_path(config_path: str | Path | None = None) -> Path:
    raw_path = config_path or os.environ.get("DATAFLOW_PATHS_CONFIG")
    if raw_path:
        resolved = Path(raw_path).expanduser()
        if not resolved.is_absolute():
            resolved = _discover_repo_root() / resolved
        return resolved
    return _discover_repo_root() / _DEFAULT_CONFIG_REL_PATH


def _read_yaml_mapping(config_path: Path) -> Mapping[str, Any]:
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Path config must be a YAML mapping: {config_path}")
    return data


@lru_cache(maxsize=None)
def load_repo_paths(config_path: str | Path | None = None) -> RepoPaths:
    discovered_root = _discover_repo_root()
    config = _read_yaml_mapping(_resolve_config_path(config_path))

    configured_home = config.get("home_path")
    home_path = Path(str(configured_home)).expanduser() if configured_home else Path.home()
    repo_name = discovered_root.name

    configured_repo_root = config.get("repo_root")
    if configured_repo_root:
        repo_root = Path(str(configured_repo_root)).expanduser()
        if not repo_root.is_absolute():
            repo_root = discovered_root / repo_root
    else:
        repo_root = discovered_root

    return RepoPaths(
        home_path=home_path,
        repo_name=repo_name,
        repo_root=repo_root,
        master_config_root=repo_root / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_SCRIPTS" / "SUPPORT" / "CONFIG_FILES",
        stations_root=repo_root / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_STATIONS",
        digital_twin_root=repo_root / "PIPELINE" / "MINGO_DIGITAL_TWIN",
        operations_runtime_root=repo_root / "CONTEXTUAL" / "OPERATIONS" / "OPERATIONS_RUNTIME",
    )


def get_home_path(config_path: str | Path | None = None) -> Path:
    return load_repo_paths(config_path).home_path


def get_repo_root(config_path: str | Path | None = None) -> Path:
    return load_repo_paths(config_path).repo_root


def get_master_config_root(config_path: str | Path | None = None) -> Path:
    return load_repo_paths(config_path).master_config_root


def resolve_home_path_from_config(
    config: Mapping[str, Any] | None = None,
    *,
    config_path: str | Path | None = None,
) -> Path:
    if isinstance(config, Mapping):
        value = config.get("home_path")
        if value:
            return Path(str(value)).expanduser()
    return get_home_path(config_path)


def resolve_master_config_root_from_config(
    config: Mapping[str, Any] | None = None,
    *,
    config_path: str | Path | None = None,
) -> Path:
    if isinstance(config, Mapping):
        value = config.get("config_files_directory")
        if value:
            return Path(str(value)).expanduser()
    return get_master_config_root(config_path)


def resolve_products_root(config: Mapping[str, Any], *, checkout: Path | None = None) -> Path:
    """Validate the configured external products root without creating it.

    This explicit opt-in path does not change legacy RepoPaths or writer routing.
    """
    raw = config.get("products_root")
    if not isinstance(raw, str) or not Path(raw).is_absolute():
        raise ValueError("products_root must be an explicit absolute path")
    path = Path(raw)
    if path.name != "mingo-computing-products" or path.is_symlink():
        raise ValueError("products_root must be named mingo-computing-products and not be a symlink")
    resolved = path.resolve()
    operational = config.get("operational_repository")
    if not isinstance(operational, str) or not Path(operational).is_absolute():
        raise ValueError("operational_repository must be an explicit absolute path")
    for root in (Path(operational).resolve(), (checkout or _discover_repo_root()).resolve()):
        if root == resolved or root in resolved.parents or resolved in root.parents:
            raise ValueError("products_root must be separate from source checkouts")
    if resolved.exists() and not resolved.is_dir():
        raise ValueError("products_root must be a directory")
    return resolved


def get_products_root(config_path: str | Path | None = None) -> Path:
    """Return the configured proposed/active products root, never mkdir or activate."""
    return resolve_products_root(_read_yaml_mapping(_resolve_config_path(config_path)))


def simulation_products_paths(repo_root: Path) -> tuple[Path, Path]:
    """Resolve STEP_FINAL FILES and timing CSV from the explicit checkout config.

    Missing layout (historical checkouts) and existing layout retain the
    checkout-relative paths. Products layout selects the configured external
    physical paths, never creates them and never enables a writer.
    This intentionally does not follow a DATAFLOW_PATHS_CONFIG override
    belonging to another checkout.
    """
    repo_root = Path(repo_root).resolve(strict=True)
    config_path = repo_root / _DEFAULT_CONFIG_REL_PATH
    if config_path.is_symlink():
        raise ValueError("Simulation products configuration must not be a symlink")
    config = _read_yaml_mapping(config_path)
    layout = config.get("products_layout", "existing")
    if layout == "existing":
        dt = repo_root / "PIPELINE/MINGO_DIGITAL_TWIN"
        return (dt / "SIMULATION_OUTPUTS/SIMULATED_DATA/FILES",
                dt / "PLOTTERS/EXECUTION/SIMULATION_TIME/simulation_execution_times.csv")
    if layout != "products":
        raise ValueError("Unknown products_layout")
    root = resolve_products_root(config, checkout=repo_root)
    files = root / "SIMULATED_DATA/FILES"
    timing = root / "SIMULATION_TIME/simulation_execution_times.csv"
    for path in (files, timing):
        if path.resolve() != path or path.is_symlink():
            raise ValueError("Products writer path must not traverse symlinks")
    return files, timing


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Resolve explicit simulation products paths.")
    parser.add_argument("product", choices=("simulation-files", "simulation-timing"))
    parser.add_argument("repo_root", type=Path)
    args = parser.parse_args()
    files, timing = simulation_products_paths(args.repo_root)
    print(files if args.product == "simulation-files" else timing)
