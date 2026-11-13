#!/usr/bin/env python3
"""Compare MINGO01 and MINGO00 detector observables under matched event gates."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
ANGULAR_DIR = ROOT / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE"
sys.path.insert(0, str(ANGULAR_DIR))
import analyze_angular_sky_coverage as angular  # noqa: E402
from task5_cluster_gate import load_file_crosstalk_thresholds, task5_cluster_1_or_2_mask  # noqa: E402

GEOMETRY_Z_MM = (0.0, 90.0, 190.0, 420.0)
TRIGGER_TYPES = ("12", "23", "234")
PLANE_QUANTITIES = ("ypos", "xpos", "tsum", "tdif", "qsum", "qdif")
STRIP_QUANTITIES = ("tsum_cal", "tdif_cal", "qsum_cal", "qdif_cal")
VARIABLES = {
    "ypos": (np.linspace(-160, 160, 65), "Y position (mm)"),
    "xpos": (np.linspace(-250, 250, 101), "X position from T-difference (mm)"),
    "tsum": (np.linspace(-2, 8, 101), "Calibrated plane T-sum (ns)"),
    "tdif": (np.linspace(-1.25, 1.25, 101), "Calibrated plane T-difference (ns)"),
    "qsum": (np.linspace(0, 200, 101), "Calibrated plane Q-sum"),
    "qdif": (np.linspace(-50, 50, 101), "Calibrated plane Q-difference"),
    "tsum_cal": (np.linspace(-150, 200, 141), "Calibrated strip T-sum (ns)"),
    "tdif_cal": (np.linspace(-2, 2, 161), "Calibrated strip T-difference (ns)"),
    "qsum_cal": (np.linspace(0, 200, 101), "Calibrated strip Q-sum"),
    "qdif_cal": (np.linspace(-50, 50, 101), "Calibrated strip Q-difference"),
}
GATE_NAMES = (
    "no_extra_gate",
    "task5_at_most_2_adjacent",
    "at_most_1_active_strip_per_plane",
    "trigger_topology_only",
)
SIM_OUT = ROOT / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/PLOTS"
DATA_STUDY_OUT = ROOT / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/ANGULAR_SKY_COVERAGE/PLOTS"
DATA_ROOT = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1"
DATA_FITS = DATA_ROOT / "TASK_5/INPUT_FILES/COMPLETED_DIRECTORY"
SIM_EXTRA_FIT_COLUMNS = [
    *[f"p{p}_{q}" for p in range(1, 5) for q in PLANE_QUANTITIES],
    *[f"p{p}_s{s}_{q}" for p in range(1, 5) for s in range(1, 5) for q in STRIP_QUANTITIES],
]


def selected_simulation_params() -> pd.DataFrame:
    params = pd.read_csv(angular.PARAMS)
    params["basename"] = params["file_name"].astype(str).str.removesuffix(".dat")
    mask = np.ones(len(params), dtype=bool)
    for col, value in zip((f"z_plane_{i}" for i in range(1, 5)), GEOMETRY_Z_MM):
        mask &= np.isclose(pd.to_numeric(params[col], errors="coerce"), value, rtol=0, atol=1e-9)
    mask &= np.isclose(pd.to_numeric(params["cos_n"], errors="coerce"), 2.0)
    mask &= params["trigger_combinations"].astype(str).eq('["12", "23", "34", "13"]')
    selected = params.loc[mask].copy()
    return selected.loc[selected["basename"].map(lambda b:
        (angular.FITTED / f"fitted_{b}.parquet").is_file()
        and (angular.SIDECARS / f"sidecar_{b}.parquet").is_file())]


def latest_data_file() -> str:
    index_path = DATA_STUDY_OUT / "real_data_files_and_efficiencies.csv"
    if index_path.is_file():
        index = pd.read_csv(index_path).sort_values("execution_timestamp")
        for basename in reversed(index["basename"].astype(str).tolist()):
            path = DATA_FITS / f"fitted_{basename}.parquet"
            if path.is_file():
                return basename
    raise FileNotFoundError("Run the angular sky coverage analysis first to select a gated MINGO01 reference file.")


def charge_matrix(frame: pd.DataFrame) -> np.ndarray:
    columns = [f"p{p}_s{s}_qsum_cal" for p in range(1, 5) for s in range(1, 5)]
    return frame.loc[:, columns].apply(pd.to_numeric, errors="coerce").to_numpy(float).reshape(-1, 4, 4)


def gate_masks(frame: pd.DataFrame, thresholds: np.ndarray, observed_tt: np.ndarray) -> dict[str, np.ndarray]:
    charge = charge_matrix(frame)
    active = np.isfinite(charge) & (charge > np.asarray(thresholds, dtype=float)[None, :, :])
    counts = active.sum(axis=2)
    strip_indices = np.arange(4, dtype=int)[None, None, :]
    first = np.where(active, strip_indices, 4).min(axis=2)
    last = np.where(active, strip_indices, -1).max(axis=2)
    contiguous = (counts <= 1) | ((last - first + 1) == counts)
    task5 = task5_cluster_1_or_2_mask(frame, thresholds)
    single = counts.max(axis=1) <= 1
    topology = np.zeros(len(frame), dtype=bool)
    patterns = np.asarray(observed_tt, dtype=str)
    for pattern in set(patterns) - {"", "none"}:
        rows = patterns == pattern
        valid_pattern = np.ones(int(rows.sum()), dtype=bool)
        for plane in range(1, 5):
            plane_counts = counts[rows, plane - 1]
            if str(plane) in pattern:
                valid_pattern &= (plane_counts >= 1) & (plane_counts <= 2) & contiguous[rows, plane - 1]
            else:
                valid_pattern &= plane_counts == 0
        topology[rows] = valid_pattern
    return {
        "no_extra_gate": np.ones(len(frame), dtype=bool),
        "task5_at_most_2_adjacent": task5,
        "at_most_1_active_strip_per_plane": single,
        "trigger_topology_only": topology,
    }


def summarize_hist(data_values: np.ndarray, sim_values: np.ndarray, edges: np.ndarray) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Return Jensen-Shannon distance, binned Wasserstein distance, and normalized histograms."""
    width = float(edges[1] - edges[0])

    def hist(values: np.ndarray) -> tuple[np.ndarray, float, float]:
        values = values[np.isfinite(values)]
        if not len(values):
            return np.zeros(len(edges) + 1), np.nan, np.nan
        counts, _ = np.histogram(values, bins=edges)
        under = float(np.count_nonzero(values < edges[0]) / len(values))
        over = float(np.count_nonzero(values > edges[-1]) / len(values))
        probs = np.r_[under, counts / len(values), over]
        return probs, under, over

    d, du, do = hist(data_values)
    s, su, so = hist(sim_values)
    if not np.isfinite(data_values).any() or not np.isfinite(sim_values).any():
        return np.nan, np.nan, np.array([du, do]), np.array([su, so])
    midpoint = 0.5 * (d + s)
    mask_d, mask_s = d > 0, s > 0
    js = np.sqrt(0.5 * np.sum(d[mask_d] * np.log2(d[mask_d] / midpoint[mask_d]))
                 + 0.5 * np.sum(s[mask_s] * np.log2(s[mask_s] / midpoint[mask_s])))
    w1 = float(np.sum(np.abs(np.cumsum(d - s)[:-1])) * width)
    return float(js), w1, np.array([du, do]), np.array([su, so])


