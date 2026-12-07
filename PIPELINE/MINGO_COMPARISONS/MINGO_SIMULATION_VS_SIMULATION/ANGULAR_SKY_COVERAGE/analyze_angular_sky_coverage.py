#!/usr/bin/env python3
"""Compare ideal geometric, efficiency-limited, and fitted angular coverage.

The STEP_FINAL sidecar supplies generated directions and event IDs. Geometry
from the simulation parameter index is applied with the same active-area
rectangle and plane-intersection calculation used by digital-twin STEP_2.
The fitted Task-5 file is joined one-to-one by event_id.
"""

from __future__ import annotations

import argparse
import ast
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm, TwoSlopeNorm
from matplotlib.cm import ScalarMappable


HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file())
SIM_ROOT = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA"
SIDECARS = SIM_ROOT / "FILES_SIDECARS"
PARAMS = SIM_ROOT / "step_final_simulation_params.csv"
FITTED = ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00/STAGE_1/EVENT_DATA/STEP_1/TASK_5/INPUT_FILES/COMPLETED_DIRECTORY"
STEP2_CONFIG = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_2/config_step_2_physics.yaml"
STEP1_CONFIG = ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_1/config_step_1_physics.yaml"
DEFAULT_BASENAME = "mi0007265000000"
THETA_EDGES = np.linspace(0.0, 90.0, 46)
PHI_EDGES = np.linspace(-180.0, 180.0, 73)


def read_yaml(path: Path) -> dict:
    import yaml
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}


def to_degrees(values: pd.Series, kind: str) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce").astype(float)
    q95 = float(numeric.abs().quantile(0.95)) if numeric.notna().any() else 0.0
    limit = math.pi + 0.25 if kind == "theta" else 2 * math.pi + 0.25
    return numeric if q95 > limit else np.degrees(numeric)


def wrap_phi(values: pd.Series) -> pd.Series:
    return (pd.to_numeric(values, errors="coerce") + 180.0) % 360.0 - 180.0


def crossing_labels(
    sidecar: pd.DataFrame, z_positions: list[float], bounds: dict, generation_z: float,
) -> pd.Series:
    """Reproduce STEP_2 plane crossings from generated sidecar truth."""
    x0 = pd.to_numeric(sidecar["X_gen"], errors="coerce").to_numpy(float)
    y0 = pd.to_numeric(sidecar["Y_gen"], errors="coerce").to_numpy(float)
    theta = pd.to_numeric(sidecar["Theta_gen"], errors="coerce").to_numpy(float)
    phi = pd.to_numeric(sidecar["Phi_gen"], errors="coerce").to_numpy(float)
    # STEP_2 normalizes the parameterized z positions to the first plane.
    z_rel = np.asarray(z_positions, dtype=float) - float(z_positions[0]) + generation_z
    labels = np.full(len(sidecar), "", dtype=object)
    for plane, z in enumerate(z_rel, start=1):
        xp = x0 + z * np.tan(theta) * np.cos(phi)
        yp = y0 + z * np.tan(theta) * np.sin(phi)
        inside = (
            (xp >= float(bounds["x_min"])) & (xp <= float(bounds["x_max"]))
            & (yp >= float(bounds["y_min"])) & (yp <= float(bounds["y_max"]))
        )
        labels[inside] = np.char.add(labels[inside].astype(str), str(plane))
    labels[labels == ""] = "none"
    return pd.Series(labels, index=sidecar.index, dtype="string")


