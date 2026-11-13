#!/usr/bin/env python3
"""Compare one-variable and combined RPC environmental HV corrections."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import pearsonr

OUT = Path(__file__).resolve().parent
PLANES = (1, 2, 3, 4)
SIZES = (1, 2, 3, 4)
P0_HPA = 1013.25
T0_K = 293.15
ALPHA = 0.8
COLORS = {1: "#2457a7", 2: "#2f855a", 3: "#dd6b20", 4: "#805ad5"}


def metric(frame: pd.DataFrame, xcol: str, ycol: str, plane: int,
           cluster_size: int | None, name: str) -> dict[str, object]:
    values = frame[[xcol, ycol]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(values) >= 3 and values[xcol].nunique() > 1 and values[ycol].nunique() > 1:
        result = pearsonr(values[xcol], values[ycol])
        r, p = float(result.statistic), float(result.pvalue)
    else:
        r = p = np.nan
    return {"model": name, "plane": plane, "metric": "efficiency" if cluster_size is None else "width",
            "cluster_size": cluster_size, "n": len(values), "pearson_r": r, "p_value": p}


def point_limits(axes, all_x: list[np.ndarray], all_y: list[np.ndarray]) -> None:
    x = np.concatenate([values for values in all_x if values.size])
    y = np.concatenate([values for values in all_y if values.size])
    xpad = max(float(np.ptp(x)) * .04, .005)
    ypad = max(float(np.ptp(y)) * .04, .1)
    for ax in np.asarray(axes).ravel():
        ax.set_xlim(float(x.min()) - xpad, float(x.max()) + xpad)
        ax.set_ylim(float(y.min()) - ypad, float(y.max()) + ypad)


def main() -> None:
    data = pd.read_csv(OUT / "efficiency_width_environment_12h.csv", parse_dates=["time_bin"])
    temp_k = pd.to_numeric(data.sensors_ext_Temperature_ext, errors="coerce") + 273.15
    pressure = pd.to_numeric(data.sensors_ext_Pressure_ext, errors="coerce")
    candidates = (
        ("Applied HV", "raw"),
        ("Temperature only", "temperature_only"),
        ("Pressure only", "pressure_only"),
        ("Full ideal-gas", "full_ideal_gas"),
        ("RPC α=0.8", "rpc_alpha_0_8"),
    )
    rows: list[dict[str, object]] = []
    fig_eff, axes_eff = plt.subplots(4, len(candidates), figsize=(19, 13), squeeze=False,
                                     sharex="col", sharey="row")
    for plane in PLANES:
        hv = pd.to_numeric(data[f"hv_plane_{plane}_kv"], errors="coerce")
        models = {
            "raw": hv,
            "temperature_only": hv * temp_k / T0_K,
            "pressure_only": hv * P0_HPA / pressure,
            "full_ideal_gas": hv * P0_HPA / pressure * temp_k / T0_K,
            "rpc_alpha_0_8": hv / ((1 - ALPHA) + ALPHA * (pressure / P0_HPA) * (T0_K / temp_k)),
        }
        ycol = f"efficiency_plane_{plane}"
        yerr = f"efficiency_error_plane_{plane}"
        for col, (label, key) in enumerate(candidates):
            x = models[key]
            frame = pd.DataFrame({"x": x, "y": data[ycol], "error": data[yerr]}).dropna(subset=["x", "y"])
            axes_eff[plane - 1, col].errorbar(frame.x, 100 * frame.y, yerr=100 * frame.error,
                                             fmt="o", ms=3, capsize=1, alpha=.68, color=COLORS[plane])
            axes_eff[plane - 1, col].set(title=f"P{plane}: {label}", xlabel="Corrected plane voltage [kV]")
            axes_eff[plane - 1, col].grid(alpha=.2)
            rows.append(metric(frame, "x", "y", plane, None, key))
        axes_eff[plane - 1, 0].set_ylabel(f"P{plane} efficiency [%]")
    fig_eff.suptitle("Plane efficiency versus applied and environmentally corrected HV\n"
                     "Single-variable terms are shown separately from combined corrections")
    fig_eff.tight_layout()
    fig_eff.savefig(OUT / "hv_correction_candidates_efficiency.png", dpi=180)
    plt.close(fig_eff)

    for size in SIZES:
        fig, axes = plt.subplots(4, len(candidates), figsize=(19, 13), squeeze=False,
                                 sharex="col", sharey="row")
        all_x: list[list[np.ndarray]] = [[] for _ in candidates]
        all_y: list[list[np.ndarray]] = [[] for _ in candidates]
        for plane in PLANES:
            hv = pd.to_numeric(data[f"hv_plane_{plane}_kv"], errors="coerce")
            models = {
                "raw": hv,
                "temperature_only": hv * temp_k / T0_K,
                "pressure_only": hv * P0_HPA / pressure,
                "full_ideal_gas": hv * P0_HPA / pressure * temp_k / T0_K,
                "rpc_alpha_0_8": hv / ((1 - ALPHA) + ALPHA * (pressure / P0_HPA) * (T0_K / temp_k)),
            }
            width = f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"
            error = f"charge_plane_fc_fwhm_error_cluster_{size}_plane_{plane}"
            entries = f"charge_plane_fc_entries_cluster_{size}_plane_{plane}"
            for col, (label, key) in enumerate(candidates):
                frame = pd.DataFrame({"x": models[key], "y": data[width], "error": data[error],
                                      "entries": data[entries]}).dropna(subset=["x", "y"])
                frame = frame.loc[frame.entries >= 1000]
                x, y = frame.x.to_numpy(float), frame.y.to_numpy(float)
                all_x[col].append(x)
                all_y[col].append(y)
                axes[plane - 1, col].errorbar(x, y, yerr=frame.error.to_numpy(float), fmt="o",
                                              ms=3, capsize=1, alpha=.68, color=COLORS[plane])
                axes[plane - 1, col].set(title=f"P{plane}: {label}", xlabel="Corrected plane voltage [kV]")
                axes[plane - 1, col].grid(alpha=.2)
                rows.append(metric(frame, "x", "y", plane, size, key))
            axes[plane - 1, 0].set_ylabel(f"P{plane}, size {size} FWHM [fC]")
        for col in range(len(candidates)):
            point_limits(axes[:, col], all_x[col], all_y[col])
        fig.suptitle(f"Cluster-size {size} charge width versus applied and corrected plane HV\n"
                     "Shared limits use data points; uncertainty bars do not set limits")
        fig.tight_layout()
        fig.savefig(OUT / f"hv_correction_candidates_width_size_{size}.png", dpi=180)
        plt.close(fig)

    pd.DataFrame(rows).to_csv(OUT / "hv_correction_candidate_correlations.csv", index=False)
    print(f"Saved candidate comparisons from {len(data)} 12-hour bins; reference: P0={P0_HPA} hPa, T0={T0_K} K, alpha={ALPHA}.")
    print(pd.DataFrame(rows).groupby(["metric", "model"]).size().to_string())


if __name__ == "__main__":
    main()
