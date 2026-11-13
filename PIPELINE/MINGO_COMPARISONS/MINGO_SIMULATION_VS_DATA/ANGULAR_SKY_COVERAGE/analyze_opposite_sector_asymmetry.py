#!/usr/bin/env python3
"""Compare opposite-sector angular asymmetry in fitted MINGO01 data and simulation."""

from __future__ import annotations

import ast
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
SIM_ANALYSIS = ROOT / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE"
sys.path.insert(0, str(SIM_ANALYSIS))
import analyze_angular_sky_coverage as angular  # noqa: E402
from task5_cluster_gate import load_file_crosstalk_thresholds, task5_cluster_1_or_2_mask  # noqa: E402

THETA_EDGES = np.array([0.0, 30.0, 60.0, 90.0])
METHODS = ("existing_phi_edges", "compass_centered_phi0_north")
PAIR_NAMES = {
    METHODS[0]: ["−180° vs 0°", "−135° vs 45°", "−90° vs 90°", "−45° vs 135°"],
    METHODS[1]: ["N vs S", "NE vs SW", "E vs W", "SE vs NW"],
}
DATA_ROOT = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1"
DATA_FITS = DATA_ROOT / "TASK_5/INPUT_FILES/COMPLETED_DIRECTORY"
EFFICIENCY_META = DATA_ROOT / "TASK_4/METADATA/task_4_metadata_robust_efficiency.csv"
PARAMS = angular.PARAMS
MAX_REAL_FILES = 100
GEOMETRY_Z_MM = (0.0, 90.0, 190.0, 420.0)
ANGULAR_THETA_EDGES = np.arange(0.0, 91.0, 10.0)
ANGULAR_PHI_EDGES = np.linspace(-180.0, 180.0, 17)
SHAPE_THETA_EDGES = np.arange(0.0, 92.0, 2.0)
SHAPE_PHI_EDGES = np.arange(-180.0, 185.0, 5.0)


def asymmetry_records(
    theta_deg: np.ndarray, phi_deg: np.ndarray, source: str, basename: str,
    mean_efficiency: float, efficiency_detail: str, trigger_types: np.ndarray,
) -> list[dict]:
    valid_angles = np.isfinite(theta_deg) & np.isfinite(phi_deg) & (theta_deg >= 0) & (theta_deg <= 90)
    output = []
    trigger_types = np.asarray(trigger_types, dtype=str)
    for trigger_type in sorted(set(trigger_types) - {"", "none"}, key=lambda x: (len(x), x)):
        valid = valid_angles & (trigger_types == trigger_type)
        for method in METHODS:
            if method == METHODS[0]:
                phi_bin = ((phi_deg + 180.0) % 360.0) - 180.0
                phi_edges = np.linspace(-180.0, 180.0, 9)
            else:
                # Eight bins centered on compass headings when φ=0 is North.
                phi_bin = (phi_deg + 22.5) % 360.0
                phi_edges = np.linspace(0.0, 360.0, 9)
            counts, _, _ = np.histogram2d(theta_deg[valid], phi_bin[valid],
                                          bins=(THETA_EDGES, phi_edges))
            for ti in range(3):
                for pi in range(4):
                    n1, n2 = int(counts[ti, pi]), int(counts[ti, pi + 4])
                    n = n1 + n2
                    asym = 2.0 * (n1 - n2) / n if n else np.nan
                    if n:
                        alpha, beta = n1 + 0.5, n2 + 0.5
                        se = 4.0 * np.sqrt(alpha * beta / ((n + 1) ** 2 * (n + 2)))
                    else:
                        se = np.nan
                    output.append({
                        "source": source, "basename": basename, "trigger_type": trigger_type,
                        "azimuth_method": method, "azimuth_pair": PAIR_NAMES[method][pi],
                        "theta_min_deg": THETA_EDGES[ti], "theta_max_deg": THETA_EDGES[ti + 1],
                        "mean_efficiency": mean_efficiency, "plane_efficiencies": efficiency_detail,
                        "sector_1_events": n1, "sector_2_events": n2, "paired_events": n,
                        "asymmetry": asym, "asymmetry_counting_se": se,
                    })
    return output