def load_and_join(basename: str, *, extra_fit_columns: list[str] | None = None) -> tuple[pd.DataFrame, dict]:
    side_path = SIDECARS / f"sidecar_{basename}.parquet"
    fit_path = FITTED / f"fitted_{basename}.parquet"
    if not side_path.is_file():
        raise FileNotFoundError(side_path)
    if not fit_path.is_file():
        raise FileNotFoundError(f"Fitted STEP_5 product not found: {fit_path}")
    side = pd.read_parquet(side_path)
    fit = pd.read_parquet(fit_path)
    params = pd.read_csv(PARAMS)
    param = params.loc[params["file_name"].astype(str).eq(f"{basename}.dat")]
    if len(param) != 1:
        raise ValueError(f"Expected one parameter record for {basename}, found {len(param)}")
    record = param.iloc[0]
    geometry = [float(record[f"z_plane_{i}"]) for i in range(1, 5)]
    try:
        efficiencies = [float(x) for x in ast.literal_eval(str(record["efficiencies"]))]
    except (ValueError, SyntaxError) as exc:
        raise ValueError(f"Could not parse efficiencies for {basename}") from exc
    config = read_yaml(STEP2_CONFIG)
    generation_z = float(read_yaml(STEP1_CONFIG)["z_plane_mm"])
    bounds = config.get("active_area_bounds_mm")
    if not bounds:
        raise ValueError(f"Missing active_area_bounds_mm in {STEP2_CONFIG}")
    needed_side = ["event_id", "X_gen", "Y_gen", "Theta_gen", "Phi_gen"]
    charge_columns = [f"p{plane}_s{strip}_qsum_cal" for plane in range(1, 5) for strip in range(1, 5)]
    needed_fit = list(dict.fromkeys(["event_id", "tt_task0_acq", "event_theta", "event_phi", "event_x", "event_y",
                                     *charge_columns, *(extra_fit_columns or [])]))
    for frame, cols, source in [(side, needed_side, side_path), (fit, needed_fit, fit_path)]:
        missing = set(cols) - set(frame.columns)
        if missing:
            raise KeyError(f"{source} is missing columns: {sorted(missing)}")
        frame["event_id"] = pd.to_numeric(frame["event_id"], errors="coerce")
        if frame["event_id"].duplicated().any():
            raise ValueError(f"Duplicate event_id values in {source}")
    merged = side.merge(fit[needed_fit], on="event_id", how="inner", validate="one_to_one")
    if len(merged) != len(side) or len(merged) != len(fit):
        raise ValueError(f"Sidecar/fitted event join is incomplete: {len(merged)}/{len(side)}/{len(fit)}")
    merged["tt_ideal"] = crossing_labels(merged, geometry, bounds, generation_z)
    merged["tt_observed"] = merged["tt_task0_acq"].map(normalize_tt)
    merged["theta_truth_deg"] = to_degrees(merged["Theta_gen"], "theta")
    merged["phi_truth_deg"] = wrap_phi(to_degrees(merged["Phi_gen"], "phi"))
    merged["theta_fit_deg"] = to_degrees(merged["event_theta"], "theta")
    merged["phi_fit_deg"] = wrap_phi(to_degrees(merged["event_phi"], "phi"))
    merged["theta_error_deg"] = merged["theta_fit_deg"] - merged["theta_truth_deg"]
    merged["phi_error_deg"] = (merged["phi_fit_deg"] - merged["phi_truth_deg"] + 180) % 360 - 180
    theta_rad = np.radians(merged["theta_truth_deg"].to_numpy(float))
    phi_rad = np.radians(merged["phi_truth_deg"].to_numpy(float))
    theta_fit_rad = np.radians(merged["theta_fit_deg"].to_numpy(float))
    phi_fit_rad = np.radians(merged["phi_fit_deg"].to_numpy(float))
    direction_dot = (
        np.cos(theta_rad) * np.cos(theta_fit_rad)
        + np.sin(theta_rad) * np.sin(theta_fit_rad) * np.cos(phi_rad - phi_fit_rad)
    )
    merged["angular_separation_deg"] = np.degrees(np.arccos(np.clip(direction_dot, -1.0, 1.0)))
    # Task-4 fits use z positions normalized so plane 1 is z=0. STEP_2 projects
    # from the sidecar generation plane by generation_z mm to that reference.
    projected_x = pd.to_numeric(merged["X_gen"], errors="coerce") + generation_z * np.tan(np.radians(merged["theta_truth_deg"])) * np.cos(np.radians(merged["phi_truth_deg"]))
    projected_y = pd.to_numeric(merged["Y_gen"], errors="coerce") + generation_z * np.tan(np.radians(merged["theta_truth_deg"])) * np.sin(np.radians(merged["phi_truth_deg"]))
    merged["x_truth_z0"] = projected_x
    merged["y_truth_z0"] = projected_y
    merged["x_fit_z0"] = pd.to_numeric(merged["event_x"], errors="coerce")
    merged["y_fit_z0"] = pd.to_numeric(merged["event_y"], errors="coerce")
    merged["position_error_x_mm"] = merged["x_fit_z0"] - merged["x_truth_z0"]
    merged["position_error_y_mm"] = merged["y_fit_z0"] - merged["y_truth_z0"]
    merged["position_error_mm"] = np.hypot(merged["position_error_x_mm"], merged["position_error_y_mm"])
    metadata = {
        "basename": basename,
        "param_set_id": int(record["param_set_id"]),
        "efficiencies": efficiencies,
        "geometry": geometry,
        "generation_z": generation_z,
        "bounds": bounds,
        "sidecar_rows": len(side),
        "fitted_rows": len(fit),
        "joined_rows": len(merged),
    }
    # Preserve the provenance of the fitted measurements, not the truth sidecar.
    merged.attrs = dict(fit.attrs)
    return merged, metadata