def read_real_data(basename: str) -> tuple[pd.DataFrame, tuple[float, ...]]:
    plane_cols = [f"p{p}_{q}" for p in range(1, 5) for q in PLANE_QUANTITIES]
    strip_cols = [f"p{p}_s{s}_qsum_cal" for p in range(1, 5) for s in range(1, 5)]
    calibrated_cols = [f"p{p}_s{s}_{q}" for p in range(1, 5) for s in range(1, 5)
                       for q in STRIP_QUANTITIES]
    cols = ["tt_task0_acq", "z_p1", "z_p2", "z_p3", "z_p4", *plane_cols, *strip_cols, *calibrated_cols]
    frame = pd.read_parquet(DATA_FITS / f"fitted_{basename}.parquet", columns=list(dict.fromkeys(cols)))
    z = tuple(float(pd.to_numeric(frame[f"z_p{i}"], errors="coerce").median()) for i in range(1, 5))
    if not np.allclose(z, GEOMETRY_Z_MM, rtol=0, atol=1e-6):
        raise ValueError(f"MINGO01 reference geometry {z} does not match {GEOMETRY_Z_MM}")
    metadata = pd.read_csv(DATA_ROOT / "TASK_4/METADATA/task_4_metadata_robust_efficiency.csv")
    row = metadata.loc[metadata["filename_base"].astype(str).eq(basename)].sort_values("execution_timestamp").iloc[-1]
    efficiency = tuple(float(row[f"P{i}_eff_robust_xyphi"]) for i in range(1, 5))
    frame["tt_normalized"] = frame["tt_task0_acq"].map(angular.normalize_tt)
    return frame, efficiency


