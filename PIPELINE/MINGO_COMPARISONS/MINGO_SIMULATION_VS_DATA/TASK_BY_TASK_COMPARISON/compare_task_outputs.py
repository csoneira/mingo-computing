#!/usr/bin/env python3
"""Compare one station data file with a robust-efficiency-matched MINGO00 envelope.

The study reads the completed products from Tasks 2--5 directly. Each simulation
file is kept separate, and all comparisons use the same per-file Task-5
cluster-size gate (or no additional gate as a control).
"""

from __future__ import annotations

import sys
import argparse
import json
import subprocess
import shutil
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from matplotlib.ticker import MaxNLocator


HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
sys.path.insert(0, str(ROOT))

from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_SIMULATION.ANGULAR_SKY_COVERAGE.task5_cluster_gate import (  # noqa: E402
    load_file_crosstalk_thresholds,
    task5_cluster_1_or_2_mask,
)


STATIONS = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
SIM_ROOT = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
SIM_PARAMS = SIM_ROOT / "step_final_simulation_params.csv"
N_SIMULATIONS = 4
GEOMETRY = (0.0, 90.0, 190.0, 420.0)
POSITION_REGION_HALF_MM = 330.0
POSITION_REGION_DIVISIONS = 3
POSITION_CENTER_REGION_WIDTH_MM = 150.0
COS_N = 2.0
SIM_TRIGGER_COMBINATIONS = '["12", "23", "34", "13"]'
TRIGGERS = ("12", "23", "234")
TASK_PRODUCTS = {
    1: ("raw_", "Task 1 · parsed raw detector signals"),
    2: ("cleaned_", "Task 2 · cleaned detector signals"),
    3: ("calibrated_", "Task 3 · calibrated signals and plane observables"),
    4: ("listed_", "Task 4 · listed plane and charge observables"),
    5: ("fitted_", "Task 5 · fitted track and direction observables"),
}
OUT = HERE / "MINGO01"
DATA_STATION = "MINGO01"
DEFAULT_CONFIG = HERE / "comparison_config.json"


def position_region_bounds(ix: int, iy: int) -> tuple[float, float, float, float]:
    """Return shared tiling bounds, with larger surrounding cells around center."""
    center = POSITION_REGION_DIVISIONS // 2
    half_width = POSITION_CENTER_REGION_WIDTH_MM / 2.0
    edges = np.linspace(-POSITION_REGION_HALF_MM, POSITION_REGION_HALF_MM,
                        POSITION_REGION_DIVISIONS + 1)
    # For the configured 3×3 map, move the internal edges around the center cell.
    # That shrinks the center while enlarging the surrounding cells with no gaps.
    if POSITION_REGION_DIVISIONS == 3:
        edges[center] = -half_width
        edges[center + 1] = half_width
    return (float(edges[ix]), float(edges[ix + 1]),
            float(edges[iy]), float(edges[iy + 1]))


def position_region_specs(letters: tuple[str, ...] = ("A", "B", "C", "D")) -> list[dict]:
    """Build the common 3×3 square map used by all position-conditioned plots."""
    specs = []
    for iy in range(POSITION_REGION_DIVISIONS):
        for ix in range(POSITION_REGION_DIVISIONS):
            index = iy * POSITION_REGION_DIVISIONS + ix
            xlo, xhi, ylo, yhi = position_region_bounds(ix, iy)
            specs.append({"name": f"{letters[iy]}{ix + 1}", "ix": ix, "iy": iy,
                          "xlo": xlo, "xhi": xhi, "ylo": ylo, "yhi": yhi,
                          "color": plt.get_cmap("tab20")(index)})
    return specs


def format_independent_region_y_axes(axes: np.ndarray) -> None:
    """Keep per-panel scales legible on dense nine-column region sheets."""
    for ax in np.asarray(axes, dtype=object).flat:
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
        ax.tick_params(axis="y", labelsize=5.5, pad=1)


def load_config(path: Path) -> dict:
    """Load the single run profile used by the task-by-task comparison."""
    if not path.is_file():
        raise FileNotFoundError(f"Comparison config not found: {path}")
    config = json.loads(path.read_text(encoding="utf-8"))
    config["_path"] = path.resolve()
    return config


def station_task_dir(station: str, task: int) -> Path:
    return STATIONS / station / "STAGE_1/EVENT_DATA/STEP_1" / f"TASK_{task}" / "INPUT_FILES/COMPLETED_DIRECTORY"


def latest_efficiency_rows(station: str) -> pd.DataFrame:
    path = STATIONS / station / "STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA/task_4_metadata_robust_efficiency.csv"
    df = pd.read_csv(path, low_memory=False)
    df["filename_base"] = df["filename_base"].astype(str)
    if "execution_timestamp" in df:
        df = df.sort_values("execution_timestamp", kind="mergesort")
    return df.groupby("filename_base", sort=False).tail(1).set_index("filename_base")


def select_simulations(data_basename: str, target_eff: np.ndarray,
                       explicit_basenames: list[str] | None = None,
                       n_simulations: int = N_SIMULATIONS) -> tuple[pd.DataFrame, np.ndarray]:
    """Select files with exact geometry/beam setup and nearest robust efficiency."""
    params = pd.read_csv(SIM_PARAMS)
    params["basename"] = params["file_name"].astype(str).str.removesuffix(".dat")
    mask = np.ones(len(params), dtype=bool)
    for i, z in enumerate(GEOMETRY, start=1):
        mask &= np.isclose(pd.to_numeric(params[f"z_plane_{i}"], errors="coerce"), z, rtol=0, atol=1e-9)
    mask &= np.isclose(pd.to_numeric(params["cos_n"], errors="coerce"), COS_N)
    mask &= params["trigger_combinations"].astype(str).eq(SIM_TRIGGER_COMBINATIONS)
    candidates = params.loc[mask].copy()
    if explicit_basenames:
        missing = sorted(set(explicit_basenames) - set(candidates["basename"].astype(str)))
        if missing:
            raise ValueError(f"Configured simulations do not match the configured geometry/trigger setup: {missing}")
        candidates = candidates.loc[candidates["basename"].astype(str).isin(explicit_basenames)].copy()
    candidates = candidates.loc[candidates["basename"].map(
        lambda base: all((station_task_dir("MINGO00", task) / f"{prefix}{base}.parquet").is_file()
                         for task, (prefix, _) in TASK_PRODUCTS.items())
    )]
    eff_meta = latest_efficiency_rows("MINGO00")
    eff_cols = [f"P{i}_eff_robust_xyphi" for i in range(1, 5)]
    candidates = candidates.join(eff_meta[eff_cols], on="basename", rsuffix="_metadata")
    candidates = candidates.dropna(subset=eff_cols).copy()
    candidates["eff_distance"] = np.linalg.norm(
        candidates[eff_cols].to_numpy(float) - target_eff[None, :], axis=1
    )
    candidates = candidates.sort_values(["eff_distance", "basename"], kind="mergesort").head(n_simulations).copy()
    if candidates.empty:
        raise RuntimeError("No complete simulation products match the configured comparison.")
    candidates["mean_efficiency"] = candidates[eff_cols].mean(axis=1)
    return candidates.reset_index(drop=True), eff_cols


def load_task(station: str, task: int, basename: str) -> pd.DataFrame:
    prefix = TASK_PRODUCTS[task][0]
    path = station_task_dir(station, task) / f"{prefix}{basename}.parquet"
    if not path.is_file():
        raise FileNotFoundError(path)
    frame = pd.read_parquet(path)
    if "event_id" not in frame:
        raise KeyError(f"{path} has no event_id; cannot align task products safely")
    ids = pd.to_numeric(frame["event_id"], errors="coerce")
    if ids.isna().any() or ids.duplicated().any():
        raise ValueError(f"Invalid or duplicate event_id in {path}")
    frame = frame.copy()
    frame["event_id"] = ids.astype(np.int64)
    return frame


def task3_trigger_col(frame: pd.DataFrame) -> str:
    for col in ("tt_task2_cal", "tt_task3_list", "tt_task4_fit", "tt_task1_clean"):
        if col in frame:
            return col
    raise KeyError("No observed trigger-type column found")


def build_gate_ids(station: str, basename: str, calibrated: pd.DataFrame) -> set[int]:
    thresholds, _ = load_file_crosstalk_thresholds(station, [basename])[basename]
    keep = task5_cluster_1_or_2_mask(calibrated, thresholds)
    return set(calibrated.loc[keep, "event_id"].astype(int))


def numeric_values(series: pd.Series, *, circular_phi: bool = False) -> np.ndarray:
    values = pd.to_numeric(series, errors="coerce").to_numpy(float)
    values = values[np.isfinite(values)]
    if circular_phi:
        if values.size and np.nanpercentile(np.abs(values), 95) <= 2 * np.pi + 0.25:
            values = np.degrees(values)
        values = (values + 180.0) % 360.0 - 180.0
    return values


def active_strip_lookup(calibrated: pd.DataFrame, thresholds: np.ndarray) -> pd.DataFrame:
    columns = [f"p{plane}_s{strip}_qsum_cal" for plane in range(1, 5) for strip in range(1, 5)]
    charge = calibrated[columns].apply(pd.to_numeric, errors="coerce")
    threshold_row = pd.Series(np.asarray(thresholds, dtype=float).reshape(-1), index=columns)
    active = charge.gt(threshold_row, axis="columns")
    active.index = pd.Index(calibrated["event_id"].astype(int), name="event_id")
    return active


def cluster_size_1_event_ids(calibrated: pd.DataFrame, thresholds: np.ndarray) -> set[int]:
    """Select events whose active cluster has at most one strip on every plane.

    This event-ID gate is evaluated from calibrated strip activity once, then
    propagated unchanged to Task 1 through the fitted-event products.
    """
    active = active_strip_lookup(calibrated, thresholds).to_numpy(dtype=bool).reshape(-1, 4, 4)
    counts = active.sum(axis=2)
    keep = (counts <= 1).all(axis=1) & (counts.sum(axis=1) > 0)
    return set(calibrated.loc[keep, "event_id"].astype(int))


def stage_observables(task: int, frame: pd.DataFrame, trigger: str,
                      active_lookup: pd.DataFrame) -> dict[str, np.ndarray]:
    """Return each task's primary numeric outputs, pooling only planes in TT."""
    plane_ids = [int(c) for c in trigger]
    event_ids = frame["event_id"].astype(int).to_numpy()
    active_rows = active_lookup.reindex(event_ids).fillna(False).to_numpy(bool)
    result: dict[str, np.ndarray] = {}
    if task in (1, 2):
        for quantity in ("Tsum raw", "Tdif raw", "Qsum raw", "Qdif raw"):
            chunks = []
            for plane in plane_ids:
                for strip in range(1, 5):
                    if quantity.startswith("T"):
                        front = f"p{plane}_s{strip}_ef_t"
                        back = f"p{plane}_s{strip}_eb_t"
                    else:
                        front = f"p{plane}_s{strip}_ef_q"
                        back = f"p{plane}_s{strip}_eb_q"
                    if front not in frame or back not in frame:
                        continue
                    a = pd.to_numeric(frame[front], errors="coerce").to_numpy(float)
                    b = pd.to_numeric(frame[back], errors="coerce").to_numpy(float)
                    channel_active = active_rows[:, (plane - 1) * 4 + strip - 1]
                    if "sum" in quantity:
                        values = (a + b) / 2.0 if quantity.startswith("T") else a + b
                    else:
                        values = a - b
                    chunks.append(values[channel_active & np.isfinite(values)])
            result[quantity] = np.concatenate(chunks) if chunks else np.array([], dtype=float)
    elif task == 3:
        for quantity, suffix in (("Tsum calibrated", "tsum_cal"), ("Tdif calibrated", "tdif_cal"),
                                 ("Qsum calibrated", "qsum_cal"), ("Qdif calibrated", "qdif_cal")):
            chunks = []
            for p in plane_ids:
                for s in range(1, 5):
                    col = f"p{p}_s{s}_{suffix}"
                    if col not in frame:
                        continue
                    values = pd.to_numeric(frame[col], errors="coerce").to_numpy(float)
                    active = active_rows[:, (p - 1) * 4 + s - 1]
                    chunks.append(values[active & np.isfinite(values)])
            result[quantity] = np.concatenate(chunks) if chunks else np.array([], dtype=float)
    elif task == 4:
        # qsum_fc is emitted in the MINGO01 listed product but is absent from
        # the available MINGO00 listed products, so it is not a fair comparison.
        for quantity, suffix in (("Qsum", "qsum"), ("Qdif", "qdif"), ("Tsum", "tsum"),
                                 ("X position", "xpos"), ("Y position", "ypos")):
            chunks = [numeric_values(frame[f"p{p}_{suffix}"]) for p in plane_ids if f"p{p}_{suffix}" in frame]
            result[quantity] = np.concatenate(chunks) if chunks else np.array([], dtype=float)
    else:
        columns = {
            "Theta": ("event_theta", False), "Phi": ("event_phi", True),
            "X": ("event_x", False), "Y": ("event_y", False),
            "XP": ("event_xp", False), "YP": ("event_yp", False),
            "Slowness": ("event_s", False),
            "Chisq": ("event_tim_th_chi_sigmafit_1234", False),
        }
        for label, (column, is_phi) in columns.items():
            values = numeric_values(frame[column], circular_phi=is_phi) if column in frame else np.array([], dtype=float)
            if label == "Theta" and values.size and np.nanpercentile(np.abs(values), 95) <= np.pi + 0.25:
                values = np.degrees(values)
            result[label] = values
    return result


def essential_components(task: int, frame: pd.DataFrame, trigger: str,
                         active_lookup: pd.DataFrame) -> dict[str, dict[str, np.ndarray]]:
    """Keep calibrated strips and listed planes separate for diagnostic plots."""
    planes = [int(c) for c in trigger]
    result: dict[str, dict[str, np.ndarray]] = {}
    if task in (1, 2):
        active_rows = active_lookup.reindex(frame["event_id"].astype(int).to_numpy()).fillna(False).to_numpy(bool)
        for quantity in ("Tdif raw", "Tsum raw", "Qdif raw", "Qsum raw"):
            result[quantity] = {}
            for plane in planes:
                for strip in range(1, 5):
                    suffix = "t" if quantity.startswith("T") else "q"
                    front, back = f"p{plane}_s{strip}_ef_{suffix}", f"p{plane}_s{strip}_eb_{suffix}"
                    if front not in frame or back not in frame:
                        result[quantity][f"P{plane} S{strip}"] = np.array([], dtype=float)
                        continue
                    a = pd.to_numeric(frame[front], errors="coerce").to_numpy(float)
                    b = pd.to_numeric(frame[back], errors="coerce").to_numpy(float)
                    values = ((a + b) / 2.0 if quantity == "Tsum raw" else
                              a + b if quantity == "Qsum raw" else
                              a - b)
                    active = active_rows[:, (plane - 1) * 4 + strip - 1]
                    result[quantity][f"P{plane} S{strip}"] = values[active & np.isfinite(values)]
    elif task == 3:
        active_rows = active_lookup.reindex(frame["event_id"].astype(int).to_numpy()).fillna(False).to_numpy(bool)
        suffixes = (("Tdif calibrated", "tdif_cal"), ("Tsum calibrated", "tsum_cal"),
                    ("Qdif calibrated", "qdif_cal"), ("Qsum calibrated", "qsum_cal"))
        for quantity, suffix in suffixes:
            result[quantity] = {}
            for plane in planes:
                for strip in range(1, 5):
                    column = f"p{plane}_s{strip}_{suffix}"
                    values = pd.to_numeric(frame[column], errors="coerce").to_numpy(float) if column in frame else np.array([])
                    active = active_rows[:, (plane - 1) * 4 + strip - 1]
                    result[quantity][f"P{plane} S{strip}"] = values[active & np.isfinite(values)]
    elif task == 4:
        for quantity, suffix in (("Tsum", "tsum"), ("X position", "xpos"), ("Y position", "ypos"),
                                 ("Qsum", "qsum"), ("Qdif", "qdif")):
            result[quantity] = {}
            for plane in planes:
                column = f"p{plane}_{suffix}"
                result[quantity][f"P{plane}"] = numeric_values(frame[column]) if column in frame else np.array([])
    elif task == 5:
        for quantity, values in stage_observables(task, frame, trigger, active_lookup).items():
            result[quantity] = {"Events": values}
    return result


def trigger_series(frame: pd.DataFrame, task: int) -> pd.Series:
    candidates = {1: "tt_task0_raw", 2: "tt_task1_clean", 3: "tt_task2_cal",
                  4: "tt_task3_list", 5: "tt_task4_fit"}
    col = candidates[task]
    if col not in frame:
        # Early products may omit a task-specific alias; use the nearest stored alias.
        col = task3_trigger_col(frame)
    return frame[col].map(lambda value: str(int(value)) if pd.notna(value) and float(value).is_integer() else str(value))


def histogram(values: np.ndarray, edges: np.ndarray) -> np.ndarray:
    if not len(values):
        return np.zeros(len(edges) - 1)
    counts = np.histogram(values, bins=edges)[0].astype(float)
    total = counts.sum()
    return counts / total if total else np.zeros_like(counts)


def adaptive_histogram_edges(
    values: np.ndarray, bounds: tuple[float, float], *, max_bins: int = 45,
    target_samples_per_bin: int = 30, enabled: bool = True,
) -> np.ndarray:
    """Make shared per-region quantile bins; density plots divide probability by bin width."""
    lo, hi = map(float, bounds)
    if not np.isfinite([lo, hi]).all() or hi <= lo:
        return np.linspace(0.0, 1.0, max(2, max_bins + 1))
    sample = np.asarray(values, dtype=float)
    sample = sample[np.isfinite(sample) & (sample >= lo) & (sample <= hi)]
    if not enabled:
        return np.linspace(lo, hi, max(2, int(max_bins) + 1))
    n_bins = max(1, min(int(max_bins), int(np.ceil(sample.size / max(1, target_samples_per_bin)))))
    if sample.size:
        probabilities = np.linspace(0.0, 1.0, n_bins + 1)
        edges = np.quantile(sample, probabilities)
        edges = np.unique(np.concatenate(([lo], edges, [hi])))
    else:
        edges = np.array([lo, hi], dtype=float)
    if edges.size < 2:
        edges = np.array([lo, hi], dtype=float)
    return edges


def histogram_per_event(values: np.ndarray, edges: np.ndarray, denominator: int) -> np.ndarray:
    """Bin counts divided by all selected source events, including other TTs."""
    if not len(values) or denominator <= 0:
        return np.zeros(len(edges) - 1)
    return np.histogram(values, bins=edges)[0].astype(float) / float(denominator)


def js_distance(p: np.ndarray, q: np.ndarray) -> float:
    from scipy.spatial.distance import jensenshannon
    if p.sum() <= 0 or q.sum() <= 0:
        return float("nan")
    return float(jensenshannon(p, q, base=2))


def finite_edges(arrays: list[np.ndarray], *, circular: bool = False) -> np.ndarray:
    if circular:
        return np.linspace(-180, 180, 73)
    pooled = np.concatenate([a[np.isfinite(a)] for a in arrays if a.size]) if any(a.size for a in arrays) else np.array([])
    if pooled.size == 0:
        return np.linspace(-1, 1, 41)
    lo, hi = np.quantile(pooled, [0.005, 0.995])
    if not np.isfinite(lo + hi) or lo == hi:
        lo, hi = float(np.min(pooled)) - 0.5, float(np.max(pooled)) + 0.5
    return np.linspace(float(lo), float(hi), 61)


