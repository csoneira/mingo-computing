#!/usr/bin/env python3
"""Build TT12 raw-channel occupancy and strip-pair response diagnostics."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon


ROOT = Path(__file__).resolve().parents[4]
STATIONS = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
OUT = Path(__file__).resolve().parent
DATA = ("MINGO01", "mi0126314063710")
SIMULATIONS = [
    ("MINGO00", "mi0007241000000"),
    ("MINGO00", "mi0007257000000"),
    ("MINGO00", "mi0007217000000"),
    ("MINGO00", "mi0007227000000"),
]


def load_tt12(station: str, basename: str) -> pd.DataFrame:
    path = (
        STATIONS
        / station
        / "STAGE_1/EVENT_DATA/STEP_1/TASK_1/INPUT_FILES/COMPLETED_DIRECTORY"
        / f"raw_{basename}.parquet"
    )
    if not path.is_file():
        raise FileNotFoundError(path)
    frame = pd.read_parquet(path)
    return frame.loc[frame["tt_task0_acq"] == 12].copy()


def strip_values(frame: pd.DataFrame, plane: int, strip: int) -> dict[str, np.ndarray]:
    stem = f"p{plane}_s{strip}"
    q_front = frame[f"{stem}_ef_q"].to_numpy(dtype=float)
    q_back = frame[f"{stem}_eb_q"].to_numpy(dtype=float)
    t_front = frame[f"{stem}_ef_t"].to_numpy(dtype=float)
    t_back = frame[f"{stem}_eb_t"].to_numpy(dtype=float)
    active = (q_front > 0) | (q_back > 0)
    return {
        "active": active,
        "qsum": (q_front + q_back)[active],
        "tdif": (t_front - t_back)[active],
    }


def main() -> None:
    sources = [("data", *DATA), *(("simulation", *item) for item in SIMULATIONS)]
    frames = {basename: load_tt12(station, basename) for _, station, basename in sources}
    activity_rows: list[dict[str, object]] = []
    coincidence_rows: list[dict[str, object]] = []
    bit_rows: list[dict[str, object]] = []
    values = {
        basename: {
            (plane, strip): strip_values(frame, plane, strip)
            for plane in (1, 2)
            for strip in range(1, 5)
        }
        for basename, frame in frames.items()
    }

    for kind, station, basename in sources:
        frame = frames[basename]
        plane_active: dict[int, np.ndarray] = {}
        for plane in (1, 2):
            plane_active[plane] = np.column_stack(
                [values[basename][(plane, strip)]["active"] for strip in range(1, 5)]
            )
            for strip in range(1, 5):
                active = values[basename][(plane, strip)]["active"]
                activity_rows.append(
                    {
                        "source": kind,
                        "basename": basename,
                        "station": station,
                        "tt12_events": len(frame),
                        "plane": plane,
                        "strip": strip,
                        "active_events": int(active.sum()),
                        "active_fraction": float(active.mean()) if len(active) else np.nan,
                    }
                )

        pair_counts = plane_active[1].astype(np.int64).T @ plane_active[2].astype(np.int64)
        for i, strip1 in enumerate(range(1, 5)):
            for j, strip2 in enumerate(range(1, 5)):
                count = int(pair_counts[i, j])
                coincidence_rows.append(
                    {
                        "source": kind,
                        "basename": basename,
                        "tt12_events": len(frame),
                        "p1_strip": strip1,
                        "p2_strip": strip2,
                        "coincident_active_events": count,
                        "fraction_of_tt12_events": count / len(frame) if len(frame) else np.nan,
                    }
                )

        masks = frame["topology_task1_channel"].fillna("").astype(str)
        valid_masks = masks.str.len() == 32
        for bit in range(32):
            occupancy = masks.loc[valid_masks].str[bit] == "1"
            bit_rows.append(
                {
                    "source": kind,
                    "basename": basename,
                    "tt12_events": len(frame),
                    "mask_bit_from_left_0_to_31": bit,
                    "events_with_bit_set": int(occupancy.sum()),
                    "fraction_of_tt12_events": float(occupancy.mean()) if len(occupancy) else np.nan,
                    "valid_mask_events": int(valid_masks.sum()),
                }
            )

    pd.DataFrame(activity_rows).to_csv(OUT / "tt12_channel_activity.csv", index=False)
    pd.DataFrame(coincidence_rows).to_csv(OUT / "tt12_strip_coincidence_response.csv", index=False)
    pd.DataFrame(bit_rows).to_csv(OUT / "tt12_trigger_mask_bit_occupancy.csv", index=False)

    # Compare each data strip with every same-plane simulation strip. A fixed shared
    # histogram range is used for each observable so every matrix entry is comparable.
    similarity_rows: list[dict[str, object]] = []
    data_name = DATA[1]
    for plane in (1, 2):
        for quantity in ("qsum", "tdif"):
            all_values = np.concatenate(
                [
                    values[name][(plane, strip)][quantity]
                    for name in frames
                    for strip in range(1, 5)
                ]
            )
            all_values = all_values[np.isfinite(all_values)]
            low, high = np.quantile(all_values, [0.005, 0.995])
            edges = np.linspace(low, high, 61)
            for data_strip in range(1, 5):
                data_values = values[data_name][(plane, data_strip)][quantity]
                data_values = data_values[np.isfinite(data_values)]
                data_hist = np.histogram(data_values, bins=edges)[0] + 1e-9
                for simulation_strip in range(1, 5):
                    scores = []
                    for _, _, simulation_name in sources[1:]:
                        sim_values = values[simulation_name][(plane, simulation_strip)][quantity]
                        sim_values = sim_values[np.isfinite(sim_values)]
                        sim_hist = np.histogram(sim_values, bins=edges)[0] + 1e-9
                        scores.append(float(jensenshannon(data_hist, sim_hist)))
                    similarity_rows.append(
                        {
                            "plane": plane,
                            "quantity": quantity,
                            "data_strip": data_strip,
                            "simulation_strip": simulation_strip,
                            "median_js_distance_across_simulations": float(np.median(scores)),
                            "min_js_distance_across_simulations": float(np.min(scores)),
                            "max_js_distance_across_simulations": float(np.max(scores)),
                            "shared_histogram_low": float(low),
                            "shared_histogram_high": float(high),
                        }
                    )
    pd.DataFrame(similarity_rows).to_csv(OUT / "tt12_cross_strip_js_matrix.csv", index=False)


if __name__ == "__main__":
    main()
