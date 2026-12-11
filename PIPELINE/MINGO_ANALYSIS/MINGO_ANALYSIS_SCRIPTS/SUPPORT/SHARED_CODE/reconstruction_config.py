"""Station-specific reconstruction parameter precedence and CSV references.

The legacy public resolver remains available for existing consumers.
Essential tasks require their own parameter files before resolving layers;
the historical plot CSV remains an override layer for numerical settings.
"""
from __future__ import annotations

import builtins
from pathlib import Path
from typing import Callable, Iterable, Mapping

from .config_loader import load_declared_parameter_names, load_parameter_overrides


def apply_step1_task_parameter_overrides(
    config_obj: dict,
    station_id: str,
    task_parameter_path: str | Path,
    fallback_parameter_path: str | Path,
    task_number: int,
    log_fn: Callable[..., None] = builtins.print,
    exclude_keys: Iterable[str] | None = None,
) -> dict:
    excluded = {str(key) for key in (exclude_keys or ()) if str(key)}

    def _apply_parameter_file(config_dict: dict, csv_path: Path) -> dict:
        overrides = load_parameter_overrides(csv_path, station_id)
        if excluded:
            overrides = {
                key: value for key, value in overrides.items() if key not in excluded
            }
        if overrides:
            config_dict.update(overrides)
        return config_dict

    task_path = Path(task_parameter_path)
    if task_path.exists():
        config_obj = _apply_parameter_file(config_obj, task_path)
        log_fn(f"Info: Loaded task parameters from {task_path}")
        return config_obj

    fallback_path = Path(fallback_parameter_path)
    if fallback_path.exists():
        log_fn(f"Warning: Task parameters file not found; falling back to {fallback_path}")
        config_obj = _apply_parameter_file(config_obj, fallback_path)
    else:
        log_fn(f"Warning: No parameters file found for task {task_number}")
    return config_obj


def apply_step1_optional_parameter_overrides(
    config_obj: dict,
    station_id: str,
    parameter_path: str | Path,
    *,
    label: str,
    log_fn: Callable[..., None] = builtins.print,
) -> dict:
    path = Path(parameter_path)
    if not path.exists():
        return config_obj

    overrides = load_parameter_overrides(path, station_id)
    if not overrides:
        return config_obj

    config_obj.update(overrides)
    log_fn(f"Info: Loaded {label} parameters from {path}")
    return config_obj


def load_step1_filter_parameter_state(
    filter_parameter_path: str | Path,
    station_id: str,
    *,
    enabled: bool = True,
    warn_if_missing: bool = False,
    log_fn: Callable[..., None] = builtins.print,
) -> tuple[set[str], dict[str, object], bool]:
    path = Path(filter_parameter_path)
    if not enabled:
        log_fn("Info: Skipping filter parameter config (use_filter_parameter_config=false).")
        return set(), {}, False

    if not path.exists():
        if warn_if_missing:
            log_fn(f"Warning: Requested filter parameter config not found: {path}")
        return set(), {}, False

    declared_keys = load_declared_parameter_names(path)
    overrides = load_parameter_overrides(path, station_id)
    return declared_keys, overrides, True


def resolve_step1_effective_task_config(
    config_obj: Mapping[str, object],
    *,
    station_id: str,
    task_number: int,
    config_root: str | Path,
    parameter_config_file_path: str | Path,
    fallback_parameter_config_file_path: str | Path,
    plot_parameter_config_file_path: str | Path | None = None,
    filter_parameter_config_file_path: str | Path | None = None,
    use_filter_parameter_config: bool = True,
    warn_if_missing_filter: bool = False,
    log_fn: Callable[..., None] = builtins.print,
) -> dict:
    # config_root is retained for legacy callers; all layers are explicit paths.
    config = dict(config_obj)
    filter_parameter_declared_keys: set[str] = set()
    filter_parameter_overrides: dict[str, object] = {}
    filter_parameter_config_loaded = False

    if filter_parameter_config_file_path is not None:
        (
            filter_parameter_declared_keys,
            filter_parameter_overrides,
            filter_parameter_config_loaded,
        ) = load_step1_filter_parameter_state(
            filter_parameter_config_file_path,
            station_id,
            enabled=use_filter_parameter_config,
            warn_if_missing=warn_if_missing_filter,
            log_fn=log_fn,
        )

    config = apply_step1_task_parameter_overrides(
        config_obj=config,
        station_id=station_id,
        task_parameter_path=parameter_config_file_path,
        fallback_parameter_path=fallback_parameter_config_file_path,
        task_number=task_number,
        log_fn=log_fn,
        exclude_keys=filter_parameter_declared_keys,
    )
    if filter_parameter_config_loaded:
        config.update(filter_parameter_overrides)
        log_fn(f"Info: Loaded filter parameters from {Path(filter_parameter_config_file_path)}")
    if plot_parameter_config_file_path is not None:
        config = apply_step1_optional_parameter_overrides(
            config_obj=config,
            station_id=station_id,
            parameter_path=plot_parameter_config_file_path,
            label="plot",
            log_fn=log_fn,
        )
    return config