def retain_finite_values(values: np.ndarray) -> tuple[np.ndarray, int, int, float]:
    """Keep finite samples, including physical zero, and audit zero prevalence."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    tolerance = max(1e-12, float(np.max(np.abs(values))) * 1e-12) if values.size else 1e-12
    exact = int(np.count_nonzero(values == 0.0))
    near = int(np.count_nonzero((values != 0.0) & (np.abs(values) <= tolerance)))
    return values, exact, near, tolerance


def cut_event_ids(frames: dict[int, pd.DataFrame], cuts: list[dict]) -> set[int]:
    """Evaluate configured numeric cuts across task products by event_id."""
    if not cuts:
        return set.intersection(*(set(f["event_id"].astype(int)) for f in frames.values()))
    operations = {"lt": lambda s, x: s < x, "le": lambda s, x: s <= x,
                  "gt": lambda s, x: s > x, "ge": lambda s, x: s >= x,
                  "eq": lambda s, x: s == x, "ne": lambda s, x: s != x}
    keep: set[int] | None = None
    for cut in cuts:
        task, column, op = int(cut["task"]), str(cut["column"]), str(cut["op"])
        if task not in frames or op not in operations or column not in frames[task]:
            raise ValueError(f"Invalid cut definition or unavailable column: {cut}")
        frame = frames[task]
        values = pd.to_numeric(frame[column], errors="coerce")
        passed = set(frame.loc[operations[op](values, float(cut["value"])), "event_id"].astype(int))
        keep = passed if keep is None else keep & passed
    return keep or set()


def tdif_lineage_arrays(task: int, frame: pd.DataFrame, trigger: str,
                        active_lookup: pd.DataFrame) -> dict[str, dict[str, np.ndarray]]:
    """Return matched per-strip Tdif, Tsum, Qsum, Qdif samples for lineage checks."""
    event_ids = frame["event_id"].astype(int).to_numpy()
    active = active_lookup.reindex(event_ids).fillna(False).to_numpy(bool)
    tt = trigger_series(frame, task).to_numpy() == trigger
    result: dict[str, dict[str, np.ndarray]] = {}
    for plane in (int(c) for c in trigger):
        for strip in range(1, 5):
            idx = (plane - 1) * 4 + strip - 1
            if task in (1, 2):
                columns = (f"p{plane}_s{strip}_ef_t", f"p{plane}_s{strip}_eb_t",
                           f"p{plane}_s{strip}_ef_q", f"p{plane}_s{strip}_eb_q")
                if not all(column in frame for column in columns):
                    continue
                ef_t, eb_t, ef_q, eb_q = [pd.to_numeric(frame[c], errors="coerce").to_numpy(float)
                                            for c in columns]
                values = {"Tdif": ef_t - eb_t, "Tsum": (ef_t + eb_t) / 2,
                          "Qsum": ef_q + eb_q, "Qdif": ef_q - eb_q}
            elif task == 3:
                columns = {name: f"p{plane}_s{strip}_{suffix}" for name, suffix in
                           (("Tdif", "tdif_cal"), ("Tsum", "tsum_cal"),
                            ("Qsum", "qsum_cal"), ("Qdif", "qdif_cal"))}
                if not all(column in frame for column in columns.values()):
                    continue
                values = {name: pd.to_numeric(frame[column], errors="coerce").to_numpy(float)
                          for name, column in columns.items()}
            else:
                continue
            common = active[:, idx] & tt
            common &= np.logical_and.reduce([np.isfinite(value) for value in values.values()])
            component = f"P{plane} S{strip}"
            result[component] = {name: value[common] for name, value in values.items()}
    return result


def write_tdif_lineage_diagnostics(datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]],
                                   output_dir: Path) -> tuple[Path, Path]:
    """Summarize per-strip Tdif shape and correlations through Tasks 1–3."""
    from scipy.stats import pearsonr, spearmanr

    shape_rows: list[dict] = []
    correlation_rows: list[dict] = []
    for gate, ids_by_file in gate_ids_by_gate.items():
        for task in (1, 2, 3):
            for trigger in TRIGGERS:
                extracted = {}
                for dataset in datasets:
                    frame = dataset["frames"][task]
                    selected = frame.loc[frame["event_id"].isin(ids_by_file[dataset["basename"]])]
                    extracted[dataset["basename"]] = tdif_lineage_arrays(
                        task, selected, trigger, dataset["active_lookup"])
                components = sorted(set.intersection(*[
                    set(values) for values in extracted.values()
                ])) if extracted else []
                for component in components:
                    data_set = next(ds for ds in datasets if ds["source"] == "data")
                    data_values = extracted[data_set["basename"]][component]
                    for dataset in datasets:
                        values = extracted[dataset["basename"]][component]
                        tdif = values["Tdif"]
                        for variable, samples in values.items():
                            row = {"source_task": task, "gate": gate, "trigger": trigger,
                                   "component": component, "variable": variable,
                                   "source": dataset["source"], "basename": dataset["basename"],
                                   "n": len(samples),
                                   "value_mean": float(np.mean(samples)) if len(samples) else np.nan,
                                   "value_std": float(np.std(samples)) if len(samples) else np.nan}
                            for quantile in (0.01, 0.05, 0.5, 0.95, 0.99):
                                row[f"value_q{int(quantile * 100):02d}"] = (
                                    float(np.quantile(samples, quantile)) if len(samples) else np.nan)
                            data_samples = data_values[variable]
                            if dataset["source"] == "simulation" and len(data_samples) and len(samples):
                                edges = finite_edges([data_samples, samples])
                                row["js_distance_to_data"] = js_distance(
                                    histogram(data_samples, edges), histogram(samples, edges))
                            else:
                                row["js_distance_to_data"] = np.nan
                            shape_rows.append(row)

                        for variable in ("Tsum", "Qsum", "Qdif"):
                            x = values[variable]
                            valid = np.isfinite(tdif) & np.isfinite(x)
                            x, y = x[valid], tdif[valid]
                            enough = len(x) >= 3 and np.std(x) > 0 and np.std(y) > 0
                            correlation_rows.append({
                                "source_task": task, "gate": gate, "trigger": trigger,
                                "component": component, "source": dataset["source"],
                                "basename": dataset["basename"], "x_variable": variable,
                                "n": len(x),
                                "pearson_r": float(pearsonr(x, y).statistic) if enough else np.nan,
                                "spearman_r": float(spearmanr(x, y).statistic) if enough else np.nan,
                            })
    output_dir.mkdir(parents=True, exist_ok=True)
    shape_path = output_dir / "92_strip_lineage_shapes.csv"
    corr_path = output_dir / "93_Tdif_lineage_correlations.csv"
    pd.DataFrame(shape_rows).to_csv(shape_path, index=False, float_format="%.7g")
    pd.DataFrame(correlation_rows).to_csv(corr_path, index=False, float_format="%.7g")
    return shape_path, corr_path


def make_plane2_tdif_qsum_study(datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]],
                                output_dir: Path, *, max_points_per_source: int = 4500) -> pd.DataFrame:
    """Focus on plane-2 Tdif versus strip Qsum before and after calibration."""
    from scipy.stats import spearmanr

    stages = ((2, "Task 2 cleaned", "ef_t", "eb_t", "ef_q", "eb_q"),
              (3, "Task 3 calibrated", "tdif_cal", None, "qsum_cal", None))
    triggers = tuple(trigger for trigger in TRIGGERS if "2" in trigger)
    sample_map: dict[tuple[str, str, int, int, str], tuple[np.ndarray, np.ndarray]] = {}
    summary_rows: list[dict] = []
    for gate, ids_by_file in gate_ids_by_gate.items():
        for dataset in datasets:
            for task, stage_name, tdif_suffix, _, qsum_suffix, _ in stages:
                frame = dataset["frames"][task]
                ids = frame["event_id"].astype(int).to_numpy()
                keep_gate = np.isin(ids, np.fromiter(ids_by_file[dataset["basename"]], dtype=np.int64))
                active = dataset["active_lookup"].reindex(ids).fillna(False).to_numpy(bool)
                tt_values = trigger_series(frame, task).to_numpy()
                for trigger in triggers:
                    for strip in range(1, 5):
                        if task == 2:
                            cols = [f"p2_s{strip}_ef_t", f"p2_s{strip}_eb_t",
                                    f"p2_s{strip}_ef_q", f"p2_s{strip}_eb_q"]
                            if not all(c in frame for c in cols):
                                continue
                            ef_t, eb_t, ef_q, eb_q = [pd.to_numeric(frame[c], errors="coerce").to_numpy(float) for c in cols]
                            tdif, qsum = ef_t - eb_t, ef_q + eb_q
                        else:
                            tdif_col, qsum_col = f"p2_s{strip}_{tdif_suffix}", f"p2_s{strip}_{qsum_suffix}"
                            if tdif_col not in frame or qsum_col not in frame:
                                continue
                            tdif = pd.to_numeric(frame[tdif_col], errors="coerce").to_numpy(float)
                            qsum = pd.to_numeric(frame[qsum_col], errors="coerce").to_numpy(float)
                        strip_active = active[:, 4 + strip - 1]
                        valid = keep_gate & (tt_values == trigger) & strip_active & np.isfinite(tdif) & np.isfinite(qsum)
                        x, y = qsum[valid], tdif[valid]
                        sample_map[(gate, trigger, task, strip, dataset["basename"])] = (x, y)
                        data_set = next(d for d in datasets if d["source"] == "data")
                        data_x, _ = sample_map.get((gate, trigger, task, strip, data_set["basename"]), (np.array([]), np.array([])))
                        if len(data_x) >= 4 and np.unique(data_x).size >= 4:
                            q_edges = np.unique(np.quantile(data_x, [0, .25, .5, .75, 1]))
                        else:
                            q_edges = np.array([])
                        rho = float(spearmanr(x, y).statistic) if len(x) >= 3 and np.std(x) > 0 and np.std(y) > 0 else np.nan
                        base = {"gate": gate, "trigger": trigger, "plane": 2, "strip": strip,
                                "task": task, "stage": stage_name, "source": dataset["source"],
                                "basename": dataset["basename"], "n": len(x), "spearman_qsum_tdif": rho,
                                "qsum_median": float(np.median(x)) if len(x) else np.nan,
                                "tdif_median": float(np.median(y)) if len(y) else np.nan,
                                "abs_tdif_median": float(np.median(np.abs(y))) if len(y) else np.nan}
                        if len(q_edges) >= 3:
                            for qbin in range(4):
                                lo, hi = q_edges[qbin], q_edges[qbin + 1]
                                mask = (x >= lo) & ((x <= hi) if qbin == 3 else (x < hi))
                                base[f"q{qbin+1}_qsum_lo"] = float(lo)
                                base[f"q{qbin+1}_qsum_hi"] = float(hi)
                                base[f"q{qbin+1}_n"] = int(mask.sum())
                                base[f"q{qbin+1}_abs_tdif_median"] = float(np.median(np.abs(y[mask]))) if mask.any() else np.nan
                                base[f"q{qbin+1}_abs_tdif_q90"] = float(np.quantile(np.abs(y[mask]), .90)) if mask.any() else np.nan
                                base[f"q{qbin+1}_abs_tdif_q99"] = float(np.quantile(np.abs(y[mask]), .99)) if mask.any() else np.nan
                                base[f"q{qbin+1}_tdif_median"] = float(np.median(y[mask])) if mask.any() else np.nan
                        summary_rows.append(base)

    out_dir = output_dir / "TASK_2"
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261111)
    for gate_order, gate in enumerate(gate_ids_by_gate, start=1):
        for trigger_order, trigger in enumerate(triggers, start=1):
            fig, axes = plt.subplots(4, 2, figsize=(13, 13), squeeze=False, constrained_layout=True)
            for strip in range(1, 5):
                for col, (task, stage_name, *_rest) in enumerate(stages):
                    ax = axes[strip - 1, col]
                    data_set = next(d for d in datasets if d["source"] == "data")
                    data_x, _ = sample_map.get((gate, trigger, task, strip, data_set["basename"]), (np.array([]), np.array([])))
                    if len(data_x) >= 4:
                        q25 = float(np.quantile(data_x, .25))
                        ax.axvspan(float(np.min(data_x)), q25, color="#f2c14e", alpha=.16, zorder=0,
                                   label="Data lowest Qsum quartile")
                        ax.axvline(q25, color="#a87900", linewidth=.8, linestyle="--", zorder=1)
                    for dataset in datasets:
                        x, y = sample_map.get((gate, trigger, task, strip, dataset["basename"]), (np.array([]), np.array([])))
                        if not len(x):
                            continue
                        if len(x) > max_points_per_source:
                            sel = rng.choice(len(x), max_points_per_source, replace=False)
                            px, py = x[sel], y[sel]
                        else:
                            px, py = x, y
                        label = "Data" if dataset["source"] == "data" else dataset["basename"]
                        is_data = dataset["source"] == "data"
                        ax.scatter(px, py, s=5 if is_data else 4, alpha=.22 if is_data else .10,
                                   label=label, rasterized=True)
                    all_y = [sample_map[(gate, trigger, task, strip, d["basename"])][1]
                             for d in datasets if len(sample_map.get((gate, trigger, task, strip, d["basename"]), ([], []))[1])]
                    if all_y:
                        pooled_y = np.concatenate(all_y)
                        low_y, high_y = np.quantile(pooled_y, [.005, .995])
                        if low_y < high_y:
                            ax.set_ylim(float(low_y), float(high_y))
                    ax.set_title(f"P2 S{strip} · {stage_name}", loc="left", fontsize=10)
                    ax.set_xlabel("Qsum (strip charge)")
                    ax.set_ylabel("Tdif")
                    ax.grid(alpha=.18)
                    if strip == 1 and col == 0:
                        ax.legend(fontsize=6, markerscale=2, ncol=2)
            fig.suptitle(f"Plane 2 Tdif vs strip Qsum · TT{trigger} · {gate}\n"
                         "Data and simulations; active strips only; y range shows pooled 0.5–99.5%", fontsize=14)
            fig.savefig(out_dir / f"94_TT_{trigger}__{gate_order:02d}_GATE_{gate}__plane2_tdif_vs_qsum.png",
                        dpi=150, bbox_inches="tight")
            plt.close(fig)
    summary = pd.DataFrame(summary_rows)
    summary.to_csv(out_dir / "95_plane2_tdif_vs_qsum_summary.csv", index=False, float_format="%.7g")
    colors = plt.get_cmap("tab10").colors
    sources = [d["basename"] for d in datasets]
    source_labels = ["Data" if d["source"] == "data" else d["basename"] for d in datasets]
    for gate_order, gate in enumerate(gate_ids_by_gate, start=1):
        for trigger_order, trigger in enumerate(triggers, start=1):
            fig, axes = plt.subplots(4, 2, figsize=(13, 12), squeeze=False, constrained_layout=True)
            for strip in range(1, 5):
                for col, (task, stage_name, *_rest) in enumerate(stages):
                    ax = axes[strip - 1, col]
                    group_width = .82 / len(sources)
                    xbase = np.arange(4, dtype=float)
                    for source_idx, (basename, source_label) in enumerate(zip(sources, source_labels)):
                        rows = summary[(summary.gate == gate) & (summary.trigger == trigger) &
                                       (summary.task == task) & (summary.strip == strip) &
                                       (summary.basename == basename)]
                        if rows.empty:
                            continue
                        vals = [float(rows.iloc[0].get(f"q{q}_abs_tdif_q99", np.nan)) for q in range(1, 5)]
                        offset = (source_idx - (len(sources) - 1) / 2) * group_width
                        ax.bar(xbase + offset, vals, width=group_width * .92, color=colors[source_idx % len(colors)],
                               alpha=.9 if source_idx == 0 else .68, label=source_label)
                    ax.set_xticks(xbase, ["Q1 low", "Q2", "Q3", "Q4 high"])
                    ax.set_title(f"P2 S{strip} · {stage_name}", loc="left", fontsize=10)
                    ax.set_ylabel("99th percentile |Tdif|")
                    ax.grid(axis="y", alpha=.2)
                    if strip == 1 and col == 0:
                        ax.legend(fontsize=6, ncol=2)
            fig.suptitle(f"Plane 2 Tdif tail versus strip charge · TT{trigger} · {gate}\n"
                         "Qsum quartiles are defined from data per strip and reused for simulations", fontsize=14)
            fig.savefig(out_dir / f"96_TT_{trigger}__{gate_order:02d}_GATE_{gate}__plane2_low_charge_tdif_tails.png",
                        dpi=150, bbox_inches="tight")
            plt.close(fig)
    return summary


def make_data_plane2_tdif_charge_cut_histograms(dataset: dict, event_ids: set[int],
                                                output_dir: Path,
                                                charge_thresholds: tuple[float, ...] = (0, 5, 10, 20, 30)) -> pd.DataFrame:
    """Show data-only calibrated plane-2 Tdif histograms after strip Qsum cuts."""
    frame = dataset["frames"][3]
    ids = frame["event_id"].astype(int).to_numpy()
    gate_mask = np.isin(ids, np.fromiter(event_ids, dtype=np.int64))
    active = dataset["active_lookup"].reindex(ids).fillna(False).to_numpy(bool)
    tts = trigger_series(frame, 3).to_numpy()
    triggers = tuple(trigger for trigger in TRIGGERS if "2" in trigger)
    rows: list[dict] = []
    out_dir = output_dir / "TASK_2"
    out_dir.mkdir(parents=True, exist_ok=True)
    colors = plt.get_cmap("viridis")(np.linspace(.08, .9, len(charge_thresholds)))
    core_edges = np.linspace(-1.0, 1.0, 101)

    for trigger_order, trigger in enumerate(triggers, start=1):
        fig, axes = plt.subplots(4, 2, figsize=(13, 12), squeeze=False, constrained_layout=True)
        for strip in range(1, 5):
            idx = 4 + strip - 1
            tdif_col, qsum_col = f"p2_s{strip}_tdif_cal", f"p2_s{strip}_qsum_cal"
            if tdif_col not in frame or qsum_col not in frame:
                continue
            tdif = pd.to_numeric(frame[tdif_col], errors="coerce").to_numpy(float)
            qsum = pd.to_numeric(frame[qsum_col], errors="coerce").to_numpy(float)
            eligible = gate_mask & (tts == trigger) & active[:, idx] & np.isfinite(tdif) & np.isfinite(qsum)
            pooled_tdif = tdif[eligible]
            edges = finite_edges([pooled_tdif])
            for threshold, color in zip(charge_thresholds, colors):
                selected = eligible & (qsum > threshold)
                values = tdif[selected]
                rows.append({"trigger": trigger, "plane": 2, "strip": strip,
                             "charge_cut": f"Qsum>{threshold:g}", "qsum_threshold": threshold,
                             "events": int(selected.sum()), "eligible_active_events": int(eligible.sum()),
                             "acceptance": float(selected.sum() / eligible.sum()) if eligible.any() else np.nan,
                             "tdif_median": float(np.median(values)) if len(values) else np.nan,
                             "tdif_q99_abs": float(np.quantile(np.abs(values), .99)) if len(values) else np.nan,
                             "core_minus_0p5_count": int(np.count_nonzero((values >= -.6) & (values <= -.4))),
                             "core_minus_0p5_fraction": float(np.mean((values >= -.6) & (values <= -.4))) if len(values) else np.nan,
                             "core_plus_0p5_count": int(np.count_nonzero((values >= .4) & (values <= .6))),
                             "core_plus_0p5_fraction": float(np.mean((values >= .4) & (values <= .6))) if len(values) else np.nan})
                if len(values):
                    density, _ = np.histogram(values, bins=edges, density=True)
                    core_values = values[(values >= -1.0) & (values <= 1.0)]
                    core_counts, _ = np.histogram(core_values, bins=core_edges)
                    core_density = core_counts / (len(values) * np.diff(core_edges))
                    label = f"Qsum>{threshold:g} (n={len(values)})"
                    axes[strip - 1, 0].stairs(density, edges, color=color, linewidth=1.7, label=label)
                    axes[strip - 1, 1].stairs(core_density, core_edges, color=color, linewidth=1.7,
                                             label=label)
            for col, ax in enumerate(axes[strip - 1]):
                ax.set_title(f"P2 S{strip} · {'full central range' if col == 0 else 'core zoom'}", loc="left", fontsize=10)
                ax.set_xlabel("Calibrated Tdif")
                ax.set_ylabel("Fraction per Tdif unit")
                ax.grid(alpha=.2)
                if col == 1:
                    ax.set_xlim(-1, 1)
                    ax.axvspan(-.6, -.4, color="#777777", alpha=.08, zorder=0)
                    ax.axvspan(.4, .6, color="#777777", alpha=.08, zorder=0)
                elif pooled_tdif.size:
                    lo, hi = np.quantile(pooled_tdif, [.005, .995])
                    ax.set_xlim(float(lo), float(hi))
                ax.legend(fontsize=7, ncol=2)
        fig.suptitle(f"{DATA_STATION} plane 2 calibrated Tdif after strip charge cuts · TT{trigger}\n"
                     "Task 3 data only; no extra event gate; Qsum threshold applied strip by strip", fontsize=14)
        fig.savefig(out_dir / f"97_TT_{trigger_order:02d}_{trigger}__data_only_plane2_cal_tdif_charge_cuts.png",
                    dpi=150, bbox_inches="tight")
        plt.close(fig)
    summary = pd.DataFrame(rows)
    summary.to_csv(out_dir / "98_data_only_plane2_cal_tdif_charge_cut_counts.csv", index=False,
                   float_format="%.7g")
    return summary


def make_task2_tdif_offset_timeline(station: str, output_dir: Path, *, days: int = 7) -> pd.DataFrame:
    """Plot the Task-2 per-strip Tdif calibration offsets over recent executions."""
    metadata_path = station_task_dir(station, 2).parents[1] / "METADATA" / "task_2_metadata_calibration.csv"
    header = pd.read_csv(metadata_path, nrows=0).columns
    value_cols = [c for c in header if c.startswith("P") and c.endswith("_T_dif")]
    required = {"filename_base", "execution_timestamp"}
    if not required.issubset(header) or len(value_cols) != 16:
        raise ValueError(f"Unexpected Task-2 Tdif calibration metadata schema: {metadata_path}")
    frame = pd.read_csv(metadata_path, usecols=[*sorted(required), *value_cols], low_memory=False)
    frame["timestamp"] = pd.to_datetime(frame["execution_timestamp"],
                                         format="%Y-%m-%d_%H.%M.%S", errors="coerce")
    frame = frame.dropna(subset=["timestamp"])
    if frame.empty:
        raise ValueError(f"No valid execution timestamps in {metadata_path}")
    latest = frame["timestamp"].max()
    cutoff = latest - pd.Timedelta(days=days)
    frame = frame.loc[frame["timestamp"] >= cutoff].copy()

    # Retain one latest calibration record per distinct input file in the
    # window, so files reprocessed several times do not get extra weight.
    per_file = (frame.sort_values("timestamp", kind="mergesort")
                .drop_duplicates("filename_base", keep="last"))
    long = per_file.melt(id_vars=["filename_base", "timestamp"], value_vars=value_cols,
                         var_name="component",
                         value_name="tdif_offset_ns")
    long["plane"] = long["component"].str.extract(r"^P([1-4])_").astype(int)
    long["strip"] = long["component"].str.extract(r"_s([1-4])_").astype(int)
    long["date"] = long["timestamp"].dt.floor("D")
    long = long.dropna(subset=["tdif_offset_ns"])
    daily = (long.groupby(["date", "plane", "strip"], as_index=False)
             .agg(calibration_files=("filename_base", "nunique"),
                  median_offset_ns=("tdif_offset_ns", "median"),
                  q10_offset_ns=("tdif_offset_ns", lambda x: x.quantile(.10)),
                  q90_offset_ns=("tdif_offset_ns", lambda x: x.quantile(.90)),
                  min_offset_ns=("tdif_offset_ns", "min"),
                  max_offset_ns=("tdif_offset_ns", "max")))
    daily["daily_q90_q10_span_ns"] = daily["q90_offset_ns"] - daily["q10_offset_ns"]
    file_summary = (long.groupby(["plane", "strip"], as_index=False)
                    .agg(files=("filename_base", "nunique"),
                         median_offset_ns=("tdif_offset_ns", "median"),
                         q10_offset_ns=("tdif_offset_ns", lambda x: x.quantile(.10)),
                         q90_offset_ns=("tdif_offset_ns", lambda x: x.quantile(.90)),
                         min_offset_ns=("tdif_offset_ns", "min"),
                         max_offset_ns=("tdif_offset_ns", "max")))
    file_summary["q90_q10_span_ns"] = file_summary["q90_offset_ns"] - file_summary["q10_offset_ns"]
    file_summary["full_range_ns"] = file_summary["max_offset_ns"] - file_summary["min_offset_ns"]
    task2_out = output_dir / "TASK_2"
    task2_out.mkdir(parents=True, exist_ok=True)
    daily.to_csv(task2_out / "99_Tdif_offset_last_7_days_daily_summary.csv",
                 index=False, float_format="%.7g")
    file_summary.to_csv(task2_out / "99_Tdif_offset_last_7_days_file_summary.csv",
                        index=False, float_format="%.7g")

    fig, axes = plt.subplots(4, 4, figsize=(17, 12), squeeze=False, sharex=True)
    for plane in range(1, 5):
        for strip in range(1, 5):
            ax = axes[plane - 1, strip - 1]
            component = f"P{plane}_s{strip}_T_dif"
            values = long.loc[long["component"] == component].sort_values("timestamp")
            daily_values = daily.loc[(daily["plane"] == plane) & (daily["strip"] == strip)].sort_values("date")
            if not values.empty:
                ax.scatter(values["timestamp"], values["tdif_offset_ns"], s=10, alpha=.22,
                           color="tab:blue", label="Distinct input file")
            if not daily_values.empty:
                ax.fill_between(daily_values["date"], daily_values["q10_offset_ns"],
                                daily_values["q90_offset_ns"], color="tab:orange", alpha=.22,
                                label="Daily 10–90%")
                ax.plot(daily_values["date"], daily_values["median_offset_ns"],
                        color="tab:red", linewidth=1.5, marker="o", markersize=3,
                        label="Daily median")
            ax.set_title(f"P{plane} S{strip}", loc="left", fontsize=10)
            ax.grid(alpha=.2)
            if strip == 1:
                ax.set_ylabel("Task 2 Tdif offset (ns)")
            if plane == 4:
                ax.tick_params(axis="x", rotation=30)
            if plane == 1 and strip == 1:
                ax.legend(fontsize=7)
    fig.suptitle(f"{station} Task 2 Tdif calibration offsets · last {days} days\n"
                 f"{cutoff:%Y-%m-%d %H:%M} to {latest:%Y-%m-%d %H:%M} · latest record per distinct file",
                 fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, .95])
    fig.savefig(task2_out / "99_Tdif_calibration_offsets_last_7_days.png",
                dpi=160, bbox_inches="tight")
    plt.close(fig)
    return file_summary


def make_median_tdif_offset_histogram_check(station: str, output_dir: Path,
                                            *, days: int = 7) -> pd.DataFrame:
    """Compare recent Task-3 Tdif histograms with file offsets replaced by their median."""
    task2_meta = station_task_dir(station, 2).parents[1] / "METADATA" / "task_2_metadata_calibration.csv"
    task3_meta = station_task_dir(station, 3).parents[1] / "METADATA" / "task_3_metadata_execution.csv"
    product_dir = station_task_dir(station, 3)
    header = pd.read_csv(task2_meta, nrows=0).columns
    offset_cols = [f"P{p}_s{s}_T_dif" for p in range(1, 5) for s in range(1, 5)]
    width_cols = []
    width_for_strip: dict[tuple[int, int], list[str]] = {}
    for p in range(1, 5):
        for s in range(1, 5):
            candidates = [
                f"P{p}_s{s}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}"
                for side in ("front", "back")
            ] + [f"P{p}_s{s}_Q_crosstalk_width_10_90_{side}" for side in ("front", "back")]
            available = [c for c in candidates if c in header]
            width_for_strip[(p, s)] = available
            width_cols.extend(available)
    required_meta = ["filename_base", "execution_timestamp", *offset_cols, *dict.fromkeys(width_cols)]
    calib = pd.read_csv(task2_meta, usecols=required_meta, low_memory=False)
    calib["cal_ts"] = pd.to_datetime(calib["execution_timestamp"], format="%Y-%m-%d_%H.%M.%S", errors="coerce")
    task3_exec = pd.read_csv(task3_meta, usecols=["filename_base", "execution_timestamp"], low_memory=False)
    task3_exec["task3_ts"] = pd.to_datetime(task3_exec["execution_timestamp"], format="%Y-%m-%d_%H.%M.%S", errors="coerce")
    task3_exec = task3_exec.dropna(subset=["task3_ts"]).sort_values("task3_ts").drop_duplicates("filename_base", keep="last")
    latest = task3_exec["task3_ts"].max()
    cutoff = latest - pd.Timedelta(days=days)
    task3_exec = task3_exec.loc[task3_exec["task3_ts"] >= cutoff].copy()
    if task3_exec.empty:
        raise ValueError(f"No Task-3 files in the last {days} days for {station}")

    calib_groups = {str(base): group.sort_values("cal_ts") for base, group in calib.groupby("filename_base", sort=False)}
    selected: list[dict] = []
    for row in task3_exec.itertuples(index=False):
        base = str(row.filename_base)
        product = product_dir / f"calibrated_{base}.parquet"
        candidates = calib_groups.get(base)
        if not product.is_file() or candidates is None:
            continue
        valid_cal = candidates.loc[candidates["cal_ts"] <= row.task3_ts]
        if valid_cal.empty:
            continue
        cal_row = valid_cal.iloc[-1]
        offsets = np.array([pd.to_numeric(pd.Series([cal_row[c]]), errors="coerce").iloc[0]
                            for c in offset_cols], dtype=float).reshape(4, 4)
        thresholds = np.full((4, 4), np.nan, dtype=float)
        for p in range(1, 5):
            for s in range(1, 5):
                side_values = []
                for side in ("front", "back"):
                    names = [f"P{p}_s{s}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}",
                             f"P{p}_s{s}_Q_crosstalk_width_10_90_{side}"]
                    for name in names:
                        if name not in cal_row.index:
                            continue
                        value = pd.to_numeric(pd.Series([cal_row[name]]), errors="coerce").iloc[0]
                        if np.isfinite(value) and value > 0:
                            side_values.append(float(value))
                            break
                if side_values:
                    thresholds[p - 1, s - 1] = float(np.mean(side_values) / 2)
        if not np.isfinite(offsets).all() or not np.isfinite(thresholds).all():
            continue
        selected.append({"basename": base, "task3_ts": row.task3_ts, "product": product,
                         "offsets": offsets, "thresholds": thresholds})
    if len(selected) < 2:
        raise ValueError(f"Only {len(selected)} matched Task-2/Task-3 files for the median-offset check")

    median_offsets = np.median(np.stack([item["offsets"] for item in selected]), axis=0)
    actual_samples: dict[tuple[int, int], list[np.ndarray]] = {(p, s): [] for p in range(1, 5) for s in range(1, 5)}
    median_samples: dict[tuple[int, int], list[np.ndarray]] = {(p, s): [] for p in range(1, 5) for s in range(1, 5)}
    for item in selected:
        cols = [f"p{p}_s{s}_{suffix}" for p in range(1, 5) for s in range(1, 5)
                for suffix in ("tdif_cal", "qsum_cal")]
        frame = pd.read_parquet(item["product"], columns=cols)
        for p in range(1, 5):
            for s in range(1, 5):
                actual = pd.to_numeric(frame[f"p{p}_s{s}_tdif_cal"], errors="coerce").to_numpy(float)
                qsum = pd.to_numeric(frame[f"p{p}_s{s}_qsum_cal"], errors="coerce").to_numpy(float)
                active = np.isfinite(actual) & np.isfinite(qsum) & (qsum > item["thresholds"][p - 1, s - 1])
                actual = actual[active]
                if not len(actual):
                    continue
                adjusted = actual + item["offsets"][p - 1, s - 1] - median_offsets[p - 1, s - 1]
                actual_samples[(p, s)].append(actual)
                median_samples[(p, s)].append(adjusted)

    task2_out = output_dir / "TASK_2"
    task2_out.mkdir(parents=True, exist_ok=True)
    records = []
    fig, axes = plt.subplots(4, 4, figsize=(17, 12), squeeze=False, constrained_layout=True)
    for p in range(1, 5):
        for s in range(1, 5):
            actual = np.concatenate(actual_samples[(p, s)]) if actual_samples[(p, s)] else np.array([])
            median_cal = np.concatenate(median_samples[(p, s)]) if median_samples[(p, s)] else np.array([])
            ax = axes[p - 1, s - 1]
            if not len(actual) or not len(median_cal):
                ax.set_visible(False)
                continue
            edges = finite_edges([actual, median_cal])
            p_actual, p_median = histogram(actual, edges), histogram(median_cal, edges)
            ax.stairs(p_actual, edges, label="Offsets actually used", color="tab:blue", linewidth=1.5)
            ax.stairs(p_median, edges, label="One median offset", color="tab:orange", linewidth=1.5)
            ax.axvline(-.5, color="0.4", linestyle=":", linewidth=.8)
            ax.axvline(.5, color="0.4", linestyle=":", linewidth=.8)
            ax.set_title(f"P{p} S{s}", loc="left", fontsize=10)
            ax.set_xlabel("Calibrated Tdif (ns)")
            ax.set_ylabel("Fraction per bin")
            ax.grid(alpha=.2)
            if p == 1 and s == 1:
                ax.legend(fontsize=7)
            from scipy.spatial.distance import jensenshannon
            row = {"plane": p, "strip": s, "files": len(selected),
                   "active_samples": len(actual),
                   "median_offset_used_ns": float(median_offsets[p - 1, s - 1]),
                   "actual_offset_q10_ns": float(np.quantile([x["offsets"][p - 1, s - 1] for x in selected], .1)),
                   "actual_offset_q90_ns": float(np.quantile([x["offsets"][p - 1, s - 1] for x in selected], .9)),
                   "offset_q90_q10_span_ns": float(np.quantile([x["offsets"][p - 1, s - 1] for x in selected], .9)
                                                  - np.quantile([x["offsets"][p - 1, s - 1] for x in selected], .1)),
                   "tdif_actual_median_ns": float(np.median(actual)),
                   "tdif_median_offset_median_ns": float(np.median(median_cal)),
                   "tdif_actual_q99_abs_ns": float(np.quantile(np.abs(actual), .99)),
                   "tdif_median_offset_q99_abs_ns": float(np.quantile(np.abs(median_cal), .99)),
                   "actual_frac_near_minus_0p5": float(np.mean((actual >= -.6) & (actual <= -.4))),
                   "median_frac_near_minus_0p5": float(np.mean((median_cal >= -.6) & (median_cal <= -.4))),
                   "actual_frac_near_plus_0p5": float(np.mean((actual >= .4) & (actual <= .6))),
                   "median_frac_near_plus_0p5": float(np.mean((median_cal >= .4) & (median_cal <= .6))),
                   "histogram_js_distance": float(jensenshannon(p_actual, p_median, base=2))}
            records.append(row)
    fig.suptitle(f"{DATA_STATION} Task-3 calibrated Tdif · actual file offsets vs common median offsets\n"
                 f"{len(selected)} files, {cutoff:%Y-%m-%d}–{latest:%Y-%m-%d}; same active events; dotted lines at ±0.5 ns",
                 fontsize=14)
    fig.savefig(task2_out / "100_Tdif_hist_actual_vs_median_offset_last_7_days.png",
                dpi=160, bbox_inches="tight")
    plt.close(fig)
    summary = pd.DataFrame(records)
    summary.to_csv(task2_out / "100_Tdif_hist_actual_vs_median_offset_summary.csv",
                   index=False, float_format="%.7g")
    return summary


def make_event_rate_test(datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]],
                         output_dir: Path, *, rolling_seconds: int = 30) -> pd.DataFrame:
    """Compare per-second trigger rates and flag overdispersed burst seconds."""
    from scipy.stats import poisson

    output_dir.mkdir(parents=True, exist_ok=True)
    rate_triggers = ("ALL", *TRIGGERS)
    prepared = {}
    summary_rows = []
    for dataset in datasets:
        frame = dataset["frames"][1]
        if "datetime" not in frame:
            raise KeyError(f"Task 1 product has no datetime column: {dataset['basename']}")
        timestamps = pd.to_datetime(frame["datetime"], errors="coerce")
        valid = timestamps.notna()
        if not valid.all():
            print(f"Warning: {dataset['basename']} has {(~valid).sum()} invalid event timestamps")
        if not valid.any():
            continue
        seconds = timestamps.loc[valid].dt.floor("s")
        subsecond_mask = timestamps.loc[valid].dt.microsecond.ne(0) | timestamps.loc[valid].dt.nanosecond.ne(0)
        full_seconds = pd.date_range(seconds.min(), seconds.max(), freq="s")
        relative_minutes = (full_seconds - full_seconds[0]).total_seconds() / 60.0
        trigger_values = trigger_series(frame.loc[valid], 1).to_numpy()
        prepared[dataset["basename"]] = {
            "dataset": dataset, "event_ids": frame.loc[valid, "event_id"].astype(int).to_numpy(),
            "seconds": seconds.to_numpy(), "full_seconds": full_seconds,
            "relative_minutes": relative_minutes, "trigger_values": trigger_values,
            "subsecond_samples": int(subsecond_mask.sum()),
        }

    for gate, ids_by_file in gate_ids_by_gate.items():
        per_file_trigger_counts = {}
        for dataset in datasets:
            base = prepared.get(dataset["basename"])
            if base is None:
                continue
            gate_ids = ids_by_file[dataset["basename"]]
            event_keep = np.isin(base["event_ids"], np.fromiter(gate_ids, dtype=np.int64))
            for trigger in rate_triggers:
                keep = event_keep if trigger == "ALL" else event_keep & (base["trigger_values"] == trigger)
                counts = (pd.Series(base["seconds"][keep]).value_counts()
                          .reindex(base["full_seconds"], fill_value=0).sort_index().astype(int))
                values = counts.to_numpy(dtype=float)
                mean_rate = float(values.mean()) if values.size else 0.0
                variance = float(values.var(ddof=1)) if values.size > 1 else 0.0
                fano = variance / mean_rate if mean_rate > 0 else np.nan
                burst_threshold = int(poisson.ppf(0.999, mean_rate)) if mean_rate > 0 else 0
                burst_mask = values > burst_threshold
                n_burst = int(burst_mask.sum())
                data_row = {"gate": gate, "trigger": trigger, "source": dataset["source"],
                            "basename": dataset["basename"], "events": int(keep.sum()),
                            "elapsed_seconds": int(values.size), "mean_events_per_second": mean_rate,
                            "variance_events_per_second": variance, "fano_factor": fano,
                            "p95_events_per_second": float(np.quantile(values, 0.95)) if values.size else np.nan,
                            "p99_events_per_second": float(np.quantile(values, 0.99)) if values.size else np.nan,
                            "max_events_per_second": float(np.max(values)) if values.size else np.nan,
                            "zero_rate_seconds": int(np.count_nonzero(values == 0)),
                            "fraction_zero_rate_seconds": float(np.mean(values == 0)) if values.size else np.nan,
                            "poisson_0p999_burst_threshold": burst_threshold,
                            "seconds_above_poisson_0p999": n_burst,
                            "fraction_seconds_above_poisson_0p999": n_burst / len(values) if values.size else np.nan,
                            "timestamp_subsecond_samples": base["subsecond_samples"]}
                summary_rows.append(data_row)
                per_file_trigger_counts[(dataset["basename"], trigger)] = counts

        fig, axes = plt.subplots(len(rate_triggers), 2, figsize=(13, 3.0 * len(rate_triggers)),
                                 squeeze=False, constrained_layout=True)
        sim_datasets = [d for d in datasets if d["source"] == "simulation"]
        colors = plt.get_cmap("viridis")(np.linspace(0.12, 0.88, max(1, len(sim_datasets))))
        for row_idx, trigger in enumerate(rate_triggers):
            hist_ax, series_ax = axes[row_idx]
            for dataset in datasets:
                key = (dataset["basename"], trigger)
                if key not in per_file_trigger_counts:
                    continue
                base = prepared[dataset["basename"]]
                counts = per_file_trigger_counts[key]
                vals = counts.to_numpy(float)
                row = next(r for r in summary_rows if r["gate"] == gate and
                           r["trigger"] == trigger and r["basename"] == dataset["basename"])
                if dataset["source"] == "data":
                    color, alpha, label = "#d62728", 1.0, f"{DATA_STATION} data"
                else:
                    sim_idx = next(i for i, d in enumerate(sim_datasets) if d["basename"] == dataset["basename"])
                    color, alpha, label = colors[sim_idx], 0.7, dataset["basename"]
                max_count = max(1, int(vals.max()))
                hist_ax.hist(vals, bins=np.arange(-0.5, max_count + 1.5, 1), density=True,
                             histtype="step", linewidth=1.5 if dataset["source"] == "data" else 1.0,
                             color=color, alpha=alpha, label=f"{label} · {row['mean_events_per_second']:.2f}/s")
                rolling = counts.rolling(rolling_seconds, center=True, min_periods=1).mean().to_numpy(float)
                normalized = rolling / row["mean_events_per_second"] if row["mean_events_per_second"] > 0 else rolling
                stride = max(1, len(normalized) // 2500)
                series_ax.plot(base["relative_minutes"][::stride], normalized[::stride],
                               color=color, alpha=alpha, linewidth=1.0,
                               label=label if dataset["source"] == "data" else None)
            hist_ax.set_title("All trigger types: per-second event counts" if trigger == "ALL"
                              else f"TT={trigger}: per-second event counts")
            hist_ax.set_xlabel("Events in one second (including empty seconds)")
            hist_ax.set_ylabel("Fraction of elapsed seconds")
            hist_ax.grid(alpha=0.2)
            hist_ax.legend(fontsize=7, ncol=2)
            series_ax.axhline(1.0, color="#444444", linestyle=":", linewidth=1.0)
            series_ax.set_title("All trigger types: rolling rate / file mean" if trigger == "ALL"
                                else f"TT={trigger}: {rolling_seconds}-second rolling rate / file mean")
            series_ax.set_xlabel("Minutes since each file's first timestamp")
            series_ax.set_ylabel("Relative event rate")
            series_ax.grid(alpha=0.2)
        fig.suptitle(f"Per-second event rate and burst check · {gate}\n"
                     "Calendar timestamps are not aligned; time is measured from each file's start",
                     fontsize=13)
        plot_path = output_dir / f"01_event_rate_per_second__{gate}.png"
        fig.savefig(plot_path, dpi=130, bbox_inches="tight")
        plt.close(fig)
    result = pd.DataFrame(summary_rows)
    result.to_csv(output_dir / "02_event_rate_burst_summary.csv", index=False, float_format="%.7g")
    return result


def make_raw_tdif_scatter_study(datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]],
                                output_dir: Path, *, max_points_per_source: int = 1800) -> pd.DataFrame:
    """Plot raw Task-1 Tdif vs Tsum and Qsum for each active strip."""
    from scipy.stats import pearsonr, spearmanr

    output_dir.mkdir(parents=True, exist_ok=True)
    records: dict[tuple[str, str, str], list[dict]] = {}
    summary_rows = []
    for gate, ids_by_file in gate_ids_by_gate.items():
        for trigger in TRIGGERS:
            for dataset in datasets:
                frame = dataset["frames"][1]
                event_ids = frame["event_id"].astype(int).to_numpy()
                active = dataset["active_lookup"].reindex(event_ids).fillna(False).to_numpy(bool)
                trigger_mask = trigger_series(frame, 1).to_numpy() == trigger
                gate_mask = np.isin(event_ids, np.fromiter(ids_by_file[dataset["basename"]], dtype=np.int64))
                for plane in (int(c) for c in trigger):
                    for strip in range(1, 5):
                        idx = (plane - 1) * 4 + strip - 1
                        columns = (f"p{plane}_s{strip}_ef_t", f"p{plane}_s{strip}_eb_t",
                                   f"p{plane}_s{strip}_ef_q", f"p{plane}_s{strip}_eb_q")
                        if not all(column in frame for column in columns):
                            continue
                        ef_t, eb_t, ef_q, eb_q = [pd.to_numeric(frame[c], errors="coerce").to_numpy(float)
                                                    for c in columns]
                        tdif = ef_t - eb_t
                        tsum = (ef_t + eb_t) / 2.0
                        qsum = ef_q + eb_q
                        component = f"P{plane} S{strip}"
                        keep = active[:, idx] & trigger_mask & gate_mask
                        keep &= np.isfinite(tdif) & np.isfinite(tsum) & np.isfinite(qsum)
                        x_tsum, x_qsum, y_tdif = tsum[keep], qsum[keep], tdif[keep]
                        records.setdefault((gate, trigger, component), []).append({
                            "source": dataset["source"], "basename": dataset["basename"],
                            "mean_efficiency": dataset["mean_efficiency"],
                            "x_tsum": x_tsum, "x_qsum": x_qsum, "y_tdif": y_tdif,
                        })
                        enough = len(y_tdif) >= 3
                        summary_rows.append({
                            "gate": gate, "trigger": trigger, "component": component,
                            "source": dataset["source"], "basename": dataset["basename"],
                            "active_samples": int(len(y_tdif)),
                            "points_plotted": min(len(y_tdif), max_points_per_source),
                            "pearson_r_tdif_vs_tsum": float(pearsonr(x_tsum, y_tdif).statistic)
                                if enough and np.std(x_tsum) > 0 and np.std(y_tdif) > 0 else np.nan,
                            "spearman_r_tdif_vs_tsum": float(spearmanr(x_tsum, y_tdif).statistic)
                                if enough and np.std(x_tsum) > 0 and np.std(y_tdif) > 0 else np.nan,
                            "pearson_r_tdif_vs_qsum": float(pearsonr(x_qsum, y_tdif).statistic)
                                if enough and np.std(x_qsum) > 0 and np.std(y_tdif) > 0 else np.nan,
                            "spearman_r_tdif_vs_qsum": float(spearmanr(x_qsum, y_tdif).statistic)
                                if enough and np.std(x_qsum) > 0 and np.std(y_tdif) > 0 else np.nan,
                        })

            sim_datasets = [d for d in datasets if d["source"] == "simulation"]
            colors = plt.get_cmap("viridis")(np.linspace(0.12, 0.88, max(1, len(sim_datasets))))
            components = [f"P{int(p)} S{s}" for p in trigger for s in range(1, 5)]
            fig, axes = plt.subplots(len(components), 2, figsize=(11.5, max(10, 0.82 * len(components))),
                                     squeeze=False, sharey="row", constrained_layout=True)
            for row_idx, component in enumerate(components):
                curves = records.get((gate, trigger, component), [])
                all_tsum = np.concatenate([r["x_tsum"] for r in curves if len(r["x_tsum"])]) if any(
                    len(r["x_tsum"]) for r in curves) else np.array([])
                all_qsum = np.concatenate([r["x_qsum"] for r in curves if len(r["x_qsum"])]) if any(
                    len(r["x_qsum"]) for r in curves) else np.array([])
                all_tdif = np.concatenate([r["y_tdif"] for r in curves if len(r["y_tdif"])]) if any(
                    len(r["y_tdif"]) for r in curves) else np.array([])
                x_limits = [np.quantile(all_tsum, [0.005, 0.995]) if all_tsum.size else (-1, 1),
                            np.quantile(all_qsum, [0.005, 0.995]) if all_qsum.size else (-1, 1)]
                y_limits = np.quantile(all_tdif, [0.005, 0.995]) if all_tdif.size else (-1, 1)
                for col_idx, x_key in enumerate(("x_tsum", "x_qsum")):
                    ax = axes[row_idx, col_idx]
                    for record in curves:
                        x, y = record[x_key], record["y_tdif"]
                        if not len(y):
                            continue
                        n = len(y)
                        seed = (sum((i + 1) * ord(ch) for i, ch in enumerate(record["basename"]))
                                + int(trigger) * 31 + row_idx * 7 + col_idx)
                        rng = np.random.default_rng(seed)
                        chosen = rng.choice(n, size=min(n, max_points_per_source), replace=False)
                        if record["source"] == "data":
                            color, marker, alpha, label = "#d62728", "x", 0.4, f"{DATA_STATION} data"
                        else:
                            sim_idx = next(i for i, d in enumerate(sim_datasets)
                                           if d["basename"] == record["basename"])
                            color, marker, alpha = colors[sim_idx], ".", 0.28
                            label = record["basename"] if row_idx == 0 else None
                        ax.scatter(x[chosen], y[chosen], s=6, alpha=alpha, color=color,
                                   marker=marker, linewidths=0.4, rasterized=True, label=label)
                    ax.set_xlim(*x_limits[col_idx])
                    ax.set_ylim(*y_limits)
                    ax.set_ylabel(f"{component}\nraw Tdif")
                    ax.set_xlabel("raw Tsum [ns]" if x_key == "x_tsum" else "raw Qsum [a.u.]")
                    ax.grid(alpha=0.18)
                    if row_idx == 0:
                        ax.set_title("Tdif vs Tsum" if x_key == "x_tsum" else "Tdif vs Qsum")
                    if row_idx == 0 and col_idx == 0:
                        ax.legend(fontsize=7, ncol=2, loc="best")
            fig.suptitle(f"Task 1 raw per-strip correlations · TT={trigger} · {gate}\n"
                         "Only crosstalk-active strips; finite zero values retained", fontsize=13)
            trigger_order = TRIGGERS.index(trigger) + 1
            gate_order = list(gate_ids_by_gate).index(gate) + 1
            fig.savefig(output_dir / (
                f"10_TT_{trigger_order:02d}_{trigger}__{gate_order:02d}_GATE_{gate}"
                "__raw_Tdif_vs_Tsum_Qsum.png"), dpi=115, bbox_inches="tight")
            plt.close(fig)
    result = pd.DataFrame(summary_rows)
    result.to_csv(output_dir / "11_raw_tdif_scatter_summary.csv", index=False, float_format="%.7g")
    return result


def make_plot(task: int, gate: str, quantity: str, records: list[dict], simulations: pd.DataFrame, output: Path | None,
              *, per_event: bool = False) -> list[dict]:
    trigger_data = [record for record in records if record["task"] == task and record["gate"] == gate]
    trigger_data = [item for item in trigger_data if item["quantity"] == quantity]
    fig, axes = plt.subplots(1, len(TRIGGERS), figsize=(15, 4.6), squeeze=False, constrained_layout=True)
    eff = simulations["mean_efficiency"].to_numpy(float)
    norm = Normalize(float(np.min(eff)), float(np.max(eff)))
    cmap = plt.get_cmap("viridis")
    metrics = []
    for ti, trigger in enumerate(TRIGGERS):
            ax = axes[0, ti]
            curves = [r for r in trigger_data if r["quantity"] == quantity and r["trigger"] == trigger]
            data = next((r for r in curves if r["source"] == "data"), None)
            sim_curves = [r for r in curves if r["source"] == "simulation"]
            edge_arrays = ([data["values"]] if data else []) + [r["values"] for r in sim_curves]
            edges = finite_edges(edge_arrays, circular=(task == 5 and quantity == "Phi"))
            centers = (edges[:-1] + edges[1:]) / 2
            sim_hists = []
            for sim in sim_curves:
                h = (histogram_per_event(sim["values"], edges, sim["event_denominator"])
                     if per_event else histogram(sim["values"], edges))
                sim_hists.append(h)
                ax.stairs(h, edges, color=cmap(norm(sim["mean_efficiency"])), alpha=0.72, linewidth=1.0)
                if data is not None:
                    metrics.append({"task": task, "gate": gate, "trigger": trigger, "quantity": quantity,
                                    "simulation_basename": sim["basename"], "mean_robust_efficiency": sim["mean_efficiency"],
                                    "robust_efficiency_distance": sim["eff_distance"],
                                    "simulation_values": len(sim["values"]), "data_values": len(data["values"]),
                                    "jensen_shannon_distance": js_distance(histogram(data["values"], edges),
                                                                            histogram(sim["values"], edges))})
            if sim_hists:
                stack = np.vstack(sim_hists)
                ax.fill_between(centers, np.quantile(stack, 0.16, axis=0), np.quantile(stack, 0.84, axis=0),
                                step="mid", color="#7f7f7f", alpha=0.16, linewidth=0,
                                label="simulation 16–84% envelope")
            if data is not None:
                data_hist = (histogram_per_event(data["values"], edges, data["event_denominator"])
                             if per_event else histogram(data["values"], edges))
                ax.stairs(data_hist, edges, color="#d62728", linewidth=1.8,
                          linestyle="--", label=f"{DATA_STATION} single file")
            if not any(values.size for values in edge_arrays):
                ax.text(0.5, 0.5, "No finite values for this trigger", ha="center", va="center",
                        transform=ax.transAxes, fontsize=9, color="#666666")
            ax.set_title(f"TT={trigger}")
            ax.set_ylabel("Counts per selected file event per bin" if per_event else "Fraction per bin")
            ax.set_xlabel(quantity)
            ax.grid(alpha=0.18)
            if ti == 0:
                ax.legend(fontsize=8, loc="best")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean robust plane efficiency", shrink=0.8)
    normalization_label = "counts divided by all selected file events" if per_event else "normalized within each trigger type"
    fig.suptitle(f"{TASK_PRODUCTS[task][1]} · {quantity} · {gate}\n"
                 f"one {DATA_STATION} file vs {len(sim_curves)} configured MINGO00 files; {normalization_label}; curves colored by efficiency")
    if output is not None:
        fig.savefig(output, dpi=155, bbox_inches="tight")
    plt.close(fig)
    return metrics


def make_essential_grid(task: int, gate: str, trigger: str, folder: str,
                        quantities: tuple[str, ...], records: list[dict],
                        simulations: pd.DataFrame, output: Path) -> None:
    """Make one large TT-specific figure, with observables in columns."""
    planes = [int(c) for c in trigger]
    if task in (1, 2, 3):
        components = [f"P{plane} S{strip}" for plane in planes for strip in range(1, 5)]
    elif task == 4:
        components = [f"P{plane}" for plane in planes]
    else:
        components = ["Events"]
    records = [r for r in records if r["task"] == task and r["gate"] == gate and r["trigger"] == trigger]
    eff = simulations["mean_efficiency"].to_numpy(float)
    norm = Normalize(float(np.min(eff)), float(np.max(eff)))
    cmap = plt.get_cmap("viridis")
    fig, axes = plt.subplots(len(components), len(quantities),
                             figsize=(4.3 * len(quantities), max(4.5, 1.2 * len(components))),
                             squeeze=False, constrained_layout=True)
    for row_idx, component in enumerate(components):
        for col_idx, quantity in enumerate(quantities):
            ax = axes[row_idx, col_idx]
            curves = [r for r in records if r["component"] == component and r["quantity"] == quantity]
            data = next((r for r in curves if r["source"] == "data"), None)
            sim_curves = [r for r in curves if r["source"] == "simulation"]
            arrays = ([data["values"]] if data is not None else []) + [r["values"] for r in sim_curves]
            edges = finite_edges(arrays, circular=(task == 5 and quantity == "Phi"))
            centers = (edges[:-1] + edges[1:]) / 2
            sim_hists = []
            for sim in sim_curves:
                h = histogram_per_event(sim["values"], edges, sim["event_denominator"])
                sim_hists.append(h)
                ax.stairs(h, edges, color=cmap(norm(sim["mean_efficiency"])), alpha=0.78, linewidth=1.2)
            if sim_hists:
                stack = np.vstack(sim_hists)
                ax.fill_between(centers, np.quantile(stack, 0.16, axis=0), np.quantile(stack, 0.84, axis=0),
                                step="mid", color="#777777", alpha=0.18, linewidth=0,
                                label="MINGO00 16–84% envelope")
            if data is not None:
                data_hist = histogram_per_event(data["values"], edges, data["event_denominator"])
                ax.stairs(data_hist, edges, color="#d62728", linewidth=1.8, linestyle="--",
                          label=f"{DATA_STATION} single file")
            if not any(values.size for values in arrays):
                ax.text(0.5, 0.5, "No finite values for this trigger", ha="center", va="center",
                        transform=ax.transAxes, fontsize=9, color="#666666")
            if row_idx == 0:
                ax.set_title(quantity, fontsize=12, pad=8)
            if col_idx == 0:
                ax.set_ylabel(f"{component}\ncounts / file event / bin")
            ax.set_xlabel(quantity)
            ax.grid(alpha=0.2)
            if row_idx == 0 and col_idx == 0:
                ax.legend(fontsize=8, loc="best")
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                 label="MINGO00 mean robust plane efficiency", shrink=0.7)
    stage_name = TASK_PRODUCTS[task][1]
    fig.suptitle(f"{stage_name} · TT={trigger} · {gate}\n"
                 "Each curve is binned sample counts divided by all selected events in that file",
                 fontsize=16)
    fig.savefig(output, dpi=115, bbox_inches="tight")
    plt.close(fig)


def histogram_fwhm_ns(values: np.ndarray, bin_width_ns: float = 0.05) -> tuple[float, str]:
    """Estimate the connected peak FWHM using the Task 2 metadata convention."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size < 20:
        return float("nan"), "insufficient_sample"
    lo, hi = np.quantile(values, [0.005, 0.995])
    if hi <= lo:
        return float("nan"), "degenerate_distribution"
    bins = max(20, int(np.ceil((hi - lo) / bin_width_ns)))
    edges = lo + np.arange(bins + 1, dtype=float) * bin_width_ns
    counts, _ = np.histogram(values, bins=edges)
    peak = int(np.argmax(counts))
    half = counts[peak] / 2.0
    left = right = peak
    while left > 0 and counts[left - 1] >= half:
        left -= 1
    while right < len(counts) - 1 and counts[right + 1] >= half:
        right += 1
    if counts[peak] == 0 or left == 0 or right == len(counts) - 1:
        return float("nan"), "peak_unbounded"
    centers = (edges[:-1] + edges[1:]) / 2.0
    left_x, right_x = centers[left], centers[right]
    if counts[left] != counts[left - 1]:
        left_x = centers[left - 1] + (half - counts[left - 1]) * (centers[left] - centers[left - 1]) / (counts[left] - counts[left - 1])
    if counts[right] != counts[right + 1]:
        right_x = centers[right] + (counts[right] - half) * (centers[right + 1] - centers[right]) / (counts[right] - counts[right + 1])
    return float(max(0.0, right_x - left_x)), "ok"