def append_dataset(
    frame: pd.DataFrame, basename: str, source: str, efficiency: tuple[float, ...],
    thresholds: np.ndarray, output: list[dict], gate_summary: list[dict],
) -> None:
    if source == "simulation":
        observed_tt = frame["tt_observed"].fillna("none").astype(str).to_numpy()
    else:
        observed_tt = frame["tt_normalized"].fillna("none").astype(str).to_numpy()
    masks = gate_masks(frame, thresholds, observed_tt)
    mean_eff = float(np.mean(efficiency))
    values = {q: [pd.to_numeric(frame[f"p{p}_{q}"], errors="coerce").to_numpy(float) for p in range(1, 5)]
              for q in PLANE_QUANTITIES}
    charge = charge_matrix(frame)
    active = np.isfinite(charge) & (charge > np.asarray(thresholds, dtype=float)[None, :, :])
    for gate_name, gate_mask in masks.items():
        for trigger in TRIGGER_TYPES:
            trigger_mask = observed_tt == trigger
            selected_count = int((trigger_mask & gate_mask).sum())
            gate_summary.append({"source": source, "basename": basename, "mean_efficiency": mean_eff,
                                 "gate": gate_name, "trigger_type": trigger,
                                 "events_before_gate": int(trigger_mask.sum()), "events_after_gate": selected_count,
                                 "pass_fraction": selected_count / int(trigger_mask.sum()) if trigger_mask.any() else np.nan})
            for plane in map(int, trigger):
                selection = trigger_mask & gate_mask
                for quantity in PLANE_QUANTITIES:
                    raw = values[quantity][plane - 1][selection]
                    _, label = VARIABLES[quantity]
                    output.append({"source": source, "basename": basename, "mean_efficiency": mean_eff,
                                   "gate": gate_name, "trigger_type": trigger, "level": "plane", "plane": plane,
                                   "strip": np.nan,
                                   "quantity": quantity, "label": label, "values": raw})
                for strip in range(1, 5):
                    selected_active = selection & active[:, plane - 1, strip - 1]
                    for quantity in STRIP_QUANTITIES:
                        col = f"p{plane}_s{strip}_{quantity}"
                        raw = pd.to_numeric(frame[col], errors="coerce").to_numpy(float)[selected_active]
                        edges, label = VARIABLES[quantity]
                        output.append({"source": source, "basename": basename, "mean_efficiency": mean_eff,
                                       "gate": gate_name, "trigger_type": trigger, "level": "strip", "plane": plane,
                                       "strip": strip, "quantity": quantity, "label": label, "values": raw})


def materialize_histograms(samples: list[dict]) -> pd.DataFrame:
    data = next(x for x in samples if x["source"] == "real_data")
    simulations = [x for x in samples if x["source"] == "simulation"]
    result = []
    def key(row: dict) -> tuple:
        strip = int(row["strip"]) if pd.notna(row["strip"]) else 0
        return (row["gate"], row["trigger_type"], row["level"], int(row["plane"]), strip, row["quantity"])

    sim_lookup = [{key(row): row for row in sim["samples"]} for sim in simulations]
    for drow in data["samples"]:
        match_key = key(drow)
        edges, label = VARIABLES[drow["quantity"]]
        dvalues = drow["values"]
        for sim, lookup in zip(simulations, sim_lookup):
            srow = lookup.get(match_key)
            if srow is None:
                continue
            svalues = srow["values"]
            js, w1, dflow, sflow = summarize_hist(dvalues, svalues, edges)
            h_data, _ = np.histogram(dvalues[np.isfinite(dvalues)], bins=edges)
            h_sim, _ = np.histogram(svalues[np.isfinite(svalues)], bins=edges)
            result.append({"source": "simulation", "gate": drow["gate"], "trigger_type": drow["trigger_type"],
                           "level": drow["level"], "plane": int(drow["plane"]), "strip": match_key[4],
                           "quantity": drow["quantity"], "label": label, "data_basename": data["basename"],
                           "simulation_basename": sim["basename"], "mean_efficiency": sim["mean_efficiency"],
                           "data_events": int(np.isfinite(dvalues).sum()),
                           "simulation_events": int(np.isfinite(svalues).sum()),
                           "data_median": float(np.nanmedian(dvalues)) if np.isfinite(dvalues).any() else np.nan,
                           "simulation_median": float(np.nanmedian(svalues)) if np.isfinite(svalues).any() else np.nan,
                           "data_underflow_fraction": dflow[0], "data_overflow_fraction": dflow[1],
                           "simulation_underflow_fraction": sflow[0], "simulation_overflow_fraction": sflow[1],
                           "jensen_shannon_distance": js, "wasserstein_distance_in_plot_units": w1,
                           "data_hist": h_data / max(1, int(np.isfinite(dvalues).sum())),
                           "simulation_hist": h_sim / max(1, int(np.isfinite(svalues).sum())), "edges": edges})
    return pd.DataFrame(result)


