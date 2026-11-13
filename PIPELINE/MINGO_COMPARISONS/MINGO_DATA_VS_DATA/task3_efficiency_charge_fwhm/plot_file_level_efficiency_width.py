#!/usr/bin/env python3
"""Plot per-file width-efficiency pairs and exploratory sigmoid fits."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import least_squares

OUT = Path(__file__).resolve().parent
PLANES = (1, 2, 3, 4)
SIZES = (1, 2, 3, 4)
MIN_ENTRIES_FOR_FIT = 1000


def sigmoid(x: np.ndarray, baseline: float, amplitude: float, midpoint: float, scale: float) -> np.ndarray:
    z = np.clip((x - midpoint) / scale, -60, 60)
    return baseline + amplitude / (1 + np.exp(-z))


def fit_models(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    span = max(float(np.ptp(x)), 1.0)
    lower = np.array([float(y.min() - 100), -200.0, float(x.min() - 5 * span), max(span / 10000, 0.01)])
    upper = np.array([float(y.max() + 100), 200.0, float(x.max() + 5 * span), span * 100])
    initial = np.array([float(y.min()), float(np.ptp(y)), float(np.median(x)), max(span / 4, 1.0)])
    fit = least_squares(lambda p: sigmoid(x, *p) - y, np.clip(initial, lower + 1e-8, upper - 1e-8),
                        bounds=(lower, upper), loss="soft_l1")
    y_sigmoid = sigmoid(x, *fit.x)
    linear = np.polyfit(x, y, 1)
    y_linear = np.polyval(linear, x)
    total = float(np.sum((y - y.mean()) ** 2))
    r2_sigmoid = 1 - float(np.sum((y - y_sigmoid) ** 2)) / total if total > 0 else np.nan
    r2_linear = 1 - float(np.sum((y - y_linear) ** 2)) / total if total > 0 else np.nan
    return {"baseline_percent": float(fit.x[0]), "amplitude_percent": float(fit.x[1]),
            "midpoint_fwhm_fc": float(fit.x[2]), "scale_fwhm_fc": float(fit.x[3]),
            "sigmoid_r_squared": r2_sigmoid, "linear_r_squared": r2_linear,
            "fit_success": bool(fit.success)}


def main() -> None:
    data = pd.read_csv(OUT / "efficiency_fwhm_file_level_long.csv", parse_dates=["acquisition_datetime"])
    fig, axes = plt.subplots(4, 4, figsize=(17, 14), squeeze=False, sharex=True, sharey=True)
    all_x: list[np.ndarray] = []
    all_y: list[np.ndarray] = []
    records: list[dict[str, object]] = []
    for plane in PLANES:
        for size in SIZES:
            ax = axes[plane - 1, size - 1]
            frame = data.loc[(data.plane == plane) & (data.cluster_size == size)].copy()
            frame = frame.loc[(frame.spectrum_entries > 0) & frame.fwhm_fc.notna() & frame.efficiency.notna()]
            fit_frame = frame.loc[frame.spectrum_entries >= MIN_ENTRIES_FOR_FIT]
            x = frame.fwhm_fc.to_numpy(float)
            y = 100 * frame.efficiency.to_numpy(float)
            all_x.append(x)
            all_y.append(y)
            low = frame.spectrum_entries < MIN_ENTRIES_FOR_FIT
            ax.scatter(frame.loc[low, "fwhm_fc"], 100 * frame.loc[low, "efficiency"],
                       s=8, alpha=.3, color="0.55", marker=".", label=f"< {MIN_ENTRIES_FOR_FIT} entries")
            ax.errorbar(fit_frame.fwhm_fc, 100 * fit_frame.efficiency,
                        xerr=fit_frame.fwhm_error_fc,
                        yerr=100 * fit_frame.efficiency_error, fmt="o", ms=3, alpha=.62, capsize=1,
                        color=f"C{plane - 1}", label="one point per file")
            model_fields: dict[str, float] = {}
            fit_x = fit_frame.fwhm_fc.to_numpy(float)
            fit_y = 100 * fit_frame.efficiency.to_numpy(float)
            if len(fit_x) >= 8 and np.ptp(fit_x) > 0 and np.ptp(fit_y) > 0:
                model_fields = fit_models(fit_x, fit_y)
                xx = np.linspace(float(fit_x.min()), float(fit_x.max()), 250)
                ax.plot(xx, sigmoid(xx, model_fields["baseline_percent"], model_fields["amplitude_percent"],
                                    model_fields["midpoint_fwhm_fc"], model_fields["scale_fwhm_fc"]),
                        color="black", lw=1.7, label="exploratory sigmoid")
            records.append({"plane": plane, "cluster_size": size, "n_files_with_width": len(frame),
                            "n_files_fit_entries_ge_1000": len(fit_frame),
                            "minimum_entries_for_fit": MIN_ENTRIES_FOR_FIT, **model_fields})
            ax.set(xlabel="Per-file charge FWHM [fC]", ylabel=f"P{plane} efficiency [%]")
            ax.set_title(f"P{plane}, size {size}: n={len(frame)}, fit={len(fit_frame)}"
                         + (f", sigmoid R²={model_fields['sigmoid_r_squared']:.2f}" if model_fields else ""),
                         fontsize=8)
            ax.grid(alpha=.2)
    xs = np.concatenate([values for values in all_x if values.size])
    ys = np.concatenate([values for values in all_y if values.size])
    xpad = max(float(np.ptp(xs)) * .04, 1.0)
    ypad = max(float(np.ptp(ys)) * .04, .1)
    for ax in axes.ravel():
        ax.set_xlim(float(xs.min()) - xpad, float(xs.max()) + xpad)
        ax.set_ylim(float(ys.min()) - ypad, float(ys.max()) + ypad)
    fig.suptitle("Same-file Task-3 efficiency versus calibrated charge-spectrum FWHM\n"
                 "One point per file; colored points have ≥1000 spectrum entries, gray points are lower-statistics. "
                 "Sigmoids fit colored points only; shared limits use points, not error bars.")
    fig.tight_layout()
    fig.savefig(OUT / "0_efficiency_vs_fwhm_file_level.png", dpi=180)
    plt.close(fig)
    pd.DataFrame(records).to_csv(OUT / "file_level_nonlinear_fit_summary.csv", index=False)
    print(f"Saved file-level scatter from {data.filename_base.nunique()} unique files.")
    print(pd.DataFrame(records)[["plane", "cluster_size", "n_files_with_width", "n_files_fit_entries_ge_1000",
                                 "sigmoid_r_squared", "linear_r_squared"]].to_string(index=False))


if __name__ == "__main__":
    main()
