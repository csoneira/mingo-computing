#!/usr/bin/env python3

"""Compatibility helpers for the retired per-process CSV timer."""

from __future__ import annotations

import os
from typing import Optional, Union

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root

__all__ = ["LOG_PATH", "start_timer", "set_station"]

LOG_PATH = (
    get_repo_root()
    / "PIPELINE"
    / "MINGO_ANALYSIS"
    / "MINGO_ANALYSIS_STATIONS"
    / "python_execution_log.csv"
)


def start_timer(script: Union[str, os.PathLike[str]]) -> None:
    """Keep the legacy call site valid; timing is recorded by pipeline profilers."""
    del script


def set_station(station: Optional[Union[str, int]]) -> None:
    """Keep the legacy call site valid; timing is recorded by pipeline profilers."""
    del station
