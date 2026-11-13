#!/usr/bin/env python3
"""Post-hoc max-charge, uniform-in-strip Y assignment and straight-track fit."""

from __future__ import annotations

import ast
import sys
import zlib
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
sys.path.insert(0, str(HERE))
import compare_detector_observables as detector  # noqa: E402
sys.path.insert(0, str(ROOT / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE"))
import analyze_angular_sky_coverage as angular  # noqa: E402
from task5_cluster_gate import load_file_crosstalk_thresholds  # noqa: E402

TRIGGERS = ("12", "23", "234")
GATES = ("no_extra_gate", "task5_at_most_2_adjacent")
Z_MM = np.asarray([0.0, 90.0, 190.0, 420.0])
Y_EDGES = np.arange(-160.0, 162.0, 2.0)
THETA_Y_EDGES = np.linspace(-80.0, 80.0, 81)
PLANE_WIDTHS = np.asarray([
    [63.0, 63.0, 63.0, 98.0],
    [98.0, 63.0, 63.0, 63.0],
    [63.0, 63.0, 63.0, 98.0],
    [98.0, 63.0, 63.0, 63.0],
])


def strip_centers(widths: np.ndarray) -> np.ndarray:
    """Same center convention as the common Task-3 y_pos helper."""
    return np.cumsum(widths) - (np.sum(widths) + widths) / 2.0


def assign_max_charge_uniform_y(frame: pd.DataFrame, basename: str) -> np.ndarray:
    """Choose the positive calibrated-Q-sum maximum and sample uniformly in that strip."""
    charge = detector.charge_matrix(frame)
    rows = len(frame)
    result = np.full((rows, 4), np.nan, dtype=float)
    seed = zlib.crc32(basename.encode("utf-8"))
    rng = np.random.default_rng(seed)
    for plane in range(4):
        q = charge[:, plane, :]
        positive_q = np.where(np.isfinite(q) & (q > 0.0), q, 0.0)
        active = positive_q.max(axis=1) > 0.0
        strip = positive_q.argmax(axis=1)
        centers = strip_centers(PLANE_WIDTHS[plane])
        chosen_center = centers[strip[active]]
        chosen_width = PLANE_WIDTHS[plane, strip[active]]
        result[active, plane] = rng.uniform(chosen_center - chosen_width / 2.0,
                                            chosen_center + chosen_width / 2.0)
    return result


def fit_y_track(ypos: np.ndarray, trigger: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fit y(z)=intercept+slope*z on the planes specified by each TT."""
    slope = np.full(len(trigger), np.nan, dtype=float)
    intercept = np.full(len(trigger), np.nan, dtype=float)
    for pattern in TRIGGERS:
        rows = np.flatnonzero(trigger == pattern)
        planes = np.asarray([int(p) - 1 for p in pattern], dtype=int)
        values = ypos[np.ix_(rows, planes)]
        valid = np.isfinite(values).all(axis=1)
        if not valid.any():
            continue
        z = Z_MM[planes]
        z_centered = z - z.mean()
        y = values[valid]
        local_slope = (y - y.mean(axis=1, keepdims=True)) @ z_centered / np.sum(z_centered ** 2)
        rows_valid = rows[valid]
        slope[rows_valid] = local_slope
        intercept[rows_valid] = y.mean(axis=1) - local_slope * z.mean()
    theta_y = np.degrees(np.arctan(slope))
    return intercept, theta_y


def sample_records(
    source: str, basename: str, mean_efficiency: float, frame: pd.DataFrame,
    ypos: np.ndarray, gates: dict[str, np.ndarray], trigger: np.ndarray,
) -> tuple[list[dict], list[dict]]:
    position_records, fit_records = [], []
    original_y = np.column_stack([pd.to_numeric(frame[f"p{p}_ypos"], errors="coerce").to_numpy(float)
                                  for p in range(1, 5)])
    _, original_theta_y = fit_y_track(original_y, trigger)
    for gate_name in GATES:
        gate = gates[gate_name]
        for tt in TRIGGERS:
            selection = gate & (trigger == tt)
            planes = [int(p) - 1 for p in tt]
            for plane in planes:
                values = ypos[selection, plane]
                original = original_y[selection, plane]
                position_records.append({"source": source, "basename": basename,
                                         "mean_efficiency": mean_efficiency, "gate": gate_name,
                                         "trigger_type": tt, "plane": plane + 1,
                                         "quantity": "max_charge_uniform_y", "values": values})
                position_records.append({"source": source, "basename": basename,
                                         "mean_efficiency": mean_efficiency, "gate": gate_name,
                                         "trigger_type": tt, "plane": plane + 1,
                                         "quantity": "stored_task3_y", "values": original})
            _, theta_y = fit_y_track(ypos, trigger)
            fit_records.append({"source": source, "basename": basename, "mean_efficiency": mean_efficiency,
                                "gate": gate_name, "trigger_type": tt,
                                "quantity": "fitted_y_slope_angle_deg", "values": theta_y[selection]})
            fit_records.append({"source": source, "basename": basename, "mean_efficiency": mean_efficiency,
                                "gate": gate_name, "trigger_type": tt,
                                "quantity": "stored_task3_y_slope_angle_deg", "values": original_theta_y[selection]})
    return position_records, fit_records


def make_counts(records: list[dict], bins: np.ndarray) -> pd.DataFrame:
    rows = []
    for record in records:
        values = record["values"]
        finite = values[np.isfinite(values)]
        counts, _ = np.histogram(finite, bins=bins)
        total = len(finite)
        for i, count in enumerate(counts):
            rows.append({**{k: v for k, v in record.items() if k != "values"},
                         "bin_min": bins[i], "bin_max": bins[i + 1], "events": int(count),
                         "total_events": total, "fraction_per_all_valid_events": count / total if total else np.nan})
    return pd.DataFrame(rows)


def plot_positions(counts: pd.DataFrame, gate: str, output: Path, data_basename: str,
                   norm: Normalize, cmap) -> None:
    fig, axes = plt.subplots(len(TRIGGERS), 4, figsize=(17, 10), sharex=True, sharey=True,
                             squeeze=False, constrained_layout=True)
    for ri, tt in enumerate(TRIGGERS):
        for ci, plane in enumerate(range(1, 5)):
            ax = axes[ri, ci]
            if str(plane) not in tt:
                ax.set_facecolor("#eeeeee")
                ax.text(0.5, 0.5, "plane not in TT", transform=ax.transAxes,
                        ha="center", va="center", fontsize=9, color="#666666")
                if ci == 0:
                    ax.set_ylabel(f"TT={tt}\nFraction of events / bin")
                if ri == len(TRIGGERS) - 1:
                    ax.set_xlabel("Assigned Y position (mm)")
                continue
            subset = counts.loc[counts["gate"].eq(gate) & counts["trigger_type"].eq(tt)
                                & counts["plane"].eq(plane)]
            edges = Y_EDGES
            for basename, group in subset.loc[(subset["source"] == "simulation")
                                               & subset["quantity"].eq("max_charge_uniform_y")].groupby("basename"):
                group = group.sort_values("bin_min")
                color = cmap(norm(float(group["mean_efficiency"].iloc[0])))
                ax.stairs(group["fraction_per_all_valid_events"], edges, color=color, lw=0.9, alpha=0.65)
            data = subset.loc[(subset["source"] == "real_data")
                              & subset["quantity"].eq("max_charge_uniform_y")].sort_values("bin_min")
            if not data.empty:
                ax.stairs(data["fraction_per_all_valid_events"], edges, color="#d95f02", lw=1.8, linestyle="--")
            orig = subset.loc[(subset["source"] == "real_data")
                              & subset["quantity"].eq("stored_task3_y")].sort_values("bin_min")
            if not orig.empty:
                ax.stairs(orig["fraction_per_all_valid_events"], edges, color="#222222", lw=1.0, linestyle=":")
            n = int(data["total_events"].max()) if not data.empty else 0
            ax.set_title(f"Plane {plane} · n(data)={n:,}")
            ax.grid(alpha=0.2)
            if ci == 0:
                ax.set_ylabel(f"TT={tt}\nFraction of events / bin")
            if ri == len(TRIGGERS) - 1:
                ax.set_xlabel("Assigned Y position (mm)")
    handles = [Line2D([0], [0], color="#555555", label="MINGO00: max-Q strip, uniform in strip"),
               Line2D([0], [0], color="#d95f02", linestyle="--", label=f"MINGO01: reassigned, {data_basename}"),
               Line2D([0], [0], color="#222222", linestyle=":", label="MINGO01 stored Task-3 Y")]
    axes[0, 0].legend(handles=handles, frameon=True, fontsize=8)
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean configured four-plane efficiency", shrink=0.85)
    fig.suptitle(f"Max-calibrated-charge strip assignment, then uniform Y within strip · gate={gate}\n"
                 "Same 63/98 mm alternating strip widths and center convention applied to both samples")
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)


def plot_fitted_y(counts: pd.DataFrame, output: Path, data_basename: str, norm: Normalize, cmap) -> None:
    fig, axes = plt.subplots(len(GATES), len(TRIGGERS), figsize=(15, 8), sharex=True, sharey=True,
                             squeeze=False, constrained_layout=True)
    for ri, gate in enumerate(GATES):
        for ci, tt in enumerate(TRIGGERS):
            ax = axes[ri, ci]
            subset = counts.loc[counts["gate"].eq(gate) & counts["trigger_type"].eq(tt)]
            uniform = subset.loc[subset["quantity"].eq("fitted_y_slope_angle_deg")]
            for basename, group in uniform.loc[uniform["source"].eq("simulation")].groupby("basename"):
                group = group.sort_values("bin_min")
                color = cmap(norm(float(group["mean_efficiency"].iloc[0])))
                ax.stairs(group["fraction_per_all_valid_events"], THETA_Y_EDGES,
                          color=color, lw=1.0, alpha=0.7)
            data = uniform.loc[uniform["source"].eq("real_data")].sort_values("bin_min")
            if not data.empty:
                ax.stairs(data["fraction_per_all_valid_events"], THETA_Y_EDGES,
                          color="#d95f02", linestyle="--", lw=1.7)
            old = subset.loc[(subset["source"].eq("real_data"))
                             & subset["quantity"].eq("stored_task3_y_slope_angle_deg")].sort_values("bin_min")
            if not old.empty:
                ax.stairs(old["fraction_per_all_valid_events"], THETA_Y_EDGES,
                          color="#222222", linestyle=":", lw=1.0)
            ax.set_title(f"TT={tt} · {gate}")
            ax.grid(alpha=0.2)
            if ci == 0:
                ax.set_ylabel("Fraction / bin")
            if ri == len(GATES) - 1:
                ax.set_xlabel("Fitted Y-slope angle (degrees)")
    axes[0, 0].legend(handles=[Line2D([0], [0], color="#555555", label="MINGO00: one curve per file"),
                               Line2D([0], [0], color="#d95f02", linestyle="--",
                                      label=f"MINGO01 reassigned: {data_basename}"),
                               Line2D([0], [0], color="#222222", linestyle=":", label="MINGO01 stored Task-3 Y")],
                      frameon=True, fontsize=8)
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean configured four-plane efficiency", shrink=0.85)
    fig.suptitle("Straight-line fits to max-charge/uniform Y positions across the triggered planes")
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    output_dir = HERE / "PLOTS"
    output_dir.mkdir(parents=True, exist_ok=True)
    data_basename = detector.latest_data_file()
    params = detector.selected_simulation_params()
    thresholds = load_file_crosstalk_thresholds("MINGO00", params["basename"].astype(str).tolist())
    thresholds.update(load_file_crosstalk_thresholds("MINGO01", [data_basename]))
    datasets = []
    data, data_eff = detector.read_real_data(data_basename)
    datasets.append(("real_data", data_basename, float(np.mean(data_eff)), data, data_eff))
    for _, row in params.iterrows():
        basename = str(row["basename"])
        frame, metadata = angular.load_and_join(basename, extra_fit_columns=detector.SIM_EXTRA_FIT_COLUMNS)
        eff = tuple(float(v) for v in ast.literal_eval(str(row["efficiencies"])))
        datasets.append(("simulation", basename, float(np.mean(eff)), frame, eff))
        print(f"Loaded {basename}: z={metadata['geometry']}")
    position_records, fit_records = [], []
    for source, basename, mean_eff, frame, efficiencies in datasets:
        if source == "simulation":
            trigger = frame["tt_observed"].fillna("none").astype(str).to_numpy()
        else:
            trigger = frame["tt_normalized"].fillna("none").astype(str).to_numpy()
        threshold_values, _ = thresholds[basename]
        gate_by_name = detector.gate_masks(frame, threshold_values, trigger)
        y_assigned = assign_max_charge_uniform_y(frame, basename)
        p_records, f_records = sample_records(source, basename, mean_eff, frame, y_assigned,
                                             gate_by_name, trigger)
        position_records.extend(p_records)
        fit_records.extend(f_records)
    positions = make_counts(position_records, Y_EDGES)
    fits = make_counts(fit_records, THETA_Y_EDGES)
    positions.to_csv(output_dir / "max_charge_uniform_y_distributions.csv", index=False, float_format="%.7g")
    fits.to_csv(output_dir / "max_charge_uniform_y_track_fits.csv", index=False, float_format="%.7g")
    comparison_metrics = []
    for gate in GATES:
        for tt in TRIGGERS:
            for plane in map(int, tt):
                d = next(x for x in position_records if x["source"] == "real_data" and x["gate"] == gate
                         and x["trigger_type"] == tt and x["plane"] == plane
                         and x["quantity"] == "max_charge_uniform_y")
                d_old = next(x for x in position_records if x["source"] == "real_data" and x["gate"] == gate
                             and x["trigger_type"] == tt and x["plane"] == plane
                             and x["quantity"] == "stored_task3_y")
                js_old, _, _, _ = detector.summarize_hist(d_old["values"], d["values"], Y_EDGES)
                for sim in [x for x in position_records if x["source"] == "simulation" and x["gate"] == gate
                            and x["trigger_type"] == tt and x["plane"] == plane
                            and x["quantity"] == "max_charge_uniform_y"]:
                    js, w1, dflow, sflow = detector.summarize_hist(d["values"], sim["values"], Y_EDGES)
                    comparison_metrics.append({"gate": gate, "trigger_type": tt, "plane": plane,
                                              "data_basename": data_basename, "simulation_basename": sim["basename"],
                                              "mean_efficiency": sim["mean_efficiency"],
                                              "data_events": int(np.isfinite(d["values"]).sum()),
                                              "simulation_events": int(np.isfinite(sim["values"]).sum()),
                                              "data_uniform_vs_stored_y_js": js_old,
                                              "data_vs_sim_uniform_y_js": js,
                                              "data_vs_sim_uniform_y_wasserstein_mm": w1,
                                              "data_underflow_fraction": dflow[0], "data_overflow_fraction": dflow[1],
                                              "simulation_underflow_fraction": sflow[0],
                                              "simulation_overflow_fraction": sflow[1]})
    pd.DataFrame(comparison_metrics).to_csv(output_dir / "max_charge_uniform_y_shape_metrics.csv",
                                            index=False, float_format="%.7g")
    fit_metrics = []
    for gate in GATES:
        for tt in TRIGGERS:
            data_new = next(x for x in fit_records if x["source"] == "real_data" and x["gate"] == gate
                            and x["trigger_type"] == tt and x["quantity"] == "fitted_y_slope_angle_deg")
            data_old = next(x for x in fit_records if x["source"] == "real_data" and x["gate"] == gate
                            and x["trigger_type"] == tt and x["quantity"] == "stored_task3_y_slope_angle_deg")
            old_js, _, _, _ = detector.summarize_hist(data_old["values"], data_new["values"], THETA_Y_EDGES)
            for sim in [x for x in fit_records if x["source"] == "simulation" and x["gate"] == gate
                        and x["trigger_type"] == tt and x["quantity"] == "fitted_y_slope_angle_deg"]:
                js, w1, dflow, sflow = detector.summarize_hist(data_new["values"], sim["values"], THETA_Y_EDGES)
                fit_metrics.append({"gate": gate, "trigger_type": tt, "data_basename": data_basename,
                                    "simulation_basename": sim["basename"],
                                    "mean_efficiency": sim["mean_efficiency"],
                                    "data_fit_events": int(np.isfinite(data_new["values"]).sum()),
                                    "simulation_fit_events": int(np.isfinite(sim["values"]).sum()),
                                    "data_uniform_vs_stored_fit_js": old_js,
                                    "data_vs_sim_uniform_fit_js": js,
                                    "data_vs_sim_uniform_fit_wasserstein_deg": w1,
                                    "data_underflow_fraction": dflow[0], "data_overflow_fraction": dflow[1],
                                    "simulation_underflow_fraction": sflow[0],
                                    "simulation_overflow_fraction": sflow[1]})
    pd.DataFrame(fit_metrics).to_csv(output_dir / "max_charge_uniform_y_fit_metrics.csv",
                                     index=False, float_format="%.7g")
    efficiency_values = np.array([d[2] for d in datasets if d[0] == "simulation"])
    norm = Normalize(vmin=float(efficiency_values.min()), vmax=float(efficiency_values.max()))
    cmap = plt.get_cmap("viridis")
    for gate in GATES:
        plot_positions(positions, gate, output_dir / f"max_charge_uniform_y_positions_{gate}.png",
                       data_basename, norm, cmap)
    plot_fitted_y(fits, output_dir / "max_charge_uniform_y_straight_line_fits.png",
                  data_basename, norm, cmap)
    print(f"MINGO01 reference: {data_basename}; MINGO00 files: {len(params)}")
    print(f"Wrote uniform-Y assignment comparison to {output_dir}")


if __name__ == "__main__":
    main()
