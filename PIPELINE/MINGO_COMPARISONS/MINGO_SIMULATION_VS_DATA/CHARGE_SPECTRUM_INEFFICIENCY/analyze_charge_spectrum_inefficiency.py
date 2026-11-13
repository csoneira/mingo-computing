#!/usr/bin/env python3
"""Compare gamma and cumulative-polynomial charge-spectrum extrapolations."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml
from scipy.optimize import minimize
from scipy.special import gammaincc
from scipy.stats import gamma

REPO_ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "CONTEXTUAL" / "CONFIG" / "config_paths.yaml").is_file()
        and (parent / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_SCRIPTS").is_dir()
    ),
    None,
)
if REPO_ROOT is None:
    raise RuntimeError(f"Could not find repository root from {__file__}")
sys.path.insert(0, str(REPO_ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import load_repo_paths
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_calibration import (
    TotChargeCalibration,
    default_tot_charge_calibration_path,
)

STUDY_ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = STUDY_ROOT / "config.yaml"
TRIGGER_PAIRS = ({1, 2}, {1, 3}, {2, 3}, {3, 4})
CLUSTER_SIZES = (1, 2)


@dataclass
class FileSample:
    station: int
    basename: str
    frame: pd.DataFrame
    charge_fc: dict[tuple[int, int], np.ndarray]
    threshold_fc: dict[tuple[int, int], float]
    plane_z_mm: np.ndarray | None
    intrinsic_efficiency: np.ndarray | None
    sidecar: pd.DataFrame | None
    active_bounds: dict[str, float] | None
    generation_z_mm: float | None
    high_voltage: tuple[float, ...] | None


def _read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        value = yaml.safe_load(handle) or {}
    if not isinstance(value, dict):
        raise ValueError(f"Expected YAML mapping in {path}")
    return value


def _latest_cleaned_files(station_root: Path, count: int) -> list[Path]:
    directory = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_2" / "INPUT_FILES" / "COMPLETED_DIRECTORY"
    files = sorted(directory.glob("cleaned_*.parquet"), key=lambda path: path.name)
    return files[-count:]


def _latest_row(path: Path, basename: str, columns: set[str]) -> pd.Series:
    if not path.is_file():
        raise FileNotFoundError(path)
    frame = pd.read_csv(path, usecols=lambda column: column in columns, low_memory=False)
    if "filename_base" not in frame:
        raise ValueError(f"Missing filename_base in {path}")
    rows = frame.loc[frame["filename_base"].astype(str).eq(basename)]
    if rows.empty:
        raise KeyError(f"No metadata row for {basename} in {path}")
    if "execution_timestamp" in rows:
        rows = rows.sort_values("execution_timestamp", kind="stable")
    return rows.iloc[-1]


def _numeric(value) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return float("nan")
    return value if np.isfinite(value) else float("nan")


def _parse_tt(value) -> set[int]:
    if pd.isna(value):
        return set()
    try:
        code = str(int(float(value)))
        if not code or any(char not in "1234" for char in code):
            return set()
        return {int(char) for char in code}
    except (TypeError, ValueError, OverflowError):
        return set()


def _is_coincidence_tt(value) -> bool:
    planes = _parse_tt(value)
    return len(planes) >= 2 and any(pair <= planes for pair in TRIGGER_PAIRS)


def _station_metadata_paths(station_root: Path):
    task2 = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_2" / "METADATA"
    task3 = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1" / "TASK_3" / "METADATA"
    return (
        task2 / "task_2_metadata_calibration.csv",
        task2 / "task_2_metadata_specific.csv",
        task3 / "task_3_metadata_specific.csv",
    )


def _load_file_sample(station: int, path: Path, calibration: TotChargeCalibration) -> FileSample:
    paths = load_repo_paths()
    station_root = paths.stations_root / f"MINGO{station:02d}"
    basename = path.stem.removeprefix("cleaned_")
    calibration_path, task2_specific_path, task3_specific_path = _station_metadata_paths(station_root)
    requested = {"filename_base", "execution_timestamp"}
    for plane in range(1, 5):
        for strip in range(1, 5):
            for side in ("front", "back"):
                requested.add(f"P{plane}_s{strip}_Q_offset_applied_{side}")
                requested.add(f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}")
                requested.add(f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}")
    calibration_row = _latest_row(calibration_path, basename, requested)

    columns = ["event_id", "tt_task0_acq"]
    for plane in range(1, 5):
        for strip in range(1, 5):
            columns.extend((f"p{plane}_s{strip}_ef_q", f"p{plane}_s{strip}_eb_q"))
    schema = set(pq.ParquetFile(path).schema.names)
    missing = [column for column in columns if column not in schema]
    if missing:
        raise ValueError(f"{path.name} lacks columns: {', '.join(missing)}")
    frame = pd.read_parquet(path, columns=columns)
    frame = frame.loc[frame["tt_task0_acq"].map(_is_coincidence_tt)].copy()

    sidecar = None
    plane_z = None
    intrinsic = None
    active_bounds = None
    generation_z = None
    high_voltage = None
    if station == 0:
        sidecar_path = (
            paths.digital_twin_root / "SIMULATION_OUTPUTS" / "SIMULATED_DATA"
            / "FILES_SIDECARS" / f"sidecar_{basename}.parquet"
        )
        if not sidecar_path.is_file():
            raise FileNotFoundError(f"Missing simulation sidecar: {sidecar_path}")
        sidecar = pd.read_parquet(
            sidecar_path,
            columns=["event_id", "X_gen", "Y_gen", "Theta_gen", "Phi_gen"],
        )
        if sidecar["event_id"].duplicated().any():
            raise ValueError(f"Duplicate sidecar event IDs: {sidecar_path}")
        before = len(frame)
        frame = frame.merge(sidecar, on="event_id", how="inner", validate="one_to_one")
        if len(frame) != before:
            raise ValueError(
                f"Only {len(frame):,}/{before:,} coincidence records match the simulation sidecar for {basename}"
            )

    charge_fc = {}
    threshold_fc = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            side_values = []
            side_thresholds = []
            for side, suffix in (("front", "ef"), ("back", "eb")):
                values = pd.to_numeric(
                    frame[f"p{plane}_s{strip}_{suffix}_q"], errors="coerce"
                ).fillna(0).to_numpy(float)
                offset = _numeric(calibration_row.get(f"P{plane}_s{strip}_Q_offset_applied_{side}"))
                if not np.isfinite(offset):
                    raise ValueError(f"Missing applied offset P{plane}s{strip} {side} in {basename}")
                side_values.append(values)
                side_width = _numeric(
                    calibration_row.get(
                        f"P{plane}_s{strip}_Q_width_crosstalk_sigmoid_3strip_10_90_{side}"
                    )
                )
                if not np.isfinite(side_width) or side_width <= 0:
                    side_width = _numeric(
                        calibration_row.get(f"P{plane}_s{strip}_Q_crosstalk_width_10_90_{side}")
                    )
                if np.isfinite(side_width) and side_width > 0:
                    side_thresholds.append(side_width)
            key = (plane, strip)
            raw_average = (side_values[0] + side_values[1]) / 2.0
            corrected_average = raw_average.copy()
            corrected_average[raw_average != 0] -= np.mean(
                [
                    _numeric(calibration_row[f"P{plane}_s{strip}_Q_offset_applied_front"]),
                    _numeric(calibration_row[f"P{plane}_s{strip}_Q_offset_applied_back"]),
                ]
            )
            charge_fc[key] = calibration.width_ns_to_charge_fc(corrected_average)
            threshold_ns = float(np.mean(side_thresholds) / 2.0) if side_thresholds else float("nan")
            threshold_fc[key] = (
                float(calibration.width_ns_to_charge_fc(threshold_ns))
                if np.isfinite(threshold_ns) else float("nan")
            )

    if station == 0:
        task3_columns = {"filename_base", "execution_timestamp", *(f"P{p}_z" for p in range(1, 5))}
        task3_row = _latest_row(task3_specific_path, basename, task3_columns)
        plane_z = np.asarray([_numeric(task3_row[f"P{plane}_z"]) for plane in range(1, 5)])
        if not np.all(np.isfinite(plane_z)):
            raise ValueError(f"Invalid per-file Task-3 plane Z metadata for {basename}")
        step1_cfg = _read_yaml(paths.digital_twin_root / "MASTER_STEPS" / "STEP_1" / "config_step_1_physics.yaml")
        step2_cfg = _read_yaml(paths.digital_twin_root / "MASTER_STEPS" / "STEP_2" / "config_step_2_physics.yaml")
        generation_z = float(step1_cfg["z_plane_mm"])
        active_bounds = step2_cfg["active_area_bounds_mm"]

        params_path = paths.digital_twin_root / "SIMULATION_OUTPUTS" / "SIMULATED_DATA" / "step_final_simulation_params.csv"
        params = pd.read_csv(params_path, low_memory=False)
        matching = params.loc[params["file_name"].astype(str).eq(f"{basename}.dat")]
        if matching.empty:
            raise KeyError(f"No simulation parameter row for {basename} in {params_path}")
        param_row = matching.iloc[-1]
        intrinsic = np.asarray(json.loads(str(param_row["efficiencies"])), dtype=float)
        if intrinsic.shape != (4,):
            raise ValueError(f"Expected four intrinsic plane efficiencies for {basename}")
        # Simulation output records for MINGO00 include actual CAEN-equivalent
        # voltages in Task-0 specific metadata where available.
        try:
            specific = pd.read_csv(task2_specific_path, low_memory=False)
            row = specific.loc[specific["filename_base"].astype(str).eq(basename)].iloc[-1]
            high_voltage = tuple(_numeric(row.get(f"P{plane}_HV_kV")) for plane in range(1, 5))
        except (FileNotFoundError, KeyError, IndexError, pd.errors.ParserError):
            high_voltage = None

    return FileSample(
        station=station,
        basename=basename,
        frame=frame,
        charge_fc=charge_fc,
        threshold_fc=threshold_fc,
        plane_z_mm=plane_z,
        intrinsic_efficiency=intrinsic,
        sidecar=sidecar,
        active_bounds=active_bounds,
        generation_z_mm=generation_z,
        high_voltage=high_voltage,
    )


def _collect_plane_cluster_samples(samples: list[FileSample]):
    collected = {
        (plane, size): {"charge": [], "threshold": []}
        for plane in range(1, 5) for size in CLUSTER_SIZES
    }
    trigger_counts = {plane: {"all_four": 0, "other_three": 0} for plane in range(1, 5)}
    direct_sim = {plane: {"eligible": 0, "detected": 0, "intrinsic_expected": []} for plane in range(1, 5)}
    for sample in samples:
        frame = sample.frame
        q = np.column_stack([
            sample.charge_fc[(plane, strip)]
            for plane in range(1, 5) for strip in range(1, 5)
        ]).reshape(len(frame), 4, 4)
        thresholds = np.asarray([
            sample.threshold_fc[(plane, strip)]
            for plane in range(1, 5) for strip in range(1, 5)
        ]).reshape(4, 4)
        above = np.isfinite(q) & np.isfinite(thresholds[None, :, :]) & (q > thresholds[None, :, :])
        cluster_size = above.sum(axis=2)
        plane_hit = cluster_size > 0
        total_by_plane = np.sum(np.where(above, q, 0.0), axis=2)
        threshold_by_plane = np.sum(np.where(above, thresholds[None, :, :], 0.0), axis=2)

        tt_planes = frame["tt_task0_acq"].map(_parse_tt).to_numpy()
        for plane in range(1, 5):
            others = {p for p in range(1, 5) if p != plane}
            for tt in tt_planes:
                if others.issubset(tt):
                    if plane in tt:
                        trigger_counts[plane]["all_four"] += 1
                    else:
                        trigger_counts[plane]["other_three"] += 1
            for size in CLUSTER_SIZES:
                mask = cluster_size[:, plane - 1] == size
                if np.any(mask):
                    collected[(plane, size)]["charge"].append(total_by_plane[mask, plane - 1])
                    collected[(plane, size)]["threshold"].append(threshold_by_plane[mask, plane - 1])

        if sample.station == 0:
            truth = sample.frame
            theta = pd.to_numeric(truth["Theta_gen"], errors="coerce").to_numpy(float)
            phi = pd.to_numeric(truth["Phi_gen"], errors="coerce").to_numpy(float)
            x0 = pd.to_numeric(truth["X_gen"], errors="coerce").to_numpy(float)
            y0 = pd.to_numeric(truth["Y_gen"], errors="coerce").to_numpy(float)
            tan_theta = np.tan(theta)
            cos_phi = np.cos(phi)
            sin_phi = np.sin(phi)
            for plane in range(1, 5):
                z = float(sample.plane_z_mm[plane - 1])
                dz = z + float(sample.generation_z_mm)
                x_plane = x0 + dz * tan_theta * cos_phi
                y_plane = y0 + dz * tan_theta * sin_phi
                bounds = sample.active_bounds
                crosses = (
                    np.isfinite(x_plane) & np.isfinite(y_plane)
                    & (x_plane >= float(bounds["x_min"])) & (x_plane <= float(bounds["x_max"]))
                    & (y_plane >= float(bounds["y_min"])) & (y_plane <= float(bounds["y_max"]))
                )
                others_hit = np.all(np.delete(plane_hit, plane - 1, axis=1), axis=1)
                eligible = crosses & others_hit
                direct_sim[plane]["eligible"] += int(np.count_nonzero(eligible))
                direct_sim[plane]["detected"] += int(np.count_nonzero(eligible & plane_hit[:, plane - 1]))
                eps0 = float(sample.intrinsic_efficiency[plane - 1])
                cosine = np.clip(np.abs(np.cos(theta[eligible])), 1e-3, 1.0)
                if len(cosine):
                    eff_angle = 1.0 - np.power(1.0 - eps0, 1.0 / cosine)
                    direct_sim[plane]["intrinsic_expected"].extend(eff_angle.tolist())
    for entry in collected.values():
        for key in entry:
            entry[key] = np.concatenate(entry[key]) if entry[key] else np.array([], dtype=float)
    return collected, trigger_counts, direct_sim


def _mode_from_log_density(values: np.ndarray, bins: int) -> float:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values) & (values > 0)]
    if len(values) < 80:
        raise ValueError(f"Need at least 80 positive charge samples; got {len(values)}")
    low = max(float(np.quantile(values, 0.001)), np.finfo(float).tiny)
    high = float(np.quantile(values, 0.9995))
    if high <= low:
        raise ValueError("Charge sample has no useful range for mode determination")
    edges = np.geomspace(low, high, bins + 1)
    counts, _ = np.histogram(values, bins=edges)
    density = counts / np.diff(edges)
    peak_index = int(np.argmax(density))
    return float(np.sqrt(edges[peak_index] * edges[peak_index + 1]))


def _fit_cumulative_cubic(
    values: np.ndarray,
    *,
    bins: int,
    mode_factors: tuple[float, float],
) -> dict[str, object]:
    """Fit a cubic to the reverse cumulative spectrum around its charge peak.

    The cumulative is normalized to the observed sample size. Its extrapolated
    value at Q=0 is the multiplicative estimate of the total-to-observed event
    ratio described by Fonte et al. (2023). Charge is scaled by the mode before
    fitting to keep the cubic numerically well conditioned.
    """
    sample = np.asarray(values, dtype=float)
    sample = sample[np.isfinite(sample) & (sample > 0)]
    if sample.size < 80:
        raise ValueError(f"Need at least 80 positive charges for cumulative fit; got {sample.size}")
    low_factor, high_factor = (float(mode_factors[0]), float(mode_factors[1]))
    if not (0 < low_factor < 1 < high_factor):
        raise ValueError(f"Cumulative fit window must straddle mode 1: {mode_factors}")

    # A linear-bin differential spectrum defines the peak used to place the
    # local cumulative fit, as in the published method. Preserve overflow in
    # the final bin so the reverse cumulative retains the full observed N.
    upper = float(np.quantile(sample, 0.9995))
    if not np.isfinite(upper) or upper <= 0:
        raise ValueError("Could not determine a finite cumulative-spectrum range")
    edges = np.linspace(0.0, upper, int(bins) + 1)
    counts, _ = np.histogram(sample, bins=edges)
    counts[-1] += int(np.count_nonzero(sample > upper))
    centers = 0.5 * (edges[:-1] + edges[1:])
    density = counts / np.diff(edges)
    mode_index = int(np.argmax(density))
    mode = float(centers[mode_index])
    if mode <= 0 or counts[mode_index] == 0:
        raise ValueError("Cumulative spectrum has no positive differential peak")
    cumulative = np.cumsum(counts[::-1])[::-1] / float(sample.size)

    fit_mask = (
        (centers >= mode * low_factor)
        & (centers <= mode * high_factor)
        & (counts > 0)
    )
    if np.count_nonzero(fit_mask) < 6:
        raise ValueError(
            f"Cumulative fit window {mode_factors} contains fewer than six populated bins"
        )
    scaled_x = (centers[fit_mask] - mode) / mode
    coeffs = np.polynomial.polynomial.polyfit(scaled_x, cumulative[fit_mask], deg=3)
    factor = float(np.polynomial.polynomial.polyval(-1.0, coeffs))
    if not np.isfinite(factor):
        raise ValueError("Cumulative cubic extrapolation produced a non-finite factor")
    inefficiency = 1.0 - 1.0 / factor if factor >= 1.0 else float("nan")
    return {
        "mode_fc": mode,
        "fit_low_fc": mode * low_factor,
        "fit_high_fc": mode * high_factor,
        "fit_bins": int(np.count_nonzero(fit_mask)),
        "factor": factor,
        "inefficiency": inefficiency,
        "centers_fc": centers,
        "cumulative_fraction": cumulative,
        "coefficients": coeffs,
    }


def _cumulative_window_fits(values, *, bins, windows, nominal_index, bootstrap_samples, seed):
    fits = []
    for window in windows:
        try:
            fits.append(_fit_cumulative_cubic(values, bins=bins, mode_factors=tuple(window)))
        except ValueError as exc:
            fits.append({"error": str(exc), "mode_factors": tuple(window)})
    if not 0 <= nominal_index < len(fits) or "factor" not in fits[nominal_index]:
        reasons = [fit.get("error", "") for fit in fits]
        raise ValueError(f"Nominal cumulative cubic fit unavailable: {reasons}")

    nominal = fits[nominal_index]
    rng = np.random.default_rng(seed)
    bootstrap = []
    sample = np.asarray(values, dtype=float)
    sample = sample[np.isfinite(sample) & (sample > 0)]
    for _ in range(bootstrap_samples):
        draw = rng.choice(sample, size=len(sample), replace=True)
        try:
            result = _fit_cumulative_cubic(
                draw, bins=bins, mode_factors=tuple(windows[nominal_index])
            )
            if np.isfinite(result["inefficiency"]):
                bootstrap.append(float(result["inefficiency"]))
        except ValueError:
            continue
    ci = (
        tuple(float(x) for x in np.quantile(bootstrap, [0.025, 0.975]))
        if len(bootstrap) >= max(20, bootstrap_samples // 2)
        else (float("nan"), float("nan"))
    )
    finite_ineff = [float(fit["inefficiency"]) for fit in fits
                    if "inefficiency" in fit and np.isfinite(fit["inefficiency"])]
    finite_factors = [float(fit["factor"]) for fit in fits
                      if "factor" in fit and np.isfinite(fit["factor"])]
    nominal["bootstrap_ci95"] = ci
    nominal["nominal_window_index"] = nominal_index
    nominal["sample_size"] = int(len(sample))
    nominal["window_fit_valid_count"] = len(finite_ineff)
    nominal["window_fit_count"] = len(windows)
    nominal["window_factor_range"] = (
        (min(finite_factors), max(finite_factors))
        if finite_factors else (float("nan"), float("nan"))
    )
    nominal["window_sensitivity"] = (
        (min(finite_ineff), max(finite_ineff))
        if finite_ineff else (float("nan"), float("nan"))
    )
    nominal["window_fits"] = fits
    nominal["bootstrap_successes"] = len(bootstrap)
    return nominal


def _fit_truncated_gamma(right_values: np.ndarray, cutoff: float) -> tuple[float, float]:
    """MLE gamma(a, scale), loc=0, conditioned on Q >= cutoff; require a > 1."""
    values = np.asarray(right_values, dtype=float)
    values = values[np.isfinite(values) & (values >= cutoff) & (values > 0)]
    if len(values) < 50:
        raise ValueError(f"Need at least 50 right-of-peak values; got {len(values)}")

    def objective(params):
        shape = 1.0 + np.exp(params[0])
        scale = np.exp(params[1])
        log_pdf = gamma.logpdf(values, a=shape, scale=scale)
        log_sf = gamma.logsf(cutoff, a=shape, scale=scale)
        if not np.all(np.isfinite(log_pdf)) or not np.isfinite(log_sf):
            return 1e100
        return float(-np.sum(log_pdf) + len(values) * log_sf)

    median = float(np.median(values))
    starts = ((np.log(1.0), np.log(max(median / 2.0, 1e-6))),
              (np.log(3.0), np.log(max(median / 4.0, 1e-6))),
              (np.log(8.0), np.log(max(median / 9.0, 1e-6))))
    fits = [
        minimize(
            objective,
            x0=np.asarray(start),
            method="L-BFGS-B",
            bounds=((-8.0, 9.0), (-18.0, 18.0)),
        )
        for start in starts
    ]
    best = min(fits, key=lambda result: result.fun)
    if not best.success and not np.isfinite(best.fun):
        raise RuntimeError(f"Truncated gamma fit failed: {best.message}")
    return float(1.0 + np.exp(best.x[0])), float(np.exp(best.x[1]))


def _wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total <= 0:
        return float("nan"), float("nan")
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    half = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def _fit_all(
    collected,
    *,
    bins: int,
    cumulative_bins: int,
    cumulative_windows: list[tuple[float, float]],
    cumulative_nominal_window_index: int,
    bootstrap_samples: int,
    seed: int,
):
    rows = []
    curves = {}
    cumulative_curves = {}
    rng = np.random.default_rng(seed)
    for (plane, cluster_size), item in collected.items():
        values = np.asarray(item["charge"], dtype=float)
        thresholds = np.asarray(item["threshold"], dtype=float)
        good = np.isfinite(values) & (values > 0) & np.isfinite(thresholds) & (thresholds >= 0)
        values, thresholds = values[good], thresholds[good]
        cutoff = _mode_from_log_density(values, bins)
        right = values[values >= cutoff]
        shape, scale = _fit_truncated_gamma(right, cutoff)
        cumulative_fit = _cumulative_window_fits(
            values,
            bins=cumulative_bins,
            windows=cumulative_windows,
            nominal_index=cumulative_nominal_window_index,
            bootstrap_samples=bootstrap_samples,
            seed=seed + plane * 100 + cluster_size,
        )
        # Event/topology-weighted probability of falling below the required
        # sum of x90 thresholds for this observed one/two-strip topology.
        x90_ineff = float(np.mean(gamma.cdf(thresholds, a=shape, scale=scale)))
        left_of_mode = float(gamma.cdf(cutoff, a=shape, scale=scale))
        bootstrap = []
        for _ in range(bootstrap_samples):
            draw = rng.choice(right, size=len(right), replace=True)
            try:
                bshape, bscale = _fit_truncated_gamma(draw, cutoff)
                bootstrap.append(float(np.mean(gamma.cdf(thresholds, a=bshape, scale=bscale))))
            except (ValueError, RuntimeError, FloatingPointError):
                continue
        low, high = (
            tuple(np.quantile(bootstrap, [0.025, 0.975]))
            if len(bootstrap) >= max(20, bootstrap_samples // 2)
            else (float("nan"), float("nan"))
        )
        grid = np.geomspace(max(np.min(values) * 0.8, 1e-4), np.quantile(values, 0.999), 500)
        curves[(plane, cluster_size)] = {
            "values": values,
            "cutoff": cutoff,
            "shape": shape,
            "scale": scale,
            "grid": grid,
            "pdf": gamma.pdf(grid, a=shape, scale=scale),
            "x90_threshold_median": float(np.median(thresholds)),
            "x90_threshold_median_fc": float(np.median(thresholds)),
            "predicted_right_fraction": float(gamma.sf(cutoff, a=shape, scale=scale)),
            "inefficiency": x90_ineff,
        }
        cumulative_curves[(plane, cluster_size)] = cumulative_fit
        rows.append({
            "plane": plane,
            "cluster_size": cluster_size,
            "n_events": len(values),
            "empirical_peak_fc": cutoff,
            "fit_n_right_of_peak": len(right),
            "gamma_shape": shape,
            "gamma_scale_fc": scale,
            "fitted_gamma_mode_fc": (shape - 1.0) * scale,
            "x90_threshold_median_fc": float(np.median(thresholds)),
            "gamma_inefficiency_below_x90": x90_ineff,
            "gamma_inefficiency_ci95_low": float(low),
            "gamma_inefficiency_ci95_high": float(high),
            "gamma_area_below_peak": left_of_mode,
            "bootstrap_successes": len(bootstrap),
            "cumulative_cubic_mode_fc": float(cumulative_fit["mode_fc"]),
            "cumulative_cubic_fit_low_fc": float(cumulative_fit["fit_low_fc"]),
            "cumulative_cubic_fit_high_fc": float(cumulative_fit["fit_high_fc"]),
            "cumulative_cubic_fit_bins": int(cumulative_fit["fit_bins"]),
            "cumulative_cubic_total_factor": float(cumulative_fit["factor"]),
            "cumulative_cubic_inefficiency": float(cumulative_fit["inefficiency"]),
            "cumulative_cubic_inefficiency_ci95_low": float(cumulative_fit["bootstrap_ci95"][0]),
            "cumulative_cubic_inefficiency_ci95_high": float(cumulative_fit["bootstrap_ci95"][1]),
            "cumulative_cubic_window_sensitivity_low": float(cumulative_fit["window_sensitivity"][0]),
            "cumulative_cubic_window_sensitivity_high": float(cumulative_fit["window_sensitivity"][1]),
            "cumulative_cubic_window_factor_low": float(cumulative_fit["window_factor_range"][0]),
            "cumulative_cubic_window_factor_high": float(cumulative_fit["window_factor_range"][1]),
            "cumulative_cubic_valid_windows": int(cumulative_fit["window_fit_valid_count"]),
            "cumulative_cubic_total_windows": int(cumulative_fit["window_fit_count"]),
            "cumulative_cubic_bootstrap_successes": int(cumulative_fit["bootstrap_successes"]),
        })
    return pd.DataFrame(rows), curves, cumulative_curves


def _charge_spectrum_figure(results: pd.DataFrame, curves, station: int, basenames: list[str]):
    fig, axes = plt.subplots(4, 2, figsize=(13, 15), sharex=False, sharey=False)
    for plane in range(1, 5):
        for col, size in enumerate(CLUSTER_SIZES):
            axis = axes[plane - 1, col]
            curve = curves[(plane, size)]
            values, cutoff, grid = curve["values"], curve["cutoff"], curve["grid"]
            edges = np.geomspace(max(np.min(values) * 0.8, 1e-4), np.quantile(values, 0.999), 100)
            counts, _ = np.histogram(values, bins=edges)
            density = counts / (len(values) * np.diff(edges))
            axis.stairs(density, edges, color="#225ea8", linewidth=1.2, label="Observed charge PDF")
            # The fitted curve is normalized to the observed fraction at/right
            # of the empirical peak; the dashed line is the extrapolation.
            model = gamma.pdf(grid, a=curve["shape"], scale=curve["scale"])
            observed_right_fraction = np.mean(values >= cutoff)
            scale_to_observed = observed_right_fraction / max(
                curve["predicted_right_fraction"], np.finfo(float).tiny
            )
            left = grid < cutoff
            right = ~left
            axis.plot(grid[right], (model * scale_to_observed)[right], color="#d7301f", lw=1.6,
                      label="Gamma fit (Q ≥ peak)")
            axis.plot(grid[left], (model * scale_to_observed)[left], color="#d7301f", lw=1.6,
                      linestyle="--", label="Predicted left side")
            axis.axvline(cutoff, color="#555555", ls="--", lw=1.0, label="Empirical peak / fit start")
            axis.axvline(curve["x90_threshold_median_fc"], color="#7a0177", ls=":", lw=1.2,
                          label="Median summed x90 threshold")
            axis.set_xscale("log")
            axis.set_yscale("log")
            axis.set_ylim(bottom=max(np.nanmax(density) * 1e-5, 1e-8))
            axis.set_title(
                f"P{plane} · cluster {size} · N={len(values):,}\n"
                f"gamma ineff@x90={100*curve['inefficiency']:.2f}% · left of peak={100*float(results.loc[(results.plane==plane)&(results.cluster_size==size),'gamma_area_below_peak'].iloc[0]):.1f}%",
                fontsize=9,
            )
            axis.grid(alpha=0.18, which="both")
            if plane == 4:
                axis.set_xlabel("Total calibrated plane charge [fC] (log bins)")
            if col == 0:
                axis.set_ylabel("Probability density [1/fC]")
            if plane == 1 and col == 0:
                axis.legend(fontsize=7)
    fig.suptitle(
        f"MINGO{station:02d} · charge-spectrum inefficiency study\n"
        f"Task-1-cleaned coincidence inputs: {', '.join(basenames)} · gamma fit uses only Q ≥ empirical mode",
        fontsize=13,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return fig


def _cumulative_cubic_figure(results, cumulative_curves, station, basenames):
    """Show the published-style reverse cumulative fits and zero-charge tails."""
    fig, axes = plt.subplots(4, 2, figsize=(14, 15), sharex=False, sharey=False)
    for plane in range(1, 5):
        for column, size in enumerate(CLUSTER_SIZES):
            axis = axes[plane - 1, column]
            fit = cumulative_curves[(plane, size)]
            centers = np.asarray(fit["centers_fc"], dtype=float)
            cumulative = np.asarray(fit["cumulative_fraction"], dtype=float)
            mode = float(fit["mode_fc"])
            windows = fit["window_fits"]
            for index, window_fit in enumerate(windows):
                if "coefficients" not in window_fit:
                    continue
                low, high = float(window_fit["fit_low_fc"]), float(window_fit["fit_high_fc"])
                xfit = np.linspace(0.0, high, 220)
                yfit = np.polynomial.polynomial.polyval(
                    (xfit - mode) / mode,
                    np.asarray(window_fit["coefficients"], dtype=float),
                )
                nominal = index == fit["nominal_window_index"]
                color = "#d7301f" if nominal else "#756bb1"
                axis.plot(
                    xfit[xfit <= low], yfit[xfit <= low],
                    color=color, linestyle="--", linewidth=1.4 if nominal else 0.9,
                    alpha=1.0 if nominal else 0.45,
                    label="Nominal extrapolation to Q=0" if nominal else None,
                )
                axis.plot(
                    xfit[xfit >= low], yfit[xfit >= low],
                    color=color, linestyle="-", linewidth=1.6 if nominal else 0.9,
                    alpha=1.0 if nominal else 0.45,
                    label="Nominal cubic fit" if nominal else None,
                )
            axis.scatter(centers, cumulative, s=10, color="#225ea8", alpha=0.72,
                         label="Observed reverse cumulative / N")
            axis.axvline(mode, color="#555555", ls=":", lw=1.0, label="Differential-spectrum peak")
            axis.axvspan(float(fit["fit_low_fc"]), float(fit["fit_high_fc"]),
                         color="#d7301f", alpha=0.08, label="Nominal fit window")
            factor = float(fit["factor"])
            ineff = float(fit["inefficiency"])
            interval = fit["window_sensitivity"]
            factor_range = fit["window_factor_range"]
            sensitivity_pct = (
                f"{100*float(interval[0]):.1f}–{100*float(interval[1]):.1f}%"
                if np.all(np.isfinite(interval)) else "unavailable"
            )
            factor_range_text = (
                f"{float(factor_range[0]):.3f}–{float(factor_range[1]):.3f}"
                if np.all(np.isfinite(factor_range)) else "unavailable"
            )
            ineff_text = f"{100*ineff:.1f}%" if np.isfinite(ineff) else "invalid (A<1)"
            axis.set_title(
                f"P{plane} · cluster {size} · N={int(fit['sample_size']):,}\n"
                f"A=C(0)/N={factor:.3f} → ineff={ineff_text} · windows A={factor_range_text}"
                f" · valid {fit['window_fit_valid_count']}/{fit['window_fit_count']}",
                fontsize=9,
            )
            axis.set_xlim(left=0)
            axis.set_ylim(bottom=0)
            axis.set_xlabel("Total calibrated plane charge [fC]")
            axis.set_ylabel(r"Reverse cumulative $C(Q)/N_{obs}$")
            axis.grid(alpha=0.2)
            if plane == 1 and column == 0:
                axis.legend(fontsize=7)
    fig.suptitle(
        f"MINGO{station:02d} · exploratory cumulative-cubic extrapolation\n"
        f"x90-selected cluster samples: {', '.join(basenames)} · not a detector-efficiency estimate",
        fontsize=13,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return fig


def _add_efficiency_comparisons(station: int, charge_rows, trigger_counts, direct_sim, samples):
    output = charge_rows.copy()
    output["tt_based_miss_fraction"] = np.nan
    output["tt_based_miss_ci95_low"] = np.nan
    output["tt_based_miss_ci95_high"] = np.nan
    output["sim_intrinsic_miss_angle_adjusted"] = np.nan
    output["sim_direct_x90_miss_truth_conditioned"] = np.nan
    output["sim_direct_x90_efficiency_denominator"] = np.nan
    for plane in range(1, 5):
        counts = trigger_counts[plane]
        denom = counts["all_four"] + counts["other_three"]
        miss = counts["other_three"]
        ci = _wilson_interval(miss, denom)
        selection = output["plane"].eq(plane)
        output.loc[selection, "tt_based_miss_fraction"] = miss / denom if denom else np.nan
        output.loc[selection, "tt_based_miss_ci95_low"] = ci[0]
        output.loc[selection, "tt_based_miss_ci95_high"] = ci[1]
        if station == 0 and direct_sim[plane]["eligible"]:
            direct_miss = 1.0 - direct_sim[plane]["detected"] / direct_sim[plane]["eligible"]
            intrinsic_eff = float(np.mean(direct_sim[plane]["intrinsic_expected"]))
            output.loc[selection, "sim_intrinsic_miss_angle_adjusted"] = 1.0 - intrinsic_eff
            output.loc[selection, "sim_direct_x90_miss_truth_conditioned"] = direct_miss
            output.loc[selection, "sim_direct_x90_efficiency_denominator"] = direct_sim[plane]["eligible"]
    return output


def _comparison_figure(summaries: dict[int, pd.DataFrame]):
    fig, axes = plt.subplots(1, 2, figsize=(15, 6), sharey=True)
    colors = {0: "#2b8cbe", 1: "#e34a33"}
    for axis, size in zip(axes, CLUSTER_SIZES):
        for station, summary in sorted(summaries.items()):
            subset = summary.loc[summary["cluster_size"].eq(size)].sort_values("plane")
            plane_values = subset["plane"].to_numpy(dtype=float)
            gamma_x = plane_values + (-0.18 if station == 0 else 0.18)
            y = 100 * subset["gamma_inefficiency_below_x90"].to_numpy(float)
            yerr = np.vstack((
                100 * (subset["gamma_inefficiency_below_x90"] - subset["gamma_inefficiency_ci95_low"]),
                100 * (subset["gamma_inefficiency_ci95_high"] - subset["gamma_inefficiency_below_x90"]),
            ))
            axis.errorbar(gamma_x, y, yerr=yerr, fmt="o", color=colors[station], capsize=3,
                          label=f"MINGO{station:02d} gamma estimate" if size == 1 else None)
            cumulative = 100 * subset["cumulative_cubic_inefficiency"].to_numpy(float)
            cumulative_low = 100 * subset["cumulative_cubic_inefficiency_ci95_low"].to_numpy(float)
            cumulative_high = 100 * subset["cumulative_cubic_inefficiency_ci95_high"].to_numpy(float)
            cumulative_yerr = np.vstack((cumulative - cumulative_low, cumulative_high - cumulative))
            cumulative_x = plane_values + (-0.06 if station == 0 else 0.06)
            axis.errorbar(
                cumulative_x, cumulative, yerr=cumulative_yerr, fmt="*", markersize=9,
                color=colors[station], capsize=3,
                label=f"MINGO{station:02d} cubic candidate" if size == 1 else None,
            )
            axis.plot(
                plane_values, 100 * subset["tt_based_miss_fraction"], marker="s",
                linestyle="--", color=colors[station], alpha=0.75,
                label=f"MINGO{station:02d} TT miss" if size == 1 else None,
            )
            if station == 0 and subset["sim_direct_x90_miss_truth_conditioned"].notna().any():
                axis.plot(plane_values - 0.30, 100 * subset["sim_direct_x90_miss_truth_conditioned"], marker="^",
                          linestyle=":", color="#238443", label="MINGO00 direct sidecar/x90 miss" if size == 1 else None)
                axis.plot(plane_values + 0.30, 100 * subset["sim_intrinsic_miss_angle_adjusted"], marker="D",
                          linestyle="-.", color="#756bb1", label="MINGO00 configured intrinsic miss" if size == 1 else None)
        axis.set_xticks(range(1, 5), [f"P{plane}" for plane in range(1, 5)])
        axis.set_title(f"x90-defined cluster size {size}")
        axis.set_xlabel("Plane")
        axis.grid(alpha=0.2)
    axes[0].set_ylabel("Estimated inefficiency [%]")
    axes[0].legend(fontsize=8)
    fig.suptitle(
        "Exploratory charge-spectrum extrapolations versus TT and simulation references\n"
        "Cluster samples already pass x90; do not interpret either fit as detector inefficiency",
        fontsize=12,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    return fig


def analyze(config: dict, output_dir: Path) -> Path:
    stations = [int(value) for value in config.get("stations", [0, 1])]
    file_count = int(config.get("consecutive_files", 1))
    bins = int(config.get("histogram_bins", 120))
    cumulative_bins = int(config.get("cumulative_bins", 120))
    cumulative_windows = [
        (float(window[0]), float(window[1]))
        for window in config.get(
            "cumulative_fit_windows_mode_factors",
            [[0.5, 1.5], [0.5, 2.0], [0.7, 2.5]],
        )
    ]
    cumulative_nominal_window_index = int(config.get("cumulative_nominal_window_index", 1))
    bootstrap_samples = int(config.get("bootstrap_samples", 100))
    seed = int(config.get("random_seed", 20261110))
    if file_count < 1 or bins < 20 or cumulative_bins < 20 or bootstrap_samples < 0:
        raise ValueError("consecutive_files >= 1, both histogram bin counts >= 20, bootstrap_samples >= 0 required")
    if not cumulative_windows or not 0 <= cumulative_nominal_window_index < len(cumulative_windows):
        raise ValueError("cumulative fit windows must be nonempty and include the nominal index")
    paths = load_repo_paths()
    calibration = TotChargeCalibration.from_csv(default_tot_charge_calibration_path(paths.repo_root))
    output_dir.mkdir(parents=True, exist_ok=True)
    station_summaries = {}
    figure_paths = []
    print("Charge-spectrum inefficiency: gamma-tail and cumulative-cubic extrapolations")
    for station in stations:
        station_root = paths.stations_root / f"MINGO{station:02d}"
        files = _latest_cleaned_files(station_root, file_count)
        if not files:
            raise FileNotFoundError(f"No Task-2 cleaned input files for MINGO{station:02d}")
        file_samples = [_load_file_sample(station, path, calibration) for path in files]
        collected, trigger_counts, direct_sim = _collect_plane_cluster_samples(file_samples)
        gamma_rows, curves, cumulative_curves = _fit_all(
            collected,
            bins=bins,
            cumulative_bins=cumulative_bins,
            cumulative_windows=cumulative_windows,
            cumulative_nominal_window_index=cumulative_nominal_window_index,
            bootstrap_samples=bootstrap_samples,
            seed=seed + station,
        )
        summary = _add_efficiency_comparisons(station, gamma_rows, trigger_counts, direct_sim, file_samples)
        summary.insert(0, "station", station)
        summary["basenames"] = ",".join(sample.basename for sample in file_samples)
        station_summaries[station] = summary
        path = output_dir / f"charge_spectrum_gamma_fits_mingo{station:02d}.png"
        fig = _charge_spectrum_figure(summary, curves, station, [sample.basename for sample in file_samples])
        fig.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        figure_paths.append(path)
        cumulative_path = output_dir / f"charge_spectrum_cumulative_cubic_fits_mingo{station:02d}.png"
        fig = _cumulative_cubic_figure(
            summary, cumulative_curves, station, [sample.basename for sample in file_samples]
        )
        fig.savefig(cumulative_path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        figure_paths.append(cumulative_path)
        print(f"MINGO{station:02d}: {', '.join(sample.basename for sample in file_samples)}")
        print(summary[[
            "plane", "cluster_size", "n_events", "gamma_shape", "gamma_scale_fc",
            "gamma_inefficiency_below_x90", "cumulative_cubic_total_factor",
            "cumulative_cubic_inefficiency", "cumulative_cubic_window_sensitivity_low",
            "cumulative_cubic_window_sensitivity_high", "tt_based_miss_fraction",
            "sim_intrinsic_miss_angle_adjusted", "sim_direct_x90_miss_truth_conditioned",
        ]].to_string(index=False))

    comparison = _comparison_figure(station_summaries)
    comparison_path = output_dir / "charge_spectrum_inefficiency_comparison.png"
    comparison.savefig(comparison_path, dpi=180, bbox_inches="tight")
    plt.close(comparison)
    figure_paths.append(comparison_path)
    csv_path = output_dir / "charge_spectrum_inefficiency_comparison.csv"
    pd.concat(station_summaries.values(), ignore_index=True).to_csv(csv_path, index=False)
    pdf_path = output_dir / "charge_spectrum_inefficiency_methods.pdf"
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(pdf_path, metadata={"Title": "Charge-spectrum inefficiency extrapolation methods"}) as pdf:
        for figure_path in figure_paths:
            image = plt.imread(figure_path)
            page, axis = plt.subplots(figsize=(11.7, 8.3))
            axis.imshow(image)
            axis.axis("off")
            page.tight_layout(pad=0)
            pdf.savefig(page, dpi=150, bbox_inches="tight")
            plt.close(page)
    print(f"CSV: {csv_path}\nPDF: {pdf_path}")
    return pdf_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=STUDY_ROOT / "PLOTS")
    args = parser.parse_args()
    analyze(_read_yaml(args.config), args.output_dir.expanduser().resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
