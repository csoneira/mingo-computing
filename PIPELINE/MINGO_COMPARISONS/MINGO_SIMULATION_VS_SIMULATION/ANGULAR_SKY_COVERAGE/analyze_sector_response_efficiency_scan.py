#!/usr/bin/env python3
"""Build angular-sector response matrices and compare coverage across efficiencies."""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize, PowerNorm, TwoSlopeNorm

from analyze_angular_sky_coverage import (
    HERE, PARAMS, ROOT, load_and_join,
)
from task5_cluster_gate import load_file_crosstalk_thresholds, task5_cluster_1_or_2_mask


DEFAULT_BASENAME = "mi0007265000000"
THETA_EDGES = np.array([0.0, 15.0, 30.0, 45.0, 60.0, 90.0])
PHI_EDGES = np.linspace(-180.0, 180.0, 17)  # 16 azimuth sectors, 22.5 degrees each
N_SECTORS = (len(THETA_EDGES) - 1) * (len(PHI_EDGES) - 1)
SECTOR_EDGES = np.arange(N_SECTORS + 1)
CORRECTION_REGIONS = [
    {"region_id": 1, "name": "θ 0–30°, all φ", "theta_min_deg": 0.0, "theta_max_deg": 30.0,
     "phi_min_deg": -180.0, "phi_max_deg": 180.0, "phi_bins": 1},
    *[{"region_id": 2 + i, "name": f"θ 30–60°, φ {lo:g}–{lo + 90:g}°",
       "theta_min_deg": 30.0, "theta_max_deg": 60.0, "phi_min_deg": lo,
       "phi_max_deg": lo + 90.0, "phi_bins": 4} for i, lo in enumerate(np.arange(-180.0, 180.0, 90.0))],
    *[{"region_id": 6 + i, "name": f"θ 60–90°, φ {lo:g}–{lo + 45:g}°",
       "theta_min_deg": 60.0, "theta_max_deg": 90.0, "phi_min_deg": lo,
       "phi_max_deg": lo + 45.0, "phi_bins": 8} for i, lo in enumerate(np.arange(-180.0, 180.0, 45.0))],
]
N_CORRECTION_REGIONS = len(CORRECTION_REGIONS)


def efficiencies(value: object) -> tuple[float, ...]:
    return tuple(float(x) for x in ast.literal_eval(str(value)))


def sector_ids(theta: pd.Series, phi: pd.Series) -> np.ndarray:
    theta_values = pd.to_numeric(theta, errors="coerce").to_numpy(float)
    phi_values = ((pd.to_numeric(phi, errors="coerce").to_numpy(float) + 180) % 360) - 180
    theta_index = np.searchsorted(THETA_EDGES, theta_values, side="right") - 1
    phi_index = np.searchsorted(PHI_EDGES, phi_values, side="right") - 1
    valid = np.isfinite(theta_values) & np.isfinite(phi_values)
    valid &= (theta_values >= THETA_EDGES[0]) & (theta_values <= THETA_EDGES[-1])
    theta_index = np.clip(theta_index, 0, len(THETA_EDGES) - 2)
    phi_index = np.clip(phi_index, 0, len(PHI_EDGES) - 2)
    result = theta_index * (len(PHI_EDGES) - 1) + phi_index
    return np.where(valid, result, -1).astype(int)


def correction_region_ids(theta: pd.Series, phi: pd.Series) -> np.ndarray:
    """Map directions to 13 broad regions: 1 + 4 + 8 across three theta bands."""
    theta_values = pd.to_numeric(theta, errors="coerce").to_numpy(float)
    phi_values = ((pd.to_numeric(phi, errors="coerce").to_numpy(float) + 180) % 360) - 180
    valid = np.isfinite(theta_values) & np.isfinite(phi_values)
    valid &= (theta_values >= 0.0) & (theta_values <= 90.0)
    regions = np.full(len(theta_values), -1, dtype=int)
    low = valid & (theta_values < 30.0)
    middle = valid & (theta_values >= 30.0) & (theta_values < 60.0)
    high = valid & (theta_values >= 60.0)
    regions[low] = 0
    regions[middle] = 1 + np.minimum(((phi_values[middle] + 180.0) / 90.0).astype(int), 3)
    regions[high] = 5 + np.minimum(((phi_values[high] + 180.0) / 45.0).astype(int), 7)
    return regions


def read_candidates(reference_basename: str) -> tuple[pd.DataFrame, pd.Series]:
    params = pd.read_csv(PARAMS)
    params["basename"] = params["file_name"].astype(str).str.removesuffix(".dat")
    ref_rows = params.loc[params["basename"].eq(reference_basename)]
    if len(ref_rows) != 1:
        raise ValueError(f"Expected one parameter row for {reference_basename}, found {len(ref_rows)}")
    ref = ref_rows.iloc[0]
    geometry_columns = [f"z_plane_{i}" for i in range(1, 5)]
    same = np.ones(len(params), dtype=bool)
    for col in geometry_columns:
        same &= np.isclose(pd.to_numeric(params[col], errors="coerce"), float(ref[col]), rtol=0, atol=1e-9)
    same &= np.isclose(pd.to_numeric(params["cos_n"], errors="coerce"), float(ref["cos_n"]), rtol=0, atol=1e-9)
    same &= params["trigger_combinations"].astype(str).eq(str(ref["trigger_combinations"]))
    candidates = params.loc[same].copy()
    fit_dir = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00/STAGE_1/EVENT_DATA/STEP_1/TASK_5/INPUT_FILES/COMPLETED_DIRECTORY"
    side_dir = PARAMS.parent / "FILES_SIDECARS"
    candidates = candidates.loc[
        candidates["basename"].map(lambda b: (fit_dir / f"fitted_{b}.parquet").is_file())
        & candidates["basename"].map(lambda b: (side_dir / f"sidecar_{b}.parquet").is_file())
    ].copy()
    candidates["eff_vector"] = candidates["efficiencies"].map(efficiencies)
    candidates["mean_eff"] = candidates["eff_vector"].map(np.mean)
    robust_path = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00/STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA/task_4_metadata_robust_efficiency.csv"
    robust_table = pd.read_csv(robust_path)
    key = "filename_base" if "filename_base" in robust_table else "file_name"
    robust_table["basename"] = robust_table[key].astype(str).str.removesuffix(".dat")
    robust_table = robust_table.drop_duplicates("basename", keep="last").set_index("basename")
    robust_vectors = []
    for basename in candidates["basename"]:
        if basename not in robust_table.index:
            robust_vectors.append((np.nan,) * 4)
            continue
        row = robust_table.loc[basename]
        values = []
        for plane in range(1, 5):
            measured = pd.to_numeric(pd.Series([row.get(f"P{plane}_eff_robust_xyphi")]), errors="coerce").iloc[0]
            fallback = pd.to_numeric(pd.Series([row.get(f"P{plane}_eff_robust")]), errors="coerce").iloc[0]
            values.append(float(measured if np.isfinite(measured) else fallback))
        robust_vectors.append(tuple(values))
    candidates["robust_eff_vector"] = robust_vectors
    candidates["robust_mean_eff"] = candidates["robust_eff_vector"].map(
        lambda values: float(np.mean(values)) if np.isfinite(values).all() else np.nan
    )
    candidates["min_eff"] = candidates["eff_vector"].map(min)
    candidates = candidates.sort_values(["mean_eff", "basename"]).reset_index(drop=True)
    if len(candidates) < 2:
        raise ValueError("Need at least two completed sidecar/fitted samples with matching geometry and cos_n")
    return candidates, ref