def make_tdif_crosstalk_gate_study(datasets: list[dict], simulations: pd.DataFrame,
                                    output_dir: Path) -> list[dict]:
    """Compare per-strip Tdif for every TT under progressively stricter crosstalk gates."""
    conditions = (
        ("no_extra_gate", "No additional event gate", "none"),
        ("cluster_1_or_2", "Task 5 cluster size ≤2", "cluster"),
        ("target_plane_singleton", "Cluster ≤2 + target plane singleton", "target_singleton"),
        ("TT_planes_singleton", "Cluster ≤2 + all TT planes singleton", "tt_singleton"),
    )
    records: list[dict] = []
    diagnostics: list[dict] = []
    for dataset in datasets:
        frame = dataset["frames"][3]
        event_ids = frame["event_id"].astype(int).to_numpy()
        active = dataset["active_lookup"].reindex(event_ids).fillna(False).to_numpy(bool)
        trigger_values = trigger_series(frame, 3).to_numpy()
        cluster_mask = np.isin(event_ids, np.fromiter(dataset["gate_ids"], dtype=np.int64))
        plane_counts = active.reshape(len(frame), 4, 4).sum(axis=2)
        for trigger in TRIGGERS:
            tt_planes = [int(c) for c in trigger]
            trigger_mask = trigger_values == trigger
            for plane in tt_planes:
                plane_active = active[:, (plane - 1) * 4:plane * 4]
                target_plane_singleton = plane_counts[:, plane - 1] == 1
                tt_planes_singleton = (plane_counts[:, np.asarray(tt_planes) - 1] == 1).all(axis=1)
                for strip in range(1, 5):
                    component = f"P{plane} S{strip}"
                    active_strip = plane_active[:, strip - 1]
                    column = f"p{plane}_s{strip}_tdif_cal"
                    source_values = pd.to_numeric(frame[column], errors="coerce").to_numpy(float) if column in frame else np.full(len(frame), np.nan)
                    for condition, label, mode in conditions:
                        keep = trigger_mask & active_strip
                        if mode != "none":
                            keep &= cluster_mask
                        if mode == "target_singleton":
                            keep &= target_plane_singleton
                        elif mode == "tt_singleton":
                            keep &= tt_planes_singleton
                        values = source_values[keep & np.isfinite(source_values)]
                        input_count = int(values.size)
                        values, exact_zeros, near_zeros, tolerance = retain_finite_values(values)
                        diagnostics.append({"source": dataset["source"], "basename": dataset["basename"],
                                            "task": 3, "gate": condition, "trigger": trigger,
                                            "scope": "tdif_crosstalk_gate", "component": component,
                                            "quantity": "Tdif calibrated", "finite_input_values": input_count,
                                            "exact_zeros_present": exact_zeros,
                                            "machine_near_zeros_present": near_zeros,
                                            "tolerance": tolerance, "retained_values": len(values)})
                        records.append({"condition": condition, "condition_label": label,
                                        "source": dataset["source"], "basename": dataset["basename"],
                                        "trigger": trigger, "component": component, "values": values,
                                        "event_denominator": len(frame), "mean_efficiency": dataset["mean_efficiency"]})

    baseline_lookup = {(r["source"], r["basename"], r["trigger"], r["component"]): r["values"]
                       for r in records if r["condition"] == "no_extra_gate"}
    summary: list[dict] = []
    for record in records:
        key = (record["source"], record["basename"], record["trigger"], record["component"])
        baseline = baseline_lookup[key]
        edges = finite_edges([baseline, record["values"]])
        baseline_fwhm, baseline_status = histogram_fwhm_ns(baseline)
        fwhm, fwhm_status = histogram_fwhm_ns(record["values"])
        baseline_width = (float(np.quantile(baseline, 0.95) - np.quantile(baseline, 0.05))
                          if baseline.size else float("nan"))
        width = (float(np.quantile(record["values"], 0.95) - np.quantile(record["values"], 0.05))
                 if record["values"].size else float("nan"))
        n_base, n_values = int(baseline.size), int(record["values"].size)
        summary.append({"source": record["source"], "basename": record["basename"],
                        "trigger": record["trigger"], "component": record["component"],
                        "gate": record["condition"], "gate_label": record["condition_label"],
                        "accepted_samples": n_values, "file_events_denominator": record["event_denominator"],
                        "samples_per_file_event": n_values / record["event_denominator"] if record["event_denominator"] else np.nan,
                        "acceptance_vs_no_gate": n_values / n_base if n_base else np.nan,
                        "tdif_fwhm_ns": fwhm, "tdif_fwhm_status": fwhm_status,
                        "baseline_fwhm_ns": baseline_fwhm, "baseline_fwhm_status": baseline_status,
                        "tdif_p95_minus_p05_ns": width, "baseline_p95_minus_p05_ns": baseline_width,
                        "p95_p05_width_ratio_vs_no_gate": width / baseline_width if baseline_width > 0 else np.nan,
                        "shape_js_distance_vs_no_gate": js_distance(histogram(baseline, edges), histogram(record["values"], edges))})

    eff = simulations["mean_efficiency"].to_numpy(float)
    norm = Normalize(float(np.min(eff)), float(np.max(eff)))
    cmap = plt.get_cmap("viridis")
    for trigger in TRIGGERS:
        planes = [int(c) for c in trigger]
        components = [f"P{plane} S{strip}" for plane in planes for strip in range(1, 5)]
        fig, axes = plt.subplots(len(components), len(conditions),
                                 figsize=(5.1 * len(conditions), 2.0 * len(components)),
                                 squeeze=False, constrained_layout=True)
        for ri, component in enumerate(components):
            for ci, (condition, label, _) in enumerate(conditions):
                ax = axes[ri, ci]
                curves = [r for r in records if r["trigger"] == trigger and
                          r["component"] == component and r["condition"] == condition]
                data = next(r for r in curves if r["source"] == "data")
                sim_curves = [r for r in curves if r["source"] == "simulation"]
                edges = finite_edges([data["values"], *[r["values"] for r in sim_curves]])
                centers = (edges[:-1] + edges[1:]) / 2.0
                sim_hists = []
                for sim in sim_curves:
                    hist_values = histogram_per_event(sim["values"], edges, sim["event_denominator"])
                    sim_hists.append(hist_values)
                    ax.stairs(hist_values, edges, color=cmap(norm(sim["mean_efficiency"])), linewidth=1.1, alpha=0.8)
                if sim_hists:
                    stack = np.vstack(sim_hists)
                    ax.fill_between(centers, np.quantile(stack, 0.16, axis=0), np.quantile(stack, 0.84, axis=0),
                                    step="mid", color="#777777", alpha=0.18, linewidth=0,
                                    label="MINGO00 16–84% envelope")
                ax.stairs(histogram_per_event(data["values"], edges, data["event_denominator"]), edges,
                          color="#d62728", linestyle="--", linewidth=1.8, label=f"{DATA_STATION} single file")
                if ri == 0:
                    ax.set_title(label, fontsize=10)
                if ci == 0:
                    ax.set_ylabel(f"{component}\ncounts / input event / bin")
                ax.set_xlabel("Calibrated Tdif [ns]")
                ax.grid(alpha=0.2)
                if ri == 0 and ci == 0:
                    ax.legend(fontsize=8, loc="best")
        fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                     label="MINGO00 mean robust plane efficiency", shrink=0.7)
        fig.suptitle(f"TT={trigger} per-strip calibrated Tdif: crosstalk-gate comparison\n"
                     "All gates use the full input-file event count; active strips exceed file crosstalk thresholds",
                     fontsize=14)
        target = output_dir / "TASK_2" / f"90_TT_{trigger}__tdif_crosstalk_gate_study.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target, dpi=145, bbox_inches="tight")
        plt.close(fig)
        pd.DataFrame([r for r in summary if r["trigger"] == trigger]).to_csv(
            target.with_name(f"91_TT_{trigger}__tdif_crosstalk_gate_metrics.csv"), index=False, float_format="%.7g")
    return diagnostics


