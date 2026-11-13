#!/usr/bin/env python3
"""Compare recorded trigger-class proportions for MINGO01 and MINGO02."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.spatial.distance import jensenshannon


ROOT = Path(__file__).resolve().parents[4]
STATIONS = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
OUT = Path(__file__).resolve().parent
COHORTS = {
    "MINGO01": {
        "data": ("MINGO01", "mi0126314063710"),
        "simulations": [
            ("MINGO00", "mi0007241000000"),
            ("MINGO00", "mi0007257000000"),
            ("MINGO00", "mi0007217000000"),
            ("MINGO00", "mi0007227000000"),
        ],
    },
    "MINGO02": {
        "data": ("MINGO02", "mi0226309011801"),
        "simulations": [
            ("MINGO00", "mi0007233000000"),
            ("MINGO00", "mi0007253000000"),
            ("MINGO00", "mi0007208000000"),
            ("MINGO00", "mi0007239000000"),
        ],
    },
}


def raw_file(station: str, basename: str) -> Path:
    return (
        STATIONS
        / station
        / "STAGE_1/EVENT_DATA/STEP_1/TASK_1/INPUT_FILES/COMPLETED_DIRECTORY"
        / f"raw_{basename}.parquet"
    )


def class_label(value: object) -> str:
    if pd.isna(value):
        return "missing"
    return str(int(value))


def contains_planes_12(label: str) -> bool:
    return "1" in label and "2" in label


def main() -> None:
    detailed_rows: list[dict[str, object]] = []
    aggregate_rows: list[dict[str, object]] = []
    js_rows: list[dict[str, object]] = []
    mask_validation_rows: list[dict[str, object]] = []
    multiplicity_rows: list[dict[str, object]] = []

    for station_name, cohort in COHORTS.items():
        datasets = [("data", *cohort["data"])] + [
            ("simulation", *item) for item in cohort["simulations"]
        ]
        counts_by_source: dict[str, dict[str, int]] = {}
        totals: dict[str, int] = {}
        for kind, station, basename in datasets:
            raw = pd.read_parquet(
                raw_file(station, basename),
                columns=["tt_task0_acq", "topology_task1_channel"],
            )
            labels = raw["tt_task0_acq"].map(class_label)
            counts = labels.value_counts().to_dict()
            counts_by_source[basename] = {str(k): int(v) for k, v in counts.items()}
            totals[basename] = len(raw)
            masks = raw["topology_task1_channel"].fillna("").astype(str).to_numpy()
            if not all(len(mask) == 32 for mask in masks):
                raise ValueError(f"Expected 32-bit topology masks for {basename}")
            bits = np.fromiter((char == "1" for row in masks for char in row), dtype=np.uint8)
            bits = bits.reshape(len(masks), 32)
            for plane in range(1, 5):
                mask_plane_active = bits[:, (plane - 1) * 8 : plane * 8].any(axis=1)
                class_plane_active = labels.str.contains(str(plane)).to_numpy(dtype=bool)
                mask_validation_rows.append({
                    "comparison_station": station_name,
                    "source_kind": kind,
                    "station": station,
                    "basename": basename,
                    "plane": plane,
                    "events": len(raw),
                    "class_plane_active_events": int(class_plane_active.sum()),
                    "endpoint_mask_plane_active_events": int(mask_plane_active.sum()),
                    "agreement_fraction": float(np.mean(class_plane_active == mask_plane_active)),
                    "class_only_events": int(np.sum(class_plane_active & ~mask_plane_active)),
                    "mask_only_events": int(np.sum(mask_plane_active & ~class_plane_active)),
                })
            for label, count in sorted(counts_by_source[basename].items()):
                detailed_rows.append({
                    "comparison_station": station_name,
                    "source_kind": kind,
                    "station": station,
                    "basename": basename,
                    "total_events": len(raw),
                    "trigger_class": label,
                    "events": count,
                    "fraction_of_all_events": count / len(raw) if len(raw) else np.nan,
                    "plane_multiplicity": len(label) if label.isdigit() else np.nan,
                    "class_contains_planes_1_and_2": contains_planes_12(label),
                })

        all_classes = sorted({
            label for per_source in counts_by_source.values() for label in per_source
        })
        data_name = cohort["data"][1]
        simulation_names = [name for _, name in cohort["simulations"]]
        for label in all_classes:
            data_count = counts_by_source[data_name].get(label, 0)
            data_fraction = data_count / totals[data_name]
            sim_fractions = [
                counts_by_source[name].get(label, 0) / totals[name]
                for name in simulation_names
            ]
            aggregate_rows.append({
                "comparison_station": station_name,
                "trigger_class": label,
                "class_contains_planes_1_and_2": contains_planes_12(label),
                "data_basename": data_name,
                "data_total_events": totals[data_name],
                "data_events": data_count,
                "data_fraction_of_all_events": data_fraction,
                "simulation_mean_fraction": float(np.mean(sim_fractions)),
                "simulation_min_fraction": float(np.min(sim_fractions)),
                "simulation_max_fraction": float(np.max(sim_fractions)),
                "data_minus_simulation_mean_percentage_points": 100 * (data_fraction - float(np.mean(sim_fractions))),
                "simulation_basenames": "+".join(simulation_names),
            })

        labels = all_classes
        data_distribution = np.asarray(
            [counts_by_source[data_name].get(label, 0) / totals[data_name] for label in labels]
        )
        for sim_name in simulation_names:
            sim_distribution = np.asarray(
                [counts_by_source[sim_name].get(label, 0) / totals[sim_name] for label in labels]
            )
            js_rows.append({
                "comparison_station": station_name,
                "data_basename": data_name,
                "simulation_basename": sim_name,
                "trigger_class_js_distance": float(jensenshannon(data_distribution, sim_distribution)),
            })

        exact12_data = counts_by_source[data_name].get("12", 0)
        inclusive12_data = sum(
            n for label, n in counts_by_source[data_name].items() if contains_planes_12(label)
        )
        sim_exact = [counts_by_source[n].get("12", 0) / totals[n] for n in simulation_names]
        sim_inclusive = [
            sum(n for label, n in counts_by_source[name].items() if contains_planes_12(label)) / totals[name]
            for name in simulation_names
        ]
        aggregate_rows.append({
            "comparison_station": station_name,
            "trigger_class": "AGGREGATE_exact_TT12",
            "class_contains_planes_1_and_2": True,
            "data_basename": data_name,
            "data_total_events": totals[data_name],
            "data_events": exact12_data,
            "data_fraction_of_all_events": exact12_data / totals[data_name],
            "simulation_mean_fraction": float(np.mean(sim_exact)),
            "simulation_min_fraction": float(np.min(sim_exact)),
            "simulation_max_fraction": float(np.max(sim_exact)),
            "data_minus_simulation_mean_percentage_points": 100 * (exact12_data / totals[data_name] - float(np.mean(sim_exact))),
            "simulation_basenames": "+".join(simulation_names),
        })

        for multiplicity in (2, 3, 4):
            class_subset = [label for label in all_classes if label.isdigit() and len(label) == multiplicity]
            data_count = sum(counts_by_source[data_name].get(label, 0) for label in class_subset)
            sim_fractions = [
                sum(counts_by_source[name].get(label, 0) for label in class_subset) / totals[name]
                for name in simulation_names
            ]
            multiplicity_rows.append({
                "comparison_station": station_name,
                "category": f"{multiplicity}_active_planes",
                "data_basename": data_name,
                "data_total_events": totals[data_name],
                "data_events": data_count,
                "data_fraction_of_all_events": data_count / totals[data_name],
                "simulation_mean_fraction": float(np.mean(sim_fractions)),
                "simulation_min_fraction": float(np.min(sim_fractions)),
                "simulation_max_fraction": float(np.max(sim_fractions)),
                "data_minus_simulation_mean_percentage_points": 100 * (data_count / totals[data_name] - float(np.mean(sim_fractions))),
                "simulation_basenames": "+".join(simulation_names),
            })
        data_mean_multiplicity = sum(
            len(label) * count for label, count in counts_by_source[data_name].items() if label.isdigit()
        ) / totals[data_name]
        sim_mean_multiplicities = [
            sum(len(label) * count for label, count in counts_by_source[name].items() if label.isdigit()) / totals[name]
            for name in simulation_names
        ]
        multiplicity_rows.append({
            "comparison_station": station_name,
            "category": "mean_planes_per_recorded_event",
            "data_basename": data_name,
            "data_total_events": totals[data_name],
            "data_events": np.nan,
            "data_fraction_of_all_events": data_mean_multiplicity,
            "simulation_mean_fraction": float(np.mean(sim_mean_multiplicities)),
            "simulation_min_fraction": float(np.min(sim_mean_multiplicities)),
            "simulation_max_fraction": float(np.max(sim_mean_multiplicities)),
            "data_minus_simulation_mean_percentage_points": data_mean_multiplicity - float(np.mean(sim_mean_multiplicities)),
            "simulation_basenames": "+".join(simulation_names),
        })
        aggregate_rows.append({
            "comparison_station": station_name,
            "trigger_class": "AGGREGATE_TT_classes_containing_1_and_2",
            "class_contains_planes_1_and_2": True,
            "data_basename": data_name,
            "data_total_events": totals[data_name],
            "data_events": inclusive12_data,
            "data_fraction_of_all_events": inclusive12_data / totals[data_name],
            "simulation_mean_fraction": float(np.mean(sim_inclusive)),
            "simulation_min_fraction": float(np.min(sim_inclusive)),
            "simulation_max_fraction": float(np.max(sim_inclusive)),
            "data_minus_simulation_mean_percentage_points": 100 * (inclusive12_data / totals[data_name] - float(np.mean(sim_inclusive))),
            "simulation_basenames": "+".join(simulation_names),
        })
        aggregate_rows.append({
            "comparison_station": station_name,
            "trigger_class": "AGGREGATE_exact_TT12_share_within_12_containing",
            "class_contains_planes_1_and_2": True,
            "data_basename": data_name,
            "data_total_events": totals[data_name],
            "data_events": exact12_data,
            "data_fraction_of_all_events": exact12_data / inclusive12_data if inclusive12_data else np.nan,
            "simulation_mean_fraction": float(np.mean([
                counts_by_source[name].get("12", 0)
                / sum(n for label, n in counts_by_source[name].items() if contains_planes_12(label))
                for name in simulation_names
            ])),
            "simulation_min_fraction": float(np.min([
                counts_by_source[name].get("12", 0)
                / sum(n for label, n in counts_by_source[name].items() if contains_planes_12(label))
                for name in simulation_names
            ])),
            "simulation_max_fraction": float(np.max([
                counts_by_source[name].get("12", 0)
                / sum(n for label, n in counts_by_source[name].items() if contains_planes_12(label))
                for name in simulation_names
            ])),
            "data_minus_simulation_mean_percentage_points": 100 * (
                exact12_data / inclusive12_data
                - float(np.mean([
                    counts_by_source[name].get("12", 0)
                    / sum(n for label, n in counts_by_source[name].items() if contains_planes_12(label))
                    for name in simulation_names
                ]))
            ),
            "simulation_basenames": "+".join(simulation_names),
        })

    pd.DataFrame(detailed_rows).to_csv(OUT / "tt_class_proportions_by_source.csv", index=False)
    pd.DataFrame(aggregate_rows).to_csv(OUT / "tt_class_proportions_summary.csv", index=False)
    pd.DataFrame(js_rows).to_csv(OUT / "tt_class_proportions_js.csv", index=False)
    pd.DataFrame(mask_validation_rows).to_csv(OUT / "tt_class_plane_mask_validation.csv", index=False)
    pd.DataFrame(multiplicity_rows).to_csv(OUT / "tt_plane_multiplicity_summary.csv", index=False)

    detail = pd.DataFrame(detailed_rows)
    classes = sorted(
        detail["trigger_class"].unique(),
        key=lambda label: (len(label), label),
    )
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True, constrained_layout=True)
    for ax, station_name in zip(axes, COHORTS):
        station_rows = detail.loc[
            (detail["comparison_station"] == station_name)
            & (detail["source_kind"] == "simulation")
        ]
        data_rows = detail.loc[
            (detail["comparison_station"] == station_name)
            & (detail["source_kind"] == "data")
        ].set_index("trigger_class")
        means, minima, maxima, data_percent = [], [], [], []
        for label in classes:
            sim_values = station_rows.loc[
                station_rows["trigger_class"].eq(label), "fraction_of_all_events"
            ].to_numpy(dtype=float)
            means.append(float(np.mean(sim_values)) * 100)
            minima.append(float(np.min(sim_values)) * 100)
            maxima.append(float(np.max(sim_values)) * 100)
            data_percent.append(
                float(data_rows.loc[label, "fraction_of_all_events"]) * 100
                if label in data_rows.index else 0.0
            )
        x = np.arange(len(classes))
        ax.bar(x - 0.19, data_percent, width=0.38, label="Data", color="#277da1")
        ax.bar(x + 0.19, means, width=0.38, label="Simulation mean", color="#f9c74f")
        ax.errorbar(
            x + 0.19,
            means,
            yerr=[np.asarray(means) - np.asarray(minima), np.asarray(maxima) - np.asarray(means)],
            fmt="none",
            ecolor="#333333",
            capsize=3,
            linewidth=1,
            label="Simulation range",
        )
        data_name = COHORTS[station_name]["data"][1]
        ax.set_title(f"{station_name} — {data_name}; 4 selected simulations")
        ax.set_ylabel("Share of all recorded events (%)")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(ncols=3, frameon=False, loc="upper right")
    axes[-1].set_xticks(np.arange(len(classes)), classes)
    axes[-1].set_xlabel("Recorded TT class")
    fig.suptitle("Trigger-class composition: data versus selected simulations", fontsize=14)
    fig.savefig(OUT / "tt_class_proportions_comparison.png", dpi=180)
    plt.close(fig)

    summary = pd.DataFrame(aggregate_rows)
    focus = summary[summary.trigger_class.str.startswith("AGGREGATE_")]
    print(focus[["comparison_station", "trigger_class", "data_total_events", "data_events",
                 "data_fraction_of_all_events", "simulation_mean_fraction", "simulation_min_fraction",
                 "simulation_max_fraction", "data_minus_simulation_mean_percentage_points"]].to_string(index=False))
    print("class-composition JS distances:")
    print(pd.DataFrame(js_rows).to_string(index=False))
    print("plane multiplicity:")
    print(pd.DataFrame(multiplicity_rows).to_string(index=False))
    print("class digit versus plane endpoint mask agreement:")
    print(pd.DataFrame(mask_validation_rows).groupby(["comparison_station", "source_kind"])["agreement_fraction"].agg(["min", "max"]).to_string())


if __name__ == "__main__":
    main()