def plot_gate_trigger(
    histograms: pd.DataFrame, gate: str, trigger: str, output: Path,
    data_basename: str, norm: Normalize, cmap,
) -> None:
    rows = len(PLANE_QUANTITIES)
    cols = len(trigger)
    fig, axes = plt.subplots(rows, cols, figsize=(5.0 * cols, 2.5 * rows), squeeze=False,
                             constrained_layout=True, sharex="row", sharey="row")
    for ri, quantity in enumerate(PLANE_QUANTITIES):
        edges, label = VARIABLES[quantity]
        centers = 0.5 * (edges[:-1] + edges[1:])
        for ci, plane in enumerate(map(int, trigger)):
            ax = axes[ri, ci]
            subset = histograms.loc[histograms["gate"].eq(gate)
                                    & histograms["trigger_type"].eq(trigger)
                                    & histograms["plane"].eq(plane)
                                    & histograms["level"].eq("plane")
                                    & histograms["quantity"].eq(quantity)]
            for _, curve in subset.loc[subset["source"] == "simulation"].iterrows():
                ax.stairs(curve["simulation_hist"], edges, color=cmap(norm(curve["mean_efficiency"])),
                          linewidth=0.9, alpha=0.72)
            if not subset.empty:
                curve = subset.iloc[0]
                ax.stairs(curve["data_hist"], edges, color="#d95f02", linestyle="--", linewidth=1.7)
            ax.set_title(f"Plane {plane}")
            ax.grid(alpha=0.2)
            if ci == 0:
                ax.set_ylabel(f"{label}\nFraction of trigger events / bin")
            if ri == rows - 1:
                ax.set_xlabel(label)
    handles = [Line2D([0], [0], color="#555555", label="MINGO00: one curve per file, color = mean efficiency"),
               Line2D([0], [0], color="#d95f02", linestyle="--", label=f"MINGO01: single file {data_basename}")]
    axes[0, 0].legend(handles=handles, frameon=True, fontsize=8, loc="upper right")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean configured plane efficiency", shrink=0.82)
    fig.suptitle(f"Detector observables · observed TT={trigger} · gate={gate}\n"
                 "Plane z positions match [0, 90, 190, 420] mm; transverse data bounds are not recorded")
    fig.savefig(output, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_gate_metric(metrics: pd.DataFrame, output: Path) -> None:
    gates = list(GATE_NAMES)
    quantities = PLANE_QUANTITIES
    fig, axes = plt.subplots(len(TRIGGER_TYPES), len(quantities), figsize=(18, 10),
                             sharey=True, constrained_layout=True)
    for ri, trigger in enumerate(TRIGGER_TYPES):
        for ci, quantity in enumerate(quantities):
            ax = axes[ri, ci]
            subset = metrics.loc[metrics["trigger_type"].eq(trigger) & metrics["quantity"].eq(quantity)]
            grouped = [subset.loc[subset["gate"].eq(g), "jensen_shannon_distance"].dropna().to_numpy() for g in gates]
            ax.boxplot(grouped, tick_labels=["All", "Task5", "Single", "TT map"], showfliers=False)
            ax.set_title(quantity)
            ax.grid(axis="y", alpha=0.2)
            if ci == 0:
                ax.set_ylabel(f"TT={trigger}\nData-vs-sim JS distance\n(lower is closer)")
            if ri == len(TRIGGER_TYPES) - 1:
                ax.tick_params(axis="x", labelrotation=25)
    fig.suptitle("Do matched event gates improve detector-observable shape agreement?\n"
                 "Each box pools plane × simulation-file comparisons; lower JS distance means closer normalized shapes")
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)