def make_cluster_size_2_xpos_tdif_projection(datasets: list[dict], output_dir: Path,
                                            *, max_points_per_pair_source: int = 1200) -> pd.DataFrame:
    """Relate plane X to the two strip Tdif values that form it, with projections."""
    collected: dict[tuple[str, str, int, str, str], tuple[np.ndarray, np.ndarray]] = {}
    count_rows: list[dict] = []
    pair_names = {(0, 1): "S1–S2", (1, 2): "S2–S3", (2, 3): "S3–S4"}
    for dataset in datasets:
        calibrated = dataset["frames"][3]
        listed = dataset["frames"][4].set_index("event_id")
        active_lookup = dataset["active_lookup"]
        row_active = active_lookup.reindex(calibrated["event_id"].astype(int)).fillna(False).to_numpy(bool).reshape(-1, 4, 4)
        trigger_values = trigger_series(calibrated, 3).astype(str).to_numpy()
        listed_rows = listed.reindex(calibrated["event_id"].astype(int))
        for trigger in TRIGGERS:
            tt_mask = trigger_values == trigger
            for plane in (int(char) for char in trigger):
                active = row_active[:, plane - 1, :]
                pair_counts = active.sum(axis=1)
                first = np.where(active, np.arange(4)[None, :], 4).min(axis=1)
                last = np.where(active, np.arange(4)[None, :], -1).max(axis=1)
                eligible = tt_mask & (pair_counts == 2) & ((last - first + 1) == 2)
                x_col = f"p{plane}_xpos"
                if x_col not in listed_rows:
                    continue
                xpos = pd.to_numeric(listed_rows[x_col], errors="coerce").to_numpy(float)
                for (left, right), pair_name in pair_names.items():
                    pair_mask = eligible & active[:, left] & active[:, right] & np.isfinite(xpos)
                    ids = np.flatnonzero(pair_mask)
                    for strip in (left, right):
                        suffix = "tdif_cal" if f"p{plane}_s{strip + 1}_tdif_cal" in calibrated else "tdif"
                        col = f"p{plane}_s{strip + 1}_{suffix}"
                        tdif = pd.to_numeric(calibrated[col], errors="coerce").to_numpy(float)
                        valid_ids = ids[np.isfinite(tdif[ids])]
                        key = (trigger, dataset["basename"], plane, pair_name, dataset["source"])
                        old_x, old_t = collected.get(key, (np.array([], float), np.array([], float)))
                        collected[key] = (np.concatenate((old_x, xpos[valid_ids])),
                                          np.concatenate((old_t, tdif[valid_ids])))
                    count_rows.append({"source": dataset["source"], "basename": dataset["basename"],
                                       "trigger": trigger, "plane": plane, "cluster_pair": pair_name,
                                       "eligible_events": int(len(ids)), "strip_tdif_samples": int(2 * len(ids))})

    out_dir = output_dir / "TASK_3"
    out_dir.mkdir(parents=True, exist_ok=True)
    sim_eff = [d["mean_efficiency"] for d in datasets if d["source"] == "simulation"]
    norm = Normalize(float(min(sim_eff)), float(max(sim_eff))) if sim_eff else Normalize(0, 1)
    cmap = plt.get_cmap("viridis")
    marker_for_pair = {name: marker for name, marker in zip(pair_names.values(), ("o", "s", "^"))}
    for trigger in TRIGGERS:
        planes = [int(char) for char in trigger]
        fig, axes = plt.subplots(len(planes), 2, figsize=(12, max(4.4, 3.6 * len(planes))),
                                 squeeze=False, sharey="row", constrained_layout=True,
                                 gridspec_kw={"width_ratios": [4.0, 1.1]})
        for row_idx, plane in enumerate(planes):
            ax, proj = axes[row_idx]
            records = [(key, vals) for key, vals in collected.items() if key[0] == trigger and key[2] == plane]
            finite_y = [vals[1][np.isfinite(vals[1])] for _, vals in records if len(vals[1])]
            if not finite_y:
                ax.text(.5, .5, "No two-strip clusters", ha="center", va="center", transform=ax.transAxes)
                proj.set_visible(False)
                continue
            ypool = np.concatenate(finite_y)
            ylo, yhi = np.quantile(ypool, [.005, .995])
            if ylo == yhi:
                ylo, yhi = ylo - .5, yhi + .5
            finite_x = [vals[0][np.isfinite(vals[0])] for _, vals in records if len(vals[0])]
            xpool = np.concatenate(finite_x)
            xlo, xhi = np.quantile(xpool, [.005, .995])
            if xlo == xhi:
                xlo, xhi = xlo - .5, xhi + .5
            edges = np.linspace(ylo, yhi, 61)
            for key, (xs, ts) in records:
                _, basename, _, pair_name, source = key
                valid = (np.isfinite(xs) & np.isfinite(ts) & (ts >= ylo) & (ts <= yhi)
                         & (xs >= xlo) & (xs <= xhi))
                xs, ts = xs[valid], ts[valid]
                if not len(xs):
                    continue
                if source == "data":
                    color, alpha, marker = "#d62728", .38, marker_for_pair[pair_name]
                else:
                    info = next(item for item in datasets if item["basename"] == basename)
                    color, alpha, marker = cmap(norm(info["mean_efficiency"])), .2, marker_for_pair[pair_name]
                rng = np.random.default_rng(sum((i + 1) * ord(c) for i, c in enumerate(basename + pair_name)))
                take = rng.choice(len(xs), size=min(len(xs), max_points_per_pair_source), replace=False)
                ax.scatter(xs[take], ts[take], s=7, alpha=alpha, color=color, marker=marker,
                           linewidths=0, rasterized=True)
            # Marginal Tdif projections use one shared y axis and bins for each plane.
            for dataset in datasets:
                source, basename = dataset["source"], dataset["basename"]
                chunks = [collected.get((trigger, basename, plane, pair, source), (np.array([]), np.array([])))[1]
                          for pair in pair_names.values()]
                vals = np.concatenate(chunks) if chunks else np.array([])
                vals = vals[np.isfinite(vals)]
                if not len(vals):
                    continue
                hist, _ = np.histogram(vals, bins=edges, density=True)
                if source == "data":
                    proj.stairs(hist, edges, orientation="horizontal", color="#d62728", linewidth=1.8,
                                label=f"{DATA_STATION} data")
                else:
                    proj.stairs(hist, edges, orientation="horizontal",
                                color=cmap(norm(dataset["mean_efficiency"])), linewidth=1.0, alpha=.8)
            ax.set_ylim(ylo, yhi)
            ax.set_xlim(xlo, xhi)
            ax.set_title(f"Plane {plane} · size-2 contiguous clusters", loc="left", fontsize=10)
            ax.set_xlabel("Plane X position [mm]")
            ax.set_ylabel("Contributing strip Tdif [ns]")
            proj.set_xlabel("Density")
            proj.grid(alpha=.18)
            ax.grid(alpha=.18)
            if row_idx == 0:
                proj.legend(fontsize=8, loc="best")
        fig.suptitle(f"TT={trigger} · cluster size exactly 2 · X vs contributing strip Tdif\n"
                     "Markers: S1–S2 circles, S2–S3 squares, S3–S4 triangles; right panels project Tdif; axes show central 99%",
                     fontsize=13)
        if sim_eff:
            fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes[:, 0].ravel().tolist(),
                         label="MINGO00 mean robust plane efficiency", shrink=.75)
        trigger_order = TRIGGERS.index(trigger) + 1
        fig.savefig(out_dir / f"110_TT_{trigger_order:02d}_{trigger}__cluster2_xpos_vs_strip_tdif_projection.png",
                    dpi=150, bbox_inches="tight")
        plt.close(fig)
    counts = pd.DataFrame(count_rows)
    counts.to_csv(out_dir / "111_cluster2_xpos_tdif_sample_counts.csv", index=False, float_format="%.7g")
    return counts