def angular_distribution_records(
    theta_deg: np.ndarray, phi_deg: np.ndarray, trigger_types: np.ndarray,
    source: str, basename: str, mean_efficiency: float,
    file_event_count: int, gated_file_event_count: int,
) -> list[dict]:
    """Binned fitted-angle distributions after the Task-5 cluster gate."""
    valid = np.isfinite(theta_deg) & np.isfinite(phi_deg) & (theta_deg >= 0) & (theta_deg <= 90)
    wrapped_phi = ((phi_deg + 180.0) % 360.0) - 180.0
    output = []
    trigger_types = np.asarray(trigger_types, dtype=str)
    for trigger_type in sorted(set(trigger_types) - {"", "none"}, key=lambda x: (len(x), x)):
        selected = valid & (trigger_types == trigger_type)
        for variable, values, edges in (
            ("theta", theta_deg, SHAPE_THETA_EDGES),
            ("phi", wrapped_phi, SHAPE_PHI_EDGES),
        ):
            counts, _ = np.histogram(values[selected], bins=edges)
            for i, count in enumerate(counts):
                output.append({
                    "source": source, "basename": basename, "trigger_type": trigger_type,
                    "mean_efficiency": mean_efficiency,
                    "file_event_count": int(file_event_count),
                    "gated_file_event_count": int(gated_file_event_count),
                    "variable": variable, "bin_min_deg": edges[i], "bin_max_deg": edges[i + 1],
                    "events": int(count),
                })
    return output


def simulation_angular_efficiency_records(
    frame: pd.DataFrame, gate: np.ndarray, metadata: pd.Series, efficiencies: tuple[float, ...],
) -> list[dict]:
    """Measure exact trigger-pattern recovery versus true θ/φ from sidecars."""
    truth_theta = pd.to_numeric(frame["theta_truth_deg"], errors="coerce").to_numpy(float)
    truth_phi = ((pd.to_numeric(frame["phi_truth_deg"], errors="coerce").to_numpy(float) + 180.0) % 360.0) - 180.0
    ideal = frame["tt_ideal"].fillna("none").astype(str).to_numpy()
    observed = frame["tt_observed"].fillna("none").astype(str).to_numpy()
    valid = np.isfinite(truth_theta) & np.isfinite(truth_phi) & (truth_theta >= 0) & (truth_theta <= 90)
    output = []
    patterns = sorted((set(ideal) - {"", "none"}), key=lambda x: (len(x), x))
    for trigger_type in patterns:
        if len(trigger_type) < 2:
            continue
        ideal_pattern = valid & (ideal == trigger_type)
        observed_pattern = observed == trigger_type
        for variable, values, edges in (
            ("theta", truth_theta, ANGULAR_THETA_EDGES),
            ("phi", truth_phi, ANGULAR_PHI_EDGES),
        ):
            denominator, _ = np.histogram(values[ideal_pattern], bins=edges)
            before_gate, _ = np.histogram(values[ideal_pattern & observed_pattern], bins=edges)
            after_gate, _ = np.histogram(values[ideal_pattern & observed_pattern & gate], bins=edges)
            for i, denom in enumerate(denominator):
                before = int(before_gate[i])
                after = int(after_gate[i])
                output.append({
                    "basename": str(metadata["basename"]), "trigger_type": trigger_type,
                    "variable": variable, "bin_min_deg": edges[i], "bin_max_deg": edges[i + 1],
                    "mean_efficiency": float(metadata["mean_eff"]), "efficiencies": str(efficiencies),
                    "ideal_events": int(denom), "exact_trigger_events_before_gate": before,
                    "exact_trigger_events_after_gate": after,
                    "efficiency_before_gate": before / denom if denom else np.nan,
                    "efficiency_after_gate": after / denom if denom else np.nan,
                })
    return output


