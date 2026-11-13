#!/usr/bin/env python3
"""Quantify TT12 impact from omitting one endpoint or strip from a plane OR."""

from __future__ import annotations

from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon


ROOT = Path(__file__).resolve().parents[4]
STATIONS = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
SIDECARS = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/FILES_SIDECARS"
OUT = Path(__file__).resolve().parent
DATA = ("MINGO01", "mi0126314063710")
SIMULATIONS = [
    ("MINGO00", "mi0007241000000"),
    ("MINGO00", "mi0007257000000"),
    ("MINGO00", "mi0007217000000"),
    ("MINGO00", "mi0007227000000"),
]
OBSERVABLES = ("event_theta", "event_phi", "event_x", "event_y")
GENERATED = ("Theta_gen", "Phi_gen", "X_gen", "Y_gen")
NBINS = 60
PLANE_MASK = 0xFF

ENDPOINTS = [
    (plane, strip, end)
    for plane in (1, 2)
    for strip in range(1, 5)
    for end in ("F", "B")
]
ENDPOINT_LABELS = [f"P{plane}S{strip}{end}" for plane, strip, end in ENDPOINTS]


def station_file(station: str, task: str, prefix: str, basename: str) -> Path:
    return (
        STATIONS
        / station
        / "STAGE_1/EVENT_DATA/STEP_1"
        / task
        / "INPUT_FILES/COMPLETED_DIRECTORY"
        / f"{prefix}_{basename}.parquet"
    )


def load_source(kind: str, station: str, basename: str) -> pd.DataFrame:
    raw = pd.read_parquet(
        station_file(station, "TASK_1", "raw", basename),
        columns=["event_id", "tt_task0_acq", "topology_task1_channel"],
    )
    fitted = pd.read_parquet(
        station_file(station, "TASK_5", "fitted", basename),
        columns=["event_id", *OBSERVABLES],
    )
    frame = raw.merge(fitted, on="event_id", how="inner", validate="one_to_one")
    masks = frame["topology_task1_channel"].fillna("").astype(str).to_numpy()
    if not all(len(value) == 32 for value in masks):
        raise ValueError(f"Expected 32-bit channel masks in {basename}")
    bits = np.fromiter((char == "1" for row in masks for char in row), dtype=np.uint8)
    bits = bits.reshape(len(masks), 32)[:, :16]
    powers = 1 << np.arange(16, dtype=np.uint32)
    frame["channel_code"] = bits @ powers
    code = frame["tt_task0_acq"].astype("Int64").astype(str)
    frame["inclusive_tt12"] = (
        code.str.contains("1") & code.str.contains("2")
    ).to_numpy(dtype=bool)
    frame["exact_tt12"] = frame["tt_task0_acq"].eq(12).to_numpy(dtype=bool)
    if kind == "simulation":
        sidecar = pd.read_parquet(
            SIDECARS / f"sidecar_{basename}.parquet",
            columns=["event_id", *GENERATED],
        )
        frame = frame.merge(sidecar, on="event_id", how="left", validate="one_to_one")
        if frame[list(GENERATED)].isna().any().any():
            raise ValueError(f"Generated truth missing from sidecar {basename}")
    return frame


def js_distance(data: np.ndarray, simulation: np.ndarray, edges: np.ndarray) -> float:
    data = data[np.isfinite(data)]
    simulation = simulation[np.isfinite(simulation)]
    if not len(data) or not len(simulation):
        return float("nan")
    h_data = np.histogram(data, bins=edges)[0]
    h_sim = np.histogram(simulation, bins=edges)[0]
    return float(jensenshannon(h_data, h_sim))