def make_angle_position_pdf(
    position_dir: Path, gates: tuple[str, ...], triggers: tuple[str, ...],
    datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]],
    *, theta_phi_only: bool = False,
) -> Path:
    """Assemble the region map and sequential, paginated comparison sheets into a PDF."""
    from matplotlib.backends.backend_pdf import PdfPages

    pdf_path = position_dir / ("130_angle_position_theta_phi_only.pdf" if theta_phi_only
                               else "130_angle_position_complete.pdf")
    map_path = position_dir / "122_tracker_xy_square_regions_perspective_and_zenithal.png"
    if not map_path.is_file():
        raise FileNotFoundError(f"Shared tracker region map is missing: {map_path}")
    gate_titles = {
        "no_extra_gate": "No extra gate",
        "cluster_size_1_from_task1": "Cluster size 1 from Task 1",
    }

    def add_image_page(image_path: Path, *, width: float = 16.0) -> None:
        image = plt.imread(image_path)
        height = width * image.shape[0] / image.shape[1]
        fig = plt.figure(figsize=(width, height))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.imshow(image, interpolation="nearest")
        ax.axis("off")
        pdf.savefig(fig)
        plt.close(fig)
        del image, fig, ax

    def add_efficiency_page(gate: str) -> None:
        # The standard three-to-four-plane method: TT1234 / (TT1234 + TT(other 3)).
        missing_plane_tt = {1: "234", 2: "134", 3: "124", 4: "123"}
        rows = []
        for dataset in datasets:
            frame = dataset["frames"][5]
            selected_ids = gate_ids_by_gate[gate][dataset["basename"]]
            selected = frame.loc[frame["event_id"].astype(int).isin(selected_ids)]
            tt = trigger_series(selected, 5).astype(str)
            n1234 = int(tt.eq("1234").sum())
            row = ["Data" if dataset["source"] == "data" else dataset["basename"]]
            for plane in range(1, 5):
                missing_count = int(tt.eq(missing_plane_tt[plane]).sum())
                denominator = n1234 + missing_count
                empirical = n1234 / denominator if denominator else np.nan
                value = f"{empirical:.1%}" if np.isfinite(empirical) else "n/a"
                if dataset["source"] == "simulation":
                    configured = dataset.get("configured_efficiencies")
                    if configured is not None and len(configured) == 4:
                        value += f"  ·  used {configured[plane - 1]:.1%}"
                row.append(value)
            row.append(f"{n1234:,}")
            rows.append(row)

        fig, ax = plt.subplots(figsize=(14, max(5.0, 2.7 + .48 * len(rows))))
        ax.axis("off")
        ax.set_title(
            f"Plane efficiencies · {gate_titles.get(gate, gate.replace('_', ' '))}\n"
            "Empirical: TT1234 / [TT1234 + TT(other three planes)]; simulations also show configured efficiency",
            fontsize=14, pad=20,
        )
        table = ax.table(
            cellText=rows,
            colLabels=["Dataset", "Plane 1\n(empirical)", "Plane 2\n(empirical)",
                       "Plane 3\n(empirical)", "Plane 4\n(empirical)", "TT1234 events"],
            cellLoc="center", colLoc="center", loc="center",
            colWidths=[.30, .14, .14, .14, .14, .14],
        )
        table.auto_set_font_size(False)
        table.set_fontsize(10)
        table.scale(1.0, 1.65)
        for (row_idx, _), cell in table.get_celld().items():
            if row_idx == 0:
                cell.set_facecolor("#dce8f2")
                cell.set_text_props(weight="bold")
            elif row_idx == 1:
                cell.set_facecolor("#edf4e8")
        fig.text(.5, .035,
                 "Each empirical plane efficiency is N(TT1234) / [N(TT1234) + N(TT missing only that plane)]. "
                 "‘Used’ values are the per-plane efficiencies configured for that simulation file.",
                 ha="center", fontsize=9)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

    with PdfPages(pdf_path) as pdf:
        add_image_page(map_path, width=16.0)

        for gate in gates:
            fig = plt.figure(figsize=(12, 8.5))
            fig.text(.5, .5, f"Gate: {gate_titles.get(gate, gate.replace('_', ' '))}",
                     ha="center", va="center", fontsize=24)
            plt.axis("off")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
            if not theta_phi_only:
                add_efficiency_page(gate)
            for trigger_order, trigger in enumerate(triggers, start=1):
                pattern = (f"123_TT_{trigger_order:02d}_{trigger}__theta_phi_by_xy_squares__{gate}__page_*.png"
                           if theta_phi_only else
                           f"121_TT_{trigger_order:02d}_{trigger}__comparison__{gate}__page_*.png")
                pages = sorted(position_dir.glob(pattern))
                for panel in pages:
                    add_image_page(panel, width=20.0)
    return pdf_path


POSITION_VARIABLE_CATALOG = {
    "plane_x": {"task": 4, "scope": "plane", "column": "p{plane}_xpos", "label": "Plane X", "unit": "mm"},
    "plane_y": {"task": 4, "scope": "plane", "column": "p{plane}_ypos", "label": "Plane Y", "unit": "mm"},
    "plane_tsum": {"task": 4, "scope": "plane", "column": "p{plane}_tsum", "label": "Plane Tsum", "unit": "ns"},
    "plane_qsum": {"task": 4, "scope": "plane", "column": "p{plane}_qsum", "label": "Plane Qsum", "unit": "stored units"},
    "plane_qdif": {"task": 4, "scope": "plane", "column": "p{plane}_qdif", "label": "Plane Qdif", "unit": "stored units"},
    "tdif_cal_per_strip": {"task": 3, "scope": "strip", "column": "p{plane}_s{strip}_tdif_cal", "label": "Calibrated Tdif", "unit": "ns"},
    "tsum_cal_per_strip": {"task": 3, "scope": "strip", "column": "p{plane}_s{strip}_tsum_cal", "label": "Calibrated Tsum", "unit": "ns"},
    "qsum_cal_per_strip": {"task": 3, "scope": "strip", "column": "p{plane}_s{strip}_qsum_cal", "label": "Calibrated Qsum", "unit": "stored units"},
    "qdif_cal_per_strip": {"task": 3, "scope": "strip", "column": "p{plane}_s{strip}_qdif_cal", "label": "Calibrated Qdif", "unit": "stored units"},
    "qf_raw_per_strip": {"task": 1, "scope": "strip", "column": "p{plane}_s{strip}_ef_q", "label": "Raw Qf", "unit": "stored units"},
    "qb_raw_per_strip": {"task": 1, "scope": "strip", "column": "p{plane}_s{strip}_eb_q", "label": "Raw Qb", "unit": "stored units"},
    "event_xp": {"task": 5, "scope": "event", "column": "event_xp", "label": "XP", "unit": "slope"},
    "event_yp": {"task": 5, "scope": "event", "column": "event_yp", "label": "YP", "unit": "slope"},
}


def balanced_page_slices(item_count: int, max_rows: int) -> list[tuple[int, int]]:
    """Split rows into nearly equal pages without exceeding max_rows per page."""
    if item_count <= 0:
        return []
    if max_rows <= 0:
        raise ValueError("max_rows must be positive")
    pages = int(np.ceil(item_count / max_rows))
    short, extra = divmod(item_count, pages)
    slices = []
    start = 0
    for page in range(pages):
        stop = start + short + (page < extra)
        slices.append((start, stop))
        start = stop
    return slices


def make_position_variable_study(
    datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]], output_dir: Path,
    variables: list[str], gates: tuple[str, ...], *, bins: int = 50,
    quantile_range: tuple[float, float] = (.005, .995), custom_variables: list[dict] | None = None,
    rows_per_page: int = 4, dpi: int = 200,
    limits: dict[str, tuple[float, float]] | None = None,
    required_event_columns: list[str] | None = None,
    adaptive_binning: dict | None = None,
) -> tuple[pd.DataFrame, Path | None]:
    """Compare configured Task-3/4 observables by the shared reconstructed x/y squares."""
    from matplotlib.lines import Line2D

    catalog = dict(POSITION_VARIABLE_CATALOG)
    for custom in custom_variables or []:
        required = {"name", "task", "scope", "column", "label", "unit"}
        missing = required - set(custom)
        if missing:
            raise ValueError(f"Custom position variable is missing fields {sorted(missing)}: {custom}")
        key = str(custom["name"])
        if key in catalog:
            raise ValueError(f"Custom position variable name conflicts with a built-in choice: {key}")
        task = int(custom["task"])
        scope = str(custom["scope"])
        if task not in TASK_PRODUCTS or scope not in {"event", "plane", "strip"}:
            raise ValueError(f"Invalid task/scope for custom position variable {key}: {task}/{scope}")
        catalog[key] = {"task": task, "scope": scope, "column": str(custom["column"]),
                        "label": str(custom["label"]), "unit": str(custom["unit"])}
    unknown = [key for key in variables if key not in catalog]
    if unknown:
        choices = ", ".join(catalog)
        raise ValueError(f"Unknown position comparison variable(s) {unknown}; choose from: {choices}")
    limits = {key: tuple(map(float, value)) for key, value in (limits or {}).items()}
    unknown_limits = sorted(set(limits) - set(variables))
    if unknown_limits:
        raise ValueError(f"Position-variable limits must refer to selected variables: {unknown_limits}")
    for key, value in limits.items():
        if len(value) != 2 or not np.isfinite(value).all() or value[0] >= value[1]:
            raise ValueError(f"Invalid histogram limits for {key}: {value}; expected [low, high]")
    if bins < 2 or rows_per_page < 1 or not (0 <= quantile_range[0] < quantile_range[1] <= 1):
        raise ValueError("position-variable bins, rows_per_page, and quantile_range are invalid")
    if not variables:
        return pd.DataFrame(), None
    required_event_columns = tuple(str(column) for column in (required_event_columns or []))
    adaptive_binning = dict(adaptive_binning or {})
    adaptive_enabled = bool(adaptive_binning.get("enabled", True))
    target_samples_per_bin = int(adaptive_binning.get("target_samples_per_bin", 30))

    variable_dir = output_dir / "TASK_4" / "ANGLE_POSITION"
    variable_dir.mkdir(parents=True, exist_ok=True)
    colors = {"data": "#b2182b", "simulation": "#2166ac",
              "data_outlier": "#e68613", "simulation_outlier": "#762a83"}
    metrics: list[dict] = []
    data_ds = next(d for d in datasets if d["source"] == "data")

    def components_for(spec: dict, trigger: str) -> list[tuple[str, int, int | None]]:
        if spec["scope"] == "event":
            return [("Event", 0, None)]
        planes = [int(p) for p in trigger]
        if spec["scope"] == "plane":
            return [(f"P{p}", p, None) for p in planes]
        return [(f"P{p} S{s}", p, s) for p in planes for s in range(1, 5)]

    for gate in gates:
        if gate not in gate_ids_by_gate:
            continue
        for trigger_order, trigger in enumerate(TRIGGERS, start=1):
            component_keys: list[tuple[str, str, dict, str, int, int | None]] = []
            rows_by_dataset: dict[str, dict] = {}
            data_reference_values: dict[str, list[np.ndarray]] = {key: [] for key in variables}
            for dataset in datasets:
                fitted = dataset["frames"][5]
                ids = fitted["event_id"].astype(int)
                gate_ids = gate_ids_by_gate[gate][dataset["basename"]]
                selected = fitted.loc[ids.isin(gate_ids).to_numpy() &
                                      trigger_series(fitted, 5).astype(str).eq(trigger).to_numpy()].copy()
                if selected.empty:
                    continue
                for column in required_event_columns:
                    if column not in selected:
                        raise KeyError(f"Required fitted event column {column!r} is missing for {dataset['basename']}")
                    selected = selected.loc[np.isfinite(pd.to_numeric(selected[column], errors="coerce"))]
                    if selected.empty:
                        break
                if selected.empty:
                    continue
                event_ids = selected["event_id"].astype(int).to_numpy()
                x = pd.to_numeric(selected["event_x"], errors="coerce").to_numpy(float)
                y = pd.to_numeric(selected["event_y"], errors="coerce").to_numpy(float)
                active_for_events = dataset["active_lookup"].reindex(event_ids).fillna(False)
                sample = {"x": x, "y": y, "active": active_for_events,
                          "event_id": event_ids, "values": {}}
                for key in variables:
                    spec = catalog[key]
                    source = dataset["frames"][spec["task"]].set_index("event_id").reindex(event_ids)
                    sample["values"][key] = {}
                    for component, plane, strip in components_for(spec, trigger):
                        column = spec["column"].format(plane=plane, strip=strip)
                        if column not in source:
                            continue
                        values = pd.to_numeric(source[column], errors="coerce").to_numpy(float)
                        if spec["scope"] == "strip":
                            active_col = f"p{plane}_s{strip}_qsum_cal"
                            if active_col in active_for_events:
                                values = np.where(active_for_events[active_col].to_numpy(bool), values, np.nan)
                            else:
                                values[:] = np.nan
                        sample["values"][key][component] = values
                        if dataset["source"] == "data":
                            usable = values[np.isfinite(values)]
                            if usable.size:
                                data_reference_values[key].append(usable)
                        component_keys.append((key, component, spec, column, plane, strip))
                clipped_population = np.zeros(len(event_ids), dtype=bool)
                for clipped_key, (clip_lo, clip_hi) in limits.items():
                    for clipped_values in sample["values"].get(clipped_key, {}).values():
                        clipped_population |= (np.isfinite(clipped_values) &
                                               ((clipped_values < clip_lo) | (clipped_values > clip_hi)))
                sample["clipped_population"] = clipped_population
                rows_by_dataset[dataset["basename"]] = {"dataset": dataset, "sample": sample}

            # One row per configured variable and plane/strip; all 16 region columns share its range.
            row_specs = []
            seen_rows = set()
            for key, component, spec, column, plane, strip in component_keys:
                row_id = (key, component)
                if row_id in seen_rows:
                    continue
                seen_rows.add(row_id)
                values = np.concatenate(data_reference_values[key]) if data_reference_values[key] else np.array([])
                values = values[np.isfinite(values)]
                if key in limits:
                    lo, hi = limits[key]
                elif values.size:
                    lo, hi = np.quantile(values, quantile_range)
                    if hi <= lo:
                        lo, hi = float(values.min()), float(values.max()) + 1e-9
                else:
                    lo, hi = 0.0, 1.0
                label = f"{component} · {spec['label']} [{spec['unit']}]"
                row_specs.append((key, component, spec, (lo, hi), label, limits.get(key)))
            if not row_specs:
                continue

            letters = ("A", "B", "C", "D")
            region_specs = position_region_specs(letters)

            def in_region(sample: dict, region: dict, values: np.ndarray) -> np.ndarray:
                x, y = sample["x"], sample["y"]
                x_upper = x <= region["xhi"] if region["ix"] == POSITION_REGION_DIVISIONS - 1 else x < region["xhi"]
                y_upper = y <= region["yhi"] if region["iy"] == POSITION_REGION_DIVISIONS - 1 else y < region["yhi"]
                return (np.isfinite(x) & np.isfinite(y) & np.isfinite(values) &
                        (x >= region["xlo"]) & x_upper & (y >= region["ylo"]) & y_upper)

            # The core angle panel now contains only theta, phi, and slowness.
            core_rows = 3
            first_page = int(np.ceil(core_rows / rows_per_page)) + 1
            page_width_inches = 20.0
            row_height_inches = 1.62
            for page_offset, (row_start, row_stop) in enumerate(balanced_page_slices(len(row_specs), rows_per_page)):
                page_rows = row_specs[row_start:row_stop]
                fig, axes = plt.subplots(len(page_rows), len(region_specs), sharey=False,
                                         figsize=(page_width_inches, row_height_inches * len(page_rows)),
                                         squeeze=False)
                fig.subplots_adjust(left=.065, right=.995, top=.80, bottom=.08, wspace=.30, hspace=.36)
                format_independent_region_y_axes(axes)
                for row, (key, component, spec, bounds, label, value_limits) in enumerate(page_rows):
                    for col, region in enumerate(region_specs):
                        ax = axes[row, col]
                        data_record = rows_by_dataset.get(data_ds["basename"])
                        dvalues = (data_record["sample"]["values"].get(key, {}).get(component)
                                   if data_record else None)
                        d_region_mask = (in_region(data_record["sample"], region, dvalues)
                                         if dvalues is not None else np.zeros(0, dtype=bool))
                        dvals = dvalues[d_region_mask] if dvalues is not None else np.array([])
                        d_flagged = (data_record["sample"]["clipped_population"][d_region_mask]
                                     if dvalues is not None else np.array([], dtype=bool))
                        d_total = int(dvals.size)
                        if value_limits:
                            d_low_count = int(np.count_nonzero(dvals < value_limits[0]))
                            d_high_count = int(np.count_nonzero(dvals > value_limits[1]))
                            d_in_range = (dvals >= value_limits[0]) & (dvals <= value_limits[1])
                        else:
                            d_low_count = d_high_count = 0
                            d_in_range = np.ones(dvals.size, dtype=bool)
                        d_inside = dvals[d_in_range]
                        d_flagged_inside = d_flagged[d_in_range]
                        d_regular = d_inside[~d_flagged_inside]
                        d_clipped_population = d_inside[d_flagged_inside]
                        d_count = int(d_inside.size)
                        edges = adaptive_histogram_edges(
                            d_inside, bounds, max_bins=bins,
                            target_samples_per_bin=target_samples_per_bin,
                            enabled=adaptive_enabled)
                        widths = np.diff(edges)
                        d_hist = (np.histogram(d_regular, bins=edges)[0].astype(float) / d_count
                                  if d_count else np.zeros(len(edges) - 1))
                        d_clipped_hist = (np.histogram(d_clipped_population, bins=edges)[0].astype(float) / d_count
                                          if d_count else np.zeros(len(edges) - 1))
                        if d_count:
                            d_hist = d_hist / widths
                            d_clipped_hist = d_clipped_hist / widths
                            if d_regular.size:
                                ax.stairs(d_hist, edges, color=colors["data"], linewidth=1.25)
                            if d_clipped_population.size:
                                ax.stairs(d_clipped_hist, edges, color=colors["data_outlier"], linewidth=1.25)
                        sim_hists = []
                        sim_clipped_hists = []
                        for record in rows_by_dataset.values():
                            dataset, sample = record["dataset"], record["sample"]
                            if dataset["source"] != "simulation":
                                continue
                            values = sample["values"].get(key, {}).get(component)
                            if values is None:
                                continue
                            sim_region_mask = in_region(sample, region, values)
                            sim_all = values[sim_region_mask]
                            sim_flagged = sample["clipped_population"][sim_region_mask]
                            if not sim_all.size:
                                continue
                            if value_limits:
                                sim_low_count = int(np.count_nonzero(sim_all < value_limits[0]))
                                sim_high_count = int(np.count_nonzero(sim_all > value_limits[1]))
                                sim_in_range = (sim_all >= value_limits[0]) & (sim_all <= value_limits[1])
                            else:
                                sim_low_count = sim_high_count = 0
                                sim_in_range = np.ones(sim_all.size, dtype=bool)
                            sim_inside = sim_all[sim_in_range]
                            sim_flagged_inside = sim_flagged[sim_in_range]
                            sim_denominator = max(len(sim_inside), 1)
                            sim_hist = (np.histogram(sim_inside[~sim_flagged_inside], bins=edges)[0].astype(float)
                                        / sim_denominator / widths)
                            sim_clipped_hist = (np.histogram(sim_inside[sim_flagged_inside], bins=edges)[0].astype(float)
                                                / sim_denominator / widths)
                            if sim_inside.size:
                                sim_hists.append(sim_hist)
                            if np.any(sim_flagged_inside):
                                sim_clipped_hists.append(sim_clipped_hist)
                            metrics.append({"gate": gate, "trigger": trigger, "variable": key,
                                            "component": component, "region": region["name"],
                                            "simulation_basename": dataset["basename"],
                                            "data_values": d_count, "data_total_values": d_total,
                                            "data_below_limit": d_low_count, "data_above_limit": d_high_count,
                                            "simulation_values": len(sim_inside), "simulation_total_values": len(sim_all),
                                            "data_flagged_by_limited_variables": int(d_clipped_population.size),
                                            "simulation_flagged_by_limited_variables": int(np.count_nonzero(sim_flagged_inside)),
                                            "simulation_below_limit": sim_low_count,
                                            "simulation_above_limit": sim_high_count,
                                            "jensen_shannon_distance": js_distance(d_hist * widths,
                                                                                   sim_hist * widths)
                                            if d_count and sim_inside.size else np.nan})
                        if sim_hists:
                            stack = np.vstack(sim_hists)
                            median = np.median(stack, axis=0)
                            low, high = np.quantile(stack, [.16, .84], axis=0)
                            centers = (edges[:-1] + edges[1:]) / 2
                            ax.stairs(median, edges, color=colors["simulation"], linewidth=1.25)
                            ax.fill_between(centers, low, high, step="mid", color=colors["simulation"],
                                            alpha=.18, linewidth=0)
                        if sim_clipped_hists:
                            stack = np.vstack(sim_clipped_hists)
                            median = np.median(stack, axis=0)
                            low, high = np.quantile(stack, [.16, .84], axis=0)
                            centers = (edges[:-1] + edges[1:]) / 2
                            ax.stairs(median, edges, color=colors["simulation_outlier"], linewidth=1.1)
                            ax.fill_between(centers, low, high, step="mid",
                                            color=colors["simulation_outlier"], alpha=.15, linewidth=0)
                        if row == 0:
                            ax.set_title(region["name"], color=region["color"], fontweight="bold", fontsize=8)
                        count_label = (f"n={d_count}; flagged={d_clipped_population.size}; "
                                       f"out={d_low_count + d_high_count}"
                                       if value_limits else f"n={d_count}")
                        ax.text(.98, .96, count_label, transform=ax.transAxes,
                                ha="right", va="top", fontsize=6, color=colors["data"])
                        if col == 0:
                            ax.set_ylabel(f"{label}\nProbability density", fontsize=7, labelpad=3)
                        ax.tick_params(labelsize=6, direction="in")
                        ax.grid(alpha=.15)
                page_number = first_page + page_offset
                fig.legend(handles=[
                    Line2D([0], [0], color=colors["data"], lw=1.3,
                           label="Data · in-range, no clipped source value"),
                    Line2D([0], [0], color=colors["simulation"], lw=1.3,
                           label="Simulation · in-range, no clipped source value"),
                    Line2D([0], [0], color=colors["data_outlier"], lw=1.3,
                           label="Data · in-range, event clipped in another variable"),
                    Line2D([0], [0], color=colors["simulation_outlier"], lw=1.3,
                           label="Simulation · in-range, event clipped in another variable"),
                ], loc="upper center", bbox_to_anchor=(.5, .995), ncol=2, frameon=False, fontsize=7)
                target = variable_dir / (
                    f"121_TT_{trigger_order:02d}_{trigger}__comparison__{gate}__page_{page_number:02d}.png")
                fig.savefig(target, dpi=dpi)
                plt.close(fig)
                del fig, axes

    metrics_frame = pd.DataFrame(metrics)
    metrics_path = output_dir / "TASK_4" / "127_position_variable_shape_metrics.csv"
    metrics_frame.to_csv(metrics_path, index=False, float_format="%.7g")
    return metrics_frame, variable_dir