def sector_response(df: pd.DataFrame, trigger: str) -> np.ndarray:
    subset = df.loc[df["tt_observed"].eq(trigger)]
    truth = sector_ids(subset["theta_truth_deg"], subset["phi_truth_deg"])
    fitted = sector_ids(subset["theta_fit_deg"], subset["phi_fit_deg"])
    valid = (truth >= 0) & (fitted >= 0)
    counts, _, _ = np.histogram2d(truth[valid], fitted[valid], bins=(SECTOR_EDGES, SECTOR_EDGES))
    sums = counts.sum(axis=1, keepdims=True)
    return np.divide(counts, sums, out=np.full_like(counts, np.nan), where=sums > 0)


def read_data_efficiency(station: str, basename: str) -> np.ndarray:
    """Read the measured four-plane robust efficiency used to choose a scan point."""
    path = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS" / station / (
        "STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA/task_4_metadata_robust_efficiency.csv"
    )
    table = pd.read_csv(path)
    key = "filename_base" if "filename_base" in table else "file_name"
    names = table[key].astype(str).str.removesuffix(".dat")
    rows = table.loc[names.eq(basename)]
    if len(rows) != 1:
        raise ValueError(f"Expected one robust-efficiency row for {station}/{basename}, found {len(rows)}")
    row = rows.iloc[0]
    values = []
    for plane in range(1, 5):
        robust = pd.to_numeric(pd.Series([row.get(f"P{plane}_eff_robust_xyphi")]), errors="coerce").iloc[0]
        fallback = pd.to_numeric(pd.Series([row.get(f"P{plane}_eff_robust")]), errors="coerce").iloc[0]
        values.append(float(robust if np.isfinite(robust) else fallback))
    result = np.asarray(values, dtype=float)
    if not np.isfinite(result).all():
        raise ValueError(f"Nonfinite robust efficiency vector for {station}/{basename}: {result}")
    return result


def configured_data_geometry(station: str) -> np.ndarray:
    """Read the station's plane positions from the unified data/simulation profile."""
    task_root = ROOT / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON"
    configs = [task_root / "comparison_config.json", task_root / "comparison_config_mingo02.json"]
    for config_path in configs:
        config = json.loads(config_path.read_text())
        profiles = config.get("station_profiles", {})
        if station in profiles:
            return np.asarray(profiles[station]["geometry_mm"], dtype=float)
        if str(config.get("data_station", "")).upper() == station:
            return np.asarray(config["geometry_mm"], dtype=float)
    raise KeyError(f"No task-by-task geometry configured for {station}")