def normalize_tt(value: object) -> str:
    if pd.isna(value):
        return "none"
    try:
        text = str(int(float(value)))
    except (ValueError, TypeError):
        text = str(value).strip()
    text = "".join(ch for ch in text if ch in "1234")
    return text or "none"


def draw_sky_triptych(df: pd.DataFrame, meta: dict, output: Path, *, polar: bool) -> None:
    categories = sorted(
        (set(df["tt_ideal"]) | set(df["tt_observed"])) - {"none", "1", "2", "3", "4"},
        key=lambda x: (len(x), x),
    )
    # Keep legible per-trigger maps while preserving every observed crossing type.
    nrows = max(1, len(categories))
    projection = "polar" if polar else None
    fig, axes = plt.subplots(nrows, 3, figsize=(16 if not polar else 17, max(4, 2.8 * nrows)),
                             subplot_kw={"projection": projection} if polar else {}, squeeze=False,
                             constrained_layout=True)
    datasets = [
        ("tt_ideal", "Generated truth · ideal geometry (eff=1)"),
        ("tt_observed", "Generated truth · observed triggers (eff<1)"),
        ("tt_observed", "Fitted direction · reconstruction (eff<1)"),
    ]
    panels: list[tuple[np.ndarray, np.ndarray]] = []
    for row, category in enumerate(categories):
        for col, (group_col, _) in enumerate(datasets):
            subset = df[df[group_col].eq(category)]
            theta_col = "theta_fit_deg" if col == 2 else "theta_truth_deg"
            phi_col = "phi_fit_deg" if col == 2 else "phi_truth_deg"
            valid = subset[[theta_col, phi_col]].replace([np.inf, -np.inf], np.nan).dropna()
            counts, _, _ = np.histogram2d(valid[theta_col], valid[phi_col], bins=(THETA_EDGES, PHI_EDGES))
            panels.append((counts, (counts > 0).sum()))
    vmax = max((int(counts.max()) for counts, _ in panels), default=1)
    vmax = max(vmax, 1)
    for row, category in enumerate(categories):
        for col, (group_col, heading) in enumerate(datasets):
            ax = axes[row, col]
            subset = df[df[group_col].eq(category)]
            theta_col = "theta_fit_deg" if col == 2 else "theta_truth_deg"
            phi_col = "phi_fit_deg" if col == 2 else "phi_truth_deg"
            valid = subset[[theta_col, phi_col]].replace([np.inf, -np.inf], np.nan).dropna()
            counts, theta_edges, phi_edges = np.histogram2d(valid[theta_col], valid[phi_col], bins=(THETA_EDGES, PHI_EDGES))
            if polar:
                phi_radians = np.radians(phi_edges)
                phi_grid, radius_grid = np.meshgrid(phi_radians, theta_edges)
                ax.pcolormesh(phi_grid, radius_grid, counts, cmap="magma",
                              norm=LogNorm(vmin=1, vmax=max(vmax, 2)), shading="auto")
                ax.set_theta_zero_location("E")
                ax.set_theta_direction(1)
                ax.set_thetamin(-180)
                ax.set_thetamax(180)
                ax.set_ylim(0, 90)
                ax.set_rlabel_position(135)
            else:
                ax.pcolormesh(theta_edges, phi_edges, counts.T, cmap="magma",
                              norm=LogNorm(vmin=1, vmax=max(vmax, 2)), shading="auto")
                ax.set_xlim(0, 90)
                ax.set_ylim(-180, 180)
                ax.grid(alpha=0.2)
                if col == 0:
                    ax.set_ylabel("Generated azimuth φ (deg)")
                if row == nrows - 1:
                    ax.set_xlabel("Polar angle θ (deg)")
            if row == 0:
                ax.set_title(heading, fontsize=10)
            ax.text(0.02, 0.95, f"pattern {category} · n={len(valid):,}", transform=ax.transAxes,
                    va="top", ha="left", fontsize=8,
                    bbox={"facecolor": "white", "alpha": 0.72, "edgecolor": "none"})
    fig.suptitle(
        f"{meta['basename']} · θ–φ sky coverage · geometry param {meta['param_set_id']}\n"
        f"plane efficiencies={','.join(f'{v:.3f}' for v in meta['efficiencies'])} · "
        f"ideal category is inferred from sidecar truth and STEP_2 geometry",
        fontsize=12,
    )
    fig.colorbar(
        ScalarMappable(norm=LogNorm(vmin=1, vmax=max(vmax, 2)), cmap="magma"),
        ax=axes.ravel().tolist(), label="Events per angular bin", shrink=0.86, pad=0.02,
    )
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def draw_error_maps(df: pd.DataFrame, meta: dict, output: Path, csv_path: Path) -> None:
    categories = sorted(df["tt_observed"].dropna().unique(), key=lambda x: (len(x), x))
    nrows = max(1, len(categories))
    fig, axes = plt.subplots(nrows, 2, figsize=(12, max(4, 2.5 * nrows)), squeeze=False,
                             constrained_layout=True)
    rows: list[dict] = []
    maxabs = []
    prepared = {}
    for category in categories:
        subset = df[df["tt_observed"].eq(category)].replace([np.inf, -np.inf], np.nan).dropna(
            subset=["theta_truth_deg", "phi_truth_deg", "theta_error_deg", "phi_error_deg"]
        )
        te, pe = subset["theta_truth_deg"], subset["phi_truth_deg"]
        counts, _, _ = np.histogram2d(te, pe, bins=(THETA_EDGES, PHI_EDGES))
        vals = {}
        for key, col in [("theta", "theta_error_deg"), ("phi", "phi_error_deg")]:
            sums, _, _ = np.histogram2d(te, pe, bins=(THETA_EDGES, PHI_EDGES), weights=subset[col])
            mean = np.divide(sums, counts, out=np.full_like(sums, np.nan), where=counts > 0)
            vals[key] = mean
            if np.isfinite(mean).any():
                maxabs.append(float(np.nanquantile(np.abs(mean), 0.98)))
        prepared[category] = (counts, vals)
        for key, col in [("theta", "theta_error_deg"), ("phi", "phi_error_deg")]:
            residual = subset[col]
            rows.append({
                "trigger": category, "n": len(subset), "error": key,
                "bias_deg": float(residual.mean()) if len(residual) else np.nan,
                "rms_deg": float(np.sqrt(np.mean(np.square(residual)))) if len(residual) else np.nan,
                "median_abs_deg": float(residual.abs().median()) if len(residual) else np.nan,
            })
    limit = max(float(np.median(maxabs)) if maxabs else 1.0, 1e-3)
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0.0, vmax=limit)
    image = None
    for row, category in enumerate(categories):
        counts, vals = prepared[category]
        for col, (key, title) in enumerate([("theta", "Mean θ error (deg)"), ("phi", "Mean wrapped φ error (deg)")]):
            ax = axes[row, col]
            image = ax.pcolormesh(THETA_EDGES, PHI_EDGES, vals[key].T, cmap="coolwarm", norm=norm, shading="auto")
            ax.set_xlim(0, 90)
            ax.set_ylim(-180, 180)
            ax.grid(alpha=0.15)
            ax.set_title(f"trigger {category} · {title} · n={int(counts.sum()):,}", fontsize=9)
            ax.set_xlabel("Generated θ (deg)")
            if col == 0:
                ax.set_ylabel("Generated φ (deg)")
    if image is not None:
        fig.colorbar(image, ax=axes.ravel().tolist(), label="Mean signed error (deg)", shrink=0.82)
    fig.suptitle(f"{meta['basename']} · angular reconstruction error by observed trigger", fontsize=12)
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)
    pd.DataFrame(rows).to_csv(csv_path, index=False, float_format="%.6g")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basename", default=DEFAULT_BASENAME, help="Simulation basename without extension")
    parser.add_argument("--output-dir", type=Path, default=HERE / "PLOTS")
    args = parser.parse_args()
    df, meta = load_and_join(args.basename)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = [
        args.output_dir / f"{args.basename}_sky_coverage_cartesian.png",
        args.output_dir / f"{args.basename}_sky_coverage_polar.png",
        args.output_dir / f"{args.basename}_angular_error_maps.png",
        args.output_dir / f"{args.basename}_angular_error_summary.csv",
        args.output_dir / f"{args.basename}_ideal_vs_observed_trigger_counts.csv",
    ]
    draw_sky_triptych(df, meta, outputs[0], polar=False)
    draw_sky_triptych(df, meta, outputs[1], polar=True)
    draw_error_maps(df, meta, outputs[2], outputs[3])
    (df.groupby(["tt_ideal", "tt_observed"], dropna=False).size()
       .rename("events").reset_index()
       .to_csv(outputs[4], index=False))
    ideal_all4 = int(df["tt_ideal"].eq("1234").sum())
    print(f"Joined events: {meta['joined_rows']:,}")
    print(f"Ideal geometric 1234 crossings in sidecar sample: {ideal_all4:,}")
    print(f"Observed trigger patterns: {', '.join(sorted(df['tt_observed'].unique()))}")
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