def make_angle_model_position_study(
    datasets: list[dict], gate_ids_by_gate: dict[str, dict[str, set[int]]], output_dir: Path,
    *, gates: tuple[str, ...] = ("no_extra_gate", "cluster_size_1_from_task1"),
    rows_per_page: int = 4, dpi: int = 200, theta_phi_only: bool = False,
    limits: dict[str, tuple[float, float]] | None = None,
    custom_variables: list[dict] | None = None,
    adaptive_binning: dict | None = None,
    triggers: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    """Compare fit-model angle shapes in a shared, fixed grid of square x/y regions."""
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    if rows_per_page < 1:
        raise ValueError("rows_per_page must be a positive integer")
    task_dir = output_dir / "TASK_4"
    task_dir.mkdir(parents=True, exist_ok=True)
    position_dir = task_dir / "ANGLE_POSITION"
    position_dir.mkdir(parents=True, exist_ok=True)
    model_cols = {"Detached": ("event_det_theta", "event_det_phi"),
                  "TimTrack": ("event_tim_theta", "event_tim_phi")}
    variable_catalog = dict(POSITION_VARIABLE_CATALOG)
    for custom in custom_variables or []:
        variable_catalog[str(custom["name"])] = custom
    limits = {key: tuple(map(float, value)) for key, value in (limits or {}).items()}
    adaptive_binning = dict(adaptive_binning or {})
    adaptive_enabled = bool(adaptive_binning.get("enabled", True))
    adaptive_max_bins = int(adaptive_binning.get("max_bins", 45))
    target_samples_per_bin = int(adaptive_binning.get("target_samples_per_bin", 30))
    study_triggers = tuple(str(trigger) for trigger in (triggers if triggers is not None else TRIGGERS))
    quantities = ("Theta", "Phi")
    records: list[dict] = []
    region_cmap = plt.get_cmap("tab10")
    region_letters = ("A", "B", "C", "D")  # low to high Y
    sim_line = "#2166ac"
    sim_tt_line = "#67a9cf"
    data_line = "#b2182b"
    data_tt_line = "#ef8a62"
    sim_eff = [d["mean_efficiency"] for d in datasets if d["source"] == "simulation"]

    def angle_degrees(frame: pd.DataFrame, col: str, *, circular: bool) -> np.ndarray:
        values = pd.to_numeric(frame[col], errors="coerce").to_numpy(float)
        finite = values[np.isfinite(values)]
        if finite.size and np.quantile(np.abs(finite), .95) <= 2 * np.pi + .25:
            values = np.degrees(values)
        if circular:
            values = (values + 180.0) % 360.0 - 180.0
        return values

    def hist_in_region(item: dict, quantity: str, edges: np.ndarray,
                       xlo: float | None = None, xhi: float | None = None,
                       ylo: float | None = None, yhi: float | None = None,
                       last_x: bool = False, last_y: bool = False,
                       population: str = "unflagged", density: bool = True) -> tuple[np.ndarray, int]:
        values = item[quantity]
        mask = np.isfinite(values) & (values >= edges[0]) & (values <= edges[-1])
        clipped = item.get("clipped_population", np.zeros(values.size, dtype=bool))
        if xlo is not None and xhi is not None:
            x = item["x"]
            mask &= np.isfinite(x) & (x >= xlo) & ((x <= xhi) if last_x else (x < xhi))
        if ylo is not None and yhi is not None:
            y = item["y"]
            mask &= np.isfinite(y) & (y >= ylo) & ((y <= yhi) if last_y else (y < yhi))
        denominator = int(mask.sum())
        if population == "unflagged":
            mask &= ~clipped
        elif population == "flagged":
            mask &= clipped
        selected = values[mask]
        counts = np.histogram(selected, bins=edges)[0].astype(float)
        result = counts / denominator if denominator else np.zeros(len(edges) - 1)
        if density:
            result = result / np.diff(edges)
        return result, int(selected.size)

    def values_in_region(item: dict, quantity: str, bounds: tuple[float, float], region: dict) -> np.ndarray:
        values = item[quantity]
        x, y = item["x"], item["y"]
        mask = (np.isfinite(values) & (values >= bounds[0]) & (values <= bounds[1]) &
                np.isfinite(x) & np.isfinite(y) &
                (x >= region["xlo"]) &
                ((x <= region["xhi"]) if region["ix"] == POSITION_REGION_DIVISIONS - 1 else
                 (x < region["xhi"])) &
                (y >= region["ylo"]) &
                ((y <= region["yhi"]) if region["iy"] == POSITION_REGION_DIVISIONS - 1 else
                 (y < region["yhi"])))
        return values[mask]

    for gate in gates:
        if gate not in gate_ids_by_gate:
            continue
        for trigger_order, trigger in enumerate(study_triggers, start=1):
            samples: dict[tuple[str, str], dict[str, np.ndarray]] = {}
            for dataset in datasets:
                frame = dataset["frames"][5]
                ids = frame["event_id"].astype(int)
                gate_ids = gate_ids_by_gate[gate][dataset["basename"]]
                tt = trigger_series(frame, 5).astype(str).to_numpy()
                keep = ids.isin(gate_ids).to_numpy() & (tt == trigger)
                selected = frame.loc[keep].copy()
                if selected.empty:
                    continue
                selected_ids = selected["event_id"].astype(int).to_numpy()
                clipped_population = np.zeros(len(selected_ids), dtype=bool)
                for clipped_key, (clip_lo, clip_hi) in limits.items():
                    spec = variable_catalog.get(clipped_key)
                    if spec is None:
                        continue
                    source = dataset["frames"][int(spec["task"])].set_index("event_id").reindex(selected_ids)
                    if spec["scope"] == "event":
                        components = [(0, None)]
                    elif spec["scope"] == "plane":
                        components = [(int(plane), None) for plane in trigger]
                    else:
                        components = [(int(plane), strip) for plane in trigger for strip in range(1, 5)]
                    for plane, strip in components:
                        column = str(spec["column"]).format(plane=plane, strip=strip)
                        if column not in source.columns:
                            continue
                        values = pd.to_numeric(source[column], errors="coerce").to_numpy(float)
                        valid = np.isfinite(values)
                        if strip is not None:
                            active_column = f"p{plane}_s{strip}_qsum_cal"
                            active = dataset["active_lookup"].reindex(selected_ids)
                            if active_column not in active.columns:
                                continue
                            valid &= active[active_column].fillna(False).to_numpy(bool)
                        clipped_population |= valid & ((values < clip_lo) | (values > clip_hi))
                slowness = pd.to_numeric(selected.get("event_s", pd.Series(np.nan, index=selected.index)),
                                         errors="coerce").to_numpy(float)
                for model, columns in model_cols.items():
                    samples[(dataset["basename"], model)] = {
                        "Theta": angle_degrees(selected, columns[0], circular=False),
                        "Phi": angle_degrees(selected, columns[1], circular=True),
                        "Slowness": slowness,
                        "x": pd.to_numeric(selected["event_x"], errors="coerce").to_numpy(float),
                        "y": pd.to_numeric(selected["event_y"], errors="coerce").to_numpy(float),
                        "clipped_population": clipped_population,
                    }

            data_ds = next(d for d in datasets if d["source"] == "data")
            data_sample = samples.get((data_ds["basename"], "Detached"))
            if data_sample is None:
                continue
            xdata, ydata = data_sample["x"], data_sample["y"]
            pos_ok = np.isfinite(xdata) & np.isfinite(ydata)
            if int(pos_ok.sum()) < 90 and not theta_phi_only:
                continue
            # Fixed 165 mm cells extend well beyond the detector plane footprint.
            # The same physical boundaries are used for every trigger and simulation.
            region_specs = position_region_specs(region_letters)
            legend_handles = [
                Line2D([0], [0], color=data_line, lw=1.8, label="Data · detached"),
                Line2D([0], [0], color=data_tt_line, lw=1.8, ls="--", label="Data · TimTrack"),
                Line2D([0], [0], color=sim_line, lw=1.8, label="Sim median · detached"),
                Line2D([0], [0], color=sim_tt_line, lw=1.8, ls="--", label="Sim median · TimTrack"),
                Patch(facecolor="#777777", alpha=.18, label="Fit-method difference"),
                Patch(facecolor=sim_line, alpha=.18, label="Simulation 16–84% envelope"),
            ]
            if limits:
                legend_handles.extend([
                    Line2D([0], [0], color="#e68613", lw=1.4,
                           label="Data · in-range values from events clipped in another variable"),
                    Line2D([0], [0], color="#762a83", lw=1.4,
                           label="Simulation · in-range values from events clipped in another variable"),
                ])

            # Keep an uncut baseline metric to compare against the nine conditioned cells.
            for quantity in quantities:
                angle_edges = np.linspace(0, 90, 46) if quantity == "Theta" else np.linspace(-180, 180, 73)
                data_hist, n_data = hist_in_region(data_sample, quantity, angle_edges,
                                                   population="all", density=False)
                for dataset in datasets:
                    if dataset["source"] != "simulation":
                        continue
                    sim_item = samples.get((dataset["basename"], "Detached"))
                    if sim_item is None:
                        continue
                    for model in model_cols:
                        data_item = samples.get((data_ds["basename"], model))
                        sim_item_model = samples.get((dataset["basename"], model))
                        if data_item is None or sim_item_model is None:
                            continue
                        d_hist, d_count = hist_in_region(data_item, quantity, angle_edges,
                                                         population="all", density=False)
                        s_hist, s_count = hist_in_region(sim_item_model, quantity, angle_edges,
                                                         population="all", density=False)
                        records.append({"gate": gate, "trigger": trigger, "position_axis": "all",
                                        "position_bin": "all", "region": "all",
                                        "position_x_low_mm": np.nan, "position_x_high_mm": np.nan,
                                        "position_y_low_mm": np.nan, "position_y_high_mm": np.nan,
                                        "quantity": quantity, "fit_model": model,
                                        "simulation_basename": dataset["basename"],
                                        "data_events_in_angle": d_count, "simulation_events_in_angle": s_count,
                                        "jensen_shannon_distance": js_distance(d_hist, s_hist)})

            display_quantities = (("Theta", "Phi") if theta_phi_only else
                                  ("Theta", "Phi", "Slowness"))
            data_slowness = data_sample["Slowness"]
            finite_slowness = data_slowness[np.isfinite(data_slowness)]
            if finite_slowness.size:
                slow_lo, slow_hi = np.quantile(finite_slowness, [.005, .995])
                if slow_hi <= slow_lo:
                    slow_lo, slow_hi = float(finite_slowness.min()), float(finite_slowness.max()) + 1e-9
            else:
                slow_lo, slow_hi = 0.0, 1.0
            rows_per_page = int(rows_per_page)
            page_width_inches = 20.0
            row_height_inches = 1.62
            for page_number, (page_start, page_stop) in enumerate(
                    balanced_page_slices(len(display_quantities), rows_per_page), start=1):
                page_quantities = display_quantities[page_start:page_stop]
                fig, axes = plt.subplots(len(page_quantities), len(region_specs), sharey=False,
                                         figsize=(page_width_inches, row_height_inches * len(page_quantities)),
                                         squeeze=False)
                fig.subplots_adjust(left=.065, right=.995, top=.80, bottom=.08, wspace=.30, hspace=.36)
                format_independent_region_y_axes(axes)
                for col, region in enumerate(region_specs):
                    for row, quantity in enumerate(page_quantities):
                        ax = axes[row, col]
                        data_det = samples.get((data_ds["basename"], "Detached"))
                        data_tt = samples.get((data_ds["basename"], "TimTrack"))
                        if data_det is None or data_tt is None:
                            continue
                        if quantity == "Theta":
                            bounds = (0.0, 90.0)
                            edge_items = (data_det, data_tt)
                        elif quantity == "Phi":
                            bounds = (-180.0, 180.0)
                            edge_items = (data_det, data_tt)
                        elif quantity == "Slowness":
                            bounds = (slow_lo, slow_hi)
                            edge_items = (data_det,)
                        else:
                            bounds = (charge_lo, charge_hi)
                            edge_items = (data_tt,)
                        edge_values = [values_in_region(item, quantity, bounds, region)
                                       for item in edge_items]
                        edge_values = np.concatenate([v for v in edge_values if v.size]) if any(
                            v.size for v in edge_values) else np.array([], dtype=float)
                        angle_edges = adaptive_histogram_edges(
                            edge_values, bounds, max_bins=adaptive_max_bins,
                            target_samples_per_bin=target_samples_per_bin,
                            enabled=adaptive_enabled)
                        centers = (angle_edges[:-1] + angle_edges[1:]) / 2
                        if quantity == "Slowness":
                            h_data, n_slowness = hist_in_region(data_det, quantity, angle_edges, region["xlo"], region["xhi"],
                                                                region["ylo"], region["yhi"], region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                                                region["iy"] == POSITION_REGION_DIVISIONS - 1)
                            h_data_flagged, _ = hist_in_region(
                                data_det, quantity, angle_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1, population="flagged")
                            sim_hists = []
                            sim_flagged_hists = []
                            for dataset in datasets:
                                if dataset["source"] != "simulation":
                                    continue
                                sim_item = samples.get((dataset["basename"], "Detached"))
                                if sim_item is None:
                                    continue
                                h_sim, n_sim = hist_in_region(sim_item, quantity, angle_edges, region["xlo"], region["xhi"],
                                                             region["ylo"], region["yhi"],
                                                             region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                                             region["iy"] == POSITION_REGION_DIVISIONS - 1)
                                if n_sim:
                                    sim_hists.append(h_sim)
                                h_sim_flagged, n_sim_flagged = hist_in_region(
                                    sim_item, quantity, angle_edges, region["xlo"], region["xhi"],
                                    region["ylo"], region["yhi"],
                                    region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                    region["iy"] == POSITION_REGION_DIVISIONS - 1,
                                    population="flagged")
                                if n_sim_flagged:
                                    sim_flagged_hists.append(h_sim_flagged)
                            ax.stairs(h_data, angle_edges, color=data_line, lw=1.6)
                            if np.any(h_data_flagged):
                                ax.stairs(h_data_flagged, angle_edges, color="#e68613", lw=1.25)
                            if sim_hists:
                                ax.stairs(np.median(np.vstack(sim_hists), axis=0), angle_edges, color=sim_line, lw=1.6)
                            if sim_flagged_hists:
                                ax.stairs(np.median(np.vstack(sim_flagged_hists), axis=0), angle_edges,
                                          color="#762a83", lw=1.25)
                            ax.set_xlim(angle_edges[0], angle_edges[-1])
                            ax.grid(alpha=.15)
                            if row == 0:
                                ax.set_title(region["name"], fontsize=8, color=region["color"], fontweight="bold")
                            ax.text(.98, .96, f"n={n_slowness}", transform=ax.transAxes, ha="right", va="top",
                                    fontsize=6, color=data_line)
                            for spine in ax.spines.values():
                                spine.set_edgecolor(region["color"])
                                spine.set_linewidth(1.4)
                            if col == 0:
                                ax.set_ylabel("Slowness [stored units]\nProbability density", fontsize=8)
                            continue
                        if quantity.startswith("Qsum_P"):
                            data_item = samples.get((data_ds["basename"], "TimTrack"))
                            h_data, n_charge = hist_in_region(
                                data_item, quantity, charge_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1)
                            h_data_flagged, _ = hist_in_region(
                                data_item, quantity, charge_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1, population="flagged")
                            sim_hists = []
                            sim_flagged_hists = []
                            for dataset in datasets:
                                if dataset["source"] != "simulation":
                                    continue
                                sim_item = samples.get((dataset["basename"], "TimTrack"))
                                if sim_item is None:
                                    continue
                                h_sim, n_sim = hist_in_region(
                                    sim_item, quantity, charge_edges, region["xlo"], region["xhi"],
                                    region["ylo"], region["yhi"],
                                    region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                    region["iy"] == POSITION_REGION_DIVISIONS - 1)
                                if n_sim:
                                    sim_hists.append(h_sim)
                                h_sim_flagged, n_sim_flagged = hist_in_region(
                                    sim_item, quantity, charge_edges, region["xlo"], region["xhi"],
                                    region["ylo"], region["yhi"],
                                    region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                    region["iy"] == POSITION_REGION_DIVISIONS - 1,
                                    population="flagged")
                                if n_sim_flagged:
                                    sim_flagged_hists.append(h_sim_flagged)
                            ax.stairs(h_data, charge_edges, color=data_line, lw=1.6)
                            if np.any(h_data_flagged):
                                ax.stairs(h_data_flagged, charge_edges, color="#e68613", lw=1.25)
                            if sim_hists:
                                ax.stairs(np.median(np.vstack(sim_hists), axis=0), charge_edges,
                                          color=sim_line, lw=1.6)
                            if sim_flagged_hists:
                                ax.stairs(np.median(np.vstack(sim_flagged_hists), axis=0), charge_edges,
                                          color="#762a83", lw=1.25)
                            ax.set_xlim(charge_lo, charge_hi)
                            if row == 0:
                                ax.set_title(region["name"], fontsize=8, color=region["color"], fontweight="bold")
                            ax.text(.98, .96, f"n={n_charge}", transform=ax.transAxes, ha="right", va="top",
                                    fontsize=6, color=data_line)
                            for spine in ax.spines.values():
                                spine.set_edgecolor(region["color"])
                                spine.set_linewidth(1.4)
                            ax.grid(alpha=.15)
                            if col == 0:
                                ax.set_ylabel(f"Plane {quantity[-1]} Qsum [stored units]\nProbability density", fontsize=8)
                            continue
                        h_data_det, n_data_det = hist_in_region(
                            data_det, quantity, angle_edges, region["xlo"], region["xhi"],
                            region["ylo"], region["yhi"],
                            region["ix"] == POSITION_REGION_DIVISIONS - 1,
                            region["iy"] == POSITION_REGION_DIVISIONS - 1)
                        h_data_tt, n_data_tt = hist_in_region(
                            data_tt, quantity, angle_edges, region["xlo"], region["xhi"],
                            region["ylo"], region["yhi"],
                            region["ix"] == POSITION_REGION_DIVISIONS - 1,
                            region["iy"] == POSITION_REGION_DIVISIONS - 1)
                        h_data_det_flagged, n_data_det_flagged = hist_in_region(
                            data_det, quantity, angle_edges, region["xlo"], region["xhi"],
                            region["ylo"], region["yhi"],
                            region["ix"] == POSITION_REGION_DIVISIONS - 1,
                            region["iy"] == POSITION_REGION_DIVISIONS - 1, population="flagged")
                        h_data_tt_flagged, n_data_tt_flagged = hist_in_region(
                            data_tt, quantity, angle_edges, region["xlo"], region["xhi"],
                            region["ylo"], region["yhi"],
                            region["ix"] == POSITION_REGION_DIVISIONS - 1,
                            region["iy"] == POSITION_REGION_DIVISIONS - 1, population="flagged")
                        sim_det_hists, sim_tt_hists = [], []
                        sim_det_flagged_hists, sim_tt_flagged_hists = [], []
                        sim_counts = []
                        for dataset in datasets:
                            if dataset["source"] != "simulation":
                                continue
                            det_item = samples.get((dataset["basename"], "Detached"))
                            tt_item = samples.get((dataset["basename"], "TimTrack"))
                            if det_item is None or tt_item is None:
                                continue
                            h_det, n_det = hist_in_region(
                                det_item, quantity, angle_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1)
                            h_tt, n_tt = hist_in_region(
                                tt_item, quantity, angle_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1)
                            h_det_flagged, n_det_flagged = hist_in_region(
                                det_item, quantity, angle_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1,
                                population="flagged")
                            h_tt_flagged, n_tt_flagged = hist_in_region(
                                tt_item, quantity, angle_edges, region["xlo"], region["xhi"],
                                region["ylo"], region["yhi"],
                                region["ix"] == POSITION_REGION_DIVISIONS - 1,
                                region["iy"] == POSITION_REGION_DIVISIONS - 1,
                                population="flagged")
                            if n_det and n_tt:
                                sim_det_hists.append(h_det)
                                sim_tt_hists.append(h_tt)
                                sim_counts.append((dataset["basename"], n_det, n_tt))
                                if n_det_flagged:
                                    sim_det_flagged_hists.append(h_det_flagged)
                                if n_tt_flagged:
                                    sim_tt_flagged_hists.append(h_tt_flagged)
                                records.append({"gate": gate, "trigger": trigger, "position_axis": "XY_square",
                                                "position_bin": region["name"], "region": region["name"],
                                                "position_x_low_mm": region["xlo"], "position_x_high_mm": region["xhi"],
                                                "position_y_low_mm": region["ylo"], "position_y_high_mm": region["yhi"],
                                                "quantity": quantity, "fit_model": "Detached",
                                                "simulation_basename": dataset["basename"],
                                                "data_events_in_angle": n_data_det, "simulation_events_in_angle": n_det,
                                                "jensen_shannon_distance": js_distance(
                                                    h_data_det * np.diff(angle_edges), h_det * np.diff(angle_edges))})
                                records.append({"gate": gate, "trigger": trigger, "position_axis": "XY_square",
                                                "position_bin": region["name"], "region": region["name"],
                                                "position_x_low_mm": region["xlo"], "position_x_high_mm": region["xhi"],
                                                "position_y_low_mm": region["ylo"], "position_y_high_mm": region["yhi"],
                                                "quantity": quantity, "fit_model": "TimTrack",
                                                "simulation_basename": dataset["basename"],
                                                "data_events_in_angle": n_data_tt, "simulation_events_in_angle": n_tt,
                                                "jensen_shannon_distance": js_distance(
                                                    h_data_tt * np.diff(angle_edges), h_tt * np.diff(angle_edges))})
                        if sim_det_hists:
                            det_stack, tt_stack = np.vstack(sim_det_hists), np.vstack(sim_tt_hists)
                            median_det = np.median(det_stack, axis=0)
                            median_tt = np.median(tt_stack, axis=0)
                            ax.stairs(median_det, angle_edges, color=sim_line, lw=1.6)
                            ax.stairs(median_tt, angle_edges, color=sim_tt_line, lw=1.6, ls="--")
                            ax.fill_between(centers, median_det, median_tt, step="mid", color=sim_line, alpha=.14)
                        else:
                            median_det = median_tt = None
                        ax.stairs(h_data_det, angle_edges, color=data_line, lw=1.6)
                        ax.stairs(h_data_tt, angle_edges, color=data_tt_line, lw=1.6, ls="--")
                        if np.any(h_data_det_flagged):
                            ax.stairs(h_data_det_flagged, angle_edges, color="#e68613", lw=1.25)
                        if np.any(h_data_tt_flagged):
                            ax.stairs(h_data_tt_flagged, angle_edges, color="#e68613", lw=1.25, ls="--")
                        ax.fill_between(centers, h_data_det, h_data_tt, step="mid", color=data_line, alpha=.14)
                        if sim_det_flagged_hists:
                            ax.stairs(np.median(np.vstack(sim_det_flagged_hists), axis=0), angle_edges,
                                      color="#762a83", lw=1.15)
                        if sim_tt_flagged_hists:
                            ax.stairs(np.median(np.vstack(sim_tt_flagged_hists), axis=0), angle_edges,
                                      color="#762a83", lw=1.15, ls="--")
                        if row == 0:
                            ax.set_title(region["name"], fontsize=8, color=region["color"], fontweight="bold")
                        ax.text(.98, .96, f"n={n_data_det}; clip={n_data_det_flagged}", transform=ax.transAxes,
                                ha="right", va="top", fontsize=6,
                                color=data_line)
                        for spine in ax.spines.values():
                            spine.set_edgecolor(region["color"])
                            spine.set_linewidth(1.4)
                        ax.grid(alpha=.15)
                        ax.set_xlim(angle_edges[0], angle_edges[-1])
                        if col == 0:
                            units = "deg" if quantity in {"Theta", "Phi"} else ""
                            ax.set_ylabel(f"{quantity} [{units}]\nProbability density" if units else
                                          f"{quantity}\nProbability density",
                                          fontsize=8)
                if page_number == 1:
                    fig.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(.5, .995),
                               ncol=4, frameon=False, fontsize=6.5)
                    fig.text(.5, .875, f"TT={trigger} · {gate} · shared x/y square comparison",
                             ha="center", va="top", fontsize=9, fontweight="bold")
                if theta_phi_only:
                    output_name = (f"123_TT_{trigger_order:02d}_{trigger}__theta_phi_by_xy_squares__"
                                   f"{gate}__page_{page_number:02d}.png")
                else:
                    output_name = (f"121_TT_{trigger_order:02d}_{trigger}__comparison__"
                                   f"{gate}__page_{page_number:02d}.png")
                fig.savefig(position_dir / output_name, dpi=dpi)
                plt.close(fig)
                del fig, axes


    # One shared map defines the exact same 3x3 regions used by every trigger and gate.
    square_half = POSITION_REGION_HALF_MM
    region_letters = ("A", "B", "C", "D")
    region_specs = position_region_specs(region_letters)
    fig = plt.figure(figsize=(16, 7), constrained_layout=True)
    ax3d = fig.add_subplot(1, 2, 1, projection="3d", proj_type="persp")
    ax2d = fig.add_subplot(1, 2, 2)
    plane_x, plane_y = 150.0, 178.5
    z_positions = tuple(float(z) for z in GEOMETRY)
    lim = square_half + 45
    for plane_i, z in enumerate(z_positions, start=1):
        verts = [[(-plane_x, -plane_y, z), (plane_x, -plane_y, z),
                  (plane_x, plane_y, z), (-plane_x, plane_y, z)]]
        ax3d.add_collection3d(Poly3DCollection(verts, facecolors="#8093a3", edgecolors="#394b59",
                                                linewidths=.8, alpha=.20))
        ax3d.text(plane_x + 15, plane_y + 12, z, f"P{plane_i} · z={z:g} mm", fontsize=8)
    for region in region_specs:
        z = z_positions[0] + 1.5
        verts = [[(region["xlo"], region["ylo"], z), (region["xhi"], region["ylo"], z),
                  (region["xhi"], region["yhi"], z), (region["xlo"], region["yhi"], z)]]
        ax3d.add_collection3d(Poly3DCollection(verts, facecolors=[region["color"]],
                                                edgecolors=[region["color"]], linewidths=.8, alpha=.38))
        ax3d.text((region["xlo"] + region["xhi"]) / 2, (region["ylo"] + region["yhi"]) / 2,
                  z + 2, region["name"], ha="center", va="center", fontsize=7)
        ax2d.add_patch(plt.Rectangle((region["xlo"], region["ylo"]),
                                     region["xhi"] - region["xlo"], region["yhi"] - region["ylo"],
                                     facecolor=region["color"], edgecolor="#333333", linewidth=.7, alpha=.55))
        ax2d.text((region["xlo"] + region["xhi"]) / 2, (region["ylo"] + region["yhi"]) / 2,
                  region["name"], ha="center", va="center", fontsize=9, fontweight="bold")
    ax3d.set(xlim=(-lim, lim), ylim=(-lim, lim), zlim=(max(z_positions) + 35, min(z_positions) - 20),
             xlabel="X at z=0 [mm]", ylabel="Y at z=0 [mm]", zlabel="Z [mm]")
    ax3d.set_box_aspect((2 * lim, 2 * lim, max(z_positions) - min(z_positions) + 45))
    ax3d.view_init(elev=22, azim=-58)
    ax3d.set_title("Tracker perspective · +z follows particle direction")
    ax2d.add_patch(plt.Rectangle((-plane_x, -plane_y), 2 * plane_x, 2 * plane_y,
                                 fill=False, edgecolor="#182b3a", linewidth=2, linestyle="--",
                                 label="Plane footprint (all planes overlap)"))
    ax2d.set(xlim=(-lim, lim), ylim=(-lim, lim), xlabel="X at z=0 [mm]", ylabel="Y at z=0 [mm]")
    ax2d.set_aspect("equal", adjustable="box")
    ax2d.grid(alpha=.18)
    ax2d.legend(loc="upper right", fontsize=8, frameon=True)
    ax2d.set_title("Zenithal view · +z ⊙ out of screen")
    fig.suptitle(
        f"Shared tracker map: continuous 3 × 3 x/y tiling · center {POSITION_CENTER_REGION_WIDTH_MM:g} mm square",
        fontsize=14)
    fig.savefig(position_dir / "122_tracker_xy_square_regions_perspective_and_zenithal.png",
                dpi=160, bbox_inches="tight")
    plt.close(fig)
    result = pd.DataFrame(records)
    if not result.empty:
        result.to_csv(task_dir / "123_angle_position_cut_shape_metrics.csv", index=False, float_format="%.7g")
        summary = (result.groupby(["gate", "trigger", "quantity", "fit_model", "position_axis"], as_index=False)
                   .agg(simulation_files=("simulation_basename", "nunique"),
                        median_js=("jensen_shannon_distance", "median"),
                        min_js=("jensen_shannon_distance", "min"),
                        max_js=("jensen_shannon_distance", "max")))
        summary.to_csv(task_dir / "124_angle_position_cut_shape_summary.csv", index=False, float_format="%.7g")
    return result


