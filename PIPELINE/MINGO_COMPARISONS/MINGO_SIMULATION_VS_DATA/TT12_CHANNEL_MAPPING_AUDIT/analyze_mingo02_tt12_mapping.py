#!/usr/bin/env python3
"""Repeat the TT12 channel response and omission checks for MINGO02."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon


ROOT = Path(__file__).resolve().parents[4]
STATIONS = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
SIDECARS = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/FILES_SIDECARS"
SELECTION = (
    ROOT
    / "PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/MINGO02/selected_efficiency_matched_simulations.csv"
)
OUT = Path(__file__).resolve().parent
DATA = ("MINGO02", "mi0226309011801")
OBSERVABLES = ("event_theta", "event_phi", "event_x", "event_y")
GENERATED = ("Theta_gen", "Phi_gen", "X_gen", "Y_gen")
ENDPOINTS = [
    (plane, strip, end)
    for plane in (1, 2)
    for strip in range(1, 5)
    for end in ("ef", "eb")
]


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
        station_file(station, "TASK_1", "raw", basename)
    )
    fitted = pd.read_parquet(
        station_file(station, "TASK_5", "fitted", basename),
        columns=["event_id", *OBSERVABLES],
    )
    frame = raw.merge(fitted, on="event_id", how="inner", validate="one_to_one")
    trigger = frame["tt_task0_acq"].astype("Int64").astype(str)
    frame["inclusive_tt12"] = (
        trigger.str.contains("1") & trigger.str.contains("2")
    ).to_numpy(dtype=bool)
    frame["exact_tt12"] = frame["tt_task0_acq"].eq(12).to_numpy(dtype=bool)
    masks = frame["topology_task1_channel"].fillna("").astype(str).to_numpy()
    if not all(len(value) == 32 for value in masks):
        raise ValueError(f"Expected 32-bit topology masks in {basename}")
    frame["mask_bits"] = list(
        np.fromiter((char == "1" for row in masks for char in row), dtype=np.uint8)
        .reshape(len(masks), 32)[:, :16]
    )
    if kind == "simulation":
        sidecar = pd.read_parquet(
            SIDECARS / f"sidecar_{basename}.parquet",
            columns=["event_id", *GENERATED],
        )
        frame = frame.merge(sidecar, on="event_id", how="left", validate="one_to_one")
        if frame[list(GENERATED)].isna().any().any():
            raise ValueError(f"Missing sidecar truth rows for {basename}")
    return frame


def js_distance(first: np.ndarray, second: np.ndarray, edges: np.ndarray) -> float:
    first = first[np.isfinite(first)]
    second = second[np.isfinite(second)]
    if not len(first) or not len(second):
        return float("nan")
    h_first = np.histogram(first, bins=edges)[0]
    h_second = np.histogram(second, bins=edges)[0]
    return float(jensenshannon(h_first, h_second))


def make_edges(frames: list[pd.DataFrame], observable: str) -> np.ndarray:
    arrays = [f[observable].to_numpy(dtype=float) for f in frames]
    values = np.concatenate(arrays)
    values = values[np.isfinite(values)]
    low, high = np.quantile(values, [0.005, 0.995])
    return np.concatenate(([-np.inf], np.linspace(low, high, 61), [np.inf]))


def main() -> None:
    selected = pd.read_csv(SELECTION)
    simulations = [
        ("MINGO00", basename)
        for basename in selected["basename"].astype(str).tolist()
    ]
    sources = [("data", *DATA), *(('simulation', *item) for item in simulations)]
    frames = [load_source(kind, station, basename) for kind, station, basename in sources]
    scopes = ("exact_tt12", "inclusive_tt12")

    # Confirm the stored 16 endpoint bits reproduce the nominal 1&2 plane OR.
    trigger_validation: list[dict[str, object]] = []
    for (kind, station, basename), frame in zip(sources, frames):
        bits = np.vstack(frame["mask_bits"].to_numpy()).astype(bool)
        channel_both = bits[:, :8].any(axis=1) & bits[:, 8:16].any(axis=1)
        trigger_both = frame["inclusive_tt12"].to_numpy(dtype=bool)
        trigger_validation.append({
            "source": kind,
            "basename": basename,
            "events": len(frame),
            "trigger_class_contains_12": int(trigger_both.sum()),
            "endpoint_mask_contains_12": int(channel_both.sum()),
            "agreement_fraction": float(np.mean(trigger_both == channel_both)),
            "trigger_only": int(np.sum(trigger_both & ~channel_both)),
            "mask_only": int(np.sum(~trigger_both & channel_both)),
        })
    pd.DataFrame(trigger_validation).to_csv(
        OUT / "mingo02_tt12_trigger_mask_validation.csv", index=False
    )

    activity_rows: list[dict[str, object]] = []
    matrix_rows: list[dict[str, object]] = []
    endpoint_rows: list[dict[str, object]] = []
    shape_rows: list[dict[str, object]] = []
    truth_rows: list[dict[str, object]] = []
    js_rows: list[dict[str, object]] = []

    for (kind, station, basename), frame in zip(sources, frames):
        for scope in scopes:
            sample = frame.loc[frame[scope]]
            hit: dict[int, np.ndarray] = {}
            for plane in (1, 2):
                for strip in range(1, 5):
                    qf = sample[f"p{plane}_s{strip}_ef_q"].to_numpy(dtype=float)
                    qb = sample[f"p{plane}_s{strip}_eb_q"].to_numpy(dtype=float)
                    active = (qf > 0) | (qb > 0)
                    hit[(plane - 1) * 4 + strip - 1] = active
                    activity_rows.append({
                        "source": kind,
                        "basename": basename,
                        "sample_scope": scope,
                        "events": len(sample),
                        "plane": plane,
                        "strip": strip,
                        "active_events": int(active.sum()),
                        "active_fraction": float(active.mean()) if len(active) else np.nan,
                    })
            if scope == "exact_tt12":
                p1 = np.column_stack([hit[i] for i in range(4)]).astype(np.int64)
                p2 = np.column_stack([hit[i] for i in range(4, 8)]).astype(np.int64)
                counts = p1.T @ p2
                for i in range(4):
                    for j in range(4):
                        matrix_rows.append({
                            "source": kind,
                            "basename": basename,
                            "events": len(sample),
                            "p1_strip": i + 1,
                            "p2_strip": j + 1,
                            "coincident_active_events": int(counts[i, j]),
                            "fraction_of_exact_tt12": float(counts[i, j] / len(sample)),
                        })
                mask_arrays = np.vstack(sample["mask_bits"].to_numpy()).astype(bool)
                for endpoint_index, (plane, strip, end) in enumerate(ENDPOINTS):
                    qcolumn = f"p{plane}_s{strip}_{end}_q"
                    positive = sample[qcolumn].to_numpy(dtype=float) > 0
                    mask_bit = mask_arrays[:, endpoint_index]
                    endpoint_rows.append({
                        "source": kind,
                        "basename": basename,
                        "plane": plane,
                        "strip": strip,
                        "endpoint": "front" if end == "ef" else "back",
                        "topology_bit_from_left": endpoint_index,
                        "positive_charge_events": int(positive.sum()),
                        "mask_bit_events": int(mask_bit.sum()),
                        "agreement_fraction": float(np.mean(positive == mask_bit)),
                    })

    # Same-plane raw charge/timing shape matrices, using the exact TT12 class.
    exact_frames = [frame.loc[frame["exact_tt12"]] for frame in frames]
    for plane in (1, 2):
        for quantity in ("qsum", "tdif"):
            values_by_source: list[dict[int, np.ndarray]] = []
            for sample in exact_frames:
                source_values: dict[int, np.ndarray] = {}
                for strip in range(1, 5):
                    stem = f"p{plane}_s{strip}"
                    qf = sample[f"{stem}_ef_q"].to_numpy(dtype=float)
                    qb = sample[f"{stem}_eb_q"].to_numpy(dtype=float)
                    tf = sample[f"{stem}_ef_t"].to_numpy(dtype=float)
                    tb = sample[f"{stem}_eb_t"].to_numpy(dtype=float)
                    active = (qf > 0) | (qb > 0)
                    val = (qf + qb)[active] if quantity == "qsum" else (tf - tb)[active]
                    source_values[strip] = val[np.isfinite(val)]
                values_by_source.append(source_values)
            all_values = np.concatenate(
                [values_by_source[src][strip] for src in range(len(frames)) for strip in range(1, 5)]
            )
            low, high = np.quantile(all_values, [0.005, 0.995])
            edges = np.linspace(low, high, 61)
            for data_strip in range(1, 5):
                for sim_strip in range(1, 5):
                    distances = [
                        float(jensenshannon(
                            np.histogram(values_by_source[0][data_strip], bins=edges)[0] + 1e-9,
                            np.histogram(values_by_source[sim_index][sim_strip], bins=edges)[0] + 1e-9,
                        ))
                        for sim_index in range(1, len(frames))
                    ]
                    js_rows.append({
                        "plane": plane,
                        "quantity": quantity,
                        "data_strip": data_strip,
                        "simulation_strip": sim_strip,
                        "median_js_across_geometry_matched_simulations": float(np.median(distances)),
                        "min_js": float(np.min(distances)),
                        "max_js": float(np.max(distances)),
                    })

    # Leave-one-endpoint and leave-one-strip-out masks; apply the same pattern to
    # data/simulation and also report sim-only filtering against fixed data.
    candidate_rows: list[dict[str, object]] = []
    for plane in (1, 2):
        for endpoint in range(8):
            p1_mask = 0xFF ^ (1 << endpoint) if plane == 1 else 0xFF
            p2_mask = 0xFF ^ (1 << endpoint) if plane == 2 else 0xFF
            candidate_rows.append({
                "candidate": f"omit_P{plane}_endpoint_{endpoint + 1}",
                "omitted_inputs": ENDPOINTS[(plane - 1) * 8 + endpoint],
                "p1_mask": p1_mask,
                "p2_mask": p2_mask,
                "case": "endpoint",
            })
        for strip in range(4):
            mask = 0xFF ^ (0b11 << (strip * 2))
            candidate_rows.append({
                "candidate": f"omit_P{plane}S{strip + 1}_both_ends",
                "omitted_inputs": f"P{plane}S{strip + 1} front+back",
                "p1_mask": mask if plane == 1 else 0xFF,
                "p2_mask": mask if plane == 2 else 0xFF,
                "case": "strip",
            })

    for scope in scopes:
        bases = [frame.loc[frame[scope]] for frame in frames]
        edges = {obs: make_edges(bases, obs) for obs in OBSERVABLES}
        baseline_scores = [
            js_distance(
                bases[0][obs].to_numpy(dtype=float),
                bases[sim_index][obs].to_numpy(dtype=float),
                edges[obs],
            )
            for sim_index in range(1, len(bases))
            for obs in OBSERVABLES
        ]
        for candidate in candidate_rows:
            p1_mask, p2_mask = int(candidate["p1_mask"]), int(candidate["p2_mask"])
            selected_frames = []
            for base in bases:
                bits = np.vstack(base["mask_bits"].to_numpy()).astype(np.uint32)
                p1_code = bits[:, :8] @ (1 << np.arange(8, dtype=np.uint32))
                p2_code = bits[:, 8:16] @ (1 << np.arange(8, dtype=np.uint32))
                keep = ((p1_code & p1_mask) != 0) & ((p2_code & p2_mask) != 0)
                selected_frames.append(base.loc[keep])
            score_paired: list[float] = []
            score_fixed: list[float] = []
            record: dict[str, object] = {
                **candidate,
                "sample_scope": scope,
                "data_pool_events": len(bases[0]),
                "data_selected_events": len(selected_frames[0]),
                "data_acceptance": len(selected_frames[0]) / len(bases[0]),
            }
            for sim_index, selected_sim in enumerate(selected_frames[1:], start=1):
                sim_name = simulations[sim_index - 1][1]
                record[f"{sim_name}_acceptance"] = len(selected_sim) / len(bases[sim_index])
                for obs in OBSERVABLES:
                    paired = js_distance(
                        selected_frames[0][obs].to_numpy(dtype=float),
                        selected_sim[obs].to_numpy(dtype=float), edges[obs]
                    )
                    fixed = js_distance(
                        bases[0][obs].to_numpy(dtype=float),
                        selected_sim[obs].to_numpy(dtype=float), edges[obs]
                    )
                    record[f"{sim_name}_{obs}_paired_js"] = paired
                    score_paired.append(paired)
                    score_fixed.append(fixed)
                for variable in GENERATED:
                    vals = selected_sim[variable].to_numpy(dtype=float)
                    vals = vals[np.isfinite(vals)]
                    truth_rows.append({
                        "candidate": candidate["candidate"],
                        "sample_scope": scope,
                        "simulation": sim_name,
                        "selected_events": len(selected_sim),
                        "generated_variable": variable,
                        "mean": float(np.mean(vals)) if len(vals) else np.nan,
                        "median": float(np.median(vals)) if len(vals) else np.nan,
                        "q16": float(np.quantile(vals, 0.16)) if len(vals) else np.nan,
                        "q84": float(np.quantile(vals, 0.84)) if len(vals) else np.nan,
                    })
            record["median_paired_js"] = float(np.median(score_paired))
            record["median_fixed_data_js"] = float(np.median(score_fixed))
            record["baseline_median_js"] = float(np.median(baseline_scores))
            shape_rows.append(record)

    pd.DataFrame(activity_rows).to_csv(OUT / "mingo02_tt12_channel_activity.csv", index=False)
    pd.DataFrame(matrix_rows).to_csv(OUT / "mingo02_tt12_strip_coincidence_response.csv", index=False)
    pd.DataFrame(endpoint_rows).to_csv(OUT / "mingo02_tt12_endpoint_bit_mapping.csv", index=False)
    pd.DataFrame(shape_rows).to_csv(OUT / "mingo02_tt12_omitted_channel_scan.csv", index=False)
    pd.DataFrame(truth_rows).to_csv(OUT / "mingo02_tt12_omitted_channel_truth.csv", index=False)
    pd.DataFrame(js_rows).to_csv(OUT / "mingo02_tt12_cross_strip_js_matrix.csv", index=False)

    activity = pd.DataFrame(activity_rows)
    matrices = pd.DataFrame(matrix_rows)
    endpoints = pd.DataFrame(endpoint_rows)
    print("selected geometry-matched simulations:", [name for _, name in simulations])
    print("trigger mask / class agreement:")
    print(pd.DataFrame(trigger_validation).to_string(index=False))
    print("exact TT12 strip activity:")
    print(activity[activity.sample_scope.eq("exact_tt12")].to_string(index=False))
    print("exact TT12 P2S4F endpoint mapping:")
    print(endpoints[(endpoints.plane.eq(2)) & (endpoints.strip.eq(4)) & (endpoints.endpoint.eq("front"))].to_string(index=False))
    print("exact TT12 P2S4 leave-out shape/acceptance:")
    print(pd.DataFrame(shape_rows).query("sample_scope == 'exact_tt12' and candidate in ['omit_P2_endpoint_7', 'omit_P2S4_both_ends']").to_string(index=False))
    print("exact TT12 4x4 response matrix fractions:")
    print(matrices.to_string(index=False))


if __name__ == "__main__":
    main()