def plot_angle_distributions(
    distributions: pd.DataFrame, trigger_types: list[str], variable: str, output: Path,
    data_basename: str, *, normalize_by_file: bool = False,
) -> None:
    edges = SHAPE_THETA_EDGES if variable == "theta" else SHAPE_PHI_EDGES
    ncols = 3
    nrows = max(1, int(np.ceil(len(trigger_types) / ncols)))
    fig, axes = plt.subplots(nrows, ncols, figsize=(15, 3.6 * nrows), sharex=True, sharey=True,
                             constrained_layout=True, squeeze=False)
    all_sim_efficiencies = distributions.loc[distributions["source"].eq("simulation"), "mean_efficiency"].dropna()
    norm = Normalize(vmin=float(all_sim_efficiencies.min()), vmax=float(all_sim_efficiencies.max()))
    cmap = plt.get_cmap("viridis")
    for ax, trigger_type in zip(axes.flat, trigger_types):
        subset = distributions.loc[distributions["trigger_type"].astype(str).eq(trigger_type)
                                   & distributions["variable"].eq(variable)]
        event_totals = {}
        sim_subset = subset.loc[subset["source"].eq("simulation")]
        sim_total = 0
        sim_file_fractions = []
        for basename, counts in sim_subset.groupby("basename"):
            counts = counts.sort_values("bin_min_deg")
            values = np.zeros(len(edges) - 1, dtype=float)
            if not counts.empty:
                indices = np.searchsorted(edges, counts["bin_min_deg"].to_numpy(float))
                values[indices] = counts["events"].to_numpy(float)
            total = values.sum()
            sim_total += int(total)
            if total:
                mean_eff = float(counts["mean_efficiency"].iloc[0])
                denominator = (int(counts["file_event_count"].iloc[0])
                               if normalize_by_file else total)
                if denominator:
                    ax.stairs(values / denominator, edges, color=cmap(norm(mean_eff)), linewidth=1.0, alpha=0.65)
                    if normalize_by_file:
                        sim_file_fractions.append(total / denominator)
        data_subset = subset.loc[subset["source"].eq("real_data")
                                 & subset["basename"].eq(data_basename)]
        data_counts = data_subset.groupby(["bin_min_deg", "bin_max_deg"], as_index=False)["events"].sum()
        data_values = np.zeros(len(edges) - 1, dtype=float)
        if not data_counts.empty:
            indices = np.searchsorted(edges, data_counts["bin_min_deg"].to_numpy(float))
            data_values[indices] = data_counts["events"].to_numpy(float)
        data_total = int(data_values.sum())
        event_totals = {"simulation": sim_total, "real_data": data_total}
        data_fraction = np.nan
        if data_total:
            data_file_total = int(data_subset["file_event_count"].iloc[0]) if normalize_by_file else data_total
            if data_file_total:
                ax.stairs(data_values / data_file_total, edges, color="#d95f02", linestyle="--", linewidth=1.8)
                if normalize_by_file:
                    data_fraction = data_total / data_file_total
        if normalize_by_file:
            sim_median = float(np.median(sim_file_fractions)) if sim_file_fractions else np.nan
            sim_min = float(np.min(sim_file_fractions)) if sim_file_fractions else np.nan
            sim_max = float(np.max(sim_file_fractions)) if sim_file_fractions else np.nan
            ax.set_title(f"TT={trigger_type}\nData {data_fraction:.3f} · Sim {sim_median:.3f} [{sim_min:.3f}, {sim_max:.3f}]",
                         fontsize=9)
        else:
            ax.set_title(f"TT={trigger_type} · n(data)={event_totals['real_data']:,}, n(sim)={event_totals['simulation']:,}")
        ax.grid(alpha=0.2)
    for ax in axes[-1]:
        ax.set_xlabel(f"Fitted {variable} (degrees)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Fraction of gated events per bin" if not normalize_by_file
                      else "Events in bin / all fitted-file events")
    for ax in axes.flat[len(trigger_types):]:
        ax.set_visible(False)
    axes[0, 0].legend(handles=[
        Line2D([0], [0], color="#555555", linestyle="-", linewidth=1.3,
               label="MINGO00 simulation (one curve per file)"),
        Line2D([0], [0], color="#d95f02", linestyle="--", linewidth=1.8,
               label=f"MINGO01 data (single file {data_basename}, dashed)"),
    ], loc="upper left", fontsize=8, frameon=True, framealpha=0.9)
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean configured four-plane efficiency", shrink=0.85)
    normalization_text = ("Bin counts / all fitted rows in that file"
                          if normalize_by_file else "Each curve normalized within its trigger class")
    fig.suptitle(f"Gated fitted {variable} distributions by observed trigger type\n"
                 f"{normalization_text} · simulation: one curve per file · MINGO01: {data_basename}")
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_angular_efficiency(
    efficiency: pd.DataFrame, variable: str, output: Path,
) -> None:
    subset = efficiency.loc[efficiency["variable"].eq(variable)]
    pattern_totals = subset.groupby("trigger_type")["ideal_events"].sum().sort_index()
    patterns = [str(t) for t, total in pattern_totals.items() if total >= 1000]
    edges = ANGULAR_THETA_EDGES if variable == "theta" else ANGULAR_PHI_EDGES
    centers = (edges[:-1] + edges[1:]) / 2.0
    efficiencies = sorted(subset["mean_efficiency"].dropna().unique())
    if not patterns or not efficiencies:
        return
    norm = Normalize(vmin=min(efficiencies), vmax=max(efficiencies))
    cmap = plt.get_cmap("viridis")
    ncols = 3
    nrows = max(1, int(np.ceil(len(patterns) / ncols)))
    fig, axes = plt.subplots(nrows, ncols, figsize=(16, 3.6 * nrows), sharex=True, sharey=True,
                             constrained_layout=True, squeeze=False)
    for ax, trigger_type in zip(axes.flat, patterns):
        group = subset.loc[subset["trigger_type"].eq(trigger_type)]
        for basename, sample in group.groupby("basename"):
            sample = sample.sort_values("bin_min_deg")
            color = cmap(norm(float(sample["mean_efficiency"].iloc[0])))
            ax.plot(centers, sample["efficiency_before_gate"], color=color, linestyle="--", alpha=0.62, linewidth=0.9)
            ax.plot(centers, sample["efficiency_after_gate"], color=color, linestyle="-", alpha=0.9, linewidth=1.2)
        total = int(pattern_totals.loc[trigger_type])
        ax.set_title(f"Ideal TT={trigger_type} · n={total:,}")
        ax.set_ylim(-0.03, 1.03)
        ax.grid(alpha=0.2)
    for ax in axes[-1]:
        ax.set_xlabel(f"Generated {variable} (degrees)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Exact trigger recovery efficiency")
    for ax in axes.flat[len(patterns):]:
        ax.set_visible(False)
    style_key = [
        Line2D([0], [0], color="black", linestyle="--", label="Before cluster gate"),
        Line2D([0], [0], color="black", linestyle="-", label="After cluster gate"),
    ]
    axes[0, 0].legend(handles=style_key, frameon=False, fontsize=8, loc="lower left")
    image = ScalarMappable(norm=norm, cmap=cmap)
    fig.colorbar(image, ax=axes.ravel().tolist(), label="Mean configured four-plane efficiency", shrink=0.85)
    fig.suptitle(f"Simulation angular trigger efficiency vs generated {variable}\n"
                 "Numerator requires observed TT to equal sidecar ideal TT; denominator is all ideal crossings")
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def simulation_records() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    params = pd.read_csv(PARAMS)
    params["basename"] = params["file_name"].astype(str).str.removesuffix(".dat")
    mask = np.ones(len(params), dtype=bool)
    for col, value in zip((f"z_plane_{i}" for i in range(1, 5)), GEOMETRY_Z_MM):
        mask &= np.isclose(pd.to_numeric(params[col], errors="coerce"), value, rtol=0, atol=1e-9)
    mask &= np.isclose(pd.to_numeric(params["cos_n"], errors="coerce"), 2.0)
    mask &= params["trigger_combinations"].astype(str).eq('["12", "23", "34", "13"]')
    selected = params.loc[mask].copy()
    selected = selected.loc[selected["basename"].map(lambda b:
        (angular.FITTED / f"fitted_{b}.parquet").is_file()
        and (angular.SIDECARS / f"sidecar_{b}.parquet").is_file())]
    threshold_map = load_file_crosstalk_thresholds("MINGO00", selected["basename"].astype(str).tolist())
    records = []
    gate_summary = []
    distributions = []
    angular_efficiency = []
    for _, row in selected.iterrows():
        basename = str(row["basename"])
        frame, _ = angular.load_and_join(basename)
        efficiency = tuple(float(x) for x in ast.literal_eval(str(row["efficiencies"])))
        threshold_values, _ = threshold_map[basename]
        gate = task5_cluster_1_or_2_mask(frame, threshold_values)
        selected_frame = frame.loc[gate]
        theta = pd.to_numeric(selected_frame["theta_fit_deg"], errors="coerce").to_numpy(float)
        phi = pd.to_numeric(selected_frame["phi_fit_deg"], errors="coerce").to_numpy(float)
        trigger_types = selected_frame["tt_observed"].fillna("none").astype(str).to_numpy()
        distributions.extend(angular_distribution_records(
            theta, phi, trigger_types, "simulation", basename, float(np.mean(efficiency)),
            file_event_count=len(frame), gated_file_event_count=len(selected_frame),
        ))
        angular_efficiency.extend(simulation_angular_efficiency_records(
            frame, gate, {"basename": basename, "mean_eff": float(np.mean(efficiency))}, efficiency
        ))
        records.extend(asymmetry_records(theta, phi, "simulation", basename,
                                        float(np.mean(efficiency)), str(efficiency), trigger_types))
        for trigger_type in sorted(set(frame["tt_observed"].astype(str)) - {"", "none"}, key=lambda x: (len(x), x)):
            before = int(frame["tt_observed"].astype(str).eq(trigger_type).sum())
            after = int(selected_frame["tt_observed"].astype(str).eq(trigger_type).sum())
            gate_summary.append({"source": "simulation", "basename": basename, "trigger_type": trigger_type,
                                 "events_in_file": len(frame),
                                 "events_before_gate": before, "events_after_gate": after,
                                 "trigger_fraction_before_gate": before / len(frame) if len(frame) else np.nan,
                                 "trigger_fraction_after_gate": after / len(frame) if len(frame) else np.nan,
                                 "gate_pass_fraction": after / before if before else np.nan,
                                 "crosstalk_threshold_strips": 16,
                                 "crosstalk_threshold_min": float(np.min(threshold_values)),
                                 "crosstalk_threshold_median": float(np.median(threshold_values)),
                                 "crosstalk_threshold_max": float(np.max(threshold_values))})
        print(f"Simulation {basename}: {len(selected_frame):,}/{len(frame):,} fitted events pass Task-5 cluster gate")
    return pd.DataFrame(records), pd.DataFrame(gate_summary), pd.DataFrame(distributions), pd.DataFrame(angular_efficiency)