def candidate_masks() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index, label in enumerate(ENDPOINT_LABELS):
        plane = 1 if index < 8 else 2
        local_bit = index if plane == 1 else index - 8
        p1_mask = PLANE_MASK ^ (1 << local_bit) if plane == 1 else PLANE_MASK
        p2_mask = PLANE_MASK ^ (1 << local_bit) if plane == 2 else PLANE_MASK
        rows.append({
            "candidate": f"omit_endpoint_{label}",
            "omitted_inputs": label,
            "p1_mask": p1_mask,
            "p2_mask": p2_mask,
            "case": "single_endpoint_omission",
        })
    for plane in (1, 2):
        for strip in range(1, 5):
            local_strip = strip - 1
            strip_mask = PLANE_MASK ^ (0b11 << (2 * local_strip))
            rows.append({
                "candidate": f"omit_P{plane}S{strip}_both_ends",
                "omitted_inputs": f"P{plane}S{strip}F+P{plane}S{strip}B",
                "p1_mask": strip_mask if plane == 1 else PLANE_MASK,
                "p2_mask": strip_mask if plane == 2 else PLANE_MASK,
                "case": "single_strip_omission",
            })
    for p1_local, p2_local in product(range(8), repeat=2):
        p1_label = ENDPOINT_LABELS[p1_local]
        p2_label = ENDPOINT_LABELS[8 + p2_local]
        rows.append({
            "candidate": f"omit_{p1_label}_and_{p2_label}",
            "omitted_inputs": f"{p1_label}+{p2_label}",
            "p1_mask": PLANE_MASK ^ (1 << p1_local),
            "p2_mask": PLANE_MASK ^ (1 << p2_local),
            "case": "one_endpoint_omitted_per_plane",
        })
    return rows


def selected(frame: pd.DataFrame, scope: str, p1_mask: int, p2_mask: int) -> np.ndarray:
    pool = frame[scope].to_numpy(dtype=bool)
    code = frame["channel_code"].to_numpy(dtype=np.uint32)
    return pool & ((code & p1_mask) != 0) & ((code & (p2_mask << 8)) != 0)


