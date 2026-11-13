#!/usr/bin/env python3
"""Scan channel-level P1/P2 TT12 trigger masks against MINGO01 data."""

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
MIN_EVENTS = 250
NBINS = 60


def station_file(station: str, task: str, prefix: str, basename: str) -> Path:
    return (
        STATIONS
        / station
        / "STAGE_1/EVENT_DATA/STEP_1"
        / task
        / "INPUT_FILES/COMPLETED_DIRECTORY"
        / f"{prefix}_{basename}.parquet"
    )


def channel_hits(raw: pd.DataFrame) -> np.ndarray:
    """Decode topology mask endpoints; columns are P1 S1..S4, then P2 S1..S4."""
    masks = raw["topology_task1_channel"].fillna("").astype(str).to_numpy()
    if not all(len(mask) == 32 for mask in masks):
        raise ValueError("Expected 32-bit topology_task1_channel masks")
    bits = np.fromiter((c == "1" for mask in masks for c in mask), dtype=bool)
    bits = bits.reshape(len(masks), 32)
    # The per-endpoint map is confirmed against raw positive-charge fields:
    # P1 starts at mask bits 0-7, P2 at bits 8-15; each strip is front, back.
    return np.column_stack(
        [bits[:, 2 * strip : 2 * strip + 2].any(axis=1) for strip in range(8)]
    )


def load_source(kind: str, station: str, basename: str) -> dict[str, object]:
    raw = pd.read_parquet(station_file(station, "TASK_1", "raw", basename))
    endpoint_columns = [
        f"p{plane}_s{strip}_{end}_q"
        for plane in (1, 2)
        for strip in range(1, 5)
        for end in ("ef", "eb")
    ]
    fitted = pd.read_parquet(
        station_file(station, "TASK_5", "fitted", basename),
        columns=["event_id", *OBSERVABLES, "tt_task0_acq"],
    )
    merged = raw[["event_id", "tt_task0_acq", "topology_task1_channel", *endpoint_columns]].merge(
        fitted, on=["event_id", "tt_task0_acq"], how="inner", validate="one_to_one"
    )
    merged["channel_hits"] = list(channel_hits(merged))

    result: dict[str, object] = {
        "kind": kind,
        "station": station,
        "basename": basename,
        "frame": merged,
        "endpoint_columns": endpoint_columns,
    }
    if kind == "simulation":
        sidecar_path = SIDECARS / f"sidecar_{basename}.parquet"
        sidecar = pd.read_parquet(sidecar_path, columns=["event_id", *GENERATED])
        result["sidecar"] = merged[["event_id"]].merge(
            sidecar, on="event_id", how="left", validate="one_to_one"
        )
    return result


def has_tt12(code: pd.Series) -> np.ndarray:
    text = code.astype("Int64").astype(str)
    return text.str.contains("1") & text.str.contains("2")


def histogram_edges(frames: list[pd.DataFrame], column: str) -> np.ndarray:
    chunks = [f[column].to_numpy(dtype=float) for f in frames]
    values = np.concatenate(chunks)
    values = values[np.isfinite(values)]
    low, high = np.quantile(values, [0.005, 0.995])
    if low == high:
        low, high = low - 0.5, high + 0.5
    return np.linspace(low, high, NBINS + 1)


def js_distance(data: np.ndarray, simulation: np.ndarray, edges: np.ndarray) -> float:
    data = data[np.isfinite(data)]
    simulation = simulation[np.isfinite(simulation)]
    if not len(data) or not len(simulation):
        return float("nan")
    h_data = np.histogram(data, bins=edges)[0].astype(float)
    h_sim = np.histogram(simulation, bins=edges)[0].astype(float)
    return float(jensenshannon(h_data, h_sim))


