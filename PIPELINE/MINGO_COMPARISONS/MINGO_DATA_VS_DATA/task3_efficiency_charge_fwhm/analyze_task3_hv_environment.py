#!/usr/bin/env python3
"""Add reduced-cluster scatter and Task-3 efficiency/width environmental studies."""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import pearsonr

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
sys.path.insert(0, str(ROOT / "PIPELINE/MINGO_COMPARISONS/COMMON/STAGE_1_PRODUCTS_TESTS"))
from comparison_paths import STATIONS_ROOT  # noqa: E402

STATION = "MINGO01"
STATION_ROOT = STATIONS_ROOT / STATION
OUT = Path(__file__).resolve().parent
START = pd.Timestamp("2026-08-01 00:00:00")
TIME_BIN = "12h"
GAS_GAP_MM = 2.0  # two 1 mm RPC gas gaps per detector plane
PLANE_CHANNELS = {1: (0, 4), 2: (1, 5), 3: (2, 6), 4: (3, 7)}
K_B_TD = 0.13806
PLANES = (1, 2, 3, 4)
SIZES = (1, 2, 3, 4)
MISSING_TT = {1: "234", 2: "134", 3: "124", 4: "123"}
COLORS = {1: "#2457a7", 2: "#2f855a", 3: "#dd6b20", 4: "#805ad5"}


def fwhm_col(plane: int, size: int) -> str:
    return f"charge_plane_fc_fwhm_cluster_{size}_plane_{plane}"


def fwhm_error_col(plane: int, size: int) -> str:
    return f"charge_plane_fc_fwhm_error_cluster_{size}_plane_{plane}"


def entries_col(plane: int, size: int) -> str:
    return f"charge_plane_fc_entries_cluster_{size}_plane_{plane}"


