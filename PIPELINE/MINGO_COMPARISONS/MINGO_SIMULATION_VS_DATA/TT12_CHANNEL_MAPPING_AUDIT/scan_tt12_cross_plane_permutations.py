#!/usr/bin/env python3
"""Test balanced reassignment of P1/P2 endpoint inputs for exact TT12 samples.

Each candidate assigns 8 of the 16 endpoint bits to coincidence input A and the
other 8 to input B, then requires at least one active endpoint in each group.
The data reference stays fixed at its recorded exact-TT12 sample; candidate
selection is applied to simulation events already recorded as exact TT12.
"""

from __future__ import annotations

from itertools import combinations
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
ALL_MASK = (1 << 16) - 1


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
    frame = frame.loc[frame["tt_task0_acq"].eq(12)].reset_index(drop=True)
    strings = frame["topology_task1_channel"].fillna("").astype(str).to_numpy()
    if not all(len(value) == 32 for value in strings):
        raise ValueError(f"Expected 32-bit topology mask in {basename}")
    bit_matrix = np.fromiter(
        (char == "1" for row in strings for char in row), dtype=np.uint8
    ).reshape(len(strings), 32)
    # Bit 0 is the first (leftmost) stored topology position; labels below use
    # that same topology order directly.
    powers = (1 << np.arange(16, dtype=np.uint32))
    frame["channel_code"] = bit_matrix[:, :16] @ powers
    if kind == "simulation":
        sidecar = pd.read_parquet(
            SIDECARS / f"sidecar_{basename}.parquet",
            columns=["event_id", *GENERATED],
        )
        frame = frame.merge(sidecar, on="event_id", how="left", validate="one_to_one")
        if frame[list(GENERATED)].isna().any().any():
            raise ValueError(f"Simulation sidecar truth missing for {basename}")
    return frame


def histogram_edges(frames: list[pd.DataFrame], variable: str) -> np.ndarray:
    arrays = [frame[variable].to_numpy(dtype=float) for frame in frames]
    values = np.concatenate(arrays)
    values = values[np.isfinite(values)]
    low, high = np.quantile(values, [0.005, 0.995])
    if low == high:
        low, high = low - 0.5, high + 0.5
    return np.concatenate(([-np.inf], np.linspace(low, high, NBINS + 1), [np.inf]))


def code_histograms(frame: pd.DataFrame, variable: str, edges: np.ndarray) -> np.ndarray:
    """Histogram each 16-bit endpoint response code, then subset-zeta transform."""
    values = frame[variable].to_numpy(dtype=float)
    finite = np.isfinite(values)
    bins = np.searchsorted(edges[1:-1], values[finite], side="right")
    hist = np.zeros((1 << 16, NBINS + 2), dtype=np.int64)
    np.add.at(hist, (frame.loc[finite, "channel_code"].to_numpy(dtype=np.uint32), bins), 1)
    indices = np.arange(1 << 16, dtype=np.uint32)
    for bit in range(16):
        flag = 1 << bit
        lower = indices[(indices & flag) == 0]
        hist[lower | flag] += hist[lower]
    return hist


def selected_histograms(zeta: np.ndarray, masks: np.ndarray) -> np.ndarray:
    complements = ALL_MASK ^ masks
    # Exclude codes with no endpoint in either required group, then add empty code back.
    return zeta[ALL_MASK] - zeta[complements] - zeta[masks] + zeta[0]


def distances(data_hist: np.ndarray, candidate_hists: np.ndarray) -> np.ndarray:
    return np.asarray(
        [jensenshannon(data_hist, candidate) for candidate in candidate_hists],
        dtype=float,
    )


def labels(mask: int) -> str:
    # Mask bit 15 is the first character in the stored topology string.
    channel_names = [f"P{1 if bit < 8 else 2}S{(bit % 8) // 2 + 1}{'F' if bit % 2 == 0 else 'B'}" for bit in range(16)]
    return "+".join(channel_names[bit] for bit in range(16) if mask & (1 << bit))