def angular_region_corrections(
    frames: list[tuple[pd.Series, pd.DataFrame]], data_efficiency: np.ndarray,
    data_station: str, data_basename: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Estimate truth-share / fitted-share factors by angular cell and trigger.

    Factors correct only the angular composition of the selected output sample.
    The sidecar files omit generated events that failed to produce any output.
    """
    records: list[dict] = []
    distance_by_basename: dict[str, float] = {}
    for metadata, df in frames:
        efficiency_vector = np.asarray(metadata["eff_vector"], dtype=float)
        robust_efficiency = np.asarray(metadata["robust_eff_vector"], dtype=float)
        if np.isfinite(robust_efficiency).all():
            distance_by_basename[str(metadata["basename"])] = float(np.linalg.norm(robust_efficiency - data_efficiency))
        trigger_values = sorted(df["tt_observed"].dropna().astype(str).unique(), key=lambda x: (len(x), x))
        scopes = ["ALL", *trigger_values]
        for scope in scopes:
            subset = df if scope == "ALL" else df.loc[df["tt_observed"].astype(str).eq(scope)]
            truth = correction_region_ids(subset["theta_truth_deg"], subset["phi_truth_deg"])
            fitted = correction_region_ids(subset["theta_fit_deg"], subset["phi_fit_deg"])
            valid = (truth >= 0) & (fitted >= 0)
            truth_counts = np.bincount(truth[valid], minlength=N_CORRECTION_REGIONS).astype(int)
            fitted_counts = np.bincount(fitted[valid], minlength=N_CORRECTION_REGIONS).astype(int)
            total = int(valid.sum())
            # Jeffreys smoothing keeps empty cells finite; retain raw counts and
            # a support flag so low-statistics factors are never mistaken for data.
            truth_share = (truth_counts + 0.5) / (total + 0.5 * N_CORRECTION_REGIONS)
            fitted_share = (fitted_counts + 0.5) / (total + 0.5 * N_CORRECTION_REGIONS)
            factor = truth_share / fitted_share
            for region_index, region in enumerate(CORRECTION_REGIONS):
                records.append({
                    "scope": scope,
                    "basename": str(metadata["basename"]),
                    "param_set_id": int(metadata["param_set_id"]),
                    "mean_efficiency": float(metadata["mean_eff"]),
                    "mean_configured_efficiency": float(metadata["mean_eff"]),
                    "efficiencies": str(tuple(float(x) for x in efficiency_vector)),
                    "simulation_robust_efficiencies": str(tuple(float(x) for x in robust_efficiency)),
                    "data_station": data_station,
                    "data_basename": data_basename,
                    "data_efficiencies": str(tuple(float(x) for x in data_efficiency)),
                    "efficiency_distance_to_data": distance_by_basename[str(metadata["basename"])],
                    **region,
                    "paired_events": total,
                    "truth_events": int(truth_counts[region_index]),
                    "fitted_events": int(fitted_counts[region_index]),
                    "truth_share": float(truth_share[region_index]),
                    "fitted_share": float(fitted_share[region_index]),
                    "truth_over_fitted_correction_factor": float(factor[region_index]),
                    "supported_20_each": bool(min(truth_counts[region_index], fitted_counts[region_index]) >= 20),
                })
    all_factors = pd.DataFrame(records)
    selected_basename = min(distance_by_basename, key=distance_by_basename.get)
    recommended_all = all_factors.loc[
        all_factors["scope"].eq("ALL") & all_factors["basename"].eq(selected_basename)
    ].copy()
    recommended_by_trigger = all_factors.loc[
        ~all_factors["scope"].eq("ALL") & all_factors["basename"].eq(selected_basename)
    ].copy()
    for selected in (recommended_all, recommended_by_trigger):
        selected["recommendation"] = "nearest available simulation efficiency vector to measured data"
    selected_metadata = next(meta for meta, _ in frames if str(meta["basename"]) == selected_basename)
    return all_factors, recommended_all, recommended_by_trigger, pd.Series({
        "data_station": data_station,
        "data_basename": data_basename,
        "data_efficiencies": str(tuple(float(x) for x in data_efficiency)),
        "data_mean_efficiency": float(np.mean(data_efficiency)),
        "recommended_simulation": selected_basename,
        "recommended_simulation_efficiencies": str(tuple(float(x) for x in selected_metadata["eff_vector"])),
        "recommended_simulation_mean_efficiency": float(selected_metadata["mean_eff"]),
        "recommended_simulation_robust_efficiencies": str(tuple(float(x) for x in selected_metadata["robust_eff_vector"])),
        "recommended_simulation_robust_mean_efficiency": float(selected_metadata["robust_mean_eff"]),
        "efficiency_vector_euclidean_distance": distance_by_basename[selected_basename],
        "simulations_in_efficiency_scan": len(distance_by_basename),
    })


def plot_correction_factor_efficiency_matrix(factors: pd.DataFrame, out: Path, basename: str) -> None:
    data = factors.loc[factors["scope"].eq("ALL")].copy()
    simulations = (data[["basename", "mean_efficiency"]].drop_duplicates()
                   .sort_values(["mean_efficiency", "basename"]))
    matrix = np.column_stack([
        data.loc[data["basename"].eq(row.basename)].sort_values("region_id")[
            "truth_over_fitted_correction_factor"].to_numpy(float)
        for row in simulations.itertuples(index=False)
    ])
    log_matrix = np.log2(matrix)
    finite = log_matrix[np.isfinite(log_matrix)]
    limit = max(0.5, float(np.quantile(np.abs(finite), 0.98))) if finite.size else 0.5
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
    fig, ax = plt.subplots(figsize=(max(12, 0.9 * len(simulations)), 7.5), constrained_layout=True)
    image = ax.imshow(log_matrix, origin="lower", aspect="auto", cmap="coolwarm", norm=norm,
                      interpolation="nearest")
    ax.set_xticks(np.arange(len(simulations)),
                  [f"{row.mean_efficiency:.3f}\n{row.basename}" for row in simulations.itertuples(index=False)],
                  rotation=45, ha="right", fontsize=7)
    ylabels = [f"R{region['region_id']:02d} · {region['name']}" for region in CORRECTION_REGIONS]
    ax.set_yticks(np.arange(N_CORRECTION_REGIONS), ylabels, fontsize=7)
    ax.set_xlabel("Simulation mean configured plane efficiency (sample basename shown below)")
    ax.set_ylabel("Correction region")
    ax.set_title(f"{basename} · 13-region truth/fitted correction factor vs efficiency\n"
                 "Multiply fitted angular-bin counts by the factor, then renormalize; color is log₂(factor)")
    fig.colorbar(image, ax=ax, label="log₂(truth share / fitted share)")
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_recommended_correction_matrix(factors: pd.DataFrame, target: pd.Series, out: Path) -> None:
    ordered = factors.sort_values("region_id")
    values = ordered["truth_over_fitted_correction_factor"].to_numpy(float)
    log_values = np.log2(values)
    finite = log_values[np.isfinite(log_values)]
    limit = max(0.5, float(np.quantile(np.abs(finite), 0.98))) if finite.size else 0.5
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
    fig, axes = plt.subplots(3, 1, figsize=(15, 6), sharex=True, constrained_layout=True)
    band_ids = [(0.0, 30.0), (30.0, 60.0), (60.0, 90.0)]
    cmap = plt.get_cmap("coolwarm")
    for ax, (theta_low, theta_high) in zip(axes, band_ids):
        band = ordered.loc[ordered["theta_min_deg"].eq(theta_low)].sort_values("phi_min_deg")
        for row in band.itertuples(index=False):
            value = float(row.truth_over_fitted_correction_factor)
            log_value = float(np.log2(value))
            color = cmap(norm(log_value))
            ax.axvspan(row.phi_min_deg, row.phi_max_deg, facecolor=color,
                       edgecolor="white", linewidth=2)
            ax.text((row.phi_min_deg + row.phi_max_deg) / 2, 0.5,
                    f"R{int(row.region_id):02d}\n×{value:.2f}",
                    ha="center", va="center", fontsize=10,
                    color="white" if abs(log_value) > limit * 0.58 else "black")
        ax.set_ylim(0, 1)
        ax.set_yticks([])
        ax.set_ylabel(f"θ {theta_low:g}–{theta_high:g}°", rotation=0, ha="right", va="center")
        ax.spines[["left", "right", "top"]].set_visible(False)
    axes[-1].set_xticks(np.arange(-180.0, 181.0, 45.0))
    axes[-1].set_xlabel("φ (deg)")
    fig.suptitle(f"Recommended 13-region angular correction for {target['data_station']} {target['data_basename']}\n"
                 f"Simulation: {target['recommended_simulation']} · configured mean ε={target['recommended_simulation_mean_efficiency']:.3f}, "
                 f"robust mean ε={target['recommended_simulation_robust_mean_efficiency']:.3f}; "
                 f"data robust mean ε={target['data_mean_efficiency']:.3f}")
    from matplotlib.cm import ScalarMappable
    image = ScalarMappable(norm=norm, cmap=cmap)
    fig.colorbar(image, ax=axes, label="log₂(correction factor); labels show factor")
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_recommended_trigger_corrections(
    factors: pd.DataFrame, target: pd.Series, out: Path,
) -> None:
    trigger_order = sorted(factors["scope"].unique(), key=lambda value: (len(value), value))
    rows = [factors.loc[factors["scope"].eq(trigger)].sort_values("region_id") for trigger in trigger_order]
    matrix = np.vstack([row["truth_over_fitted_correction_factor"].to_numpy(float) for row in rows])
    supported = np.vstack([row["supported_20_each"].to_numpy(bool) for row in rows])
    log_matrix = np.log2(matrix)
    finite = log_matrix[np.isfinite(log_matrix) & supported]
    limit = max(0.5, float(np.quantile(np.abs(finite), 0.98))) if finite.size else 0.5
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
    fig, ax = plt.subplots(figsize=(17, 7), constrained_layout=True)
    masked = np.ma.array(log_matrix, mask=~supported)
    cmap = plt.get_cmap("coolwarm").copy()
    cmap.set_bad("white")
    image = ax.imshow(masked, origin="lower", aspect="auto", cmap=cmap, norm=norm)
    ax.set_xticks(np.arange(N_CORRECTION_REGIONS),
                  [f"R{region['region_id']:02d}" for region in CORRECTION_REGIONS])
    ax.set_yticks(np.arange(len(trigger_order)), [f"TT{trigger}" for trigger in trigger_order])
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            if supported[row, column]:
                ax.text(column, row, f"{matrix[row, column]:.2f}", ha="center", va="center",
                        fontsize=7,
                        color="white" if abs(log_matrix[row, column]) > limit * 0.58 else "black")
            else:
                ax.text(column, row, "—", ha="center", va="center", fontsize=7, color="#666666")
    ax.set_xlabel("13 angular correction regions")
    ax.set_ylabel("Observed trigger type")
    ax.set_title(f"Recommended 13-region corrections by trigger · {target['data_station']} {target['data_basename']}\n"
                 f"Nearest simulation: {target['recommended_simulation']} · factors shown in cells; — means <20 events in truth or fit")
    fig.colorbar(image, ax=ax, label="log₂(correction factor)")
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_trigger_correction_efficiency_matrices(
    factors: pd.DataFrame, out: Path, basename: str,
) -> None:
    trigger_order = sorted(factors["scope"].unique(), key=lambda value: (len(value), value))
    simulations = (factors[["basename", "mean_efficiency"]].drop_duplicates()
                   .sort_values(["mean_efficiency", "basename"]))
    matrices: dict[str, np.ndarray] = {}
    support_matrices: dict[str, np.ndarray] = {}
    for trigger in trigger_order:
        trigger_data = factors.loc[factors["scope"].eq(trigger)]
        matrices[trigger] = np.column_stack([
            trigger_data.loc[trigger_data["basename"].eq(row.basename)].sort_values("region_id")[
                "truth_over_fitted_correction_factor"].to_numpy(float)
            for row in simulations.itertuples(index=False)
        ])
        support_matrices[trigger] = np.column_stack([
            trigger_data.loc[trigger_data["basename"].eq(row.basename)].sort_values("region_id")[
                "supported_20_each"].to_numpy(bool)
            for row in simulations.itertuples(index=False)
        ])
    log_values = np.concatenate([
        np.log2(matrices[trigger])[support_matrices[trigger]] for trigger in trigger_order
    ])
    finite = log_values[np.isfinite(log_values)]
    limit = max(0.5, float(np.quantile(np.abs(finite), 0.98))) if finite.size else 0.5
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
    ncols = 3
    nrows = int(np.ceil(len(trigger_order) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(19, 4.5 * nrows), squeeze=False,
                             constrained_layout=True)
    image = None
    cmap = plt.get_cmap("coolwarm").copy()
    cmap.set_bad("white")
    for ax, trigger in zip(axes.flat, trigger_order):
        log_matrix = np.log2(matrices[trigger])
        image = ax.imshow(np.ma.array(log_matrix, mask=~support_matrices[trigger]),
                          origin="lower", aspect="auto", cmap=cmap, norm=norm,
                          interpolation="nearest")
        ax.set_title(f"TT{trigger}")
        ax.set_yticks(np.arange(N_CORRECTION_REGIONS),
                      [f"R{region['region_id']:02d}" for region in CORRECTION_REGIONS], fontsize=6)
        ax.set_xticks(np.arange(len(simulations)),
                      [f"{row.mean_efficiency:.2f}" for row in simulations.itertuples(index=False)],
                      rotation=45, ha="right", fontsize=6)
        ax.set_xlabel("Mean configured efficiency")
        ax.set_ylabel("Correction region")
    for ax in axes.flat[len(trigger_order):]:
        ax.set_visible(False)
    if image is not None:
        fig.colorbar(image, ax=axes.ravel().tolist(), label="log₂(truth share / fitted share)", shrink=0.9)
    fig.suptitle(f"13-region angular correction factors by trigger and efficiency · {basename}\n"
                 "White cells have fewer than 20 truth or fitted events")
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_angular_response(df: pd.DataFrame, basename: str, out: Path) -> None:
    triggers = sorted(df["tt_observed"].unique(), key=lambda x: (len(x), x))
    ncols = 3
    nrows = int(np.ceil(len(triggers) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(15, 4.7 * nrows), squeeze=False,
                             constrained_layout=True)
    image = None
    for ax, trigger in zip(axes.flat, triggers):
        matrix = sector_response(df, trigger)
        masked = np.ma.masked_invalid(matrix)
        image = ax.imshow(masked, origin="lower", aspect="auto", interpolation="nearest",
                          cmap="viridis", norm=PowerNorm(gamma=0.4, vmin=0, vmax=1))
        ax.plot([-0.5, N_SECTORS - 0.5], [-0.5, N_SECTORS - 0.5], color="white", lw=0.55, alpha=0.6)
        ax.set_title(f"Observed trigger {trigger} · n={int(df['tt_observed'].eq(trigger).sum()):,}")
        ax.set_xlabel("Reconstructed angular sector")
        ax.set_ylabel("Generated angular sector")
        ticks = np.arange(0, N_SECTORS, len(PHI_EDGES) - 1)
        ax.set_xticks(ticks)
        ax.set_yticks(ticks)
        ax.grid(which="major", color="white", alpha=0.25, linewidth=0.4)
    for ax in axes.flat[len(triggers):]:
        ax.set_visible(False)
    if image is not None:
        fig.colorbar(image, ax=axes.ravel().tolist(), label="P(reconstructed sector | generated sector, trigger)", shrink=0.86)
    fig.suptitle(
        f"{basename} · generated-to-reconstructed angular-sector response\n"
        f"{len(THETA_EDGES)-1} θ bands × {len(PHI_EDGES)-1} φ sectors = {N_SECTORS} sectors; rows normalized",
        fontsize=13,
    )
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_trigger_migration(df: pd.DataFrame, basename: str, out: Path) -> pd.DataFrame:
    true = sorted(df["tt_ideal"].unique(), key=lambda x: (len(x), x))
    observed = sorted(df["tt_observed"].unique(), key=lambda x: (len(x), x))
    counts = pd.crosstab(df["tt_ideal"], df["tt_observed"]).reindex(index=true, columns=observed, fill_value=0)
    row_norm = counts.div(counts.sum(axis=1).replace(0, np.nan), axis=0)
    fig, ax = plt.subplots(figsize=(10, 8), constrained_layout=True)
    image = ax.imshow(row_norm.to_numpy(), origin="lower", aspect="auto", cmap="magma", vmin=0, vmax=1)
    ax.set_xticks(np.arange(len(observed)), observed, rotation=45, ha="right")
    ax.set_yticks(np.arange(len(true)), true)
    ax.set_xlabel("Observed trigger pattern with efficiency")
    ax.set_ylabel("Ideal geometric crossing pattern (eff=1)")
    ax.set_title(f"{basename} · ideal-to-observed trigger migration · row-normalized")
    for i in range(len(true)):
        for j in range(len(observed)):
            count = int(counts.iloc[i, j])
            if count:
                ax.text(j, i, f"{row_norm.iloc[i, j]:.2f}\n{count:,}", ha="center", va="center",
                        color="white" if row_norm.iloc[i, j] < 0.6 else "black", fontsize=7)
    fig.colorbar(image, ax=ax, label="Fraction within ideal crossing pattern")
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return counts.rename_axis("ideal_pattern").reset_index().melt(
        id_vars="ideal_pattern", var_name="observed_pattern", value_name="events"
    )


def plot_efficiency_sector_ratios(
    frames: list[tuple[pd.Series, pd.DataFrame]], reference_basename: str, out: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows = []
    counts_by_base: dict[str, np.ndarray] = {}
    meta_by_base: dict[str, pd.Series] = {}
    for metadata, df in frames:
        sectors = sector_ids(df["theta_truth_deg"], df["phi_truth_deg"])
        counts = np.bincount(sectors[sectors >= 0], minlength=N_SECTORS).astype(float)
        counts_by_base[str(metadata["basename"])] = counts
        meta_by_base[str(metadata["basename"])] = metadata
    ref_counts = counts_by_base[reference_basename]
    ref_total = ref_counts.sum()
    prior = 0.5
    ref_share = (ref_counts + prior) / (ref_total + prior * N_SECTORS)
    for basename, counts in counts_by_base.items():
        metadata = meta_by_base[basename]
        total = counts.sum()
        share = (counts + prior) / (total + prior * N_SECTORS)
        ratio = share / ref_share
        for sector in range(N_SECTORS):
            tbin, pbin = divmod(sector, len(PHI_EDGES) - 1)
            rows.append({
                "basename": basename,
                "param_set_id": int(metadata["param_set_id"]),
                "efficiencies": str(metadata["eff_vector"]),
                "mean_efficiency": float(metadata["mean_eff"]),
                "reference_basename": reference_basename,
                "sector": sector,
                "theta_min_deg": THETA_EDGES[tbin], "theta_max_deg": THETA_EDGES[tbin + 1],
                "phi_min_deg": PHI_EDGES[pbin], "phi_max_deg": PHI_EDGES[pbin + 1],
                "events": int(counts[sector]), "reference_events": int(ref_counts[sector]),
                "share_ratio_to_reference": float(ratio[sector]),
                "log2_share_ratio": float(np.log2(ratio[sector])),
            })
    long = pd.DataFrame(rows)
    enough_reference = long["reference_events"] >= 20
    finite = long.loc[enough_reference, "log2_share_ratio"].replace([np.inf, -np.inf], np.nan).dropna()
    limit = max(0.4, min(1.5, float(np.quantile(np.abs(finite), 0.97)) if not finite.empty else 0.4))
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
    candidates = sorted(meta_by_base.values(), key=lambda m: float(m["mean_eff"]))
    ncols = 4
    nrows = int(np.ceil(len(candidates) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(15, 3.2 * nrows), squeeze=False,
                             constrained_layout=True)
    image = None
    for ax, metadata in zip(axes.flat, candidates):
        basename = str(metadata["basename"])
        current = long.loc[long["basename"].eq(basename)].sort_values("sector")
        matrix = current["log2_share_ratio"].to_numpy().reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1)
        mask = current["reference_events"].to_numpy().reshape(matrix.shape) < 20
        shown = np.ma.array(matrix, mask=mask)
        image = ax.imshow(shown, origin="lower", aspect="auto", cmap="coolwarm", norm=norm)
        effs = ",".join(f"{x:.2f}" for x in metadata["eff_vector"])
        ax.set_title(f"{basename} · mean ε={float(metadata['mean_eff']):.3f}\nε₁…ε₄=({effs})", fontsize=8)
        ax.set_xticks(np.arange(len(PHI_EDGES) - 1), [f"{x:.0f}" for x in PHI_EDGES[:-1]], fontsize=7)
        ax.set_yticks(np.arange(len(THETA_EDGES) - 1), [f"{x:.0f}" for x in THETA_EDGES[:-1]], fontsize=7)
        ax.set_xlabel("φ sector start (deg)")
        ax.set_ylabel("θ band start (deg)")
    for ax in axes.flat[len(candidates):]:
        ax.set_visible(False)
    if image is not None:
        fig.colorbar(image, ax=axes.ravel().tolist(), label="log₂(relative sector share vs highest-efficiency sample)", shrink=0.82)
    fig.suptitle(
        f"Angular occupancy change with efficiency · same geometry and cosⁿ\n"
        f"Reference: {reference_basename}; normalized sector shares (blue lower, red higher)", fontsize=13,
    )
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Collapse over theta to see whether efficiency shifts coverage toward particular azimuths.
    phi_rows = []
    for metadata in candidates:
        basename = str(metadata["basename"])
        counts = counts_by_base[basename].reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1).sum(axis=0)
        total = counts.sum()
        share = (counts + prior) / (total + prior * (len(PHI_EDGES) - 1))
        ref_phi_counts = ref_counts.reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1).sum(axis=0)
        ref_phi_share = (ref_phi_counts + prior) / (ref_total + prior * (len(PHI_EDGES) - 1))
        for idx, (low, high) in enumerate(zip(PHI_EDGES[:-1], PHI_EDGES[1:])):
            phi_rows.append({
                "basename": basename, "mean_efficiency": float(metadata["mean_eff"]),
                "phi_min_deg": low, "phi_max_deg": high,
                "sector_share_ratio": float(share[idx] / ref_phi_share[idx]),
                "log2_sector_share_ratio": float(np.log2(share[idx] / ref_phi_share[idx])),
            })
    phi_df = pd.DataFrame(phi_rows)
    summary_rows = []
    ref_high_fraction = ref_counts.reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1)[-1].sum() / ref_total
    ref_high_count = int(ref_counts.reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1)[-1].sum())
    ref_phi_counts = ref_counts.reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1).sum(axis=0)
    for metadata in candidates:
        basename = str(metadata["basename"])
        counts = counts_by_base[basename].reshape(len(THETA_EDGES) - 1, len(PHI_EDGES) - 1)
        high_fraction = counts[-1].sum() / counts.sum()
        phi_subset = phi_df.loc[phi_df["basename"].eq(basename), "sector_share_ratio"].to_numpy()
        high_count = int(counts[-1].sum())
        high_ratio = float(high_fraction / ref_high_fraction)
        if basename == reference_basename:
            high_low, high_high = 1.0, 1.0
        else:
            log_se = np.sqrt(max(0.0, 1 / high_count - 1 / counts.sum() + 1 / ref_high_count - 1 / ref_total))
            high_low, high_high = np.exp(np.log(high_ratio) + np.array([-1, 1]) * 1.96 * log_se)
        phi_counts = counts.sum(axis=0)
        expected_phi_rms = float(np.sqrt(np.mean(1 / phi_counts + 1 / ref_phi_counts)) * 100)
        summary_rows.append({
            "basename": basename,
            "param_set_id": int(metadata["param_set_id"]),
            "efficiencies": str(metadata["eff_vector"]),
            "mean_efficiency": float(metadata["mean_eff"]),
            "events": int(counts.sum()),
            "high_theta_60_90_share": float(high_fraction),
            "high_theta_share_ratio_to_reference": high_ratio,
            "high_theta_ratio_ci95_low": float(high_low),
            "high_theta_ratio_ci95_high": float(high_high),
            "azimuthal_sector_ratio_rms_percent": float(np.sqrt(np.mean(np.square(phi_subset - 1))) * 100),
            "azimuthal_ratio_sampling_rms_percent_approx": expected_phi_rms,
            "azimuthal_sector_ratio_max_deviation_percent": float(np.max(np.abs(phi_subset - 1)) * 100),
            "reference_basename": reference_basename,
        })
    summary = pd.DataFrame(summary_rows).sort_values("mean_efficiency")
    fig, ax = plt.subplots(figsize=(10, 5.5), constrained_layout=True)
    norm_eff = Normalize(min(float(m["mean_eff"]) for m in candidates), max(float(m["mean_eff"]) for m in candidates))
    for metadata in candidates:
        basename = str(metadata["basename"])
        subset = phi_df.loc[phi_df["basename"].eq(basename)]
        ax.plot((subset["phi_min_deg"] + subset["phi_max_deg"]) / 2, subset["sector_share_ratio"],
                marker="o", markersize=3, linewidth=1.1, color=plt.cm.viridis(norm_eff(float(metadata["mean_eff"]))),
                alpha=0.9)
    ax.axhline(1, color="black", linestyle="--", linewidth=0.9)
    ax.set_xlabel("Generated azimuth φ sector (deg; integrated over θ)")
    ax.set_ylabel("Normalized sector share / high-efficiency reference")
    ax.set_title("Efficiency-dependent azimuthal occupancy")
    ax.grid(alpha=0.2)
    fig.colorbar(ScalarMappable(norm=norm_eff, cmap="viridis"), ax=ax, label="Mean four-plane efficiency")
    fig.savefig(out.with_name(out.stem + "_azimuthal_ratios.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
    plot_summary = summary.loc[summary["basename"].ne(reference_basename)]
    yerr = np.vstack([
        plot_summary["high_theta_share_ratio_to_reference"] - plot_summary["high_theta_ratio_ci95_low"],
        plot_summary["high_theta_ratio_ci95_high"] - plot_summary["high_theta_share_ratio_to_reference"],
    ])
    ax.errorbar(plot_summary["mean_efficiency"], plot_summary["high_theta_share_ratio_to_reference"],
                yerr=yerr, fmt="o-", capsize=3, color="#6a1b9a", label="Simulation sample (95% counting CI)")
    ax.axhline(1, color="black", linestyle="--", linewidth=1, label="Highest-efficiency reference")
    ax.set_xlabel("Mean configured plane efficiency")
    ax.set_ylabel("Share of θ=60–90° events / reference share")
    ax.set_title("High-angle occupancy change with efficiency")
    ax.grid(alpha=0.2)
    ax.legend(frameon=False)
    fig.savefig(out.with_name(out.stem + "_high_theta_efficiency_trend.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)
    return long, phi_df, summary


def spatial_diagnostics(df: pd.DataFrame, basename: str, out_dir: Path) -> pd.DataFrame:
    """Map fit errors against the reconstructed intercept at normalized z=0."""
    x_edges = np.linspace(-300.0, 300.0, 25)
    y_edges = np.linspace(-300.0, 300.0, 25)
    keep = df[[
        "x_truth_z0", "y_truth_z0", "angular_separation_deg", "position_error_mm",
        "tt_observed",
    ]].replace([np.inf, -np.inf], np.nan).dropna().copy()
    keep["x_bin"] = np.searchsorted(x_edges, keep["x_truth_z0"], side="right") - 1
    keep["y_bin"] = np.searchsorted(y_edges, keep["y_truth_z0"], side="right") - 1
    keep = keep.loc[keep["x_bin"].between(0, len(x_edges) - 2) & keep["y_bin"].between(0, len(y_edges) - 2)]
    grouped = keep.groupby(["y_bin", "x_bin"], sort=True)
    records = []
    shape = (len(y_edges) - 1, len(x_edges) - 1)
    count_grid = np.zeros(shape)
    median_angle = np.full(shape, np.nan)
    p90_angle = np.full(shape, np.nan)
    median_position = np.full(shape, np.nan)
    for (yi, xi), group in grouped:
        n = len(group)
        count_grid[yi, xi] = n
        med = float(group["angular_separation_deg"].median())
        p90 = float(group["angular_separation_deg"].quantile(0.90))
        pos_med = float(group["position_error_mm"].median())
        median_angle[yi, xi], p90_angle[yi, xi], median_position[yi, xi] = med, p90, pos_med
        records.append({
            "x_min_mm": x_edges[xi], "x_max_mm": x_edges[xi + 1],
            "y_min_mm": y_edges[yi], "y_max_mm": y_edges[yi + 1],
            "events": n, "median_angular_error_deg": med,
            "p90_angular_error_deg": p90, "median_position_error_mm": pos_med,
        })
    fig, axes = plt.subplots(2, 2, figsize=(13, 10), constrained_layout=True)
    panels = [
        (count_grid, "Events per position cell", "magma", False),
        (np.ma.masked_where(count_grid < 30, median_angle), "Median angular separation (deg)", "viridis", False),
        (np.ma.masked_where(count_grid < 30, p90_angle), "90th percentile angular separation (deg)", "viridis", False),
        (np.ma.masked_where(count_grid < 30, median_position), "Median position error at z=0 (mm)", "viridis", False),
    ]
    for ax, (matrix, title, cmap, _) in zip(axes.flat, panels):
        image = ax.pcolormesh(x_edges, y_edges, matrix, cmap=cmap, shading="auto")
        ax.set_xlabel("True fitted-reference-plane x (mm)")
        ax.set_ylabel("True fitted-reference-plane y (mm)")
        ax.set_title(title)
        ax.set_aspect("equal")
        fig.colorbar(image, ax=ax, shrink=0.82)
    fig.suptitle(
        f"{basename} · fit quality vs position at normalized z=0 (plane 1)\n"
        "Position truth is projected from STEP_FINAL sidecar; error maps require ≥30 events/cell",
        fontsize=12,
    )
    fig.savefig(out_dir / f"{basename}_fit_error_vs_position_z0.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    triggers = sorted(keep["tt_observed"].unique(), key=lambda x: (len(x), x))
    ncols = 3
    nrows = int(np.ceil(len(triggers) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(13, 3.8 * nrows), squeeze=False,
                             constrained_layout=True)
    image = None
    trigger_summary = []
    for ax, trigger in zip(axes.flat, triggers):
        subset = keep.loc[keep["tt_observed"].eq(trigger)].copy()
        n = len(subset)
        subset["x_bin"] = np.searchsorted(x_edges, subset["x_truth_z0"], side="right") - 1
        subset["y_bin"] = np.searchsorted(y_edges, subset["y_truth_z0"], side="right") - 1
        subset = subset.loc[subset["x_bin"].between(0, len(x_edges) - 2) & subset["y_bin"].between(0, len(y_edges) - 2)]
        values = np.full(shape, np.nan)
        for (yi, xi), group in subset.groupby(["y_bin", "x_bin"]):
            if len(group) >= 20:
                values[int(yi), int(xi)] = group["angular_separation_deg"].quantile(0.90)
        image = ax.pcolormesh(x_edges, y_edges, np.ma.masked_invalid(values), cmap="viridis", shading="auto")
        ax.set_title(f"trigger {trigger} · n={n:,}")
        ax.set_xlabel("x at z=0 (mm)")
        ax.set_ylabel("y at z=0 (mm)")
        ax.set_aspect("equal")
        trigger_summary.append({
            "trigger": trigger, "events": n,
            "median_angular_separation_deg": float(subset["angular_separation_deg"].median()),
            "p90_angular_separation_deg": float(subset["angular_separation_deg"].quantile(0.90)),
            "median_position_error_mm": float(subset["position_error_mm"].median()),
            "p90_position_error_mm": float(subset["position_error_mm"].quantile(0.90)),
        })
    for ax in axes.flat[len(triggers):]:
        ax.set_visible(False)
    if image is not None:
        fig.colorbar(image, ax=axes.ravel().tolist(), label="90th percentile angular separation (deg)", shrink=0.84)
    fig.suptitle(f"{basename} · spatially localized high angular errors by trigger\nCells shown with ≥20 events", fontsize=12)
    fig.savefig(out_dir / f"{basename}_fit_error_position_by_trigger.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    pd.DataFrame(records).to_csv(out_dir / f"{basename}_fit_error_position_z0_cells.csv", index=False, float_format="%.6g")
    pd.DataFrame(trigger_summary).to_csv(out_dir / f"{basename}_fit_error_position_by_trigger.csv", index=False, float_format="%.6g")
    return pd.DataFrame(trigger_summary)


def plot_position_efficiency_trend(frames: list[tuple[pd.Series, pd.DataFrame]], out_dir: Path, basename: str) -> pd.DataFrame:
    rows = []
    for metadata, df in frames:
        valid = df[["angular_separation_deg", "position_error_mm", "position_error_x_mm", "position_error_y_mm"]].replace([np.inf, -np.inf], np.nan).dropna()
        rows.append({
            "basename": str(metadata["basename"]), "param_set_id": int(metadata["param_set_id"]),
            "mean_efficiency": float(metadata["mean_eff"]), "efficiencies": str(metadata["eff_vector"]),
            "events": len(valid),
            "median_angular_separation_deg": float(valid["angular_separation_deg"].median()),
            "p90_angular_separation_deg": float(valid["angular_separation_deg"].quantile(0.90)),
            "median_position_error_mm": float(valid["position_error_mm"].median()),
            "p90_position_error_mm": float(valid["position_error_mm"].quantile(0.90)),
            "position_error_rmse_mm": float(np.sqrt(np.mean(valid["position_error_x_mm"] ** 2 + valid["position_error_y_mm"] ** 2))),
        })
    summary = pd.DataFrame(rows).sort_values("mean_efficiency")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    axes[0].plot(summary["mean_efficiency"], summary["p90_angular_separation_deg"], "o-", color="#d95f02")
    axes[0].set_xlabel("Mean configured plane efficiency")
    axes[0].set_ylabel("90th percentile angular separation (deg)")
    axes[0].set_title("Angular-fit tail error")
    axes[1].plot(summary["mean_efficiency"], summary["position_error_rmse_mm"], "o-", color="#1b9e77", label="position RMSE")
    axes[1].plot(summary["mean_efficiency"], summary["p90_position_error_mm"], "s--", color="#7570b3", label="position error p90")
    axes[1].set_xlabel("Mean configured plane efficiency")
    axes[1].set_ylabel("Position error at z=0 (mm)")
    axes[1].set_title("Fitted position error")
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.grid(alpha=0.2)
    fig.suptitle("Fit quality across matching-geometry efficiency samples")
    fig.savefig(out_dir / f"{basename}_fit_quality_vs_efficiency.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    summary.to_csv(out_dir / f"{basename}_fit_quality_vs_efficiency.csv", index=False, float_format="%.7g")
    return summary


def plot_opposite_sector_asymmetry(
    frames: list[tuple[pd.Series, pd.DataFrame]], out_dir: Path, basename: str,
) -> pd.DataFrame:
    """Compare coarse opposite-azimuth populations using two φ conventions."""
    theta_edges = np.array([0.0, 30.0, 60.0, 90.0])
    phi_edges = np.linspace(-180.0, 180.0, 9)  # Original bin origin, retained for comparison.
    orientation_methods = ("existing_phi_edges", "compass_centered_phi0_north")
    records = []
    crosstalk = load_file_crosstalk_thresholds(
        "MINGO00", [str(metadata["basename"]) for metadata, _ in frames]
    )
    for metadata, df in frames:
        basename = str(metadata["basename"])
        threshold_values, _ = crosstalk[basename]
        selected = df.loc[task5_cluster_1_or_2_mask(df, threshold_values)]
        theta = pd.to_numeric(selected["theta_truth_deg"], errors="coerce").to_numpy(float)
        phi = pd.to_numeric(selected["phi_truth_deg"], errors="coerce").to_numpy(float)
        trigger_values = selected["tt_observed"].fillna("none").astype(str).to_numpy()
        valid_angles = np.isfinite(theta) & np.isfinite(phi) & (theta >= 0) & (theta <= 90)
        for trigger_type in sorted(set(trigger_values) - {"", "none"}, key=lambda x: (len(x), x)):
            valid = valid_angles & (trigger_values == trigger_type)
            for method in orientation_methods:
                if method == "existing_phi_edges":
                    phi_values = ((phi + 180.0) % 360.0) - 180.0
                    edges = phi_edges
                    labels = [f"{edges[i]:.0f}–{edges[i+1]:.0f}°" for i in range(8)]
                else:
                    # φ=0 is North. Shift boundaries by half a bin so the eight
                    # sectors are centered on N, NE, E, SE, S, SW, W, and NW.
                    phi_values = (phi + 22.5) % 360.0
                    edges = np.linspace(0.0, 360.0, 9)
                    labels = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
                counts, _, _ = np.histogram2d(theta[valid], phi_values[valid], bins=(theta_edges, edges))
                for ti in range(len(theta_edges) - 1):
                    for pi in range(4):
                        opposite_pi = pi + 4
                        a1, a2 = int(counts[ti, pi]), int(counts[ti, opposite_pi])
                        denominator = a1 + a2
                        asymmetry = 2.0 * (a1 - a2) / denominator if denominator else np.nan
                        if denominator:
                            # Jeffreys-binomial posterior variance avoids a false
                            # zero-width interval when one sector has zero counts.
                            alpha, beta = a1 + 0.5, a2 + 0.5
                            asymmetry_se = 4.0 * np.sqrt(alpha * beta / ((denominator + 1) ** 2 * (denominator + 2)))
                        else:
                            asymmetry_se = np.nan
                        records.append({
                            "trigger_type": trigger_type,
                            "azimuth_method": method,
                            "azimuth_pair": f"{labels[pi]} vs {labels[opposite_pi]}",
                            "basename": basename,
                            "param_set_id": int(metadata["param_set_id"]),
                            "mean_efficiency": float(metadata["mean_eff"]),
                            "efficiencies": str(metadata["eff_vector"]),
                            "theta_min_deg": theta_edges[ti], "theta_max_deg": theta_edges[ti + 1],
                            "phi_cell_1_min_deg": edges[pi], "phi_cell_1_max_deg": edges[pi + 1],
                            "phi_cell_2_min_deg": edges[opposite_pi], "phi_cell_2_max_deg": edges[opposite_pi + 1],
                            "a1_events": a1, "a2_events": a2, "paired_events": denominator,
                            "asymmetry": asymmetry, "asymmetry_counting_se": asymmetry_se,
                        })
    data = pd.DataFrame(records).sort_values("mean_efficiency")
    trigger_totals = data.loc[data["azimuth_method"].eq(orientation_methods[0])].groupby("trigger_type")["paired_events"].sum()
    plot_dir = out_dir / "BY_TRIGGER"
    plot_dir.mkdir(parents=True, exist_ok=True)
    for trigger_type, n_events in trigger_totals.items():
        if n_events < 1000:
            continue
        fig, axes = plt.subplots(2, 3, figsize=(16, 9), sharey=True, constrained_layout=True)
        colors = plt.cm.tab10(np.arange(4))
        trigger_data = data.loc[data["trigger_type"].eq(trigger_type)]
        for row, method in enumerate(orientation_methods):
            row_data = trigger_data.loc[trigger_data["azimuth_method"].eq(method)]
            for col, (ax, (theta_low, theta_high)) in enumerate(zip(axes[row], zip(theta_edges[:-1], theta_edges[1:]))):
                band = row_data.loc[row_data["theta_min_deg"].eq(theta_low)]
                for pi, color in zip(range(4), colors):
                    pair = band.loc[band["phi_cell_1_min_deg"].eq((phi_edges[pi] if row == 0 else pi * 45.0))]
                    ax.errorbar(pair["mean_efficiency"], pair["asymmetry"],
                                yerr=1.96 * pair["asymmetry_counting_se"], marker="o", ms=3.5,
                                capsize=1.5, linewidth=0.9, color=color,
                                label=pair["azimuth_pair"].iloc[0] if not pair.empty else None)
                ax.axhline(0, color="black", linestyle="--", linewidth=0.9)
                ax.set_title(f"θ={theta_low:.0f}–{theta_high:.0f}°")
                ax.set_xlabel("Mean four-plane efficiency")
                ax.set_ylim(-2.1, 2.1)
                ax.grid(alpha=0.2)
                if col == 0:
                    ax.set_ylabel("2(a₁−a₂)/(a₁+a₂)")
            axes[row, -1].legend(frameon=False, fontsize=7, loc="best")
        axes[0, 0].text(-0.28, 0.5, "Existing φ binning", transform=axes[0, 0].transAxes,
                        rotation=90, va="center", ha="center", fontsize=10)
        axes[1, 0].text(-0.28, 0.5, "Compass-centered (φ=0 North)", transform=axes[1, 0].transAxes,
                        rotation=90, va="center", ha="center", fontsize=10)
        fig.suptitle(f"Trigger {trigger_type} · opposite-sector asymmetry vs plane efficiency · n={int(n_events):,}\n"
                     "Task-5 gate: ≤2 adjacent above-crosstalk strips per plane · 8 broad sectors; opposite cells are paired")
        fig.savefig(plot_dir / f"{basename}_tt_{trigger_type}_opposite_sector_asymmetry_vs_efficiency.png",
                    dpi=180, bbox_inches="tight")
        plt.close(fig)
    data.to_csv(out_dir / f"{basename}_opposite_sector_asymmetry.csv", index=False, float_format="%.7g")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-basename", default=DEFAULT_BASENAME,
                        help="Choose a file; the scan uses complete samples with matching geometry, cos_n, and triggers")
    parser.add_argument("--output-dir", type=Path, default=HERE / "PLOTS")
    parser.add_argument("--data-station", default="MINGO04", help="Real station whose measured efficiencies select the correction")
    parser.add_argument("--data-basename", default="mi0426284104559", help="Real-data Task-4 efficiency row to match")
    parser.add_argument("--correction-only", action="store_true",
                        help="Generate efficiency-dependent and real-data-matched regional factors without rebuilding other plots")
    args = parser.parse_args()
    candidates, ref = read_candidates(args.reference_basename)
    target_efficiency = read_data_efficiency(args.data_station, args.data_basename)
    station_geometry = configured_data_geometry(args.data_station)
    simulation_geometry = np.asarray([ref[f"z_plane_{plane}"] for plane in range(1, 5)], dtype=float)
    if not np.allclose(station_geometry - station_geometry[0],
                       simulation_geometry - simulation_geometry[0], rtol=0, atol=1e-6):
        raise ValueError(
            f"The efficiency scan geometry {simulation_geometry.tolist()} does not match "
            f"{args.data_station} geometry {station_geometry.tolist()}; choose a matching scan."
        )
    frames: list[tuple[pd.Series, pd.DataFrame]] = []
    for _, metadata in candidates.iterrows():
        print(f"Loading {metadata['basename']} · mean ε={metadata['mean_eff']:.3f}")
        frame, _ = load_and_join(str(metadata["basename"]))
        frames.append((metadata, frame))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    reference_frame = next(df for meta, df in frames if str(meta["basename"]) == args.reference_basename)
    base = args.reference_basename
    correction_factors, recommended_factors, recommended_trigger_factors, target_summary = angular_region_corrections(
        frames, target_efficiency, args.data_station, args.data_basename,
    )
    correction_factors.to_csv(
        args.output_dir / f"{base}_angular_region_correction_factors_by_efficiency.csv",
        index=False, float_format="%.7g",
    )
    target_csv = args.output_dir / (
        f"{base}_angular_region_correction_factors_for_{args.data_station}_{args.data_basename}.csv"
    )
    recommended_factors.to_csv(target_csv, index=False, float_format="%.7g")
    trigger_csv = args.output_dir / (
        f"{base}_angular_region_correction_factors_by_trigger_for_{args.data_station}_{args.data_basename}.csv"
    )
    recommended_trigger_factors.to_csv(trigger_csv, index=False, float_format="%.7g")
    target_summary.to_frame().T.to_csv(
        args.output_dir / f"{base}_angular_region_correction_recommendation_{args.data_station}_{args.data_basename}.csv",
        index=False, float_format="%.7g",
    )
    plot_correction_factor_efficiency_matrix(
        correction_factors, args.output_dir / f"{base}_angular_correction_factors_vs_efficiency.png", base,
    )
    plot_recommended_correction_matrix(
        recommended_factors, target_summary,
        args.output_dir / f"{base}_angular_correction_factors_for_{args.data_station}_{args.data_basename}.png",
    )
    plot_recommended_trigger_corrections(
        recommended_trigger_factors, target_summary,
        args.output_dir / f"{base}_angular_correction_factors_by_trigger_for_{args.data_station}_{args.data_basename}.png",
    )
    plot_trigger_correction_efficiency_matrices(
        correction_factors.loc[~correction_factors["scope"].eq("ALL")],
        args.output_dir / f"{base}_angular_correction_factors_by_trigger_vs_efficiency.png", base,
    )
    print("Regional correction is truth angular share / fitted angular share for the same θ–φ cell.")
    print("Apply to the observed real-data histogram by cell, then renormalize the corrected distribution.")
    print("This is a diagonal shape correction among events present in the fitted output, not an absolute trigger-efficiency correction or a full migration-matrix unfolding.")
    print(target_summary.to_string())
    if args.correction_only:
        print(f"Wrote efficiency scan and real-data correction factors under {args.output_dir}")
        return
    plot_angular_response(reference_frame, base, args.output_dir / f"{base}_sector_response_matrix.png")
    migration = plot_trigger_migration(reference_frame, base, args.output_dir / f"{base}_trigger_migration_matrix.png")
    ratios, phi_ratios, efficiency_summary = plot_efficiency_sector_ratios(
        frames,
        str(candidates.iloc[-1]["basename"]),
        args.output_dir / f"{base}_efficiency_sector_ratio_maps.png",
    )
    ratios.to_csv(args.output_dir / f"{base}_efficiency_sector_ratios.csv", index=False, float_format="%.7g")
    phi_ratios.to_csv(args.output_dir / f"{base}_azimuthal_efficiency_ratios.csv", index=False, float_format="%.7g")
    efficiency_summary.to_csv(args.output_dir / f"{base}_efficiency_asymmetry_summary.csv", index=False, float_format="%.7g")
    migration.to_csv(args.output_dir / f"{base}_trigger_migration_matrix.csv", index=False)
    spatial_summary = spatial_diagnostics(reference_frame, base, args.output_dir)
    fit_efficiency_summary = plot_position_efficiency_trend(frames, args.output_dir, base)
    opposite_asymmetry = plot_opposite_sector_asymmetry(frames, args.output_dir, base)
    print(f"Matching efficiency samples: {len(candidates)}")
    print(f"Highest-efficiency reference: {candidates.iloc[-1]['basename']} · ε={candidates.iloc[-1]['eff_vector']}")
    print(efficiency_summary[["basename", "mean_efficiency", "high_theta_share_ratio_to_reference", "high_theta_ratio_ci95_low", "high_theta_ratio_ci95_high", "azimuthal_sector_ratio_rms_percent", "azimuthal_ratio_sampling_rms_percent_approx"]].to_string(index=False))
    print("Position-error summary by efficiency:")
    print(fit_efficiency_summary[["basename", "mean_efficiency", "p90_angular_separation_deg", "position_error_rmse_mm", "p90_position_error_mm"]].to_string(index=False))
    print(f"Spatial trigger groups plotted: {len(spatial_summary)}; opposite-cell asymmetry rows: {len(opposite_asymmetry)}")
    print(f"Wrote sector response, trigger migration, sector-ratio and azimuthal-ratio outputs under {args.output_dir}")


if __name__ == "__main__":
    main()