def read_environment_logs() -> pd.DataFrame:
    root = STATION_ROOT / "STAGE_1_PRODUCTS/LOG_DATA/OUTPUT_FILES"
    paths = sorted(root.rglob("lab_logs_*.csv"))
    frames = []
    for path in paths:
        try:
            frame = pd.read_csv(path, low_memory=False)
        except Exception as exc:
            print(f"Skipping unreadable log {path}: {exc}")
            continue
        if "Time" not in frame:
            continue
        frame["Time"] = pd.to_datetime(frame["Time"], errors="coerce")
        frames.append(frame)
    if not frames:
        raise SystemExit(f"No LAB_LOG products found under {root}")
    logs = pd.concat(frames, ignore_index=True, sort=False)
    logs = logs.dropna(subset=["Time"]).sort_values("Time").drop_duplicates("Time", keep="last")
    logs = logs.loc[logs.Time >= START].copy()
    numeric = [
        "hv_HVneg", "hv_HVpos", "hv_CurrentNeg", "hv_CurrentPos",
        "sensors_ext_Temperature_ext", "sensors_ext_Pressure_ext", "sensors_ext_RH_ext",
        "sensors_int_Temperature_int", "sensors_int_Pressure_int", "sensors_int_RH_int",
    ]
    for column in numeric:
        if column not in logs:
            logs[column] = np.nan
        logs[column] = pd.to_numeric(logs[column], errors="coerce")
    # LAB_LOG's mapped HV fields are stale/zero in recent firmware. Overlay the
    # CAEN monitor's Vmon readings (8 channels, 8 values per channel) instead.
    hv = read_caen_hv_logs()
    if not hv.empty:
        logs = pd.merge_asof(logs.sort_values("Time"), hv.sort_values("Time"), on="Time",
                             direction="nearest", tolerance=pd.Timedelta("10min"))
        # Each plane is driven by its own pair of CAEN channels (mapping used
        # by the repository's plane-by-plane CAEN scan script).
        for plane, channels in PLANE_CHANNELS.items():
            cols = [f"caen_vmon_ch{channel}_v" for channel in channels]
            logs[f"hv_plane_{plane}_kv"] = logs[cols].where(logs[cols] > 0).mean(axis=1) / 1000
        logs["hv_mean_kv"] = logs[[f"hv_plane_{plane}_kv" for plane in PLANES]].mean(axis=1)
        vmon_cols = [f"caen_vmon_ch{i}_v" for i in range(8)]
        logs["hv_source"] = np.where(logs[vmon_cols].notna().any(axis=1), "CAEN Vmon", "unavailable")
    else:
        logs["hv_mean_kv"] = np.nan
        logs["hv_source"] = "unavailable"
    for loc in ("ext", "int"):
        temp = f"sensors_{loc}_Temperature_{loc}"
        pressure = f"sensors_{loc}_Pressure_{loc}"
        humidity = f"sensors_{loc}_RH_{loc}"
        vapor = f"water_vapor_pressure_{loc}_hpa"
        dry_pressure = f"dry_pressure_{loc}_hpa"
        # Buck saturation vapor-pressure equation (hPa), then RH × saturation pressure.
        t = logs[temp]
        saturation = 6.1121 * np.exp((18.678 - t / 234.5) * (t / (257.14 + t)))
        logs[vapor] = (logs[humidity] / 100.0) * saturation
        logs[dry_pressure] = logs[pressure] - logs[vapor]
        for plane in PLANES:
            voltage_v = logs[f"hv_plane_{plane}_kv"] * 1000.0
            logs[f"reduced_field_plane_{plane}_{loc}_Td"] = (
                K_B_TD * voltage_v * (t + 273.15) /
                (logs[pressure].where(logs[pressure] > 0) * GAS_GAP_MM)
            )
            logs[f"reduced_field_plane_{plane}_{loc}_dry_Td"] = (
                K_B_TD * voltage_v * (t + 273.15) /
                (logs[dry_pressure].where(logs[dry_pressure] > 0) * GAS_GAP_MM)
            )
        logs[f"reduced_field_{loc}_Td"] = logs[[f"reduced_field_plane_{p}_{loc}_Td" for p in PLANES]].mean(axis=1)
        logs[f"reduced_field_{loc}_dry_Td"] = logs[[f"reduced_field_plane_{p}_{loc}_dry_Td" for p in PLANES]].mean(axis=1)
    logs = logs.loc[logs.Time.notna()].sort_values("Time")
    return logs


def read_caen_hv_logs() -> pd.DataFrame:
    """Read native CAEN monitor logs; Vmon is the second value per channel."""
    root = Path.home() / "data/REMOTE_LOG_BACKUP/hosts/mingo01/current"
    paths = sorted(root.rglob("hv_2026-*.log"))
    records: list[dict[str, object]] = []
    for path in paths:
        for line in path.read_text(errors="replace").splitlines():
            fields = line.split()
            if len(fields) < 1 + 8 * 8:
                continue
            timestamp = pd.to_datetime(fields[0], errors="coerce")
            if pd.isna(timestamp) or timestamp < START:
                continue
            values = pd.to_numeric(pd.Series(fields[1:]), errors="coerce").to_numpy()
            if len(values) < 64:
                continue
            row: dict[str, object] = {"Time": timestamp}
            for channel in range(8):
                # monitor.py emits Vset, Vmon, Vmin, Vmax, Iset, Imon, Imin, ImRange.
                row[f"caen_vmon_ch{channel}_v"] = values[channel * 8 + 1]
            records.append(row)
    if not records:
        return pd.DataFrame()
    result = pd.DataFrame(records).sort_values("Time").drop_duplicates("Time", keep="last")
    return result


def add_limits_from_points(axes, all_x: list[np.ndarray], all_y: list[np.ndarray]) -> None:
    xs = np.concatenate([x for x in all_x if x.size])
    ys = np.concatenate([y for y in all_y if y.size])
    x_pad = max(float(np.ptp(xs)) * 0.04, 0.02)
    y_pad = max(float(np.ptp(ys)) * 0.04, 0.1)
    for axis in np.asarray(axes).ravel():
        axis.set_xlim(float(np.nanmin(xs)) - x_pad, float(np.nanmax(xs)) + x_pad)
        axis.set_ylim(float(np.nanmin(ys)) - y_pad, float(np.nanmax(ys)) + y_pad)