def plot_strip_calibrations(
    histograms: pd.DataFrame, gate: str, trigger: str, output: Path,
    data_basename: str, norm: Normalize, cmap,
) -> None:
    fig, axes = plt.subplots(len(STRIP_QUANTITIES) * 4, 4, figsize=(17, 23), squeeze=False,
                             constrained_layout=True, sharex="row", sharey="row")
    for qi, quantity in enumerate(STRIP_QUANTITIES):
        edges, label = VARIABLES[quantity]
        for plane in range(1, 5):
            row_index = qi * 4 + plane - 1
            for strip in range(1, 5):
                ax = axes[row_index, strip - 1]
                subset = histograms.loc[histograms["gate"].eq(gate)
                                        & histograms["trigger_type"].eq(trigger)
                                        & histograms["level"].eq("strip")
                                        & histograms["quantity"].eq(quantity)
                                        & histograms["plane"].eq(plane)
                                        & histograms["strip"].eq(strip)]
                if str(plane) in trigger:
                    for _, curve in subset.iterrows():
                        ax.stairs(curve["simulation_hist"], edges,
                                  color=cmap(norm(curve["mean_efficiency"])), linewidth=0.9, alpha=0.68)
                    if not subset.empty:
                        ax.stairs(subset.iloc[0]["data_hist"], edges,
                                  color="#d95f02", linestyle="--", linewidth=1.5)
                else:
                    ax.set_facecolor("#eeeeee")
                    ax.text(0.5, 0.5, "plane not in TT", transform=ax.transAxes,
                            ha="center", va="center", fontsize=8, color="#666666")
                if qi == 0:
                    ax.set_title(f"Strip {strip}")
                if strip == 1:
                    ax.set_ylabel(f"P{plane} {quantity}\nFraction / bin")
                if row_index == len(STRIP_QUANTITIES) * 4 - 1:
                    ax.set_xlabel(label)
                ax.grid(alpha=0.16)
    handles = [Line2D([0], [0], color="#555555", label="MINGO00: one curve per file"),
               Line2D([0], [0], color="#d95f02", linestyle="--", label=f"MINGO01: {data_basename}")]
    axes[0, 0].legend(handles=handles, frameon=True, fontsize=8, loc="upper right")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean configured plane efficiency", shrink=0.78)
    fig.suptitle(f"Calibrated strip-channel distributions · observed TT={trigger} · gate={gate}\n"
                 "Only above-crosstalk active strips are included; simulation curves are colored by efficiency")
    fig.savefig(output, dpi=140, bbox_inches="tight")
    plt.close(fig)