def main() -> None:
    data = load_source("data", *DATA)
    simulations = [load_source("simulation", *item) for item in SIMULATIONS]
    sources = [data, *simulations]
    candidates = candidate_masks()
    result_rows: list[dict[str, object]] = []
    truth_rows: list[dict[str, object]] = []

    for scope in ("exact_tt12", "inclusive_tt12"):
        base_frames = [source.loc[source[scope]] for source in sources]
        edge_map: dict[str, np.ndarray] = {}
        for observable in OBSERVABLES:
            values = np.concatenate(
                [frame[observable].to_numpy(dtype=float) for frame in base_frames]
            )
            values = values[np.isfinite(values)]
            low, high = np.quantile(values, [0.005, 0.995])
            if low == high:
                low, high = low - 0.5, high + 0.5
            edge_map[observable] = np.concatenate(
                ([-np.inf], np.linspace(low, high, NBINS + 1), [np.inf])
            )

        baseline: dict[tuple[int, str], float] = {}
        for sim_index, simulation in enumerate(simulations):
            data_base = base_frames[0]
            sim_base = base_frames[sim_index + 1]
            for observable in OBSERVABLES:
                baseline[(sim_index, observable)] = js_distance(
                    data_base[observable].to_numpy(dtype=float),
                    sim_base[observable].to_numpy(dtype=float),
                    edge_map[observable],
                )

        for candidate in candidates:
            p1_mask = int(candidate["p1_mask"])
            p2_mask = int(candidate["p2_mask"])
            selections = [
                selected(source, scope, p1_mask, p2_mask) for source in sources
            ]
            selected_frames = [
                source.loc[selection] for source, selection in zip(sources, selections)
            ]
            paired_scores: list[float] = []
            simulation_only_scores: list[float] = []
            record: dict[str, object] = {
                **candidate,
                "sample_scope": scope,
                "data_pool_events": len(base_frames[0]),
                "data_selected_events": len(selected_frames[0]),
                "data_acceptance": len(selected_frames[0]) / len(base_frames[0]),
            }
            for sim_index, (simulation, selected_sim) in enumerate(
                zip(simulations, selected_frames[1:])
            ):
                base = base_frames[sim_index + 1]
                record[f"{SIMULATIONS[sim_index][1]}_pool_events"] = len(base)
                record[f"{SIMULATIONS[sim_index][1]}_selected_events"] = len(selected_sim)
                acceptance = len(selected_sim) / len(base)
                record[f"{SIMULATIONS[sim_index][1]}_acceptance"] = acceptance
                record[f"{SIMULATIONS[sim_index][1]}_lost_events"] = len(base) - len(selected_sim)
                sim_paired: list[float] = []
                sim_fixed: list[float] = []
                for observable in OBSERVABLES:
                    edges = edge_map[observable]
                    score_paired = js_distance(
                        selected_frames[0][observable].to_numpy(dtype=float),
                        selected_sim[observable].to_numpy(dtype=float),
                        edges,
                    )
                    score_fixed = js_distance(
                        base_frames[0][observable].to_numpy(dtype=float),
                        selected_sim[observable].to_numpy(dtype=float),
                        edges,
                    )
                    record[f"{SIMULATIONS[sim_index][1]}_{observable}_paired_js"] = score_paired
                    record[f"{SIMULATIONS[sim_index][1]}_{observable}_fixed_data_js"] = score_fixed
                    sim_paired.append(score_paired)
                    sim_fixed.append(score_fixed)
                    if np.isfinite(score_paired):
                        paired_scores.append(score_paired)
                    if np.isfinite(score_fixed):
                        simulation_only_scores.append(score_fixed)
                record[f"{SIMULATIONS[sim_index][1]}_median_paired_js"] = float(np.median(sim_paired))
                record[f"{SIMULATIONS[sim_index][1]}_median_fixed_data_js"] = float(np.median(sim_fixed))
                for variable in GENERATED:
                    vals = selected_sim[variable].to_numpy(dtype=float)
                    vals = vals[np.isfinite(vals)]
                    truth_rows.append({
                        "candidate": candidate["candidate"],
                        "omitted_inputs": candidate["omitted_inputs"],
                        "sample_scope": scope,
                        "simulation": SIMULATIONS[sim_index][1],
                        "selected_events": len(selected_sim),
                        "generated_variable": variable,
                        "mean": float(np.mean(vals)) if len(vals) else np.nan,
                        "median": float(np.median(vals)) if len(vals) else np.nan,
                        "q16": float(np.quantile(vals, 0.16)) if len(vals) else np.nan,
                        "q84": float(np.quantile(vals, 0.84)) if len(vals) else np.nan,
                    })
            record["median_paired_js_all_simulations_observables"] = float(np.median(paired_scores))
            record["median_fixed_data_js_all_simulations_observables"] = float(np.median(simulation_only_scores))
            record["baseline_median_js_all_simulations_observables"] = float(
                np.median(list(baseline.values()))
            )
            result_rows.append(record)

    results = pd.DataFrame(result_rows)
    results.to_csv(OUT / "tt12_omitted_channel_scan.csv", index=False)
    pd.DataFrame(truth_rows).to_csv(OUT / "tt12_omitted_channel_truth.csv", index=False)

    endpoint_only = results.loc[results["case"].eq("single_endpoint_omission")]
    p2s4f = endpoint_only.loc[
        endpoint_only["candidate"].eq("omit_endpoint_P2S4F")
    ]
    print("single P2S4F endpoint omission:")
    print(p2s4f[["sample_scope", "data_pool_events", "data_selected_events", "data_acceptance",
                 "mi0007241000000_acceptance", "mi0007257000000_acceptance",
                 "mi0007217000000_acceptance", "mi0007227000000_acceptance",
                 "median_paired_js_all_simulations_observables",
                 "baseline_median_js_all_simulations_observables"]].to_string(index=False))
    print("lowest acceptance leave-one-endpoint rows:")
    print(endpoint_only.sort_values("data_acceptance").head(10)[
        ["candidate", "sample_scope", "data_acceptance", "mi0007241000000_acceptance",
         "mi0007257000000_acceptance", "mi0007217000000_acceptance", "mi0007227000000_acceptance",
         "median_paired_js_all_simulations_observables",
         "baseline_median_js_all_simulations_observables"]
    ].to_string(index=False))


if __name__ == "__main__":
    main()
