#!/usr/bin/env python3
"""Relate MINGO00 adjacent-strip charge-sharing smiles to sidecar truth Y."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "CONTEXTUAL" / "CONFIG" / "config_paths.yaml").is_file()
    ),
    None,
)
if REPO_ROOT is None:
    raise RuntimeError(f"Could not locate repository root from {__file__}")
sys.path.insert(0, str(REPO_ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, Normalize
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml
from scipy.optimize import minimize_scalar
from scipy.stats import spearmanr

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import load_repo_paths
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_calibration import (
    TotChargeCalibration,
    default_tot_charge_calibration_path,
)


DEFAULT_BASENAME = "mi0007265000000"
PAIR_PATTERNS = (("1100", 1, 2), ("0110", 2, 3), ("0011", 3, 4))
SIDES = ("front", "back")


def _coincidence_tt(value: object) -> bool:
    if pd.isna(value):
        return False
    try:
        code = str(int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return False
    if not code or code == "0" or any(ch not in "1234" for ch in code) or len(set(code)) < 2:
        return False
    planes = set(code)
    return any(pair <= planes for pair in ({"1", "2"}, {"1", "3"}, {"2", "3"}, {"3", "4"}))


def _read_metadata_row(path: Path, basename: str, requested: set[str]) -> pd.Series:
    if not path.is_file():
        raise FileNotFoundError(path)
    table = pd.read_csv(path, usecols=lambda name: name in requested, low_memory=False)
    if "filename_base" not in table:
        raise ValueError(f"No filename_base field in {path}")
    matching = table.loc[table["filename_base"].astype(str).eq(basename)]
    if matching.empty:
        raise KeyError(f"No Task-2 calibration metadata row for {basename} in {path}")
    if "execution_timestamp" in matching.columns:
        matching = matching.sort_values("execution_timestamp", kind="stable")
    return matching.iloc[-1]


def load_smile_samples(basename: str):
    paths = load_repo_paths()
    station_root = paths.stations_root / "MINGO00"
    task2_root = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_2"
    cleaned_path = task2_root / "INPUT_FILES" / "COMPLETED_DIRECTORY" / f"cleaned_{basename}.parquet"
    metadata_path = task2_root / "METADATA" / "task_2_metadata_calibration.csv"
    sidecar_path = (
        paths.digital_twin_root / "SIMULATION_OUTPUTS" / "SIMULATED_DATA"
        / "FILES_SIDECARS" / f"sidecar_{basename}.parquet"
    )
    if not cleaned_path.is_file():
        raise FileNotFoundError(f"Task-2 prefilter input not found: {cleaned_path}")
    if not sidecar_path.is_file():
        raise FileNotFoundError(f"Matching simulation sidecar not found: {sidecar_path}")

    metadata_columns = {"filename_base", "execution_timestamp"}
    for plane in range(1, 5):
        for strip in range(1, 5):
            for side in SIDES:
                metadata_columns.add(f"P{plane}_s{strip}_Q_offset_applied_{side}")
                metadata_columns.add(f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}")
                metadata_columns.add(f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}")
    meta = _read_metadata_row(metadata_path, basename, metadata_columns)

    input_columns = ["event_id", "tt_task0_acq"]
    for plane in range(1, 5):
        for strip in range(1, 5):
            input_columns.extend((f"p{plane}_s{strip}_ef_q", f"p{plane}_s{strip}_eb_q"))
    schema = set(pq.ParquetFile(cleaned_path).schema.names)
    missing = [column for column in input_columns if column not in schema]
    if missing:
        raise ValueError(f"Missing columns in {cleaned_path.name}: {', '.join(missing)}")
    frame = pd.read_parquet(cleaned_path, columns=input_columns)
    frame = frame.loc[frame["tt_task0_acq"].map(_coincidence_tt)].copy()

    sidecar = pd.read_parquet(
        sidecar_path,
        columns=["event_id", "Y_gen", "Theta_gen", "Phi_gen"],
    )
    if sidecar["event_id"].duplicated().any():
        raise ValueError(f"Duplicate event_id rows in sidecar: {sidecar_path}")
    frame = frame.merge(sidecar, on="event_id", how="inner", validate="one_to_one")
    if frame.empty:
        raise RuntimeError("No coincidence events matched between cleaned input and sidecar on event_id")

    calibration = TotChargeCalibration.from_csv(default_tot_charge_calibration_path(paths.repo_root))
    q_fc: dict[tuple[int, int], np.ndarray] = {}
    above_x90: dict[tuple[int, int], np.ndarray] = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            fcol, bcol = f"p{plane}_s{strip}_ef_q", f"p{plane}_s{strip}_eb_q"
            front = pd.to_numeric(frame[fcol], errors="coerce").fillna(0).to_numpy(float)
            back = pd.to_numeric(frame[bcol], errors="coerce").fillna(0).to_numpy(float)
            raw_qsum = (front + back) / 2.0
            offsets = []
            widths = []
            for side in SIDES:
                offset = pd.to_numeric(
                    pd.Series([meta.get(f"P{plane}_s{strip}_Q_offset_applied_{side}")]),
                    errors="coerce",
                ).iloc[0]
                if np.isfinite(offset):
                    offsets.append(float(offset))
                width = pd.to_numeric(
                    pd.Series([meta.get(f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}")]),
                    errors="coerce",
                ).iloc[0]
                if not np.isfinite(width) or width <= 0:
                    width = pd.to_numeric(
                        pd.Series([meta.get(f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}")]),
                        errors="coerce",
                    ).iloc[0]
                if np.isfinite(width) and width > 0:
                    widths.append(float(width))
            if len(offsets) != 2 or not widths:
                raise ValueError(f"Missing applied charge offset or x90 width for P{plane}s{strip}")
            qsum_cal_ns = raw_qsum.copy()
            qsum_cal_ns[raw_qsum != 0] -= float(np.mean(offsets))
            threshold_ns = float(np.mean(widths) / 2.0)
            q_fc[(plane, strip)] = calibration.width_ns_to_charge_fc(qsum_cal_ns)
            above_x90[(plane, strip)] = np.isfinite(qsum_cal_ns) & (qsum_cal_ns > threshold_ns)

    samples = {}
    summary_rows = []
    original_y = pd.to_numeric(frame["Y_gen"], errors="coerce").to_numpy(float)
    theta = pd.to_numeric(frame["Theta_gen"], errors="coerce").to_numpy(float)
    phi = pd.to_numeric(frame["Phi_gen"], errors="coerce").to_numpy(float)
    task3_metadata_path = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_3" / "METADATA" / "task_3_metadata_specific.csv"
    task3_meta = _read_metadata_row(
        task3_metadata_path,
        basename,
        {"filename_base", "execution_timestamp", *(f"P{plane}_z" for plane in range(1, 5))},
    )
    z_gen_config = paths.digital_twin_root / "MASTER_STEPS" / "STEP_1" / "config_step_1_physics.yaml"
    with z_gen_config.open(encoding="utf-8") as stream:
        z_gen = float(yaml.safe_load(stream)["z_plane_mm"])
    parameter_path = paths.master_config_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_2" / "config_parameters_task_2.csv"
    geometry_parameters = pd.read_csv(parameter_path).set_index("parameter")
    # MINGO00 maps to station_1 in the shared Task-2 parameter table.
    narrow_width = float(geometry_parameters.loc["narrow_strip", "station_1"])
    wide_width = float(geometry_parameters.loc["wide_strip", "station_1"])
    widths_by_plane = {
        plane: np.asarray(
            [narrow_width, narrow_width, narrow_width, wide_width]
            if plane in (1, 3)
            else [wide_width, narrow_width, narrow_width, narrow_width],
            dtype=float,
        )
        for plane in range(1, 5)
    }
    centers_by_plane = {
        plane: np.cumsum(widths) - (np.sum(widths) + widths) / 2.0
        for plane, widths in widths_by_plane.items()
    }
    for plane in range(1, 5):
        strip_masks = [above_x90[(plane, strip)] for strip in range(1, 5)]
        observed_pattern = np.column_stack(strip_masks)
        plane_fc = np.column_stack([q_fc[(plane, strip)] for strip in range(1, 5)])
        samples[plane] = {}
        for pattern, first_strip, second_strip in PAIR_PATTERNS:
            expected = np.array([digit == "1" for digit in pattern], dtype=bool)
            exact_pattern = np.all(observed_pattern == expected[None, :], axis=1)
            i, j = first_strip - 1, second_strip - 1
            q1, q2 = plane_fc[:, i], plane_fc[:, j]
            pair_total = q1 + q2
            valid = exact_pattern & np.isfinite(pair_total) & (pair_total > 0) & np.isfinite(original_y)
            asym = np.full_like(pair_total, np.nan)
            np.divide(2.0 * (q1 - q2), pair_total, out=asym, where=valid)
            total_plane_fc = np.nansum(np.where(observed_pattern, plane_fc, 0.0), axis=1)
            samples[plane][pattern] = {
                "charge_fc": total_plane_fc[valid],
                "asymmetry": asym[valid],
                "Y_gen": original_y[valid],
                "Y_true_plane": original_y[valid]
                + (float(task3_meta[f"P{plane}_z"]) + z_gen)
                * np.tan(theta[valid])
                * np.sin(phi[valid]),
                "q1_fc": q1[valid],
                "q2_fc": q2[valid],
                "strip1_center_mm": np.full(np.count_nonzero(valid), centers_by_plane[plane][i]),
                "strip2_center_mm": np.full(np.count_nonzero(valid), centers_by_plane[plane][j]),
                "strip1_width_mm": np.full(np.count_nonzero(valid), widths_by_plane[plane][i]),
                "strip2_width_mm": np.full(np.count_nonzero(valid), widths_by_plane[plane][j]),
            }
            rho = float(spearmanr(asym[valid], original_y[valid]).statistic) if np.count_nonzero(valid) >= 3 else np.nan
            pearson = float(np.corrcoef(asym[valid], original_y[valid])[0, 1]) if np.count_nonzero(valid) >= 3 else np.nan
            summary_rows.append({
                "plane": plane,
                "strip_topology": pattern,
                "n_matched_events": int(np.count_nonzero(valid)),
                "mean_Y_gen": float(np.mean(original_y[valid])) if np.any(valid) else np.nan,
                "std_Y_gen": float(np.std(original_y[valid])) if np.any(valid) else np.nan,
                "pearson_r_asymmetry_vs_Y": pearson,
                "spearman_rho_asymmetry_vs_Y": rho,
            })
    return samples, pd.DataFrame(summary_rows), len(frame), cleaned_path, sidecar_path


def _residual_metrics(prediction: np.ndarray, truth: np.ndarray) -> dict[str, float]:
    residual = np.asarray(prediction, dtype=float) - np.asarray(truth, dtype=float)
    residual = residual[np.isfinite(residual)]
    return {
        "bias_mm": float(np.mean(residual)),
        "mae_mm": float(np.mean(np.abs(residual))),
        "rmse_mm": float(np.sqrt(np.mean(np.square(residual)))),
        "residual_std_mm": float(np.std(residual)),
    }


def _exponential_charge_position(
    charges: np.ndarray, centers: np.ndarray, beta: float
) -> np.ndarray:
    """Charge-weight strip centers using exp(beta * charge fraction)."""
    charges = np.asarray(charges, dtype=float)
    centers = np.asarray(centers, dtype=float)
    total = np.sum(charges, axis=1)
    fractions = np.divide(
        charges,
        total[:, None],
        out=np.zeros_like(charges),
        where=total[:, None] > 0,
    )
    # Fractions lie in [0, 1], so this bounded beta keeps exponentials stable.
    weights = np.exp(float(beta) * fractions)
    return np.sum(weights * centers, axis=1) / np.sum(weights, axis=1)


def compare_y_estimators(samples, basename: str, test_fraction: float = 0.30, seed: int = 20261110):
    """Compare fixed estimators with a held-out, one-parameter exponential rule."""

    predictions: dict[tuple[int, str], dict[str, np.ndarray]] = {}
    truth_by_panel: dict[tuple[int, str], np.ndarray] = {}
    beta_by_panel: dict[tuple[int, str], float] = {}
    rows = []
    rng = np.random.default_rng(seed)
    for plane in range(1, 5):
        for pattern, _, _ in PAIR_PATTERNS:
            sample = samples[plane][pattern]
            truth = np.asarray(sample["Y_true_plane"], dtype=float)
            q1 = np.asarray(sample["q1_fc"], dtype=float)
            q2 = np.asarray(sample["q2_fc"], dtype=float)
            qsum = q1 + q2
            asymmetry = np.asarray(sample["asymmetry"], dtype=float)
            centers = np.column_stack((sample["strip1_center_mm"], sample["strip2_center_mm"]))
            widths = np.column_stack((sample["strip1_width_mm"], sample["strip2_width_mm"]))
            charges = np.column_stack((q1, q2))

            valid = (
                np.isfinite(truth)
                & np.isfinite(qsum)
                & (qsum > 0)
                & np.isfinite(asymmetry)
                & np.all(np.isfinite(centers), axis=1)
            )
            truth, qsum, asymmetry = truth[valid], qsum[valid], asymmetry[valid]
            centers, widths, charges = centers[valid], widths[valid], charges[valid]
            n = len(truth)
            if n < 40:
                raise RuntimeError(f"Too few events for held-out comparison: P{plane} {pattern} N={n}")

            indices = np.arange(n)
            rng.shuffle(indices)
            n_test = max(1, int(round(n * test_fraction)))
            test_idx, train_idx = indices[:n_test], indices[n_test:]
            weighted = np.sum(charges * centers, axis=1) / qsum
            max_idx = np.argmax(charges, axis=1)
            max_center = centers[np.arange(n), max_idx]
            max_width = widths[np.arange(n), max_idx]
            # Task 3's classic one-strip randomization: uniform inside the
            # selected strip. A fixed seed makes the representative draw repeatable.
            sampled_uniform = rng.uniform(
                max_center - max_width / 2.0,
                max_center + max_width / 2.0,
            )

            # This is a one-parameter analytical weighting rule, not a learned
            # regression model. The exponent acts on each strip's share of the
            # pair charge; beta is fitted on training events only.
            beta_fit = minimize_scalar(
                lambda beta: float(np.mean(np.square(
                    _exponential_charge_position(
                        charges[train_idx], centers[train_idx], beta
                    ) - truth[train_idx]
                ))),
                bounds=(0.0, 20.0),
                method="bounded",
                options={"xatol": 1e-5},
            )
            if not beta_fit.success or not np.isfinite(beta_fit.fun):
                raise RuntimeError(f"Could not optimize exponential charge weight for P{plane} {pattern}")
            beta = float(beta_fit.x)
            preds_all = {
                "Linear charge weighting": weighted[test_idx],
                "Max strip center": max_center[test_idx],
                "Max strip + uniform sample": sampled_uniform[test_idx],
                "Smile exponential charge weighting": _exponential_charge_position(
                    charges[test_idx], centers[test_idx], beta
                ),
            }
            key = (plane, pattern)
            predictions[key] = preds_all
            truth_by_panel[key] = truth[test_idx]
            beta_by_panel[key] = beta
            for method, prediction in preds_all.items():
                metrics = _residual_metrics(prediction, truth[test_idx])
                rows.append({
                    "basename": basename,
                    "plane": plane,
                    "strip_topology": pattern,
                    "n_total": n,
                    "n_train": len(train_idx),
                    "n_test": len(test_idx),
                    "method": method,
                    "exponential_beta": beta if method == "Smile exponential charge weighting" else np.nan,
                    **metrics,
                })
            # Exact expected MSE for the stochastic uniform-in-strip method,
            # averaged over the test sample, without Monte Carlo draw noise.
            uniform_expected_rmse = float(np.sqrt(np.mean(
                np.square(max_center[test_idx] - truth[test_idx])
                + np.square(max_width[test_idx]) / 12.0
            )))
            rows.append({
                "basename": basename,
                "plane": plane,
                "strip_topology": pattern,
                "n_total": n,
                "n_train": len(train_idx),
                "n_test": len(test_idx),
                "method": "Max strip + uniform expected RMSE",
                "exponential_beta": np.nan,
                "bias_mm": float(np.mean(max_center[test_idx] - truth[test_idx])),
                "mae_mm": np.nan,
                "rmse_mm": uniform_expected_rmse,
                "residual_std_mm": np.nan,
            })
    return pd.DataFrame(rows), predictions, truth_by_panel, beta_by_panel


def plot_estimator_comparison(predictions, truth_by_panel, basename: str, beta_by_panel):
    methods = [
        "Linear charge weighting",
        "Max strip center",
        "Max strip + uniform sample",
        "Smile exponential charge weighting",
    ]
    colors = ["#386cb0", "#f0027f", "#7fc97f", "#b35806"]
    fig, axes = plt.subplots(4, 3, figsize=(17, 16), sharex=True, sharey=True)
    all_truth = np.concatenate(list(truth_by_panel.values()))
    extent = float(np.quantile(np.abs(all_truth), 0.995))
    limits = (-extent, extent)
    for row, plane in enumerate(range(1, 5)):
        for col, (pattern, _, _) in enumerate(PAIR_PATTERNS):
            axis = axes[row, col]
            key = (plane, pattern)
            truth = truth_by_panel[key]
            for method, color in zip(methods, colors):
                axis.scatter(
                    truth,
                    predictions[key][method],
                    s=7,
                    alpha=0.35,
                    color=color,
                    label=method,
                    rasterized=True,
                    linewidths=0,
                )
            axis.plot(limits, limits, color="black", linestyle="--", linewidth=0.8)
            axis.set_xlim(limits)
            axis.set_ylim(limits)
            beta = beta_by_panel[key]
            axis.set_title(f"Plane {plane} · {pattern} · test N={len(truth):,} · β={beta:.3g}")
            axis.grid(alpha=0.2)
            if row == 3:
                axis.set_xlabel("Sidecar truth Y at plane [mm]")
            if col == 0:
                axis.set_ylabel("Estimated Y [mm]")
    fig.suptitle(
        f"MINGO00 held-out Y estimation · {basename}\n"
        "Exponential weight β optimized on 70% of each panel; points show unseen 30%",
        fontsize=14,
    )
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.005), frameon=False)
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.09, top=0.92, hspace=0.25, wspace=0.15)
    return fig


def plot_rmse_summary(metrics: pd.DataFrame, basename: str):
    methods = [
        "Linear charge weighting",
        "Max strip center",
        "Max strip + uniform sample",
        "Max strip + uniform expected RMSE",
        "Smile exponential charge weighting",
    ]
    panel_labels = [f"P{plane}\n{pattern}" for plane in range(1, 5) for pattern, _, _ in PAIR_PATTERNS]
    matrix = np.full((len(methods), len(panel_labels)), np.nan)
    for col, (plane, pattern) in enumerate(
        (item for plane in range(1, 5) for item in ((plane, p[0]) for p in PAIR_PATTERNS))
    ):
        selected = metrics.loc[
            metrics["plane"].eq(plane) & metrics["strip_topology"].eq(pattern)
        ].set_index("method")
        for row, method in enumerate(methods):
            if method in selected.index:
                matrix[row, col] = float(selected.loc[method, "rmse_mm"])
    fig, axis = plt.subplots(figsize=(18, 5.4))
    image = axis.imshow(matrix, aspect="auto", cmap="viridis_r")
    axis.set_yticks(np.arange(len(methods)), methods)
    axis.set_xticks(np.arange(len(panel_labels)), panel_labels)
    axis.set_title(f"Held-out Y error by method · {basename} · RMSE [mm]")
    for row in range(matrix.shape[0]):
        for col in range(matrix.shape[1]):
            if np.isfinite(matrix[row, col]):
                axis.text(col, row, f"{matrix[row, col]:.1f}", ha="center", va="center", fontsize=8,
                          color="white" if matrix[row, col] > np.nanmedian(matrix) else "black")
    fig.colorbar(image, ax=axis, label="RMSE [mm]")
    fig.tight_layout()
    return fig


def _panel_limits(samples, field: str, quantiles=(0.005, 0.995)):
    values = [
        sample[field]
        for plane in samples.values()
        for sample in plane.values()
        if len(sample[field])
    ]
    if not values:
        raise RuntimeError("No selected exact adjacent-pair topologies above the x90 threshold")
    values = np.concatenate(values)
    return tuple(float(value) for value in np.quantile(values, quantiles))


def plot_smiles_colored_by_y(samples, basename: str):
    ylo, yhi = _panel_limits(samples, "Y_gen", (0.01, 0.99))
    norm = Normalize(vmin=ylo, vmax=yhi, clip=True)
    cmap = "coolwarm"
    fig, axes = plt.subplots(4, 3, figsize=(17, 16), sharex=True, sharey=True)
    for plane in range(1, 5):
        for column, (pattern, first, second) in enumerate(PAIR_PATTERNS):
            axis = axes[plane - 1, column]
            sample = samples[plane][pattern]
            artist = axis.scatter(
                sample["charge_fc"], sample["asymmetry"], c=sample["Y_gen"],
                s=11, alpha=0.65, cmap=cmap, norm=norm, linewidths=0,
                rasterized=True,
            )
            axis.set_xscale("log")
            axis.axhline(0, color="black", linestyle="--", linewidth=0.7, alpha=0.5)
            axis.set_title(f"Plane {plane} · {pattern} (strips {first}–{second}) · N={len(sample['Y_gen']):,}")
            axis.grid(alpha=0.18, which="both")
            if plane == 4:
                axis.set_xlabel("Total charge in x90-selected plane [fC]")
            if column == 0:
                axis.set_ylabel(r"Smile asymmetry $2(Q_1-Q_2)/(Q_1+Q_2)$")
    fig.suptitle(
        f"MINGO00 simulation · exact two-strip topology, color = sidecar original Y\n{basename} · x90 crosstalk threshold per strip",
        fontsize=14,
    )
    fig.subplots_adjust(left=0.08, right=0.88, bottom=0.06, top=0.93, hspace=0.27, wspace=0.14)
    cax = fig.add_axes([0.91, 0.16, 0.018, 0.68])
    fig.colorbar(artist, cax=cax, label=f"Original sidecar Y_gen [mm] (color limits: {ylo:.1f} to {yhi:.1f}; points retained)")
    return fig


def plot_y_vs_asymmetry(samples, basename: str):
    ylo, yhi = _panel_limits(samples, "Y_gen", (0.005, 0.995))
    charge_values = np.concatenate([
        sample["charge_fc"] for plane in samples.values() for sample in plane.values()
        if len(sample["charge_fc"])
    ])
    charge_lo = max(float(np.quantile(charge_values, 0.01)), np.finfo(float).tiny)
    charge_hi = max(float(np.quantile(charge_values, 0.99)), charge_lo * 1.01)
    charge_norm = LogNorm(vmin=charge_lo, vmax=charge_hi, clip=True)
    fig, axes = plt.subplots(4, 3, figsize=(17, 16), sharex=True, sharey=True)
    for plane in range(1, 5):
        for column, (pattern, first, second) in enumerate(PAIR_PATTERNS):
            axis = axes[plane - 1, column]
            sample = samples[plane][pattern]
            asym, truth_y = sample["asymmetry"], sample["Y_gen"]
            artist = axis.scatter(
                asym, truth_y, c=sample["charge_fc"], s=11, alpha=0.55,
                cmap="viridis", norm=charge_norm, linewidths=0, rasterized=True,
            )
            if len(truth_y) >= 3:
                rho = float(spearmanr(asym, truth_y).statistic)
                axis.text(0.03, 0.97, f"Spearman ρ={rho:.3f}", transform=axis.transAxes,
                          ha="left", va="top", fontsize=8,
                          bbox={"facecolor": "white", "alpha": 0.72, "edgecolor": "none"})
            axis.axvline(0, color="black", linestyle="--", linewidth=0.7, alpha=0.5)
            axis.set_title(f"Plane {plane} · {pattern} · N={len(truth_y):,}")
            axis.set_ylim(ylo, yhi)
            axis.grid(alpha=0.18)
            if plane == 4:
                axis.set_xlabel(r"Smile asymmetry $2(Q_1-Q_2)/(Q_1+Q_2)$")
            if column == 0:
                axis.set_ylabel("Original sidecar Y_gen [mm]")
    fig.suptitle(
        f"MINGO00 simulation · sidecar truth Y versus smile asymmetry\n{basename} · "
        "points are exact x90-selected two-strip topologies",
        fontsize=14,
    )
    fig.subplots_adjust(left=0.08, right=0.88, bottom=0.06, top=0.93, hspace=0.27, wspace=0.14)
    cax = fig.add_axes([0.91, 0.16, 0.018, 0.68])
    fig.colorbar(artist, cax=cax, label="Total x90-selected plane charge [fC]")
    return fig


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basename", default=DEFAULT_BASENAME, help="MINGO00 acquisition basename")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "PLOTS")
    args = parser.parse_args()
    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    samples, summary, n_events, cleaned_path, sidecar_path = load_smile_samples(args.basename)
    first = output_dir / f"{args.basename}_smiles_colored_by_truth_y_4x3.png"
    second = output_dir / f"{args.basename}_truth_y_vs_smile_asymmetry_4x3.png"
    fig = plot_smiles_colored_by_y(samples, args.basename)
    fig.savefig(first, dpi=190, bbox_inches="tight")
    plt.close(fig)
    fig = plot_y_vs_asymmetry(samples, args.basename)
    fig.savefig(second, dpi=190, bbox_inches="tight")
    plt.close(fig)
    summary_path = output_dir / f"{args.basename}_truth_y_smile_summary.csv"
    summary.to_csv(summary_path, index=False)
    estimator_metrics, estimator_predictions, estimator_truth, estimator_betas = compare_y_estimators(
        samples, args.basename
    )
    estimator_csv = output_dir / f"{args.basename}_y_estimator_errors.csv"
    estimator_metrics.to_csv(estimator_csv, index=False)
    estimator_scatter = output_dir / f"{args.basename}_y_estimator_truth_vs_estimate_4x3.png"
    fig = plot_estimator_comparison(
        estimator_predictions, estimator_truth, args.basename, estimator_betas
    )
    fig.savefig(estimator_scatter, dpi=190, bbox_inches="tight")
    plt.close(fig)
    estimator_rmse = output_dir / f"{args.basename}_y_estimator_rmse.png"
    fig = plot_rmse_summary(estimator_metrics, args.basename)
    fig.savefig(estimator_rmse, dpi=190, bbox_inches="tight")
    plt.close(fig)
    pdf = output_dir / f"{args.basename}_smiles_vs_truth_y.pdf"
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(pdf, metadata={"Title": "MINGO00 smile asymmetry versus generated Y"}) as report:
        for image_path in (first, second, estimator_scatter, estimator_rmse):
            image = plt.imread(image_path)
            page, axis = plt.subplots(figsize=(11.7, 8.3))
            axis.imshow(image)
            axis.axis("off")
            page.tight_layout(pad=0)
            report.savefig(page, dpi=150, bbox_inches="tight")
            plt.close(page)
    print(f"Task-2 cleaned input: {cleaned_path}")
    print(f"Matched sidecar:      {sidecar_path}")
    print(f"Coincidence rows with sidecar truth: {n_events:,}")
    print(summary.to_string(index=False))
    print("Held-out Y-estimator errors (exponential beta fit on the fixed 70% training split):")
    print(
        estimator_metrics.pivot_table(
            index=["plane", "strip_topology"], columns="method", values="rmse_mm"
        ).round(2).to_string()
    )
    print(
        f"PNG: {first}\nPNG: {second}\nPNG: {estimator_scatter}\nPNG: {estimator_rmse}"
        f"\nCSV: {summary_path}\nCSV: {estimator_csv}\nPDF: {pdf}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