def main() -> None:
    data_source = load_source("data", *DATA)
    simulation_sources = [load_source("simulation", *item) for item in SIMULATIONS]
    all_sources = [data_source, *simulation_sources]
    frames = [source["frame"] for source in all_sources]

    # The candidate trigger starts from all recorded event classes containing both
    # planes, then applies an explicit channel OR on P1 and P2. Exact TT12 is retained
    # as the reference/control and is reported separately in every scan row.
    for frame in frames:
        frame["inclusive_tt12_pool"] = has_tt12(frame["tt_task0_acq"]).to_numpy(dtype=bool)
        frame["exact_tt12"] = frame["tt_task0_acq"].eq(12).to_numpy(dtype=bool)

    edges = {name: histogram_edges(frames, name) for name in OBSERVABLES}
    baseline_distances: dict[tuple[str, str], float] = {}
    data_frame = data_source["frame"]
    baseline_data = data_frame.loc[data_frame["exact_tt12"]]
    for source in simulation_sources:
        sim_frame = source["frame"]
        baseline_sim = sim_frame.loc[sim_frame["exact_tt12"]]
        for observable in OBSERVABLES:
            baseline_distances[(source["basename"], observable)] = js_distance(
                baseline_data[observable].to_numpy(dtype=float),
                baseline_sim[observable].to_numpy(dtype=float),
                edges[observable],
            )

    pattern_rows: list[dict[str, object]] = []
    detail_rows: list[dict[str, object]] = []
    truth_rows: list[dict[str, object]] = []
    mapping_rows: list[dict[str, object]] = []
    for source in all_sources:
        frame = source["frame"]
        masks = np.vstack(
            [np.fromiter((c == "1" for c in mask), dtype=bool) for mask in frame["topology_task1_channel"]]
        )
        endpoint_index = 0
        for plane in (1, 2):
            for strip in range(1, 5):
                for end in ("ef", "eb"):
                    bit = endpoint_index
                    charge_hit = frame[f"p{plane}_s{strip}_{end}_q"].to_numpy(dtype=float) > 0
                    mask_hit = masks[:, bit]
                    corr = (
                        float(np.corrcoef(charge_hit, mask_hit)[0, 1])
                        if charge_hit.std() and mask_hit.std()
                        else np.nan
                    )
                    mapping_rows.append(
                        {
                            "source": source["kind"],
                            "basename": source["basename"],
                            "plane": plane,
                            "strip": strip,
                            "endpoint": "front" if end == "ef" else "back",
                            "mask_bit_from_left_0_to_15": bit,
                            "positive_charge_events": int(charge_hit.sum()),
                            "mask_bit_events": int(mask_hit.sum()),
                            "event_agreement_fraction": float(np.mean(charge_hit == mask_hit)),
                            "pearson_correlation": corr,
                        }
                    )
                    endpoint_index += 1
    pd.DataFrame(mapping_rows).to_csv(OUT / "tt12_endpoint_bit_mapping.csv", index=False)

    for p1_mask, p2_mask in product(range(1, 16), repeat=2):
        p1_channels = [i for i in range(4) if p1_mask & (1 << i)]
        p2_channels = [i for i in range(4) if p2_mask & (1 << i)]
        pattern_name = (
            "P1[" + "+".join(f"S{i + 1}" for i in p1_channels) + "]&P2["
            + "+".join(f"S{i + 1}" for i in p2_channels) + "]"
        )
        source_selections: dict[str, pd.DataFrame] = {}
        selected_masks: dict[str, np.ndarray] = {}
        for source in all_sources:
            frame = source["frame"]
            hits = np.vstack(frame["channel_hits"].to_numpy())
            p1_pass = hits[:, p1_channels].any(axis=1)
            p2_pass = hits[:, [4 + i for i in p2_channels]].any(axis=1)
            keep = frame["inclusive_tt12_pool"].to_numpy() & p1_pass & p2_pass
            selected_masks[source["basename"]] = keep
            source_selections[source["basename"]] = frame.loc[keep]

        selected_data = source_selections[data_source["basename"]]
        per_sim_scores: list[float] = []
        score_values: list[float] = []
        record: dict[str, object] = {
            "pattern": pattern_name,
            "p1_channels": "+".join(f"S{i + 1}" for i in p1_channels),
            "p2_channels": "+".join(f"S{i + 1}" for i in p2_channels),
            "p1_channel_count": len(p1_channels),
            "p2_channel_count": len(p2_channels),
            "data_selected_events": len(selected_data),
            "data_exact_tt12_events": int(data_frame["exact_tt12"].sum()),
            "data_inclusive_tt12_pool_events": int(data_frame["inclusive_tt12_pool"].sum()),
            "data_acceptance_fraction_within_inclusive_tt12_pool": len(selected_data)
            / int(data_frame["inclusive_tt12_pool"].sum()),
        }
        for source in simulation_sources:
            sim_name = source["basename"]
            selected_sim = source_selections[sim_name]
            record[f"{sim_name}_selected_events"] = len(selected_sim)
            sim_pool_count = int(source["frame"]["inclusive_tt12_pool"].sum())
            record[f"{sim_name}_inclusive_tt12_pool_events"] = sim_pool_count
            record[f"{sim_name}_acceptance_fraction_within_inclusive_tt12_pool"] = (
                len(selected_sim) / sim_pool_count if sim_pool_count else np.nan
            )
            record[f"{sim_name}_exact_tt12_events"] = int(
                source["frame"]["exact_tt12"].sum()
            )
            per_sim_scores_for_source: list[float] = []
            for observable in OBSERVABLES:
                distance = js_distance(
                    selected_data[observable].to_numpy(dtype=float),
                    selected_sim[observable].to_numpy(dtype=float),
                    edges[observable],
                )
                record[f"{sim_name}_{observable}_js"] = distance
                detail_rows.append(
                    {
                        "pattern": pattern_name,
                        "p1_channels": record["p1_channels"],
                        "p2_channels": record["p2_channels"],
                        "simulation": sim_name,
                        "observable": observable,
                        "data_events": len(selected_data),
                        "simulation_events": len(selected_sim),
                        "js_distance": distance,
                        "exact_tt12_baseline_js": baseline_distances[(sim_name, observable)],
                    }
                )
                if np.isfinite(distance):
                    per_sim_scores_for_source.append(distance)
                    score_values.append(distance)
            per_sim_score = (
                float(np.median(per_sim_scores_for_source))
                if per_sim_scores_for_source
                else float("nan")
            )
            record[f"{sim_name}_median_js"] = per_sim_score
            per_sim_scores.append(per_sim_score)

            sidecar = source["sidecar"]
            selected_truth = sidecar.loc[selected_masks[sim_name]].copy()
            for variable in GENERATED:
                vals = selected_truth[variable].to_numpy(dtype=float)
                vals = vals[np.isfinite(vals)]
                truth_rows.append(
                    {
                        "pattern": pattern_name,
                        "p1_channels": record["p1_channels"],
                        "p2_channels": record["p2_channels"],
                        "simulation": sim_name,
                        "generated_variable": variable,
                        "selected_events": len(selected_truth),
                        "finite_truth_events": len(vals),
                        "mean": float(np.mean(vals)) if len(vals) else np.nan,
                        "median": float(np.median(vals)) if len(vals) else np.nan,
                        "q16": float(np.quantile(vals, 0.16)) if len(vals) else np.nan,
                        "q84": float(np.quantile(vals, 0.84)) if len(vals) else np.nan,
                    }
                )

        record["median_js_all_simulations_observables"] = (
            float(np.median(score_values)) if score_values else float("nan")
        )
        record["worst_simulation_median_js"] = (
            float(np.max(per_sim_scores)) if per_sim_scores else float("nan")
        )
        record["eligible_for_ranking"] = bool(
            len(selected_data) >= MIN_EVENTS
            and all(source_selections[s["basename"]].shape[0] >= MIN_EVENTS for s in simulation_sources)
        )
        record["baseline_exact_tt12_median_js_all"] = float(
            np.median(list(baseline_distances.values()))
        )
        pattern_rows.append(record)

    patterns = pd.DataFrame(pattern_rows).sort_values(
        ["eligible_for_ranking", "median_js_all_simulations_observables"],
        ascending=[False, True],
    )
    patterns.to_csv(OUT / "tt12_channel_pattern_scan.csv", index=False)
    pd.DataFrame(detail_rows).to_csv(OUT / "tt12_channel_pattern_scan_detail.csv", index=False)
    pd.DataFrame(truth_rows).to_csv(OUT / "tt12_channel_pattern_truth_summary.csv", index=False)


if __name__ == "__main__":
    main()
