#!/usr/bin/env python3
"""Fit per-file charge widths against plane-wise alpha=0.8 corrected HV."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from sklearn.model_selection import GroupKFold

OUT = Path(__file__).resolve().parent
PLANES = (1, 2, 3, 4)
SIZES = (1, 2, 3, 4)
P0_HPA = 1013.25
T0_K = 293.15
ALPHA = 0.8
MIN_ENTRIES = 1000


def sigmoid(x: np.ndarray, baseline: float, amplitude: float, midpoint: float, scale: float) -> np.ndarray:
    return baseline + amplitude / (1 + np.exp(-np.clip((x - midpoint) / scale, -60, 60)))


def fit_sigmoid(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    span = max(float(np.ptp(x)), .001)
    lower = [float(y.min() - 1000), -5000, float(x.min() - 5 * span), max(span / 10000, 1e-5)]
    upper = [float(y.max() + 1000), 5000, float(x.max() + 5 * span), span * 100]
    initial = np.clip([float(y.min()), float(np.ptp(y)), float(np.median(x)), max(span / 4, .001)],
                      np.asarray(lower) + 1e-9, np.asarray(upper) - 1e-9)
    return least_squares(lambda pars: sigmoid(x, *pars) - y, initial, bounds=(lower, upper), loss="soft_l1").x


def r_squared(y: np.ndarray, prediction: np.ndarray) -> float:
    total = float(np.sum((y - y.mean()) ** 2))
    return 1 - float(np.sum((y - prediction) ** 2)) / total if total > 0 else np.nan


def grouped_cv_rmse(x: np.ndarray, y: np.ndarray, groups: np.ndarray, model: str) -> float:
    unique_groups = np.unique(groups)
    if len(unique_groups) < 3:
        return np.nan
    splitter = GroupKFold(n_splits=min(5, len(unique_groups)))
    residuals: list[np.ndarray] = []
    for train, test in splitter.split(x, y, groups):
        if model == "linear":
            pars = np.polyfit(x[train], y[train], 1)
            prediction = np.polyval(pars, x[test])
        else:
            pars = fit_sigmoid(x[train], y[train])
            prediction = sigmoid(x[test], *pars)
        residuals.append(y[test] - prediction)
    values = np.concatenate(residuals)
    return float(np.sqrt(np.mean(values**2)))


def main() -> None:
    files = pd.read_csv(OUT / "efficiency_fwhm_file_level_long.csv", parse_dates=["acquisition_datetime"])
    logs = pd.read_csv(OUT / "hv_environment_logs_aug_to_latest.csv", usecols=lambda c: c in {
        "Time", "sensors_ext_Temperature_ext", "sensors_ext_Pressure_ext",
        *(f"hv_plane_{p}_kv" for p in PLANES),
    }, parse_dates=["Time"])
    logs = logs.sort_values("Time")
    files = files.sort_values("acquisition_datetime")
    hv_cols = [f"hv_plane_{p}_kv" for p in PLANES]
    hv_logs = logs[["Time", *hv_cols]].dropna(subset=hv_cols).rename(columns={"Time": "hv_log_time"})
    data = pd.merge_asof(files, hv_logs.sort_values("hv_log_time"),
                         left_on="acquisition_datetime", right_on="hv_log_time",
                         direction="nearest", tolerance=pd.Timedelta(minutes=10))
    env_cols = ["sensors_ext_Temperature_ext", "sensors_ext_Pressure_ext"]
    env_logs = logs[["Time", *env_cols]].dropna(subset=env_cols).rename(
        columns={"Time": "environment_log_time"})
    data = pd.merge_asof(data.sort_values("acquisition_datetime"), env_logs.sort_values("environment_log_time"),
                         left_on="acquisition_datetime", right_on="environment_log_time",
                         direction="nearest", tolerance=pd.Timedelta(minutes=20),
                         suffixes=("", "_environment"))
    temp_k = pd.to_numeric(data.sensors_ext_Temperature_ext, errors="coerce") + 273.15
    pressure = pd.to_numeric(data.sensors_ext_Pressure_ext, errors="coerce")
    for plane in PLANES:
        hv = pd.to_numeric(data[f"hv_plane_{plane}_kv"], errors="coerce")
        data[f"hv_alpha08_plane_{plane}_kv"] = hv / ((1 - ALPHA) + ALPHA *
            (pressure / P0_HPA) * (T0_K / temp_k))
    data.to_csv(OUT / "file_width_and_hv_alpha08_long.csv", index=False)

    fig, axes = plt.subplots(4, 4, figsize=(18, 14), squeeze=False, sharex="col", sharey="col")
    fit_rows: list[dict[str, object]] = []
    plot_x: list[list[np.ndarray]] = [[] for _ in SIZES]
    plot_y: list[list[np.ndarray]] = [[] for _ in SIZES]
    for plane in PLANES:
        for col, size in enumerate(SIZES):
            ax = axes[plane - 1, col]
            subset = data.loc[(data.plane == plane) & (data.cluster_size == size)].copy()
            subset = subset.loc[subset.fwhm_fc.notna() & subset[f"hv_alpha08_plane_{plane}_kv"].notna()
                                & subset.spectrum_entries.gt(0)]
            fit = subset.loc[subset.spectrum_entries >= MIN_ENTRIES].copy()
            x_all = subset[f"hv_alpha08_plane_{plane}_kv"].to_numpy(float)
            y_all = subset.fwhm_fc.to_numpy(float)
            plot_x[col].append(x_all)
            plot_y[col].append(y_all)
            low = subset.spectrum_entries < MIN_ENTRIES
            ax.scatter(x_all[low.to_numpy()], y_all[low.to_numpy()], s=8, color="0.55", alpha=.28,
                       marker=".", label=f"< {MIN_ENTRIES} entries")
            ax.errorbar(fit[f"hv_alpha08_plane_{plane}_kv"], fit.fwhm_fc,
                        yerr=fit.fwhm_error_fc, fmt="o", ms=3, capsize=1, alpha=.62,
                        color=f"C{plane - 1}", label="≥1000 entries")
            model_info: dict[str, float] = {}
            if len(fit) >= 8 and fit[f"hv_alpha08_plane_{plane}_kv"].nunique() > 2:
                x = fit[f"hv_alpha08_plane_{plane}_kv"].to_numpy(float)
                y = fit.fwhm_fc.to_numpy(float)
                linear_pars = np.polyfit(x, y, 1)
                sigmoid_pars = fit_sigmoid(x, y)
                xx = np.linspace(float(x.min()), float(x.max()), 250)
                ax.plot(xx, np.polyval(linear_pars, xx), "--", color="black", lw=1.25, label="linear")
                ax.plot(xx, sigmoid(xx, *sigmoid_pars), "-", color="#c53030", lw=1.7, label="sigmoid")
                groups = fit.acquisition_datetime.dt.date.astype(str).to_numpy()
                model_info = {
                    "linear_slope_fc_per_kv": float(linear_pars[0]),
                    "linear_intercept_fc": float(linear_pars[1]),
                    "linear_r_squared": r_squared(y, np.polyval(linear_pars, x)),
                    "sigmoid_baseline_fc": float(sigmoid_pars[0]),
                    "sigmoid_amplitude_fc": float(sigmoid_pars[1]),
                    "sigmoid_midpoint_kv": float(sigmoid_pars[2]),
                    "sigmoid_scale_kv": float(sigmoid_pars[3]),
                    "sigmoid_r_squared": r_squared(y, sigmoid(x, *sigmoid_pars)),
                    "linear_grouped_cv_rmse_fc": grouped_cv_rmse(x, y, groups, "linear"),
                    "sigmoid_grouped_cv_rmse_fc": grouped_cv_rmse(x, y, groups, "sigmoid"),
                }
            fit_rows.append({"plane": plane, "cluster_size": size, "n_files_with_width": len(subset),
                             "n_files_fit_entries_ge_1000": len(fit),
                             "n_unique_fit_days": fit.acquisition_datetime.dt.date.nunique(), **model_info})
            ax.set(xlabel="α=0.8 corrected plane HV [kV]", ylabel=f"P{plane}, size {size} FWHM [fC]")
            ax.set_title(f"P{plane}, size {size}: n={len(fit)}"
                         + (f", R² lin/sig={model_info['linear_r_squared']:.2f}/{model_info['sigmoid_r_squared']:.2f}"
                            if model_info else ""), fontsize=8)
            ax.grid(alpha=.2)
    for col in range(len(SIZES)):
        valid_x = np.concatenate([v for v in plot_x[col] if v.size])
        valid_y = np.concatenate([v for v in plot_y[col] if v.size])
        xpad = max(float(np.ptp(valid_x)) * .04, .002)
        ypad = max(float(np.ptp(valid_y)) * .04, 1.0)
        for ax in axes[:, col]:
            ax.set_xlim(float(valid_x.min()) - xpad, float(valid_x.max()) + xpad)
            ax.set_ylim(float(valid_y.min()) - ypad, float(valid_y.max()) + ypad)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, bbox_to_anchor=(.5, .985), fontsize=8)
    fig.suptitle("Per-file charge-spectrum width versus α=0.8 corrected plane voltage\n"
                 "Linear and sigmoid fits use files with ≥1000 entries; gray points are lower-statistics. "
                 "Axes use point values only.", y=1.025)
    fig.tight_layout(rect=(0, 0, 1, .96))
    fig.savefig(OUT / "width_vs_alpha08_corrected_plane_hv_fits.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    summary = pd.DataFrame(fit_rows)
    summary.to_csv(OUT / "width_vs_alpha08_hv_fit_summary.csv", index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
