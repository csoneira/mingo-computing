#!/usr/bin/env python3
"""Vectorized scan of all two-plane endpoint-channel binary trigger masks."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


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
MASKS = np.arange(1, 256, dtype=np.uint16)
P1_MASKS = np.repeat(MASKS, len(MASKS))
P2_MASKS = np.tile(MASKS, len(MASKS))
P1_COMPLEMENTS = np.bitwise_xor(P1_MASKS, 255)
P2_COMPLEMENTS = np.bitwise_xor(P2_MASKS, 255)
PATTERN_COUNT = len(P1_MASKS)


def station_file(station: str, task: str, prefix: str, basename: str) -> Path:
    return (
        STATIONS
        / station
        / "STAGE_1/EVENT_DATA/STEP_1"
        / task
        / "INPUT_FILES/COMPLETED_DIRECTORY"
        / f"{prefix}_{basename}.parquet"
    )


def trigger_pool(code: pd.Series) -> np.ndarray:
    text = code.astype("Int64").astype(str)
    return (text.str.contains("1") & text.str.contains("2")).to_numpy(dtype=bool)


def decode_channel_codes(masks: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    strings = masks.fillna("").astype(str).to_numpy()
    if not all(len(value) == 32 for value in strings):
        raise ValueError("Expected 32-bit topology_task1_channel masks")
    bits = np.fromiter((value == "1" for row in strings for value in row), dtype=np.uint8)
    bits = bits.reshape(len(strings), 32)[:, :16]
    powers = (1 << np.arange(8, dtype=np.uint16))
    # The bit order is the stored topology order: first plane's S1 front/back,
    # S2 front/back, S3 front/back, S4 front/back, then the same for plane 2.
    p1 = bits[:, :8] @ powers
    p2 = bits[:, 8:16] @ powers
    return p1.astype(np.uint8), p2.astype(np.uint8)


def load_source(kind: str, station: str, basename: str) -> dict[str, object]:
    raw = pd.read_parquet(
        station_file(station, "TASK_1", "raw", basename),
        columns=["event_id", "tt_task0_acq", "topology_task1_channel"],
    )
    fitted = pd.read_parquet(
        station_file(station, "TASK_5", "fitted", basename),
        columns=["event_id", *OBSERVABLES],
    )
    frame = raw.merge(fitted, on="event_id", how="inner", validate="one_to_one")
    pool = trigger_pool(frame["tt_task0_acq"])
    frame = frame.loc[pool].reset_index(drop=True)
    frame["channel_code_p1"], frame["channel_code_p2"] = decode_channel_codes(
        frame["topology_task1_channel"]
    )
    source: dict[str, object] = {
        "kind": kind,
        "station": station,
        "basename": basename,
        "frame": frame,
        "pool_events": len(frame),
        "exact_tt12_events": int(frame["tt_task0_acq"].eq(12).sum()),
    }
    if kind == "simulation":
        sidecar = pd.read_parquet(
            SIDECARS / f"sidecar_{basename}.parquet",
            columns=["event_id", *GENERATED],
        )
        source["frame"] = frame.merge(
            sidecar, on="event_id", how="left", validate="one_to_one"
        )
        if source["frame"][list(GENERATED)].isna().any().any():
            raise ValueError(f"Missing sidecar truth rows for {basename}")
    return source


def subset_zeta_2d(values: np.ndarray) -> np.ndarray:
    """Return sums over all event channel codes that are subsets of each mask."""
    out = values.copy()
    for bit in range(8):
        flag = 1 << bit
        for mask in range(256):
            if not (mask & flag):
                out[mask | flag, ...] += out[mask, ...]
        for mask in range(256):
            if not (mask & flag):
                out[:, mask | flag, ...] += out[:, mask, ...]
    return out


def accepted_pattern_values(zeta: np.ndarray) -> np.ndarray:
    """Inclusion-exclusion: selected bits intersect each plane mask."""
    total = zeta[255, 255]
    excluded_p1 = zeta[P1_COMPLEMENTS, 255]
    excluded_p2 = zeta[255, P2_COMPLEMENTS]
    excluded_both = zeta[P1_COMPLEMENTS, P2_COMPLEMENTS]
    return total[None, ...] - excluded_p1 - excluded_p2 + excluded_both


def source_code_counts(source: dict[str, object]) -> tuple[np.ndarray, np.ndarray]:
    frame = source["frame"]
    counts = np.zeros((256, 256), dtype=np.int64)
    np.add.at(
        counts,
        (frame["channel_code_p1"].to_numpy(), frame["channel_code_p2"].to_numpy()),
        1,
    )
    return accepted_pattern_values(subset_zeta_2d(counts)), counts


def edges_for(frames: list[pd.DataFrame], observable: str) -> np.ndarray:
    arrays = [frame[observable].to_numpy(dtype=float) for frame in frames]
    values = np.concatenate(arrays)
    values = values[np.isfinite(values)]
    low, high = np.quantile(values, [0.005, 0.995])
    if low == high:
        low, high = low - 0.5, high + 0.5
    return np.concatenate(([-np.inf], np.linspace(low, high, NBINS + 1), [np.inf]))


def hist_zeta(source: dict[str, object], observable: str, edges: np.ndarray) -> np.ndarray:
    frame = source["frame"]
    values = frame[observable].to_numpy(dtype=float)
    finite = np.isfinite(values)
    bins = np.searchsorted(edges[1:-1], values[finite], side="right")
    hist = np.zeros((256, 256, NBINS + 2), dtype=np.int64)
    np.add.at(
        hist,
        (
            frame.loc[finite, "channel_code_p1"].to_numpy(dtype=np.int64),
            frame.loc[finite, "channel_code_p2"].to_numpy(dtype=np.int64),
            bins,
        ),
        1,
    )
    return subset_zeta_2d(hist)


def js_rows(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    first = first.astype(np.float64, copy=False)
    second = second.astype(np.float64, copy=False)
    first_sum = first.sum(axis=1, keepdims=True)
    second_sum = second.sum(axis=1, keepdims=True)
    first_p = np.divide(first, first_sum, out=np.zeros_like(first), where=first_sum != 0)
    second_p = np.divide(second, second_sum, out=np.zeros_like(second), where=second_sum != 0)
    mean = (first_p + second_p) / 2
    first_term = np.zeros_like(first_p)
    second_term = np.zeros_like(second_p)
    first_mask = first_p > 0
    second_mask = second_p > 0
    first_term[first_mask] = first_p[first_mask] * np.log(first_p[first_mask] / mean[first_mask])
    second_term[second_mask] = second_p[second_mask] * np.log(second_p[second_mask] / mean[second_mask])
    return np.sqrt(0.5 * first_term.sum(axis=1) + 0.5 * second_term.sum(axis=1))


def mask_bits(mask: int) -> str:
    return "".join("1" if mask & (1 << bit) else "0" for bit in range(8))


def mask_labels(mask: int, plane: int) -> str:
    labels = []
    endpoints = ((1, "F"), (1, "B"), (2, "F"), (2, "B"), (3, "F"), (3, "B"), (4, "F"), (4, "B"))
    for bit, (strip, endpoint) in enumerate(endpoints):
        if mask & (1 << bit):
            labels.append(f"P{plane}S{strip}{endpoint}")
    return "+".join(labels)


def main() -> None:
    data = load_source("data", *DATA)
    simulations = [load_source("simulation", *item) for item in SIMULATIONS]
    all_sources = [data, *simulations]
    frames = [source["frame"] for source in all_sources]
    edges = {name: edges_for(frames, name) for name in OBSERVABLES}

    data_counts, _ = source_code_counts(data)
    data_counts = data_counts.reshape(PATTERN_COUNT)
    data_hists: dict[str, np.ndarray] = {}
    for observable in OBSERVABLES:
        data_hists[observable] = accepted_pattern_values(
            hist_zeta(data, observable, edges[observable])
        ).reshape(PATTERN_COUNT, NBINS + 2)

    all_scores: dict[str, dict[str, np.ndarray]] = {
        simulation["basename"]: {} for simulation in simulations
    }
    sim_counts: dict[str, np.ndarray] = {}
    sim_exact_baselines: dict[str, dict[str, float]] = {}
    for simulation in simulations:
        name = simulation["basename"]
        selected_counts, _ = source_code_counts(simulation)
        sim_counts[name] = selected_counts.reshape(PATTERN_COUNT)
        all_scores[name] = {}
        sim_exact_baselines[name] = {}
        sim_frame = simulation["frame"]
        exact = sim_frame["tt_task0_acq"].eq(12).to_numpy()
        for observable in OBSERVABLES:
            accepted_hist = accepted_pattern_values(
                hist_zeta(simulation, observable, edges[observable])
            ).reshape(PATTERN_COUNT, NBINS + 2)
            all_scores[name][observable] = js_rows(data_hists[observable], accepted_hist)
            data_exact = data_frame_values = data["frame"].loc[
                data["frame"]["tt_task0_acq"].eq(12), observable
            ].to_numpy(dtype=float)
            sim_exact = sim_frame.loc[exact, observable].to_numpy(dtype=float)
            data_exact_hist = np.histogram(data_exact[np.isfinite(data_exact)], bins=edges[observable])[0]
            sim_exact_hist = np.histogram(sim_exact[np.isfinite(sim_exact)], bins=edges[observable])[0]
            sim_exact_baselines[name][observable] = float(js_rows(data_exact_hist[None, :], sim_exact_hist[None, :])[0])

    per_sim_medians = np.vstack(
        [
            np.median(np.vstack([all_scores[s["basename"]][obs] for obs in OBSERVABLES]), axis=0)
            for s in simulations
        ]
    )
    across_sim_obs_medians = {
        obs: np.median(np.vstack([all_scores[s["basename"]][obs] for s in simulations]), axis=0)
        for obs in OBSERVABLES
    }
    all_scores_median = np.median(
        np.vstack([all_scores[s["basename"]][obs] for s in simulations for obs in OBSERVABLES]),
        axis=0,
    )
    worst_sim_median = per_sim_medians.max(axis=0)

    records: dict[str, object] = {
        "p1_mask_int": P1_MASKS,
        "p1_mask_binary_topology_order": [mask_bits(int(value)) for value in P1_MASKS],
        "p1_channels": [mask_labels(int(value), 1) for value in P1_MASKS],
        "p1_channel_count": [int(value).bit_count() for value in P1_MASKS],
        "p2_mask_int": P2_MASKS,
        "p2_mask_binary_topology_order": [mask_bits(int(value)) for value in P2_MASKS],
        "p2_channels": [mask_labels(int(value), 2) for value in P2_MASKS],
        "p2_channel_count": [int(value).bit_count() for value in P2_MASKS],
        "pattern": [
            f"P1:{mask_bits(int(one))}&P2:{mask_bits(int(two))}"
            for one, two in zip(P1_MASKS, P2_MASKS)
        ],
        "data_selected_events": data_counts,
        "data_inclusive_tt12_pool_events": data["pool_events"],
        "data_acceptance_fraction": data_counts / data["pool_events"],
        "data_exact_tt12_events": data["exact_tt12_events"],
        "median_js_all_simulations_observables": all_scores_median,
        "worst_simulation_median_js": worst_sim_median,
        "baseline_exact_tt12_median_js_all": float(
            np.median([value for values in sim_exact_baselines.values() for value in values.values()])
        ),
        "eligible_for_ranking": data_counts >= 250,
    }
    for observable, values in across_sim_obs_medians.items():
        records[f"median_js_{observable}"] = values
    for i, simulation in enumerate(simulations):
        name = simulation["basename"]
        records[f"{name}_selected_events"] = sim_counts[name]
        records[f"{name}_inclusive_tt12_pool_events"] = simulation["pool_events"]
        records[f"{name}_acceptance_fraction"] = sim_counts[name] / simulation["pool_events"]
        records[f"{name}_exact_tt12_events"] = simulation["exact_tt12_events"]
        records[f"{name}_median_js"] = per_sim_medians[i]
        records["eligible_for_ranking"] &= sim_counts[name] >= 250

    result = pd.DataFrame(records).sort_values(
        ["eligible_for_ranking", "median_js_all_simulations_observables"],
        ascending=[False, True],
    )
    result.to_csv(OUT / "tt12_endpoint_channel_code_scan.csv", index=False)
    result.loc[
        (result["p1_channel_count"] == 1) & (result["p2_channel_count"] == 1)
    ].to_csv(OUT / "tt12_single_endpoint_pair_scan.csv", index=False)

    # Keep truth-level detail focused on the 100 best-ranked patterns plus the
    # exact-class full endpoint OR control; event matching remains by event_id.
    top_indices = result.head(100).index.to_numpy()
    truth_rows: list[dict[str, object]] = []
    for row_index in top_indices:
        m1, m2 = int(P1_MASKS[row_index]), int(P2_MASKS[row_index])
        p1labels, p2labels = mask_labels(m1, 1), mask_labels(m2, 2)
        for simulation in simulations:
            frame = simulation["frame"]
            p1_pass = (frame["channel_code_p1"].to_numpy(dtype=np.uint16) & m1) != 0
            p2_pass = (frame["channel_code_p2"].to_numpy(dtype=np.uint16) & m2) != 0
            selected = frame.loc[p1_pass & p2_pass]
            for variable in GENERATED:
                values = selected[variable].to_numpy(dtype=float)
                truth_rows.append(
                    {
                        "rank": int(np.flatnonzero(result.index.to_numpy() == row_index)[0] + 1),
                        "pattern": f"P1:{mask_bits(m1)}&P2:{mask_bits(m2)}",
                        "p1_channels": p1labels,
                        "p2_channels": p2labels,
                        "simulation": simulation["basename"],
                        "generated_variable": variable,
                        "selected_events": len(selected),
                        "mean": float(np.mean(values)) if len(values) else np.nan,
                        "median": float(np.median(values)) if len(values) else np.nan,
                        "q16": float(np.quantile(values, 0.16)) if len(values) else np.nan,
                        "q84": float(np.quantile(values, 0.84)) if len(values) else np.nan,
                    }
                )
    pd.DataFrame(truth_rows).to_csv(
        OUT / "tt12_endpoint_channel_code_top100_truth.csv", index=False
    )


if __name__ == "__main__":
    main()
