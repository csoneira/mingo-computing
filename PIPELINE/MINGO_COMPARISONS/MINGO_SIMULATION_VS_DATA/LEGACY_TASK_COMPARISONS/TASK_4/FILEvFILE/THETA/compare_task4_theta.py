#!/usr/bin/env python3
"""Compare Task-4 fitted theta distributions for one matched simulation/data pair."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/common").is_dir()
)
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.common.task4_scalar_metric_histograms import (
    parse_metric_args,
    run_metric_histogram_comparison,
)


THIS_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = THIS_DIR / "theta_config.json"


def main() -> None:
    args = parse_metric_args(DEFAULT_CONFIG_PATH, "Match one Task-4 study file to one MINGO00 reference and compare theta histograms.")
    run_metric_histogram_comparison(
        args=args,
        metric_column="theta",
        metric_title="Task-4 theta distributions",
        summary_csv_name="task4_theta_summary.csv",
        plot_name="task4_theta_histograms.png",
        value_unit="rad",
    )


if __name__ == "__main__":
    main()