def main() -> None:
    data = load_source("data", *DATA)
    simulations = [load_source("simulation", *item) for item in SIMULATIONS]
    frames = [data, *simulations]
    edges = {name: histogram_edges(frames, name) for name in OBSERVABLES}

    # 8/8 groups reflect the 8 trigger inputs assigned to each of two planes.
    masks = np.asarray(
        [sum(1 << bit for bit in group) for group in combinations(range(16), 8)
         if sum(1 << bit for bit in group) < (ALL_MASK ^ sum(1 << bit for bit in group))],
        dtype=np.uint32,
    )
    rows: list[dict[str, object]] = []
    score_by_observable = np.zeros((len(masks), len(simulations), len(OBSERVABLES)))
    paired_score_by_observable = np.zeros((len(masks), len(simulations), len(OBSERVABLES)))
    acceptance = np.zeros((len(masks), len(simulations)))
    data_acceptance = np.zeros(len(masks))

    data_hists = {}
    data_candidate_hists = {}
    data_code = data["channel_code"].to_numpy(dtype=np.uint32)
    for observable in OBSERVABLES:
        data_hists[observable] = np.histogram(
            data[observable].to_numpy(dtype=float), bins=edges[observable]
        )[0]
        data_candidate_hists[observable] = selected_histograms(
            code_histograms(data, observable, edges[observable]), masks
        )
    for mask_index, mask in enumerate(masks):
        selected = ((data_code & mask) != 0) & ((data_code & (ALL_MASK ^ int(mask))) != 0)
        data_acceptance[mask_index] = selected.mean()
    baseline_scores = np.zeros((len(simulations), len(OBSERVABLES)))
    for sim_index, simulation in enumerate(simulations):
        for obs_index, observable in enumerate(OBSERVABLES):
            sim_base = np.histogram(
                simulation[observable].to_numpy(dtype=float), bins=edges[observable]
            )[0]
            baseline_scores[sim_index, obs_index] = jensenshannon(
                data_hists[observable], sim_base
            )

    for sim_index, simulation in enumerate(simulations):
        code = simulation["channel_code"].to_numpy(dtype=np.uint32)
        for mask_index, mask in enumerate(masks):
            selected = ((code & mask) != 0) & ((code & (ALL_MASK ^ int(mask))) != 0)
            acceptance[mask_index, sim_index] = selected.mean()
        for obs_index, observable in enumerate(OBSERVABLES):
            zeta = code_histograms(simulation, observable, edges[observable])
            candidate_hists = selected_histograms(zeta, masks)
            score_by_observable[:, sim_index, obs_index] = distances(
                data_hists[observable], candidate_hists
            )
            paired_score_by_observable[:, sim_index, obs_index] = np.asarray(
                [
                    jensenshannon(data_hist, sim_hist)
                    for data_hist, sim_hist in zip(
                        data_candidate_hists[observable], candidate_hists
                    )
                ],
                dtype=float,
            )

    baseline_median = float(np.median(baseline_scores))
    for mask_index, mask in enumerate(masks):
        obs_scores = score_by_observable[mask_index]
        rec: dict[str, object] = {
            "group_a_mask_hex": f"0x{int(mask):04x}",
            "group_a_mask_binary_topology_order": "".join(
                "1" if int(mask) & (1 << bit) else "0" for bit in range(16)
            ),
            "group_a_channels": labels(int(mask)),
            "group_b_mask_hex": f"0x{ALL_MASK ^ int(mask):04x}",
            "group_b_channels": labels(ALL_MASK ^ int(mask)),
            "median_js_all_simulations_observables": float(np.median(obs_scores)),
            "worst_simulation_median_js": float(np.max(np.median(obs_scores, axis=1))),
            "exact_tt12_baseline_median_js": baseline_median,
            "min_simulation_acceptance": float(acceptance[mask_index].min()),
            "median_simulation_acceptance": float(np.median(acceptance[mask_index])),
            "max_simulation_acceptance": float(acceptance[mask_index].max()),
            "data_retrospective_acceptance": float(data_acceptance[mask_index]),
            "paired_median_js_all_simulations_observables": float(
                np.median(paired_score_by_observable[mask_index])
            ),
            "paired_worst_simulation_median_js": float(
                np.max(np.median(paired_score_by_observable[mask_index], axis=1))
            ),
            "paired_data_acceptance": float(data_acceptance[mask_index]),
        }
        for sim_index, simulation in enumerate(simulations):
            sim_name = SIMULATIONS[sim_index][1]
            rec[f"simulation_{sim_index}_acceptance"] = float(acceptance[mask_index, sim_index])
            rec[f"simulation_{sim_index}_median_js"] = float(np.median(obs_scores[sim_index]))
        for obs_index, observable in enumerate(OBSERVABLES):
            rec[f"median_js_{observable}"] = float(np.median(obs_scores[:, obs_index]))
            rec[f"paired_median_js_{observable}"] = float(
                np.median(paired_score_by_observable[mask_index, :, obs_index])
            )
        rows.append(rec)

    result = pd.DataFrame(rows).sort_values(
        ["median_js_all_simulations_observables", "worst_simulation_median_js"],
        kind="stable",
    )
    result.to_csv(OUT / "tt12_cross_plane_permutation_scan.csv", index=False)
    # Keep a compact report of high-retention candidates, plus the exact nominal grouping.
    high_retention = result.loc[result["min_simulation_acceptance"] >= 0.80]
    high_retention.head(100).to_csv(
        OUT / "tt12_cross_plane_permutation_top100_high_retention.csv", index=False
    )
    nominal = (1 << 8) - 1
    nominal_row = result.loc[
        result["group_a_mask_hex"].eq(f"0x{nominal:04x}")
        | result["group_b_mask_hex"].eq(f"0x{nominal:04x}")
    ].head(1)
    nominal_row.to_csv(OUT / "tt12_cross_plane_nominal_grouping.csv", index=False)
    paired = result.sort_values(
        ["paired_median_js_all_simulations_observables", "paired_worst_simulation_median_js"],
        kind="stable",
    )
    paired.to_csv(OUT / "tt12_cross_plane_permutation_paired_scan.csv", index=False)
    paired_high_retention = paired.loc[
        (paired["min_simulation_acceptance"] >= 0.80)
        & (paired["paired_data_acceptance"] >= 0.80)
    ]
    paired_high_retention.head(100).to_csv(
        OUT / "tt12_cross_plane_permutation_top100_paired_high_retention.csv", index=False
    )
    simulation_acceptance_columns = [
        f"simulation_{index}_acceptance" for index in range(len(simulations))
    ]
    paired["max_abs_acceptance_gap"] = paired[simulation_acceptance_columns].sub(
        paired["paired_data_acceptance"], axis=0
    ).abs().max(axis=1)
    acceptance_matched = paired.loc[paired["max_abs_acceptance_gap"] <= 0.02]
    acceptance_matched.to_csv(
        OUT / "tt12_cross_plane_permutation_acceptance_matched.csv", index=False
    )
    truth_rows: list[dict[str, object]] = []
    selected_patterns = pd.concat(
        [result.head(10), paired.head(10), acceptance_matched.head(10)]
    ).drop_duplicates(
        "group_a_mask_hex"
    )
    for _, pattern_row in selected_patterns.iterrows():
        mask = int(pattern_row["group_a_mask_hex"], 16)
        for sim_index, simulation in enumerate(simulations):
            code = simulation["channel_code"].to_numpy(dtype=np.uint32)
            selected = ((code & mask) != 0) & ((code & (ALL_MASK ^ mask)) != 0)
            selected_frame = simulation.loc[selected]
            for variable in GENERATED:
                values = selected_frame[variable].to_numpy(dtype=float)
                values = values[np.isfinite(values)]
                truth_rows.append({
                    "group_a_mask_hex": f"0x{mask:04x}",
                    "group_a_channels": labels(mask),
                    "group_b_channels": labels(ALL_MASK ^ mask),
                    "simulation": SIMULATIONS[sim_index][1],
                    "selected_events": len(selected_frame),
                    "exact_tt12_events": len(simulation),
                    "acceptance": len(selected_frame) / len(simulation),
                    "generated_variable": variable,
                    "mean": float(np.mean(values)) if len(values) else np.nan,
                    "median": float(np.median(values)) if len(values) else np.nan,
                    "q16": float(np.quantile(values, 0.16)) if len(values) else np.nan,
                    "q84": float(np.quantile(values, 0.84)) if len(values) else np.nan,
                })
    pd.DataFrame(truth_rows).to_csv(
        OUT / "tt12_cross_plane_permutation_top_truth.csv", index=False
    )
    print(f"tested balanced endpoint partitions: {len(result)}")
    print(f"exact TT12 baseline median JS: {baseline_median:.6f}")
    print("best unrestricted candidate:")
    print(result.head(1).to_string(index=False))
    print("best candidate with >=80% acceptance in every simulation:")
    print(high_retention.head(1).to_string(index=False))
    print("nominal P1/P2 grouping:")
    print(nominal_row.to_string(index=False))
    print("best paired-data/simulation candidate with >=80% retention in all sources:")
    print(paired_high_retention.head(1).to_string(index=False))
    print("best paired-data/simulation candidate within 2 percentage points acceptance:")
    print(acceptance_matched.head(1).to_string(index=False))
    print("nominal grouping paired score:")
    print(paired.loc[paired["group_a_mask_hex"].eq(f"0x{nominal:04x}")].head(1).to_string(index=False))


if __name__ == "__main__":
    main()