def real_data_records() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    metadata = pd.read_csv(EFFICIENCY_META)
    metadata = metadata.sort_values("execution_timestamp").drop_duplicates("filename_base", keep="last")
    eff_cols = [f"P{i}_eff_robust_xyphi" for i in range(1, 5)]
    metadata = metadata.dropna(subset=eff_cols)
    metadata = metadata.loc[metadata["filename_base"].map(
        lambda b: (DATA_FITS / f"fitted_{b}.parquet").is_file())]
    # Use a recent, bounded sample: enough events for broad sectors while
    # avoiding a multi-minute read of the full archive on the shared filesystem.
    metadata = metadata.sort_values("execution_timestamp").tail(MAX_REAL_FILES)
    threshold_map = load_file_crosstalk_thresholds("MINGO01", metadata["filename_base"].astype(str).tolist())
    records, file_summary = [], []
    gate_summary = []
    distributions = []
    for _, row in metadata.iterrows():
        basename = str(row["filename_base"])
        path = DATA_FITS / f"fitted_{basename}.parquet"
        charge_columns = [f"p{plane}_s{strip}_qsum_cal" for plane in range(1, 5) for strip in range(1, 5)]
        frame = pd.read_parquet(path, columns=["event_theta", "event_phi", "tt_task0_acq", "z_p1", "z_p2", "z_p3", "z_p4", *charge_columns])
        z = [float(pd.to_numeric(frame[c], errors="coerce").median()) for c in ("z_p1", "z_p2", "z_p3", "z_p4")]
        if not np.allclose(z, [0, 90, 190, 420], atol=1e-6):
            continue
        threshold_values, _ = threshold_map[basename]
        gate = task5_cluster_1_or_2_mask(frame, threshold_values)
        selected_frame = frame.loc[gate]
        efficiency = tuple(float(row[c]) for c in eff_cols)
        theta = np.degrees(pd.to_numeric(selected_frame["event_theta"], errors="coerce").to_numpy(float))
        phi = np.degrees(pd.to_numeric(selected_frame["event_phi"], errors="coerce").to_numpy(float))
        trigger_types = selected_frame["tt_task0_acq"].map(angular.normalize_tt).to_numpy()
        distributions.extend(angular_distribution_records(
            theta, phi, trigger_types, "real_data", basename, float(np.mean(efficiency)),
            file_event_count=len(frame), gated_file_event_count=int(gate.sum()),
        ))
        records.extend(asymmetry_records(theta, phi, "real_data", basename,
                                        float(np.mean(efficiency)), str(efficiency), trigger_types))
        all_triggers = frame["tt_task0_acq"].map(angular.normalize_tt)
        selected_triggers = selected_frame["tt_task0_acq"].map(angular.normalize_tt)
        for trigger_type in sorted(set(all_triggers) - {"", "none"}, key=lambda x: (len(x), x)):
            before = int(all_triggers.eq(trigger_type).sum())
            after = int(selected_triggers.eq(trigger_type).sum())
            gate_summary.append({"source": "real_data", "basename": basename, "trigger_type": trigger_type,
                                 "events_in_file": len(frame),
                                 "events_before_gate": before, "events_after_gate": after,
                                 "trigger_fraction_before_gate": before / len(frame) if len(frame) else np.nan,
                                 "trigger_fraction_after_gate": after / len(frame) if len(frame) else np.nan,
                                 "gate_pass_fraction": after / before if before else np.nan,
                                 "crosstalk_threshold_strips": 16,
                                 "crosstalk_threshold_min": float(np.min(threshold_values)),
                                 "crosstalk_threshold_median": float(np.median(threshold_values)),
                                 "crosstalk_threshold_max": float(np.max(threshold_values))})
        file_summary.append({"basename": basename, "execution_timestamp": row["execution_timestamp"],
                             **{f"z_plane_{i}_mm": z[i - 1] for i in range(1, 5)},
                             "events_in_fit_file": len(frame),
                             "events_passing_cluster_gate": int(gate.sum()),
                             "fitted_direction_events_after_gate": int((np.isfinite(theta) & np.isfinite(phi)).sum()),
                             "trigger_counts": str(pd.Series(trigger_types).value_counts().to_dict()),
                             "mean_robust_plane_efficiency": float(np.mean(efficiency)),
                             "P1_eff_robust_xyphi": efficiency[0], "P2_eff_robust_xyphi": efficiency[1],
                             "P3_eff_robust_xyphi": efficiency[2], "P4_eff_robust_xyphi": efficiency[3]})
        if len(file_summary) % 50 == 0:
            print(f"Read {len(file_summary)} matching MINGO01 files")
    return pd.DataFrame(records), pd.DataFrame(file_summary), pd.DataFrame(gate_summary), pd.DataFrame(distributions)