def make_tt12_angle_qsum_scatter_study(datasets: list[dict], output_dir: Path) -> pd.DataFrame:
    """Plot TT12 angle/Qsum density contours with faint underlying event samples."""
    from scipy.ndimage import gaussian_filter
    from scipy.stats import spearmanr
    from matplotlib.lines import Line2D

    output_dir = output_dir / "TASK_4" / "ANGLE_VS_PLANE_QSUM"
    output_dir.mkdir(parents=True, exist_ok=True)
    prepared = []
    for dataset in datasets:
        fitted, listed = dataset["frames"][5], dataset["frames"][4]
        qcols = [f"p{plane}_qsum" for plane in (1, 2) if f"p{plane}_qsum" in listed]
        required = ["event_id", "event_x", "event_y", "event_tim_theta", "event_tim_phi"]
        missing = [name for name in required if name not in fitted]
        if missing or len(qcols) != 2:
            continue
        sample = fitted[required].merge(listed[["event_id", *qcols]], on="event_id",
                                        how="inner", validate="one_to_one")
        trigger_lookup = pd.Series(trigger_series(fitted, 5).to_numpy(),
                                   index=fitted["event_id"].astype(int))
        sample["trigger"] = sample["event_id"].map(trigger_lookup)
        sample = sample.loc[sample["trigger"].eq("12")].copy()
        for column in ("event_x", "event_y", *qcols, "event_tim_theta", "event_tim_phi"):
            sample[column] = pd.to_numeric(sample[column], errors="coerce")
        theta = sample["event_tim_theta"].to_numpy(float)
        if theta.size and np.nanquantile(np.abs(theta), .95) <= 2 * np.pi + .25:
            sample["event_tim_theta"] = np.degrees(theta)
        phi = sample["event_tim_phi"].to_numpy(float)
        if phi.size and np.nanquantile(np.abs(phi), .95) <= 2 * np.pi + .25:
            sample["event_tim_phi"] = np.degrees(phi)
        sample["event_tim_phi"] = (sample["event_tim_phi"] + 180.0) % 360.0 - 180.0
        prepared.append((dataset, sample))

    data_pair = next(((ds, sample) for ds, sample in prepared if ds["source"] == "data"), None)
    if data_pair is None:
        return pd.DataFrame()
    data_ds, data_sample = data_pair
    regions = position_region_specs(("A", "B", "C", "D"))
    records = []

    def smooth_hist(hist: np.ndarray) -> np.ndarray:
        smooth = gaussian_filter(hist.astype(float), sigma=1.4)
        return smooth / smooth.sum() if smooth.sum() else smooth

    def mass_levels(hist: np.ndarray) -> list[float]:
        values = np.sort(hist[hist > 0])[::-1]
        if not values.size:
            return []
        cumulative = np.cumsum(values)
        return np.unique([values[min(np.searchsorted(cumulative, fraction * cumulative[-1]), len(values) - 1)]
                          for fraction in (.90, .70, .50)]).tolist()

    for region_spec in regions:
        region, ix, iy = region_spec["name"], region_spec["ix"], region_spec["iy"]
        xlo, xhi = region_spec["xlo"], region_spec["xhi"]
        ylo, yhi = region_spec["ylo"], region_spec["yhi"]
        selected = []
        for dataset, sample in prepared:
            pos = (sample["event_x"].ge(xlo) &
                   (sample["event_x"].le(xhi) if ix == POSITION_REGION_DIVISIONS - 1 else sample["event_x"].lt(xhi)) &
                   sample["event_y"].ge(ylo) &
                   (sample["event_y"].le(yhi) if iy == POSITION_REGION_DIVISIONS - 1 else sample["event_y"].lt(yhi)))
            selected.append((dataset, sample.loc[pos].copy()))

        fig, axes = plt.subplots(2, 2, figsize=(12, 9), constrained_layout=False)
        for row, (quantity, angle_col, yrange) in enumerate((
                ("Theta", "event_tim_theta", (0.0, 90.0)),
                ("Phi", "event_tim_phi", (-180.0, 180.0)))):
            for col, plane in enumerate((1, 2)):
                ax = axes[row, col]
                qcol = f"p{plane}_qsum"
                available = [(ds, sample.dropna(subset=[qcol, angle_col]))
                             for ds, sample in selected if qcol in sample]
                data_part = next((sample for ds, sample in available if ds["source"] == "data"), pd.DataFrame())
                sim_parts = [sample for ds, sample in available if ds["source"] == "simulation"]
                if data_part.empty:
                    ax.text(.5, .5, "No data in this square", ha="center", va="center", transform=ax.transAxes)
                    ax.set_axis_off()
                    continue
                qlo, qhi = data_part[qcol].quantile([.01, .99]).to_numpy(float)
                if not np.isfinite(qlo + qhi) or qhi <= qlo:
                    ax.text(.5, .5, "Insufficient Qsum range", ha="center", va="center", transform=ax.transAxes)
                    ax.set_axis_off()
                    continue
                qedges = np.linspace(qlo, qhi, 46)
                angle_edges = np.linspace(*yrange, 46)
                xcenters = (qedges[:-1] + qedges[1:]) / 2
                ycenters = (angle_edges[:-1] + angle_edges[1:]) / 2

                # Faint event samples sit below the density lines to show local structure.
                data_in_view = data_part.loc[data_part[qcol].between(qlo, qhi)]
                take = min(len(data_in_view), 1800)
                if take:
                    choice = np.random.default_rng(2412 + ix * 31 + iy * 7 + plane).choice(
                        len(data_in_view), take, replace=False)
                    points = data_in_view.iloc[choice]
                    ax.scatter(points[qcol], points[angle_col], s=5, alpha=.10,
                               color="#b2182b", linewidths=0, rasterized=True)
                for sim_index, sim_part in enumerate(sim_parts):
                    sim_in_view = sim_part.loc[sim_part[qcol].between(qlo, qhi)]
                    take = min(len(sim_in_view), 700)
                    if take:
                        choice = np.random.default_rng(891 + sim_index * 113 + ix * 31 + iy * 7 + plane).choice(
                            len(sim_in_view), take, replace=False)
                        points = sim_in_view.iloc[choice]
                        ax.scatter(points[qcol], points[angle_col], s=4, alpha=.045,
                                   color="#2166ac", linewidths=0, rasterized=True)

                data_hist, _, _ = np.histogram2d(data_part[qcol], data_part[angle_col],
                                                  bins=(qedges, angle_edges))
                data_hist = smooth_hist(data_hist)
                levels = mass_levels(data_hist)
                if len(levels) >= 2:
                    ax.contour(xcenters, ycenters, data_hist.T, levels=levels,
                               colors="#b2182b", linewidths=(1.0, 1.5, 2.0)[:len(levels)])
                sim_hists = []
                for sim_part in sim_parts:
                    hist, _, _ = np.histogram2d(sim_part[qcol], sim_part[angle_col],
                                                 bins=(qedges, angle_edges))
                    if hist.sum():
                        sim_hists.append(smooth_hist(hist))
                if sim_hists:
                    median_hist = np.median(np.stack(sim_hists), axis=0)
                    levels = mass_levels(median_hist)
                    if len(levels) >= 2:
                        ax.contour(xcenters, ycenters, median_hist.T, levels=levels,
                                   colors="#2166ac", linewidths=(1.0, 1.5, 2.0)[:len(levels)])
                rho_data = spearmanr(data_part[qcol], data_part[angle_col]).statistic if len(data_part) >= 3 else np.nan
                sim_rhos = [spearmanr(part[qcol], part[angle_col]).statistic
                            for part in sim_parts if len(part) >= 3]
                for dataset, sample in available:
                    rho = spearmanr(sample[qcol], sample[angle_col]).statistic if len(sample) >= 3 else np.nan
                    records.append({"region": region, "plane": plane, "quantity": quantity,
                                    "source": dataset["source"], "basename": dataset["basename"],
                                    "events": len(sample), "spearman_rho": rho,
                                    "x_low_mm": xlo, "x_high_mm": xhi, "y_low_mm": ylo, "y_high_mm": yhi})
                rho_sim = float(np.nanmedian(sim_rhos)) if sim_rhos else np.nan
                ax.set_title(f"Plane {plane} · data ρ={rho_data:.2f} · sim median ρ={rho_sim:.2f} · n={len(data_part)}")
                ax.set_xlabel(f"Plane {plane} Qsum [stored units]")
                ax.set_ylabel(f"TimTrack {quantity} [degrees]")
                ax.set_xlim(qlo, qhi)
                ax.set_ylim(*yrange)
                ax.grid(alpha=.15)

        fig.subplots_adjust(top=.82, bottom=.09, left=.09, right=.98, hspace=.26, wspace=.22)
        handles = [Line2D([], [], marker="o", color="#b2182b", linestyle="none", alpha=.4,
                          markersize=4, label=f"{DATA_STATION} event sample"),
                   Line2D([], [], color="#b2182b", lw=1.8, label=f"{DATA_STATION} density contours"),
                   Line2D([], [], marker="o", color="#2166ac", linestyle="none", alpha=.25,
                          markersize=4, label="MINGO00 event samples"),
                   Line2D([], [], color="#2166ac", lw=1.8, label="MINGO00 median density contours")]
        fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, .94),
                   ncol=2, frameon=False, fontsize=9)
        fig.suptitle(f"TT12 · z=0 region {region} · TimTrack theta/phi versus per-plane Qsum\n"
                     "Faint points show events; contours compare normalized data and simulation densities",
                     fontsize=13, y=.99)
        fig.savefig(output_dir / f"125_TT_01_12__angles_vs_plane_qsum__region_{region}.png",
                    dpi=150, bbox_inches="tight")
        plt.close(fig)

    result = pd.DataFrame(records)
    if not result.empty:
        result.to_csv(output_dir / "126_TT12_angle_qsum_region_correlations.csv", index=False, float_format="%.7g")
    return result


def make_cluster_size_scatter_study(datasets: list[dict], output_dir: Path,
                                    *, max_points_per_source: int = 1800) -> pd.DataFrame:
    """Compare calibrated strip Tdif with charge/time per plane cluster size."""
    relationships = (("Qsum calibrated", "qsum_cal"),
                     ("Tsum calibrated", "tsum_cal"),
                     ("Qdif calibrated", "qdif_cal"),
                     ("Tdif projection", None))
    records: dict[tuple[str, int, int, str], list[dict]] = {}
    count_rows = []
    for dataset in datasets:
        frame = dataset["frames"][3]
        ids = frame["event_id"].astype(int).to_numpy()
        active = dataset["active_lookup"].reindex(ids).fillna(False).to_numpy(bool).reshape(-1, 4, 4)
        triggers = trigger_series(frame, 3).astype(str).to_numpy()
        for trigger in TRIGGERS:
            trigger_mask = triggers == trigger
            for plane in map(int, trigger):
                pactive = active[:, plane - 1, :]
                cluster_count = pactive.sum(axis=1)
                for cluster_size in (1, 2):
                    selected = trigger_mask & (cluster_count == cluster_size)
                    denominator = int(selected.sum())
                    for strip in range(1, 5):
                        use = selected & pactive[:, strip - 1]
                        if not use.any():
                            continue
                        y = pd.to_numeric(frame.loc[use, f"p{plane}_s{strip}_tdif_cal"], errors="coerce").to_numpy(float)
                        for label, suffix in relationships:
                            x = (y.copy() if suffix is None else
                                 pd.to_numeric(frame.loc[use, f"p{plane}_s{strip}_{suffix}"], errors="coerce").to_numpy(float))
                            valid = np.isfinite(x) & np.isfinite(y)
                            x, y = x[valid], y[valid]
                            if not len(y):
                                continue
                            records.setdefault((trigger, cluster_size, plane, label), []).append({
                                "source": dataset["source"], "basename": dataset["basename"],
                                "mean_efficiency": dataset["mean_efficiency"], "strip": strip,
                                "x": x, "y": y, "event_denominator": denominator,
                            })
                            count_rows.append({"trigger": trigger, "cluster_size": cluster_size,
                                               "plane": plane, "strip": strip, "quantity": label,
                                               "source": dataset["source"], "basename": dataset["basename"],
                                               "events": len(y), "plane_events": denominator})

    out_dir = output_dir / "TASK_3"
    out_dir.mkdir(parents=True, exist_ok=True)
    cmap = plt.get_cmap("viridis")
    sim_eff = [d["mean_efficiency"] for d in datasets if d["source"] == "simulation"]
    norm = Normalize(min(sim_eff), max(sim_eff)) if sim_eff and min(sim_eff) != max(sim_eff) else Normalize(0, 1)
    for trigger in TRIGGERS:
        planes = list(map(int, trigger))
        for cluster_size in (1, 2):
            fig, axes = plt.subplots(len(planes), len(relationships),
                                     figsize=(17, max(4.5, 3.2 * len(planes))), squeeze=False,
                                     sharey="row", constrained_layout=True)
            for row, plane in enumerate(planes):
                for col, (label, suffix) in enumerate(relationships):
                    ax = axes[row, col]
                    panel_records = records.get((trigger, cluster_size, plane, label), [])
                    data_recs = [r for r in panel_records if r["source"] == "data"]
                    sim_recs = [r for r in panel_records if r["source"] == "simulation"]
                    if not panel_records:
                        ax.text(.5, .5, "No eligible strip samples", ha="center", va="center", transform=ax.transAxes)
                        continue
                    ypool = np.concatenate([r["y"] for r in panel_records])
                    ylo, yhi = np.quantile(ypool, [.005, .995])
                    if yhi <= ylo:
                        ylo, yhi = float(ypool.min()) - .01, float(ypool.max()) + .01
                    yedges = np.linspace(ylo, yhi, 61)
                    if suffix is None:
                        for rec in sim_recs:
                            h = np.histogram(rec["y"], bins=yedges)[0].astype(float)
                            if h.sum():
                                h /= h.sum()
                                ax.stairs(h, yedges, color=cmap(norm(rec["mean_efficiency"])), alpha=.65, lw=1.0)
                        if data_recs:
                            data_y = np.concatenate([r["y"] for r in data_recs])
                            h = np.histogram(data_y, bins=yedges)[0].astype(float)
                            if h.sum():
                                ax.stairs(h / h.sum(), yedges, color="#b2182b", lw=1.8)
                        ax.set_xlabel("Fraction per bin")
                        ax.set_ylabel("Tdif calibrated [ns]")
                    else:
                        xpool = np.concatenate([r["x"] for r in panel_records])
                        xlo, xhi = np.quantile(xpool, [.005, .995])
                        if xhi <= xlo:
                            xlo, xhi = float(xpool.min()) - .01, float(xpool.max()) + .01
                        for rec in sim_recs:
                            n = len(rec["x"]); rng = np.random.default_rng(1031 + plane * 97 + rec["strip"] * 7 + cluster_size)
                            take = rng.choice(n, min(n, max_points_per_source), replace=False)
                            ax.scatter(rec["x"][take], rec["y"][take], s=5, alpha=.22,
                                       color=cmap(norm(rec["mean_efficiency"])), linewidths=0, rasterized=True)
                        for data_rec in data_recs:
                            n = len(data_rec["x"])
                            take = np.arange(n) if n <= max_points_per_source else np.random.default_rng(9107 + plane + data_rec["strip"]).choice(n, max_points_per_source, replace=False)
                            ax.scatter(data_rec["x"][take], data_rec["y"][take], s=7, alpha=.35,
                                       color="#b2182b", linewidths=0, rasterized=True)
                        ax.set_xlim(xlo, xhi)
                        ax.set_xlabel(f"{label} [calibrated units]")
                        ax.set_ylabel("Tdif calibrated [ns]")
                    ax.set_ylim(ylo, yhi)
                    ax.set_title(f"Plane {plane} · {label}")
                    ax.grid(alpha=.18)
            if sim_eff:
                fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes.ravel().tolist(),
                             label="MINGO00 mean robust plane efficiency", shrink=.75)
            fig.suptitle(f"TT={trigger} · plane cluster size={cluster_size} · calibrated strip Tdif relationships",
                         fontsize=13)
            order = TRIGGERS.index(trigger) + 1
            fig.savefig(out_dir / f"80_TT_{order:02d}_{trigger}__cluster_size_{cluster_size}_scatters.png",
                        dpi=140, bbox_inches="tight")
            plt.close(fig)
    counts = pd.DataFrame(count_rows)
    counts.to_csv(out_dir / "89_cluster_size_scatter_sample_counts.csv", index=False, float_format="%.7g")
    return counts


