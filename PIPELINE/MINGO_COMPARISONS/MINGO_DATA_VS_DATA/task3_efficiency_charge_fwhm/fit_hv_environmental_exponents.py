#!/usr/bin/env python3
"""Explore HV corrections HV*(P0/P)^a*(T/T0)^b without treating fits as calibration."""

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
EXPONENTS = np.round(np.arange(0.0, 2.0001, 0.1), 1)


def corr(x: np.ndarray, y: np.ndarray, entries: np.ndarray | None = None) -> float:
    frame = pd.DataFrame({"x": x, "y": y})
    if entries is not None:
        frame["entries"] = entries
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=["x", "y"])
    if entries is not None:
        frame = frame.loc[frame.entries >= 1000]
    if len(frame) < 3 or frame.x.nunique() < 2 or frame.y.nunique() < 2:
        return np.nan
    return float(pearsonr(frame.x, frame.y).statistic)


def main() -> None:
    data = pd.read_csv(OUT / "efficiency_width_environment_12h.csv")
    p_factor = np.log(P0_HPA / pd.to_numeric(data.sensors_ext_Pressure_ext, errors="coerce").to_numpy(float))
    t_factor = np.log((pd.to_numeric(data.sensors_ext_Temperature_ext, errors="coerce").to_numpy(float) + 273.15) / T0_K)
    responses: dict[int, tuple[np.ndarray, list[tuple[int, np.ndarray, np.ndarray]]]] = {}
    for plane in PLANES:
        hv = pd.to_numeric(data[f"hv_plane_{plane}_kv"], errors="coerce").to_numpy(float)
        eff = pd.to_numeric(data[f"efficiency_plane_{plane}"], errors="coerce").to_numpy(float)
        widths = []
        for size in SIZES:
            width = pd.to_numeric(data[f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"], errors="coerce").to_numpy(float)
            entries = pd.to_numeric(data[f"charge_plane_fc_entries_cluster_{size}_plane_{plane}"], errors="coerce").to_numpy(float)
            widths.append((size, width, entries))
        responses[plane] = (eff, widths)

    rows: list[dict[str, float]] = []
    for a in EXPONENTS:
        for b in EXPONENTS:
            efficiency_rs: list[float] = []
            width_rs: list[float] = []
            width_12_rs: list[float] = []
            by_plane_eff: dict[int, float] = {}
            for plane in PLANES:
                eff, widths = responses[plane]
                hv = pd.to_numeric(data[f"hv_plane_{plane}_kv"], errors="coerce").to_numpy(float)
                corrected = hv * np.exp(a * p_factor + b * t_factor)
                r_eff = corr(corrected, eff)
                if np.isfinite(r_eff):
                    efficiency_rs.append(r_eff)
                    by_plane_eff[plane] = r_eff
                for size, width, entries in widths:
                    r_width = corr(corrected, width, entries)
                    if np.isfinite(r_width):
                        width_rs.append(r_width)
                        if size in (1, 2):
                            width_12_rs.append(r_width)
            mean_eff = float(np.mean(efficiency_rs))
            mean_width = float(np.mean(width_rs))
            mean_width_12 = float(np.mean(width_12_rs))
            combined = float(np.tanh((np.arctanh(np.clip(mean_eff, -.999999, .999999)) +
                                      np.arctanh(np.clip(mean_width, -.999999, .999999))) / 2))
            row: dict[str, float] = {"pressure_exponent_a": float(a), "temperature_exponent_b": float(b),
                                     "mean_r_efficiency": mean_eff, "mean_r_width_all_sizes": mean_width,
                                     "mean_r_width_sizes_1_2": mean_width_12, "combined_fisher_score": combined}
            row.update({f"r_efficiency_plane_{p}": by_plane_eff.get(p, np.nan) for p in PLANES})
            rows.append(row)
    grid = pd.DataFrame(rows)
    grid.to_csv(OUT / "hv_environmental_exponent_grid.csv", index=False)

    specifications = (
        ("efficiency", "mean_r_efficiency"),
        ("width_all_sizes", "mean_r_width_all_sizes"),
        ("width_sizes_1_2", "mean_r_width_sizes_1_2"),
        ("efficiency_and_width", "combined_fisher_score"),
    )
    best_rows = []
    for name, score_col in specifications:
        best = grid.loc[grid[score_col].idxmax()]
        best_rows.append({"fit_target": name, "score": float(best[score_col]),
                          "pressure_exponent_a": float(best.pressure_exponent_a),
                          "temperature_exponent_b": float(best.temperature_exponent_b)})
    best_frame = pd.DataFrame(best_rows)
    best_frame.to_csv(OUT / "hv_environmental_exponent_best_fits.csv", index=False)

    fig, axes = plt.subplots(1, 3, figsize=(17, 5.5), squeeze=False)
    panels = (("mean_r_efficiency", "Mean Pearson r: efficiency"),
              ("mean_r_width_all_sizes", "Mean Pearson r: width, sizes 1–4"),
              ("combined_fisher_score", "Combined Fisher-z score"))
    for ax, (column, title) in zip(axes[0], panels):
        matrix = grid.pivot(index="temperature_exponent_b", columns="pressure_exponent_a", values=column)
        mesh = ax.imshow(matrix.to_numpy(), origin="lower", aspect="auto", cmap="viridis",
                         extent=[EXPONENTS.min()-.05, EXPONENTS.max()+.05,
                                 EXPONENTS.min()-.05, EXPONENTS.max()+.05])
        ax.set(title=title, xlabel="Pressure exponent a", ylabel="Temperature exponent b")
        ax.scatter([0, 1, 0, 1], [0, 0, 1, 1], marker="x", c="white", s=45,
                   linewidths=1.5, label="raw / single / full")
        best = grid.loc[grid[column].idxmax()]
        ax.scatter(best.pressure_exponent_a, best.temperature_exponent_b, marker="*", c="red",
                   edgecolors="white", s=120, label=f"grid max ({best.pressure_exponent_a:.1f}, {best.temperature_exponent_b:.1f})")
        fig.colorbar(mesh, ax=ax, shrink=.82)
        ax.legend(fontsize=7, loc="best")
    fig.suptitle("Exploratory power-law correction grid: HV × (P0/P)^a × (T/T0)^b\n"
                 "Best exponents maximize correlations on this same time series; not an independent validation")
    fig.tight_layout()
    fig.savefig(OUT / "hv_environmental_exponent_grid.png", dpi=180)
    plt.close(fig)
    print(best_frame.to_string(index=False))


if __name__ == "__main__":
    main()