def pool_real_by_efficiency(real: pd.DataFrame, groups: int = 8) -> pd.DataFrame:
    """Pool counts in equal-file-count efficiency bins to stabilize data points."""
    result = []
    for trigger_type in sorted(real["trigger_type"].unique(), key=lambda x: (len(x), x)):
        for method in METHODS:
            for theta_min in THETA_EDGES[:-1]:
                for pair in PAIR_NAMES[method]:
                    subset = real.loc[real["trigger_type"].eq(trigger_type)
                                      & real["azimuth_method"].eq(method)
                                      & real["theta_min_deg"].eq(theta_min)
                                      & real["azimuth_pair"].eq(pair)
                                      & real["paired_events"].gt(0)].copy()
                    n_files = subset["basename"].nunique()
                    if n_files < 2:
                        continue
                    n_groups = max(1, min(groups, n_files // 10))
                    subset["efficiency_bin"] = pd.qcut(subset["mean_efficiency"], q=n_groups, duplicates="drop")
                    for interval, group in subset.groupby("efficiency_bin", observed=True):
                        n1, n2 = int(group["sector_1_events"].sum()), int(group["sector_2_events"].sum())
                        n = n1 + n2
                        asym = 2.0 * (n1 - n2) / n if n else np.nan
                        if n:
                            alpha, beta = n1 + 0.5, n2 + 0.5
                            se = 4.0 * np.sqrt(alpha * beta / ((n + 1) ** 2 * (n + 2)))
                        else:
                            se = np.nan
                        result.append({"trigger_type": trigger_type, "azimuth_method": method, "theta_min_deg": theta_min,
                                       "azimuth_pair": pair, "efficiency_bin": str(interval),
                                       "mean_efficiency": float(group["mean_efficiency"].mean()),
                                       "files": int(group["basename"].nunique()), "paired_events": n,
                                       "asymmetry": asym, "asymmetry_counting_se": se})
    return pd.DataFrame(result)


def plot_comparison(sim: pd.DataFrame, real_binned: pd.DataFrame, trigger_type: str, out: Path) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(16, 9), sharey=True, constrained_layout=True)
    colors = plt.cm.tab10(np.arange(4))
    for ri, method in enumerate(METHODS):
        for ci, (ax, theta_min) in enumerate(zip(axes[ri], THETA_EDGES[:-1])):
            for pair, color in zip(PAIR_NAMES[method], colors):
                ss = sim.loc[sim["trigger_type"].eq(trigger_type)
                             & sim["azimuth_method"].eq(method)
                             & sim["theta_min_deg"].eq(theta_min)
                             & sim["azimuth_pair"].eq(pair)].sort_values("mean_efficiency")
                ax.errorbar(ss["mean_efficiency"], ss["asymmetry"],
                            yerr=1.96 * ss["asymmetry_counting_se"], marker="o", ms=3,
                            capsize=1.5, linewidth=0.8, color=color, alpha=0.8,
                            label=f"Sim {pair}")
                rr = real_binned.loc[real_binned["trigger_type"].eq(trigger_type)
                                     & real_binned["azimuth_method"].eq(method)
                                     & real_binned["theta_min_deg"].eq(theta_min)
                                     & real_binned["azimuth_pair"].eq(pair)].sort_values("mean_efficiency")
                ax.errorbar(rr["mean_efficiency"], rr["asymmetry"],
                            yerr=1.96 * rr["asymmetry_counting_se"], marker="D", ms=4,
                            linestyle="none", capsize=2, color=color, markeredgecolor="black",
                            markeredgewidth=0.45, label=f"Data {pair}")
            ax.axhline(0, color="black", linestyle="--", lw=0.8)
            ax.set_title(f"θ={theta_min:.0f}–{theta_min+30:.0f}°")
            ax.set_xlabel("Mean four-plane efficiency")
            ax.set_ylim(-2.1, 2.1)
            ax.grid(alpha=0.2)
            if ci == 0:
                ax.set_ylabel("Opposite-sector asymmetry\n2(a₁−a₂)/(a₁+a₂)")
        axes[ri, -1].legend(frameon=False, fontsize=6.5, ncol=2, loc="best")
    axes[0, 0].text(-0.28, 0.5, "Existing φ binning", transform=axes[0, 0].transAxes,
                    rotation=90, va="center", ha="center")
    axes[1, 0].text(-0.28, 0.5, "Compass-centered (φ=0 North)", transform=axes[1, 0].transAxes,
                    rotation=90, va="center", ha="center")
    fig.suptitle(f"Trigger {trigger_type} · fitted-direction opposite-sector asymmetry: MINGO01 data and matching simulation\n"
                 "Task-5 gate: ≤2 adjacent above-crosstalk strips per plane · real-data points pool efficiency bins · bars: approx. 95% counting intervals")
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    output = HERE / "PLOTS"
    output.mkdir(parents=True, exist_ok=True)
    sim, sim_gate_summary, sim_distributions, angular_efficiency = simulation_records()
    real, file_summary, real_gate_summary, real_distributions = real_data_records()
    pooled = pool_real_by_efficiency(real)
    all_results = pd.concat([sim, real], ignore_index=True)
    all_results.to_csv(output / "opposite_sector_asymmetry_by_file.csv", index=False, float_format="%.7g")
    pooled.to_csv(output / "real_data_opposite_sector_asymmetry_efficiency_bins.csv", index=False, float_format="%.7g")
    file_summary.to_csv(output / "real_data_files_and_efficiencies.csv", index=False, float_format="%.7g")
    pd.concat([sim_gate_summary, real_gate_summary], ignore_index=True).to_csv(
        output / "task5_cluster_gate_selection_by_trigger.csv", index=False, float_format="%.7g"
    )
    gate_fractions = pd.concat([sim_gate_summary, real_gate_summary], ignore_index=True)
    gate_fractions["gated_trigger_count_file_fraction"] = (
        gate_fractions["events_after_gate"] / gate_fractions["events_in_file"]
    )
    gate_fractions.to_csv(output / "gated_trigger_fractions_by_file.csv", index=False, float_format="%.7g")
    distributions = pd.concat([sim_distributions, real_distributions], ignore_index=True)
    distributions.to_csv(output / "gated_angular_distributions_by_bin.csv", index=False, float_format="%.7g")
    angular_efficiency.to_csv(output / "simulation_angular_efficiency_by_ideal_trigger_and_bin.csv",
                              index=False, float_format="%.7g")
    sim_totals = (sim.loc[sim["azimuth_method"].eq(METHODS[0])]
                  .groupby("trigger_type").agg(simulation_events=("paired_events", "sum"),
                                               simulation_files=("basename", "nunique")))
    data_totals = (real.loc[real["azimuth_method"].eq(METHODS[0])]
                   .groupby("trigger_type").agg(data_angular_events=("paired_events", "sum"),
                                                data_files=("basename", "nunique")))
    trigger_summary = data_totals.join(sim_totals, how="outer").fillna(0).reset_index()
    trigger_summary.to_csv(output / "trigger_type_event_counts.csv", index=False)
    latest_data = file_summary.sort_values("execution_timestamp").iloc[-1]
    sim_basenames = sorted(sim_distributions.loc[sim_distributions["source"].eq("simulation"), "basename"].unique())
    sim_params = pd.read_csv(PARAMS)
    sim_params["basename"] = sim_params["file_name"].astype(str).str.removesuffix(".dat")
    sim_geometry = sim_params.loc[sim_params["basename"].isin(sim_basenames)]
    geometry_rows = []
    bounds = angular.read_yaml(angular.STEP2_CONFIG).get("active_area_bounds_mm", {})
    for _, geometry_row in sim_geometry.iterrows():
        z_values = [float(geometry_row[f"z_plane_{i}"]) for i in range(1, 5)]
        if not np.allclose(z_values, GEOMETRY_Z_MM, rtol=0, atol=1e-9):
            raise ValueError(f"Simulation geometry mismatch for {geometry_row['basename']}: {z_values}")
        geometry_rows.append({"source": "MINGO00 simulation", "basename": geometry_row["basename"],
                              **{f"z_plane_{i}_mm": z_values[i - 1] for i in range(1, 5)},
                              "z_geometry_match": True, "simulation_active_area_x_min_mm": bounds.get("x_min"),
                              "simulation_active_area_x_max_mm": bounds.get("x_max"),
                              "simulation_active_area_y_min_mm": bounds.get("y_min"),
                              "simulation_active_area_y_max_mm": bounds.get("y_max"),
                              "data_xy_geometry_verified": False})
    data_z = [float(latest_data[f"z_plane_{i}_mm"]) for i in range(1, 5)]
    if not np.allclose(data_z, GEOMETRY_Z_MM, rtol=0, atol=1e-9):
        raise ValueError(f"Selected MINGO01 geometry mismatch: {data_z}")
    geometry_rows.append({"source": "MINGO01 data (shape reference)", "basename": latest_data["basename"],
                          **{f"z_plane_{i}_mm": data_z[i - 1] for i in range(1, 5)},
                          "z_geometry_match": True, "simulation_active_area_x_min_mm": bounds.get("x_min"),
                          "simulation_active_area_x_max_mm": bounds.get("x_max"),
                          "simulation_active_area_y_min_mm": bounds.get("y_min"),
                          "simulation_active_area_y_max_mm": bounds.get("y_max"),
                          "data_xy_geometry_verified": False})
    pd.DataFrame(geometry_rows).to_csv(output / "angular_shape_geometry_match.csv", index=False)
    sim_by_theta = (sim.loc[sim["azimuth_method"].eq(METHODS[0])]
                    .groupby(["trigger_type", "theta_min_deg"])
                    .agg(simulation_events=("paired_events", "sum"), simulation_files=("basename", "nunique")))
    data_by_theta = (real.loc[real["azimuth_method"].eq(METHODS[0])]
                     .groupby(["trigger_type", "theta_min_deg"])
                     .agg(data_angular_events=("paired_events", "sum"), data_files=("basename", "nunique")))
    theta_counts = data_by_theta.join(sim_by_theta, how="outer").fillna(0).reset_index()
    theta_counts.to_csv(output / "trigger_type_theta_event_counts.csv", index=False)
    by_trigger = output / "BY_TRIGGER"
    by_trigger.mkdir(exist_ok=True)
    eligible = trigger_summary.loc[
        (trigger_summary["data_angular_events"] >= 2500)
        & (trigger_summary["simulation_events"] >= 1000)
        & (trigger_summary["data_files"] >= 8), "trigger_type"
    ].astype(str).tolist()
    latest_data_file = (file_summary.sort_values("execution_timestamp").iloc[-1]["basename"]
                        if not file_summary.empty else "")
    for variable in ("theta", "phi"):
        plot_angle_distributions(distributions, eligible, variable,
                                 output / f"gated_{variable}_distributions_data_vs_simulation_by_trigger.png",
                                 str(latest_data_file), normalize_by_file=True)
        plot_angle_distributions(distributions, eligible, variable,
                                 output / f"gated_{variable}_distributions_data_vs_simulation_by_trigger_within_trigger_shape.png",
                                 str(latest_data_file))
        plot_angular_efficiency(angular_efficiency, variable,
                                output / f"simulation_trigger_efficiency_vs_{variable}_by_ideal_tt.png")
    for trigger_type in eligible:
        plot_comparison(sim, pooled, trigger_type,
                        by_trigger / f"opposite_sector_asymmetry_tt_{trigger_type}_data_vs_simulation.png")
    print(f"Simulation files: {sim.basename.nunique()}; MINGO01 data files: {file_summary.basename.nunique()}")
    print(f"Data timestamps: {file_summary.execution_timestamp.min()} to {file_summary.execution_timestamp.max()}")
    print(f"Trigger types plotted (minimum 2,500 data events across 8 files): {', '.join(eligible)}")
    print(f"Wrote plots and CSV tables to {output}")


if __name__ == "__main__":
    main()