def plot_strip_gate_metric(metrics: pd.DataFrame, output: Path) -> None:
    gates = list(GATE_NAMES)
    fig, axes = plt.subplots(len(TRIGGER_TYPES), len(STRIP_QUANTITIES), figsize=(14, 9),
                             sharey=True, constrained_layout=True)
    for ri, trigger in enumerate(TRIGGER_TYPES):
        for ci, quantity in enumerate(STRIP_QUANTITIES):
            ax = axes[ri, ci]
            subset = metrics.loc[metrics["level"].eq("strip") & metrics["trigger_type"].eq(trigger)
                                 & metrics["quantity"].eq(quantity)]
            grouped = [subset.loc[subset["gate"].eq(g), "jensen_shannon_distance"].dropna().to_numpy()
                       for g in gates]
            ax.boxplot(grouped, tick_labels=["All", "Task5", "Single", "TT map"], showfliers=False)
            ax.set_title(quantity)
            ax.grid(axis="y", alpha=0.2)
            if ci == 0:
                ax.set_ylabel(f"TT={trigger}\nData-vs-sim JS distance\n(lower is closer)")
            if ri == len(TRIGGER_TYPES) - 1:
                ax.tick_params(axis="x", labelrotation=25)
    fig.suptitle("Do matched gates improve calibrated strip-channel agreement?\n"
                 "Each box pools active plane/strip × simulation-file comparisons")
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    output_dir = HERE / "PLOTS"
    output_dir.mkdir(parents=True, exist_ok=True)
    sim_params = selected_simulation_params()
    if sim_params.empty:
        raise RuntimeError("No MINGO00 simulation files found for the selected geometry and angle setup.")
    data_basename = latest_data_file()
    threshold_map = load_file_crosstalk_thresholds("MINGO00", sim_params["basename"].astype(str).tolist())
    threshold_map.update(load_file_crosstalk_thresholds("MINGO01", [data_basename]))
    datasets = []
    frame, data_eff = read_real_data(data_basename)
    data_threshold, _ = threshold_map[data_basename]
    data_samples, gate_summaries = [], []
    append_dataset(frame, data_basename, "real_data", data_eff, data_threshold,
                   data_samples, gate_summaries)
    datasets.append({"source": "real_data", "basename": data_basename, "mean_efficiency": float(np.mean(data_eff)),
                     "samples": data_samples})
    for _, row in sim_params.iterrows():
        basename = str(row["basename"])
        frame, meta = angular.load_and_join(basename, extra_fit_columns=SIM_EXTRA_FIT_COLUMNS)
        eff = tuple(float(x) for x in ast.literal_eval(str(row["efficiencies"])))
        thresholds, _ = threshold_map[basename]
        samples = []
        append_dataset(frame, basename, "simulation", eff, thresholds, samples, gate_summaries)
        datasets.append({"source": "simulation", "basename": basename, "mean_efficiency": float(np.mean(eff)),
                         "samples": samples})
        print(f"Loaded {basename}: {len(frame):,} joined sidecar/fitted events; geometry={meta['geometry']}")
    histograms = materialize_histograms(datasets)
    metrics = histograms.drop(columns=["data_hist", "simulation_hist", "edges"])
    metrics.to_csv(output_dir / "detector_distribution_gate_comparison.csv", index=False, float_format="%.7g")
    metrics.groupby(["level", "quantity", "trigger_type", "plane", "gate"], as_index=False)[
        "jensen_shannon_distance"
    ].agg(median_js="median", lower_quartile_js=lambda x: x.quantile(0.25),
          upper_quartile_js=lambda x: x.quantile(0.75)).to_csv(
              output_dir / "gate_shape_distance_summary.csv", index=False, float_format="%.7g"
          )
    pd.DataFrame(gate_summaries).to_csv(output_dir / "gate_retention_by_file_trigger.csv", index=False, float_format="%.7g")
    # Save the fixed plotting definitions and geometry provenance alongside curves.
    geometry_rows = [{"source": "MINGO01 reference", "basename": data_basename,
                      **{f"z_plane_{i}_mm": GEOMETRY_Z_MM[i-1] for i in range(1, 5)},
                      "simulation_active_area_x_min_mm": -116.0, "simulation_active_area_x_max_mm": 116.0,
                      "simulation_active_area_y_min_mm": -143.5, "simulation_active_area_y_max_mm": 143.5,
                      "data_transverse_bounds_verified": False}]
    for _, row in sim_params.iterrows():
        geometry_rows.append({"source": "MINGO00 simulation", "basename": row["basename"],
                              **{f"z_plane_{i}_mm": float(row[f"z_plane_{i}"]) for i in range(1, 5)},
                              "simulation_active_area_x_min_mm": -116.0, "simulation_active_area_x_max_mm": 116.0,
                              "simulation_active_area_y_min_mm": -143.5, "simulation_active_area_y_max_mm": 143.5,
                              "data_transverse_bounds_verified": False})
    pd.DataFrame(geometry_rows).to_csv(output_dir / "detector_comparison_geometry.csv", index=False)
    sim_efficiencies = np.array([d["mean_efficiency"] for d in datasets if d["source"] == "simulation"])
    norm = Normalize(vmin=float(sim_efficiencies.min()), vmax=float(sim_efficiencies.max()))
    cmap = plt.get_cmap("viridis")
    for gate in GATE_NAMES:
        for trigger in TRIGGER_TYPES:
            plot_gate_trigger(histograms, gate, trigger,
                              output_dir / f"detector_observables_tt_{trigger}_{gate}.png",
                              data_basename, norm, cmap)
            plot_strip_calibrations(histograms, gate, trigger,
                                    output_dir / f"calibrated_strip_channels_tt_{trigger}_{gate}.png",
                                    data_basename, norm, cmap)
    plot_gate_metric(metrics, output_dir / "gate_effect_on_detector_shape_agreement.png")
    plot_strip_gate_metric(metrics, output_dir / "gate_effect_on_strip_calibration_shape_agreement.png")
    print(f"MINGO01 reference: {data_basename}; MINGO00 files: {len(sim_params)}")
    print(f"Wrote detector-level comparisons to {output_dir}")


if __name__ == "__main__":
    main()