def save_cluster_1_2_scatter(data: pd.DataFrame) -> None:
    fig, axes = plt.subplots(4, 2, figsize=(12, 14), squeeze=False, sharex=True, sharey=True)
    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    for plane in PLANES:
        for col_idx, size in enumerate((1, 2)):
            width = fwhm_col(plane, size)
            error = fwhm_error_col(plane, size)
            entries = entries_col(plane, size)
            efficiency = f"efficiency_plane_{plane}"
            frame = data[[width, error, entries, efficiency]].apply(pd.to_numeric, errors="coerce").dropna(subset=[width, efficiency])
            frame = frame.loc[frame[entries] >= 1000]
            x = frame[width].to_numpy(float)
            y = 100 * frame[efficiency].to_numpy(float)
            xs.append(x)
            ys.append(y)
            ax = axes[plane - 1, col_idx]
            ax.errorbar(x, y, xerr=frame[error].to_numpy(float), fmt="o", ms=4,
                        color=COLORS[plane], alpha=.78, capsize=2)
            r = float(frame[width].corr(frame[efficiency])) if len(frame) >= 3 else np.nan
            ax.set(title=f"P{plane}, cluster size {size} · n={len(frame)}, r={r:.2f}",
                   xlabel="Pooled charge FWHM [fC]", ylabel=f"P{plane} efficiency [%]")
            ax.grid(alpha=.2)
    add_limits_from_points(axes, xs, ys)
    fig.suptitle("Efficiency versus pooled charge width · cluster sizes 1 and 2 only\nCommon axes use points only; uncertainty bars do not set limits")
    fig.tight_layout()
    fig.savefig(OUT / "efficiency_vs_fwhm_12h_cluster_sizes_1_2.png", dpi=180)
    plt.close(fig)


def save_environment_timeseries(logs: pd.DataFrame) -> None:
    fig, axes = plt.subplots(6, 1, figsize=(17, 17), sharex=True)
    for plane in PLANES:
        axes[0].plot(logs.Time, logs[f"hv_plane_{plane}_kv"], ".", ms=1.4, label=f"P{plane}", color=COLORS[plane])
    axes[0].set_ylabel("Plane |HV| [kV]")
    axes[0].legend(ncol=4, fontsize=7)
    ax = axes[0].twinx()
    ax.plot(logs.Time, logs.hv_CurrentNeg, ".", ms=1, color="tab:red", alpha=.45, label="negative supply")
    ax.plot(logs.Time, logs.hv_CurrentPos, ".", ms=1, color="tab:blue", alpha=.45, label="positive supply")
    ax.set_ylabel("HV current [log units]")
    ax.legend(fontsize=7, loc="upper right")
    for axis, ext, inside, label, unit in (
        (axes[1], "sensors_ext_Temperature_ext", "sensors_int_Temperature_int", "Temperature", "°C"),
        (axes[2], "sensors_ext_Pressure_ext", "sensors_int_Pressure_int", "Pressure", "hPa"),
        (axes[3], "sensors_ext_RH_ext", "sensors_int_RH_int", "Relative humidity", "%"),
    ):
        axis.plot(logs.Time, logs[ext], ".", ms=1.5, label="external")
        axis.plot(logs.Time, logs[inside], ".", ms=1.5, alpha=.65, label="internal")
        axis.set_ylabel(unit)
        axis.set_title(label)
        axis.legend(fontsize=7)
    for plane in PLANES:
        axes[4].plot(logs.Time, logs[f"reduced_field_plane_{plane}_ext_Td"], ".", ms=1.2, label=f"P{plane}, total P", color=COLORS[plane])
    axes[4].plot(logs.Time, logs.reduced_field_ext_dry_Td, ".", ms=1.1, color="black", alpha=.45, label="Mean, dry-gas P")
    axes[4].set_ylabel("Reduced field [Td]")
    axes[4].legend(fontsize=7)
    axes[4].set_title(f"Plane-specific E/N; two 1 mm RPC gaps, d={GAS_GAP_MM:g} mm")
    axes[5].plot(logs.Time, logs.water_vapor_pressure_ext_hpa, ".", ms=1.5, label="external water-vapor pressure")
    axes[5].plot(logs.Time, logs.water_vapor_pressure_int_hpa, ".", ms=1.5, label="internal water-vapor pressure")
    axes[5].set_ylabel("Vapor pressure [hPa]")
    axes[5].legend(fontsize=7)
    for axis in axes:
        axis.grid(alpha=.2)
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    axes[-1].set_xlim(START, logs.Time.max())
    fig.suptitle(f"{STATION} CAEN HV and LAB_LOG environment from 1 August through latest log ({logs.Time.max():%Y-%m-%d %H:%M})\n"
        "Plane-specific CAEN Vmon; E/N uses d=2 mm and sensor P/T; dry-gas variant subtracts water-vapor pressure")
    fig.tight_layout()
    fig.savefig(OUT / "hv_environment_reduced_field_time_series.png", dpi=180)
    plt.close(fig)


