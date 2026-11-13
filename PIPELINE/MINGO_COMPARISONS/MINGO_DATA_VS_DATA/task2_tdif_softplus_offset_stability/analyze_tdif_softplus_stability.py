#!/usr/bin/env python3
"""Compare production and softplus-CDF Tdif offsets across MINGO01 files."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_STATIONS").is_dir()
)
STATION = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01"
METADATA = STATION / "STAGE_1/EVENT_DATA/STEP_1/TASK_2/METADATA/task_2_metadata_calibration.csv"
OUTPUT = Path(__file__).resolve().parent


def acquisition_time(filename_base: str) -> datetime | None:
    match = re.search(r"(\d{11})$", str(filename_base))
    if not match:
        return None
    stamp = match.group(1)
    try:
        return datetime(2000 + int(stamp[:2]), 1, 1) + timedelta(
            days=int(stamp[2:5]) - 1,
            hours=int(stamp[5:7]),
            minutes=int(stamp[7:9]),
            seconds=int(stamp[9:11]),
        )
    except ValueError:
        return None


def scaled_mad(values: np.ndarray) -> float:
    median = float(np.median(values))
    return float(1.4826 * np.median(np.abs(values - median)))


def main() -> None:
    columns = ["filename_base", "execution_timestamp"]
    for plane in range(1, 5):
        for strip in range(1, 5):
            prefix = f"P{plane}_s{strip}_T_dif"
            columns.extend(
                [
                    prefix,
                    f"{prefix}_softplus_offset_ns",
                    f"{prefix}_softplus_a_ns",
                    f"{prefix}_softplus_b_ns",
                    f"{prefix}_softplus_k_per_ns",
                    f"{prefix}_softplus_fit_n",
                    f"{prefix}_softplus_ks_statistic",
                    f"{prefix}_softplus_cdf_rmse",
                    f"{prefix}_softplus_status",
                ]
            )
    wanted = set(columns)
    data = pd.read_csv(METADATA, usecols=lambda name: name in wanted, low_memory=False)
    data["execution_dt"] = pd.to_datetime(
        data["execution_timestamp"], format="%Y-%m-%d_%H.%M.%S", errors="coerce"
    )
    data = data.sort_values("execution_dt").drop_duplicates("filename_base", keep="last")
    data["acquisition_dt"] = data["filename_base"].map(acquisition_time)

    for name in data.columns:
        if name.endswith(("_T_dif", "_T_dif_softplus_offset_ns", "_T_dif_softplus_fit_n")):
            data[name] = pd.to_numeric(data[name], errors="coerce")

    softplus_columns = [
        f"P{plane}_s{strip}_T_dif_softplus_offset_ns"
        for plane in range(1, 5)
        for strip in range(1, 5)
    ]
    data = data[data[softplus_columns].notna().any(axis=1)].copy()
    data = data.dropna(subset=["acquisition_dt"]).sort_values("acquisition_dt")
    if data.empty:
        raise SystemExit(f"No softplus Tdif metadata found in {METADATA}")

    figure, axes = plt.subplots(4, 4, figsize=(19, 13), sharex=True, squeeze=False)
    difference_figure, difference_axes = plt.subplots(
        4, 4, figsize=(19, 13), sharex=True, squeeze=False
    )
    rows: list[dict[str, object]] = []
    production_color = "#263b80"
    softplus_color = "#e36c09"

    for plane in range(1, 5):
        for strip in range(1, 5):
            production_column = f"P{plane}_s{strip}_T_dif"
            softplus_column = f"P{plane}_s{strip}_T_dif_softplus_offset_ns"
            count_column = f"P{plane}_s{strip}_T_dif_softplus_fit_n"
            status_column = f"P{plane}_s{strip}_T_dif_softplus_status"
            paired = data[
                ["filename_base", "acquisition_dt", production_column, softplus_column,
                 count_column, status_column]
            ].dropna(subset=[production_column, softplus_column]).copy()

            ax = axes[plane - 1, strip - 1]
            dax = difference_axes[plane - 1, strip - 1]
            ax.set_title(f"P{plane} s{strip}", fontsize=9)
            dax.set_title(f"P{plane} s{strip}", fontsize=9)
            if paired.empty:
                ax.text(0.5, 0.5, "no paired offsets", ha="center", va="center", transform=ax.transAxes)
                dax.text(0.5, 0.5, "no paired offsets", ha="center", va="center", transform=dax.transAxes)
                continue

            x = pd.to_datetime(paired["acquisition_dt"])
            production = paired[production_column].to_numpy(dtype=float)
            softplus = paired[softplus_column].to_numpy(dtype=float)
            delta = softplus - production
            order = np.argsort(x.to_numpy())
            x = x.iloc[order]
            production = production[order]
            softplus = softplus[order]
            delta = delta[order]

            ax.plot(x, production, "o-", color=production_color, ms=2.8, lw=0.9, label="Production Tdif offset")
            ax.plot(x, softplus, "o-", color=softplus_color, ms=2.8, lw=0.9, label="Softplus midpoint")
            ax.grid(alpha=0.25)
            ax.set_ylabel("Offset [ns]", fontsize=8)

            dax.axhline(0.0, color="0.35", lw=0.8, ls="--")
            dax.plot(x, delta, "o-", color="#6a3d9a", ms=2.8, lw=0.9)
            dax.grid(alpha=0.25)
            dax.set_ylabel("Softplus − production [ns]", fontsize=7)

            rows.append(
                {
                    "plane": plane,
                    "strip": strip,
                    "n_files": len(paired),
                    "first_acquisition": x.min().isoformat(),
                    "last_acquisition": x.max().isoformat(),
                    "production_median_ns": float(np.median(production)),
                    "softplus_median_ns": float(np.median(softplus)),
                    "production_sd_ns": float(np.std(production, ddof=1)) if len(production) > 1 else np.nan,
                    "softplus_sd_ns": float(np.std(softplus, ddof=1)) if len(softplus) > 1 else np.nan,
                    "production_mad_sigma_ns": scaled_mad(production),
                    "softplus_mad_sigma_ns": scaled_mad(softplus),
                    "softplus_over_production_sd_ratio": (
                        float(np.std(softplus, ddof=1) / np.std(production, ddof=1))
                        if len(production) > 1 and np.std(production, ddof=1) > 0 else np.nan
                    ),
                    "median_softplus_minus_production_ns": float(np.median(delta)),
                    "median_abs_difference_ns": float(np.median(np.abs(delta))),
                    "median_fit_n": float(pd.to_numeric(paired[count_column], errors="coerce").median()),
                    "all_fit_statuses": ";".join(sorted(paired[status_column].dropna().astype(str).unique())),
                }
            )

    for ax in axes[-1, :]:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    for ax in difference_axes[-1, :]:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    axes[0, 0].legend(fontsize=7, loc="best")
    figure.suptitle(
        "MINGO01 Task 2 per-strip Tdif offsets\n"
        "Latest calibration metadata row per acquisition file; production offset remains unchanged",
        fontsize=13,
    )
    difference_figure.suptitle(
        "MINGO01 Task 2 softplus midpoint minus production Tdif offset",
        fontsize=13,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.94))
    difference_figure.tight_layout(rect=(0, 0, 1, 0.94))
    figure.savefig(OUTPUT / "tdif_offset_timeseries_4x4.png", dpi=160)
    difference_figure.savefig(OUTPUT / "tdif_offset_difference_timeseries_4x4.png", dpi=160)
    plt.close(figure)
    plt.close(difference_figure)

    summary = pd.DataFrame(rows)
    summary.to_csv(OUTPUT / "tdif_offset_stability_by_strip.csv", index=False)
    latest = data.iloc[-1]
    latest_rows: list[dict[str, object]] = []
    for plane in range(1, 5):
        for strip in range(1, 5):
            prefix = f"P{plane}_s{strip}_T_dif"
            latest_rows.append(
                {
                    "plane": plane,
                    "strip": strip,
                    "filename_base": latest["filename_base"],
                    "acquisition_time": latest["acquisition_dt"].isoformat(),
                    "production_offset_ns": latest[prefix],
                    "softplus_midpoint_ns": latest[f"{prefix}_softplus_offset_ns"],
                    "softplus_minus_production_ns": (
                        latest[f"{prefix}_softplus_offset_ns"] - latest[prefix]
                    ),
                    "a_ns": latest[f"{prefix}_softplus_a_ns"],
                    "b_ns": latest[f"{prefix}_softplus_b_ns"],
                    "k_per_ns": latest[f"{prefix}_softplus_k_per_ns"],
                    "fit_n": latest[f"{prefix}_softplus_fit_n"],
                    "ks_statistic": latest[f"{prefix}_softplus_ks_statistic"],
                    "cdf_rmse": latest[f"{prefix}_softplus_cdf_rmse"],
                    "fit_status": latest[f"{prefix}_softplus_status"],
                }
            )
    pd.DataFrame(latest_rows).to_csv(
        OUTPUT / "latest_softplus_fit_parameters.csv", index=False
    )
    print(f"Selected files: {len(data)}")
    print(f"Acquisition range: {data.acquisition_dt.min()} to {data.acquisition_dt.max()}")
    print(f"Latest file: {latest['filename_base']} ({latest['acquisition_dt']})")
    print(f"Fit statuses: {data[[c for c in data if c.endswith('_T_dif_softplus_status')]].stack().value_counts().to_dict()}")
    print(f"Median channel SD ratio softplus/production: {summary.softplus_over_production_sd_ratio.median():.4g}")
    print(f"Strips with lower softplus SD: {(summary.softplus_sd_ns < summary.production_sd_ns).sum()}/16")
    print(f"Median channel robust-MAD ratio softplus/production: {(summary.softplus_mad_sigma_ns / summary.production_mad_sigma_ns).median():.4g}")
    print(f"Wrote plots and summary to {OUTPUT}")


if __name__ == "__main__":
    main()