def rotate_task_figures(output_dir: Path) -> None:
    """Move the current task figures into LAST before replacing them with a new run."""
    figure_suffixes = {".png", ".pdf", ".svg", ".jpg", ".jpeg"}
    def rotate_directory(task_dir: Path) -> None:
        current_figures = [path for path in task_dir.iterdir()
                           if path.is_file() and path.suffix.lower() in figure_suffixes]
        last_dir = task_dir / "LAST"
        if current_figures:
            if last_dir.exists():
                shutil.rmtree(last_dir)
            last_dir.mkdir()
            for figure_path in current_figures:
                shutil.move(str(figure_path), str(last_dir / figure_path.name))
        for path in task_dir.iterdir():
            if path == last_dir:
                continue
            if path.is_dir():
                rotate_directory(path)
            else:
                path.unlink()

    for task_name in ("TASK_1", "TASK_2", "TASK_3", "TASK_4", "TASK_5"):
        task_dir = output_dir / task_name
        if task_dir.is_dir():
            rotate_directory(task_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare task products across data and a simulation envelope.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="JSON comparison profile")
    cli = parser.parse_args()
    config = load_config(cli.config)
    if "stations_to_run" in config:
        profiles = config.get("station_profiles", {})
        selected_stations = [str(station).upper() for station in config["stations_to_run"]]
        if not selected_stations:
            raise ValueError("stations_to_run must contain at least one enabled station")
        for station in selected_stations:
            if station not in {f"MINGO{i:02d}" for i in range(1, 5)}:
                raise ValueError(f"Unsupported station in stations_to_run: {station}")
            profile = profiles.get(station)
            if not isinstance(profile, dict):
                raise KeyError(f"No station_profiles entry for selected station {station}")
            child_config = {k: v for k, v in config.items()
                            if k not in {"stations_to_run", "station_profiles", "_path"}}
            child_config.update(profile)
            child_config["data_station"] = station
            with tempfile.NamedTemporaryFile(
                    mode="w", suffix=f"_{station}.json", prefix=".comparison_run_",
                    dir=cli.config.resolve().parent, delete=False, encoding="utf-8") as temp_file:
                temp_path = Path(temp_file.name)
                json.dump(child_config, temp_file, indent=2)
                temp_file.write("\n")
            try:
                print(f"\n=== Running comparison for {station} ===", flush=True)
                subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                "--config", str(temp_path)], check=True)
            finally:
                temp_path.unlink(missing_ok=True)
        return
    global OUT, TRIGGERS, GEOMETRY, COS_N, SIM_TRIGGER_COMBINATIONS, DATA_STATION
    global POSITION_REGION_DIVISIONS, POSITION_CENTER_REGION_WIDTH_MM
    DATA_STATION = str(config.get("data_station", "MINGO01")).upper()
    if DATA_STATION not in {f"MINGO{i:02d}" for i in range(5)}:
        raise ValueError(f"Unsupported data_station: {DATA_STATION}")
    data_basename = str(config["data_basename"])
    GEOMETRY = tuple(float(x) for x in config.get("geometry_mm", GEOMETRY))
    POSITION_REGION_DIVISIONS = int(config.get("position_regions_per_axis", 3))
    if POSITION_REGION_DIVISIONS < 1:
        raise ValueError("position_regions_per_axis must be positive")
    POSITION_CENTER_REGION_WIDTH_MM = float(config.get("position_center_region_width_mm", 150.0))
    if not 0 < POSITION_CENTER_REGION_WIDTH_MM < 2 * POSITION_REGION_HALF_MM / POSITION_REGION_DIVISIONS:
        raise ValueError("position_center_region_width_mm must be positive and smaller than a standard region")
    TRIGGERS = tuple(str(x) for x in config.get("triggers", TRIGGERS))
    COS_N = float(config.get("cos_n", COS_N))
    SIM_TRIGGER_COMBINATIONS = json.dumps(config.get("simulation_trigger_combinations", ["12", "23", "34", "13"]))
    output_dir = Path(config.get("output_dir", DATA_STATION))
    OUT = output_dir if output_dir.is_absolute() else (cli.config.resolve().parent / output_dir).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    data_eff_rows = latest_efficiency_rows(DATA_STATION)
    if data_basename not in data_eff_rows.index:
        raise KeyError(f"No Task-4 robust-efficiency row for {data_basename}")
    eff_cols = [f"P{i}_eff_robust_xyphi" for i in range(1, 5)]
    data_eff = data_eff_rows.loc[data_basename, eff_cols].to_numpy(float)
    fallback_eff = data_eff_rows.loc[data_basename, [f"P{i}_eff_robust" for i in range(1, 5)]].to_numpy(float)
    data_eff = np.where(np.isfinite(data_eff), data_eff, fallback_eff)
    if not np.isfinite(data_eff).all():
        raise ValueError(f"No finite per-plane robust-efficiency vector for {DATA_STATION}/{data_basename}")
    sims, eff_cols = select_simulations(data_basename, data_eff,
                                        config.get("simulation_basenames"),
                                        int(config.get("n_simulations", N_SIMULATIONS)))
    sim_bases = sims["basename"].astype(str).tolist()
    data_frames = {task: load_task(DATA_STATION, task, data_basename) for task in TASK_PRODUCTS}
    data_thresholds, _ = load_file_crosstalk_thresholds(DATA_STATION, [data_basename])[data_basename]
    data_gate_ids = set(data_frames[3].loc[task5_cluster_1_or_2_mask(data_frames[3], data_thresholds), "event_id"].astype(int))
    data_active = active_strip_lookup(data_frames[3], data_thresholds)
    data_single_cluster_ids = cluster_size_1_event_ids(data_frames[3], data_thresholds)

    datasets = [{"station": DATA_STATION, "basename": data_basename, "source": "data",
                 "mean_efficiency": float(np.mean(data_eff)), "eff_distance": 0.0,
                 "frames": data_frames, "gate_ids": data_gate_ids,
                 "cluster_size_1_gate_ids": data_single_cluster_ids, "active_lookup": data_active}]
    threshold_map = load_file_crosstalk_thresholds("MINGO00", sim_bases)
    for _, row in sims.iterrows():
        basename = str(row["basename"])
        frames = {task: load_task("MINGO00", task, basename) for task in TASK_PRODUCTS}
        thresholds, _ = threshold_map[basename]
        gate_ids = set(frames[3].loc[task5_cluster_1_or_2_mask(frames[3], thresholds), "event_id"].astype(int))
        single_cluster_ids = cluster_size_1_event_ids(frames[3], thresholds)
        active_lookup = active_strip_lookup(frames[3], thresholds)
        for task in TASK_PRODUCTS:
            base_ids = set(frames[task]["event_id"].astype(int))
            if not base_ids.issubset(set(frames[3]["event_id"].astype(int))):
                raise ValueError(f"Event IDs differ across task products for {basename}")
        configured_efficiencies = None
        if "efficiencies" in row and pd.notna(row["efficiencies"]):
            try:
                configured_efficiencies = np.asarray(json.loads(str(row["efficiencies"])), dtype=float)
                if configured_efficiencies.shape != (4,):
                    configured_efficiencies = None
            except (TypeError, ValueError, json.JSONDecodeError):
                configured_efficiencies = None
        datasets.append({"station": "MINGO00", "basename": basename, "source": "simulation",
                         "mean_efficiency": float(row["mean_efficiency"]),
                         "eff_distance": float(row["eff_distance"]), "frames": frames, "gate_ids": gate_ids,
                         "cluster_size_1_gate_ids": single_cluster_ids, "active_lookup": active_lookup,
                         "configured_efficiencies": configured_efficiencies})
        print(f"Loaded {basename}, robust-efficiency distance={row['eff_distance']:.4f}")

    # Keep one prior set of task figures under LAST, then write this run at task level.
    essential_path = OUT / "ESSENTIAL"
    if essential_path.is_dir():
        shutil.rmtree(essential_path)
    rotate_task_figures(OUT)

    selection = sims[["basename", *eff_cols, "mean_efficiency", "eff_distance"]].copy()
    selection.insert(0, "data_basename", data_basename)
    selection.insert(0, "data_station", DATA_STATION)
    selection.to_csv(OUT / "selected_efficiency_matched_simulations.csv", index=False, float_format="%.7g")

    all_records = []
    retention_records = []
    zero_diagnostics = []
    essential_records = []
    gate_ids_by_gate: dict[str, dict[str, set[int]]] = {}
    gate_definitions = [("no_extra_gate", "none", [])]
    if config.get("include_cluster_gate", True):
        gate_definitions.append(("task5_cluster_1_or_2", "cluster", []))
    if config.get("include_cluster_size_1_gate", True):
        gate_definitions.append(("cluster_size_1_from_task1", "cluster1", []))
    for definition in config.get("cuts", []):
        sweep_values = definition.get("values", [definition.get("value")])
        for value in sweep_values:
            if value is None:
                raise ValueError(f"Cut requires value or values: {definition}")
            conditions = definition.get("conditions")
            if conditions is None:
                conditions = [{k: definition[k] for k in ("task", "column", "op")}]
            resolved = []
            for condition in conditions:
                condition = dict(condition)
                if condition.get("value") in (None, "$value"):
                    condition["value"] = value
                resolved.append(condition)
            gate_name = str(definition.get("name", definition.get("column", "cut"))) + "_" + str(value)
            gate_definitions.append((gate_name, str(definition.get("base", "none")), resolved))
    for gate_order, (gate, base_gate, cuts) in enumerate(gate_definitions, start=1):
        gate_ids_by_dataset = {}
        for dataset in datasets:
            all_ids = set.intersection(*(set(f["event_id"].astype(int)) for f in dataset["frames"].values()))
            if base_gate == "cluster":
                base_ids = set(dataset["gate_ids"])
            elif base_gate == "cluster1":
                base_ids = set(dataset["cluster_size_1_gate_ids"])
            else:
                base_ids = all_ids
            gate_ids_by_dataset[dataset["basename"]] = base_ids & cut_event_ids(dataset["frames"], cuts)
            retained = gate_ids_by_dataset[dataset["basename"]]
            retention_records.append({"gate": gate, "source": dataset["source"],
                                      "basename": dataset["basename"], "base_gate": base_gate,
                                      "input_events": len(all_ids), "base_events": len(base_ids),
                                      "retained_events": len(retained),
                                      "acceptance": len(retained) / len(all_ids) if all_ids else np.nan,
                                      "acceptance_within_base": len(retained) / len(base_ids) if base_ids else np.nan})
        gate_ids_by_gate[gate] = gate_ids_by_dataset
        gate_records = []
        for dataset in datasets:
            for task, (prefix, _) in TASK_PRODUCTS.items():
                frame = dataset["frames"][task]
                selected = frame.loc[frame["event_id"].isin(gate_ids_by_dataset[dataset["basename"]])]
                event_denominator = len(selected)
                tts = trigger_series(selected, task)
                for trigger in TRIGGERS:
                    subset = selected.loc[tts.eq(trigger)]
                    values_by_quantity = stage_observables(task, subset, trigger, dataset["active_lookup"])
                    for quantity, values in values_by_quantity.items():
                        input_count = len(values)
                        values, exact_zeros, near_zeros, tolerance = retain_finite_values(values)
                        zero_diagnostics.append({"source": dataset["source"], "basename": dataset["basename"],
                                                 "task": task, "gate": gate, "trigger": trigger,
                                                 "scope": "pooled", "component": "all",
                                                 "quantity": quantity, "finite_input_values": input_count,
                                                 "exact_zeros_present": exact_zeros,
                                                 "machine_near_zeros_present": near_zeros,
                                                 "tolerance": tolerance, "retained_values": len(values)})
                        gate_records.append({"task": task, "gate": gate, "source": dataset["source"],
                                             "basename": dataset["basename"], "trigger": trigger,
                                             "quantity": quantity, "values": values,
                                             "event_denominator": event_denominator,
                                             "mean_efficiency": dataset["mean_efficiency"],
                                             "eff_distance": dataset["eff_distance"]})
                    if task in (1, 2, 3, 4, 5):
                        component_values = essential_components(task, subset, trigger, dataset["active_lookup"])
                        for quantity, by_component in component_values.items():
                            for component, values in by_component.items():
                                input_count = len(values)
                                values, exact_zeros, near_zeros, tolerance = retain_finite_values(values)
                                zero_diagnostics.append({"source": dataset["source"], "basename": dataset["basename"],
                                                         "task": task, "gate": gate, "trigger": trigger,
                                                         "scope": "component", "component": component,
                                                         "quantity": quantity, "finite_input_values": input_count,
                                                         "exact_zeros_present": exact_zeros,
                                                         "machine_near_zeros_present": near_zeros,
                                                         "tolerance": tolerance, "retained_values": len(values)})
                                essential_records.append({"task": task, "gate": gate, "source": dataset["source"],
                                                          "basename": dataset["basename"], "trigger": trigger,
                                                          "quantity": quantity, "component": component,
                                                          "values": values, "event_denominator": event_denominator,
                                                          "mean_efficiency": dataset["mean_efficiency"],
                                                          "eff_distance": dataset["eff_distance"]})
        project_tasks = (("TASK_2", 3, ("Tdif calibrated", "Tsum calibrated", "Qdif calibrated", "Qsum calibrated")),
                         ("TASK_3", 4, ("X position", "Y position", "Tsum", "Qsum", "Qdif")),
                         ("TASK_4", 5, ("Theta", "Phi", "XP", "YP", "X", "Y", "Slowness", "Chisq")))
        for project_folder, task, _ in project_tasks:
            quantities = list(dict.fromkeys(item["quantity"] for item in gate_records if item["task"] == task))
            task_dir = OUT / project_folder
            task_dir.mkdir(parents=True, exist_ok=True)
            task_metrics = []
            for quantity in quantities:
                task_metrics.extend(make_plot(task, gate, quantity, gate_records, sims, None))
            if task_metrics:
                metric_task_frame = pd.DataFrame(task_metrics)
                task_metrics_path = task_dir / f"90_shape_metrics__{gate}.csv"
                metric_task_frame.to_csv(task_metrics_path, index=False, float_format="%.7g")
                task_summary = (metric_task_frame.groupby(["task", "gate", "trigger", "quantity"], as_index=False)
                                .agg(simulation_files=("simulation_basename", "nunique"),
                                     median_js=("jensen_shannon_distance", "median"),
                                     min_js=("jensen_shannon_distance", "min"), max_js=("jensen_shannon_distance", "max"),
                                     median_efficiency=("mean_robust_efficiency", "median"),
                                     median_efficiency_distance=("robust_efficiency_distance", "median")))
                task_summary.to_csv(task_dir / f"91_shape_summary__{gate}.csv", index=False, float_format="%.7g")
                all_records.extend(task_metrics)

        # One combined variable figure per trigger and gate, directly in TASK_n.
        calibrated = (3, ("Tdif calibrated", "Tsum calibrated", "Qdif calibrated", "Qsum calibrated"))
        listed = (4, ("X position", "Y position", "Tsum", "Qsum", "Qdif"))
        fitted = (5, ("Theta", "Phi", "XP", "YP", "X", "Y", "Slowness", "Chisq"))
        raw = (1, ("Tdif raw", "Tsum raw", "Qdif raw", "Qsum raw"))
        cleaned = (2, ("Tdif raw", "Tsum raw", "Qdif raw", "Qsum raw"))
        lineage = {
            "TASK_2": (raw, cleaned, calibrated),
            "TASK_3": (raw, cleaned, calibrated, listed),
            "TASK_4": (raw, cleaned, calibrated, listed, fitted),
        }
        rendered_sources = {}
        for folder, stages in lineage.items():
            for stage_order, (source_task, quantities) in enumerate(stages, start=1):
                # Some historical products omit stage columns; skip that lineage layer
                # when none of the selected files carries its representative field.
                representative = {1: "p1_s1_ef_t", 2: "p1_s1_ef_t",
                                  3: "p1_s1_tdif_cal", 4: "p1_tsum",
                                  5: "event_theta"}[source_task]
                if not any(representative in ds["frames"][source_task].columns for ds in datasets):
                    continue
                for trigger_order, trigger in enumerate(TRIGGERS, start=1):
                    target = OUT / folder / (
                        f"{trigger_order:02d}_TT_{trigger}__{gate_order:02d}_GATE_{gate}"
                        f"__{stage_order:02d}_SOURCE_TASK_{source_task}.png")
                    source_key = (trigger, source_task)
                    if source_key in rendered_sources:
                        shutil.copy2(rendered_sources[source_key], target)
                    else:
                        make_essential_grid(source_task, gate, trigger, folder, quantities,
                                            essential_records, sims, target)
                        rendered_sources[source_key] = target
        print(f"Finished {gate}")

    variable_config = config.get("position_variable_comparisons", {})
    angle_gates = tuple(g for g in ("no_extra_gate", "cluster_size_1_from_task1") if g in gate_ids_by_gate)
    rows_per_page = int(variable_config.get("rows_per_page", 4))
    plot_dpi = int(variable_config.get("dpi", 200))
    angle_cut_summary = make_angle_model_position_study(
        datasets, gate_ids_by_gate, OUT, gates=angle_gates,
        rows_per_page=rows_per_page, dpi=plot_dpi,
        limits=dict(variable_config.get("limits", {})),
        custom_variables=list(variable_config.get("custom_variables", [])),
        adaptive_binning=dict(variable_config.get("adaptive_binning", {})))
    print(f"Wrote shared-region angle, slowness, and charge comparisons for {angle_cut_summary['trigger'].nunique()} trigger classes")
    variable_config = config.get("position_variable_comparisons", {})
    variable_keys = list(variable_config.get("variables", []))
    variable_metrics, variable_dir = make_position_variable_study(
        datasets, gate_ids_by_gate, OUT, variable_keys, angle_gates,
        bins=int(variable_config.get("bins", 50)),
        quantile_range=tuple(variable_config.get("quantile_range", [.005, .995])),
        custom_variables=list(variable_config.get("custom_variables", [])),
        rows_per_page=rows_per_page, dpi=plot_dpi,
        limits=dict(variable_config.get("limits", {})),
        required_event_columns=list(variable_config.get("require_finite_event_columns", [])),
        adaptive_binning=dict(variable_config.get("adaptive_binning", {})))
    print(f"Wrote configured position-variable comparisons for {len(variable_keys)} variables "
          f"({len(variable_metrics)} per-simulation region metrics)")
    pdf_options = config.get("pdf_generation", {})
    if pdf_options.get("complex", pdf_options.get("complete", True)):
        angle_position_pdf = make_angle_position_pdf(
            OUT / "TASK_4" / "ANGLE_POSITION", angle_gates, TRIGGERS,
            datasets, gate_ids_by_gate)
        print(f"Wrote complete angle-position PDF: {angle_position_pdf}")
    if pdf_options.get("simple", True):
        simple_triggers = tuple(str(trigger) for trigger in
                                pdf_options.get("simple_triggers", TRIGGERS))
        make_angle_model_position_study(
            datasets, gate_ids_by_gate, OUT, gates=angle_gates,
            rows_per_page=2, dpi=plot_dpi, theta_phi_only=True,
            limits=dict(variable_config.get("limits", {})),
            custom_variables=list(variable_config.get("custom_variables", [])),
            adaptive_binning=dict(variable_config.get("adaptive_binning", {})),
            triggers=simple_triggers)
        simple_angle_position_pdf = make_angle_position_pdf(
            OUT / "TASK_4" / "ANGLE_POSITION", angle_gates, simple_triggers,
            datasets, gate_ids_by_gate, theta_phi_only=True)
        print(f"Wrote reduced theta/phi PDF: {simple_angle_position_pdf}")
    qsum_angle_summary = make_tt12_angle_qsum_scatter_study(datasets, OUT)
    print(f"Wrote TT12 angle/Qsum scatter-and-contour figures for {qsum_angle_summary['region'].nunique()} regions")
    metric_frame = pd.DataFrame(all_records)
    shape_path, correlation_path = write_tdif_lineage_diagnostics(datasets, gate_ids_by_gate, OUT / "TASK_2")
    print(f"Wrote upstream strip lineage summaries: {shape_path.name}, {correlation_path.name}")
    rate_summary = make_event_rate_test(datasets, gate_ids_by_gate, OUT / "TASK_1")
    print(f"Wrote per-second event-rate checks for {rate_summary['trigger'].nunique()} trigger classes")
    scatter_summary = make_raw_tdif_scatter_study(datasets, gate_ids_by_gate, OUT / "TASK_1")
    print(f"Wrote Task-1 Tdif scatters for {scatter_summary['trigger'].nunique()} trigger classes")
    plane2_summary = make_plane2_tdif_qsum_study(datasets, gate_ids_by_gate, OUT)
    print(f"Wrote focused plane-2 Tdif/Qsum plots for {plane2_summary['trigger'].nunique()} trigger classes")
    data_tdif_cut_summary = make_data_plane2_tdif_charge_cut_histograms(
        datasets[0], gate_ids_by_gate["no_extra_gate"][datasets[0]["basename"]], OUT)
    print(f"Wrote data-only calibrated Tdif charge-cut histograms for {data_tdif_cut_summary['trigger'].nunique()} trigger classes")
    offset_timeline = make_task2_tdif_offset_timeline(DATA_STATION, OUT, days=7)
    print(f"Wrote seven-day Task-2 Tdif offset trends for {len(offset_timeline['plane'].unique()) * 4} strips")
    median_offset_check = make_median_tdif_offset_histogram_check(DATA_STATION, OUT, days=7)
    print(f"Compared actual versus median Task-2 Tdif offsets for {median_offset_check['files'].max()} recent files")
    zero_diagnostics.extend(make_tdif_crosstalk_gate_study(datasets, sims, OUT))
    scatter_counts = make_cluster_size_scatter_study(datasets, OUT)
    xpos_tdif_counts = make_cluster_size_2_xpos_tdif_projection(datasets, OUT)
    pd.DataFrame(zero_diagnostics).to_csv(OUT / "zero_value_audit.csv", index=False, float_format="%.7g")
    pd.DataFrame(retention_records).to_csv(OUT / "gate_retention.csv", index=False, float_format="%.7g")
    zero_frame = pd.DataFrame(zero_diagnostics)
    print("Zero audit: "
          f"exact={zero_frame['exact_zeros_present'].sum()}, "
          f"machine-near={zero_frame['machine_near_zeros_present'].sum()} finite values retained; "
          f"details: {OUT / 'zero_value_audit.csv'}")
    print(f"{DATA_STATION}={data_basename}; MINGO00 files={len(sims)}; wrote {OUT}")
    print(f"Wrote calibrated Tdif scatter diagnostics for {scatter_counts['trigger'].nunique()} trigger types")
    print(f"Wrote cluster-size-2 plane-X/Tdif projections for {xpos_tdif_counts['trigger'].nunique()} trigger types")


if __name__ == "__main__":
    main()