def correlation_row(frame: pd.DataFrame, xcol: str, ycol: str, plane: int, size: int | None, relation: str) -> dict[str, object]:
    valid = frame[[xcol, ycol]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(valid) >= 3 and valid[xcol].nunique() > 1 and valid[ycol].nunique() > 1:
        result = pearsonr(valid[xcol], valid[ycol])
        r, p = float(result.statistic), float(result.pvalue)
        ci = result.confidence_interval()
        lo, hi = float(ci.low), float(ci.high)
    else:
        r = p = lo = hi = np.nan
    return {"relation": relation, "plane": plane, "cluster_size": size, "n": len(valid),
            "pearson_r": r, "p_value": p, "r_95ci_low": lo, "r_95ci_high": hi}


def save_efficiency_predictors(data: pd.DataFrame, predictors: dict[str, tuple[str, str]]) -> list[dict[str, object]]:
    fig, axes = plt.subplots(4, len(predictors), figsize=(5 * len(predictors), 13), squeeze=False,
                             sharex="col", sharey="row")
    rows = []
    for plane in PLANES:
        ycol = f"efficiency_plane_{plane}"
        for col_idx, (label, (xcol, xunit)) in enumerate(predictors.items()):
            plane_xcol = xcol.format(plane=plane)
            frame = data[[plane_xcol, ycol, f"efficiency_error_plane_{plane}"]].apply(pd.to_numeric, errors="coerce").dropna(subset=[plane_xcol, ycol])
            x = frame[plane_xcol].to_numpy(float)
            y = 100 * frame[ycol].to_numpy(float)
            axes[plane - 1, col_idx].errorbar(x, y, yerr=100 * frame[f"efficiency_error_plane_{plane}"],
                                               fmt="o", ms=3, color=COLORS[plane], alpha=.65, capsize=1)
            rows.append(correlation_row(frame, plane_xcol, ycol, plane, None, f"efficiency_vs_{label}"))
            axes[plane - 1, col_idx].set_title(f"P{plane}: vs {label}")
            axes[plane - 1, col_idx].set_xlabel(f"{label} [{xunit}]")
            axes[plane - 1, col_idx].grid(alpha=.2)
        axes[plane - 1, 0].set_ylabel(f"P{plane} efficiency [%]")
    fig.suptitle("Task-3 plane efficiency versus HV and environmental predictors\nError bars show counting uncertainty")
    fig.tight_layout()
    fig.savefig(OUT / "efficiency_vs_hv_environment_reduced_field.png", dpi=180)
    plt.close(fig)
    return rows


def save_efficiency_reduced_field(data: pd.DataFrame) -> list[dict[str, object]]:
    candidates = (
        ("external total pressure", "reduced_field_plane_{plane}_ext_Td"),
        ("external dry pressure", "reduced_field_plane_{plane}_ext_dry_Td"),
        ("internal total pressure", "reduced_field_plane_{plane}_int_Td"),
    )
    fig, axes = plt.subplots(4, len(candidates), figsize=(15, 13), squeeze=False,
                             sharex="col", sharey="row")
    rows = []
    for plane in PLANES:
        ycol = f"efficiency_plane_{plane}"
        for col, (label, template) in enumerate(candidates):
            xcol = template.format(plane=plane)
            frame = data[[xcol, ycol, f"efficiency_error_plane_{plane}"]].apply(pd.to_numeric, errors="coerce").dropna(subset=[xcol, ycol])
            axes[plane - 1, col].errorbar(frame[xcol], 100 * frame[ycol],
                                          yerr=100 * frame[f"efficiency_error_plane_{plane}"],
                                          fmt="o", ms=3, color=COLORS[plane], alpha=.65, capsize=1)
            rows.append(correlation_row(frame, xcol, ycol, plane, None, f"efficiency_vs_reduced_field_{label}"))
            axes[plane - 1, col].set(title=f"P{plane}: {label}", xlabel="E/N [Td]")
            axes[plane - 1, col].grid(alpha=.2)
        axes[plane - 1, 0].set_ylabel(f"P{plane} efficiency [%]")
    fig.suptitle(f"Plane efficiency versus plane-specific reduced field (d={GAS_GAP_MM:g} mm)\nError bars show counting uncertainty")
    fig.tight_layout()
    fig.savefig(OUT / "0_efficiency_vs_reduced_field.png", dpi=180)
    plt.close(fig)
    return rows


def save_width_predictor(data: pd.DataFrame, xcol: str, label: str, unit: str) -> list[dict[str, object]]:
    fig, axes = plt.subplots(4, 4, figsize=(16, 13), squeeze=False, sharex=True, sharey=True)
    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    rows = []
    for plane in PLANES:
        plane_xcol = xcol.format(plane=plane)
        for size in SIZES:
            width = fwhm_col(plane, size)
            width_error = fwhm_error_col(plane, size)
            entries = entries_col(plane, size)
            frame = data[[plane_xcol, width, width_error, entries]].apply(pd.to_numeric, errors="coerce").dropna(subset=[plane_xcol, width])
            frame = frame.loc[frame[entries] >= 1000]
            x = frame[plane_xcol].to_numpy(float)
            y = frame[width].to_numpy(float)
            xs.append(x)
            ys.append(y)
            ax = axes[plane - 1, size - 1]
            ax.errorbar(x, y, yerr=frame[width_error].to_numpy(float), fmt="o", ms=3,
                        color=COLORS[plane], alpha=.68, capsize=1)
            rows.append(correlation_row(frame, plane_xcol, width, plane, size, f"width_vs_{label}"))
            ax.set(title=f"P{plane}, size {size}", xlabel=f"{label} [{unit}]", ylabel="FWHM [fC]")
            ax.grid(alpha=.2)
    if any(x.size for x in xs):
        add_limits_from_points(axes, xs, ys)
    fig.suptitle(f"Per-plane charge width versus {label}\nCommon limits use points only; error bars do not set limits")
    fig.tight_layout()
    fig.savefig(OUT / f"width_vs_{label.lower().replace('/', '_').replace(' ', '_')}.png", dpi=180)
    plt.close(fig)
    return rows


def main() -> None:
    binned_path = OUT / "efficiency_charge_fwhm_12h_bins.csv"
    binned = pd.read_csv(binned_path, parse_dates=["time_bin"])
    logs = read_environment_logs()
    end = min(max(logs.Time.max(), binned.time_bin.max()), pd.Timestamp.now().ceil("D"))
    logs = logs.loc[logs.Time <= end].copy()
    log_numeric = [
        "hv_mean_kv", "hv_CurrentNeg", "hv_CurrentPos",
        "sensors_ext_Temperature_ext", "sensors_ext_Pressure_ext", "sensors_ext_RH_ext",
        "sensors_int_Temperature_int", "sensors_int_Pressure_int", "sensors_int_RH_int",
        "reduced_field_ext_Td", "reduced_field_ext_dry_Td", "reduced_field_int_Td",
        "reduced_field_int_dry_Td", "water_vapor_pressure_ext_hpa", "water_vapor_pressure_int_hpa",
    ]
    log_numeric += [f"hv_plane_{plane}_kv" for plane in PLANES]
    log_numeric += [f"reduced_field_plane_{plane}_{loc}{dry}_Td"
                    for plane in PLANES for loc in ("ext", "int") for dry in ("", "_dry")]
    logs["time_bin"] = logs.Time.dt.floor(TIME_BIN)
    environment_binned = logs.groupby("time_bin", as_index=False)[log_numeric].median()
    data = binned.merge(environment_binned, on="time_bin", how="left")
    start = START
    data = data.loc[data.time_bin.between(start, end)].copy()
    logs = logs.loc[logs.Time.between(start, end)].copy()
    data.to_csv(OUT / "efficiency_width_environment_12h.csv", index=False)

    save_cluster_1_2_scatter(data)
    save_environment_timeseries(logs)
    predictors = {
        "HV": ("hv_plane_{plane}_kv", "kV"),
        "E/N ext total-P": ("reduced_field_plane_{plane}_ext_Td", "Td"),
        "E/N ext dry-P": ("reduced_field_plane_{plane}_ext_dry_Td", "Td"),
        "E/N internal": ("reduced_field_plane_{plane}_int_Td", "Td"),
        "temperature ext": ("sensors_ext_Temperature_ext", "°C"),
        "pressure ext": ("sensors_ext_Pressure_ext", "hPa"),
        "humidity ext": ("sensors_ext_RH_ext", "%RH"),
    }
    correlation_rows = save_efficiency_predictors(data, predictors)
    correlation_rows.extend(save_efficiency_reduced_field(data))
    width_predictors = {
        "HV": ("hv_plane_{plane}_kv", "kV"),
        "E_N_ext_total_P": ("reduced_field_plane_{plane}_ext_Td", "Td"),
        "E_N_ext_dry_P": ("reduced_field_plane_{plane}_ext_dry_Td", "Td"),
        "E_N_internal": ("reduced_field_plane_{plane}_int_Td", "Td"),
        "temperature_ext": ("sensors_ext_Temperature_ext", "°C"),
        "pressure_ext": ("sensors_ext_Pressure_ext", "hPa"),
        "humidity_ext": ("sensors_ext_RH_ext", "%RH"),
        "water_vapor_pressure_ext": ("water_vapor_pressure_ext_hpa", "hPa"),
    }
    for label, (column, unit) in width_predictors.items():
        correlation_rows.extend(save_width_predictor(data, column, label, unit))
    correlations = pd.DataFrame(correlation_rows)
    correlations.to_csv(OUT / "efficiency_width_environment_correlations.csv", index=False)
    logs.to_csv(OUT / "hv_environment_logs_aug_to_latest.csv", index=False)
    print(f"Analysis window: {start} to {end}; LAB_LOG rows: {len(logs)}; 12h analysis bins: {len(data)}")
    print(f"Latest environment time: {logs.Time.max()}; CAEN matched rows: {logs.hv_mean_kv.notna().sum()}; bins with HV: {data.hv_mean_kv.notna().sum()}; bins with width data: {data.files_with_raw_spectra.gt(0).sum()}")
    print(correlations.groupby("relation").size().to_string())


if __name__ == "__main__":
    main()
