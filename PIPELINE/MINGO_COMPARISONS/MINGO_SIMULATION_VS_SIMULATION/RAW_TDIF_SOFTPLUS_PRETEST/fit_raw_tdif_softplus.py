#!/usr/bin/env python3
"""Exploratory softplus-CDF fits to raw per-strip Tdif in one MINGO00 parquet."""

from __future__ import annotations

import argparse
import ast
import gc
import math
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import least_squares
from scipy.special import expit

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = next((p for p in SCRIPT_DIR.parents if (p / "CONTEXTUAL/CONFIG/config_paths.yaml").is_file()), None)
if REPO_ROOT is None:
    raise RuntimeError("Cannot discover repository root from this script")
DEFAULT_LAKE = REPO_ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00/STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE"
DEFAULT_OUTPUT = SCRIPT_DIR / "OUTPUT_SINGLE_FILE"
SIMULATION_PARAMS = REPO_ROOT / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/step_final_simulation_params.csv"
TT_COLUMN = "tt_task0_raw"
SELECTIONS = (
    ("tt1234_tt124_tt134", frozenset({1234, 124, 134})),
    ("plus_tt123_tt234", frozenset({1234, 124, 134, 123, 234})),
    ("all_plane_hits", None),
)
MAX_FIT_POINTS = 12_000
MAX_PLOT_POINTS = 30_000
TDIF_TO_X_MM_PER_NS = 200.0


def softplus_top_hat_cdf(x: np.ndarray, a: float, b: float, k: float) -> np.ndarray:
    """Stable difference-of-softplus CDF; x/a/b are ns, k is ns^-1."""
    x = np.asarray(x, dtype=float)
    if not (a < b and k > 0):
        raise ValueError("softplus top-hat parameters require a < b and k > 0")
    numerator = np.logaddexp(0.0, k * (x - a)) - np.logaddexp(0.0, k * (x - b))
    return np.clip(numerator / (k * (b - a)), 0.0, 1.0)


def softplus_top_hat_pdf(x: np.ndarray, a: float, b: float, k: float) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    if not (a < b and k > 0):
        raise ValueError("softplus top-hat parameters require a < b and k > 0")
    return (expit(k * (x - a)) - expit(k * (x - b))) / (b - a)


def fit_cdf(values: Iterable[float]) -> dict[str, object]:
    raw = np.asarray(values, dtype=float)
    sample = np.sort(raw[np.isfinite(raw)])
    n = int(sample.size)
    result: dict[str, object] = {"n": n, "status": "insufficient_data"}
    if n < 30:
        return result
    x_min, x_max = float(sample[0]), float(sample[-1])
    span = x_max - x_min
    if not np.isfinite(span) or span <= np.finfo(float).eps:
        result["status"] = "degenerate_data"
        return result
    indices = np.unique(np.linspace(0, n - 1, min(n, MAX_FIT_POINTS), dtype=np.int64))
    fit_x, empirical = sample[indices], (indices + 0.5) / n
    q10, q50, q90 = np.quantile(sample, [0.10, 0.50, 0.90])
    width0 = max(float(q90 - q10), span * 0.02)
    center0 = float((q10 + q90) / 2)
    lower = np.array([x_min - span, math.log(span * 1e-4), math.log(1e-4 / span)])
    upper = np.array([x_max + span, math.log(span * 10), math.log(1e4 / span)])
    initial = np.array([np.clip(center0, lower[0] + 1e-9 * span, upper[0] - 1e-9 * span),
                        np.clip(math.log(width0), lower[1] + 1e-8, upper[1] - 1e-8),
                        np.clip(math.log(max(4 / width0, 1 / span)), lower[2] + 1e-8, upper[2] - 1e-8)])

    def decode(parameters: np.ndarray) -> tuple[float, float, float]:
        center, width, k = float(parameters[0]), float(np.exp(parameters[1])), float(np.exp(parameters[2]))
        return center - width / 2, center + width / 2, k

    def residual(parameters: np.ndarray) -> np.ndarray:
        return softplus_top_hat_cdf(fit_x, *decode(parameters)) - empirical

    try:
        fit = least_squares(residual, initial, bounds=(lower, upper), method="trf", max_nfev=3000, x_scale="jac")
    except Exception as exc:
        result.update(status="optimizer_error", optimizer_message=str(exc))
        return result
    a, b, k = decode(fit.x)
    model = softplus_top_hat_cdf(sample, a, b, k)
    ecdf = (np.arange(n, dtype=float) + 1) / n
    errors = model - ecdf
    try:
        singular = np.linalg.svd(fit.jac, compute_uv=False)
        condition = float(singular[0] / singular[-1]) if singular[-1] > 0 else float("inf")
        covariance = np.linalg.pinv(fit.jac.T @ fit.jac)
        variance = float(np.sum(fit.fun**2) / max(fit.fun.size - 3, 1))
        log_k_se = float(np.sqrt(max(covariance[2, 2] * variance, 0)))
    except Exception:
        condition, log_k_se = float("inf"), float("nan")
    status = "fit_succeeded" if fit.success else "optimizer_failed"
    if not np.isfinite(condition) or condition > 1e8:
        status += ";poorly_conditioned"
    if not np.isfinite(log_k_se) or log_k_se > 1:
        status += ";k_weakly_constrained"
    result.update(status=status, optimizer_success=bool(fit.success), optimizer_message=str(fit.message),
                  a_ns=a, b_ns=b, k_per_ns=k, width_ns=b-a,
                  ks_statistic=float(np.max(np.abs(errors))), cdf_rmse=float(np.sqrt(np.mean(errors**2))),
                  cdf_cvm=float(np.mean(errors**2)), jacobian_condition=condition,
                  log_k_se_approx=log_k_se, x_min_ns=x_min, x_max_ns=x_max,
                  empirical_q10_ns=float(q10), empirical_median_ns=float(q50), empirical_q90_ns=float(q90),
                  sorted_values=sample)
    return result


def _strip_raw_tdif(frame: pd.DataFrame, plane: int, strip: int) -> tuple[np.ndarray, np.ndarray]:
    """Return one strip's raw Tdif, excluding rows where that strip has no charge hit."""
    tdif_name, qsum_name = f"p{plane}_s{strip}_tdif", f"p{plane}_s{strip}_qsum"
    missing = [name for name in (tdif_name, qsum_name) if name not in frame.columns]
    if missing:
        raise ValueError(f"Parquet is missing raw P{plane} S{strip} columns: {missing}")
    tdif = pd.to_numeric(frame[tdif_name], errors="coerce").to_numpy(dtype=float)
    qsum = pd.to_numeric(frame[qsum_name], errors="coerce").to_numpy(dtype=float)
    return tdif, np.isfinite(tdif) & np.isfinite(qsum) & (qsum > 0)


def _plot_results(results: dict[tuple[int, int, str], dict[str, object]], output: Path, *, mode: str, title_suffix: str) -> None:
    is_mm = mode == "offset_mm"
    scale = TDIF_TO_X_MM_PER_NS
    fig, axes = plt.subplots(16, 3, figsize=(18, 42), squeeze=False, sharex=False, sharey=(mode == "cdf"))
    selection_labels = ("TT 1234, 124, 134", "Previous + TT 123, 234", "All plane-hit events")
    for plane in range(1, 5):
        for strip in range(1, 5):
            row = (plane - 1) * 4 + strip - 1
            for col, (selection, _) in enumerate(SELECTIONS):
                ax = axes[row, col]
                result = results[(plane, strip, selection)]
                ax.set_title(selection_labels[col], fontsize=9)
                if result.get("optimizer_success"):
                    values = np.asarray(result["sorted_values"], dtype=float)
                    a, b, k = float(result["a_ns"]), float(result["b_ns"]), float(result["k_per_ns"])
                    if mode == "cdf":
                        step = max(1, int(np.ceil(len(values) / MAX_PLOT_POINTS)))
                        ax.plot(values[::step], (np.arange(0, len(values), step, dtype=float) + 1) / len(values), color="#315b7d", lw=1)
                        xx = np.linspace(values[0], values[-1], 500)
                        ax.plot(xx, softplus_top_hat_cdf(xx, a, b, k), color="#d95f02", lw=1.5)
                        ax.axvline(a, color="#27823b", ls="--", lw=0.9)
                        ax.axvline(b, color="#8d3c91", ls="--", lw=0.9)
                        ax.text(0.03, 0.95, f"P{plane} S{strip}, n={len(values):,}\na={a:.4g} ns, b={b:.4g} ns\nk={k:.4g} ns⁻¹, KS={result['ks_statistic']:.3g}", transform=ax.transAxes, va="top", fontsize=7)
                        if row == 0 and col == 0:
                            ax.plot([], [], color="#315b7d", label="Empirical CDF")
                            ax.plot([], [], color="#d95f02", label="Softplus fit")
                            ax.legend(fontsize=6, loc="lower right")
                        ylabel, xlabel = "Empirical CDF", "Raw strip Tdif (ns)"
                    else:
                        offset_ns = (a + b) / 2
                        if is_mm:
                            xdata = (values - offset_ns) * scale
                            xaxis = "Offset-corrected strip Tdif (mm)"
                            density_label = "Probability density (mm⁻¹)"
                            left, right = (a-offset_ns)*scale, (b-offset_ns)*scale
                        else:
                            xdata = values
                            xaxis = "Raw strip Tdif (ns)"
                            density_label = "Probability density (ns⁻¹)"
                            left, right = a, b
                        bins = int(np.clip(np.sqrt(len(values)), 35, 120))
                        ax.hist(xdata, bins=bins, density=True, histtype="step", color="#315b7d", lw=1.0)
                        if is_mm:
                            xx = np.linspace(xdata.min(), xdata.max(), 500)
                            pdf = softplus_top_hat_pdf(xx / scale + offset_ns, a, b, k) / scale
                        else:
                            xx = np.linspace(xdata.min(), xdata.max(), 500)
                            pdf = softplus_top_hat_pdf(xx, a, b, k)
                        ax.plot(xx, pdf, color="#d95f02", lw=1.4)
                        ax.axvline(left, color="#27823b", ls="--", lw=0.9)
                        ax.axvline(right, color="#8d3c91", ls="--", lw=0.9)
                        if is_mm:
                            ax.axvline(0, color="black", ls=":", lw=0.9)
                            note = f"P{plane} S{strip}, n={len(values):,}\noffset=(a+b)/2={offset_ns:.4g} ns\n= {offset_ns*scale:.4g} mm"
                        else:
                            note = f"P{plane} S{strip}, n={len(values):,}\na={a:.4g}, b={b:.4g} ns\nk={k:.4g} ns⁻¹"
                        ax.text(0.03, 0.95, note, transform=ax.transAxes, va="top", fontsize=7)
                        if row == 0 and col == 0:
                            ax.plot([], [], color="#315b7d", label="Data")
                            ax.plot([], [], color="#d95f02", label="Fitted PDF")
                            ax.legend(fontsize=6, loc="upper right")
                        ylabel, xlabel = density_label, xaxis
                else:
                    ax.text(0.5, 0.5, f"P{plane} S{strip}\n{result.get('status')}\nn={result.get('n', 0):,}", transform=ax.transAxes, ha="center", va="center")
                    ylabel = "Empirical CDF" if mode == "cdf" else ("Probability density (mm⁻¹)" if is_mm else "Probability density (ns⁻¹)")
                    xlabel = "Offset-corrected strip Tdif (mm)" if is_mm else "Raw strip Tdif (ns)"
                if col == 0:
                    ax.set_ylabel(ylabel)
                if row == 15:
                    ax.set_xlabel(xlabel)
                ax.grid(alpha=0.2)
    mode_title = {"cdf": "Empirical CDF and softplus fits", "pdf": "Raw strip Tdif histograms and softplus PDFs", "offset_mm": "Offset corrected strip Tdif converted to mm"}[mode]
    unit_note = "\nOffset is (a+b)/2 for each strip and selection; x = (Tdif − offset) × 200 mm/ns" if is_mm else ""
    fig.suptitle(f"MINGO00 per-strip Tdif: {mode_title}{unit_note}\n{title_suffix}", y=0.998, fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(output, dpi=170)
    plt.close(fig)


def _simulation_metadata(path: Path) -> dict[str, object]:
    meta: dict[str, object] = {"simulation_metadata_status": "unavailable"}
    if not SIMULATION_PARAMS.is_file():
        return meta
    params = pd.read_csv(SIMULATION_PARAMS, usecols=lambda c: c in {"file_name", "param_hash", "param_set_id", "efficiencies"}, dtype={"file_name": "string", "param_hash": "string"})
    basename = path.stem.removeprefix("postprocessed_")
    matching = params.loc[params["file_name"].fillna("").map(lambda v: Path(str(v)).stem == basename)]
    if len(matching) == 1:
        row = matching.iloc[0]
        meta.update(simulation_metadata_status="matched", simulation_param_set_id=row.get("param_set_id", ""), simulation_metadata_param_hash=str(row.get("param_hash", "")))
        try:
            efficiencies = ast.literal_eval(str(row.get("efficiencies", "")))
            if isinstance(efficiencies, (list, tuple)) and len(efficiencies) == 4:
                for plane, value in enumerate(efficiencies, 1):
                    meta[f"simulation_efficiency_p{plane}"] = float(value)
        except (ValueError, SyntaxError, TypeError):
            meta["simulation_metadata_status"] = "matched_efficiencies_unreadable"
    elif len(matching) > 1:
        meta["simulation_metadata_status"] = "ambiguous_file_metadata"
    return meta


def run(lake_dir: Path, output_dir: Path, input_file: Path | None = None) -> list[dict[str, object]]:
    available = sorted(lake_dir.glob("postprocessed_mi00*.parquet"))
    if not available:
        raise FileNotFoundError(f"No postprocessed_mi00*.parquet inputs found under {lake_dir}")
    selected = available[-1] if input_file is None else input_file.expanduser().resolve()
    if not selected.is_file() or not selected.name.startswith("postprocessed_mi00") or selected.suffix != ".parquet":
        raise ValueError(f"Expected an existing MINGO00 postprocessed Parquet, got {selected}")
    out = output_dir / selected.stem
    out.mkdir(parents=True, exist_ok=True)
    meta = _simulation_metadata(selected)
    expected = [TT_COLUMN] + [f"p{p}_s{s}_{c}" for p in range(1, 5) for s in range(1, 5) for c in ("tdif", "qsum")]
    names = set(pq.ParquetFile(selected).schema.names)
    identity_cols = [c for c in ("param_hash", "param_set_id") if c in names]
    frame = pd.read_parquet(selected, columns=expected + identity_cols)
    tt = pd.to_numeric(frame[TT_COLUMN], errors="coerce").to_numpy(dtype=float)
    tt_masks = {int(code): np.isfinite(tt) & (tt == code) for code in np.unique(tt[np.isfinite(tt)]).astype(int)}
    valid_tt = np.isfinite(tt)
    arrays: dict[tuple[int, int, str], np.ndarray] = {}
    results: dict[tuple[int, int, str], dict[str, object]] = {}
    rows: list[dict[str, object]] = []
    for plane in range(1, 5):
        for strip in range(1, 5):
            tdif, hit = _strip_raw_tdif(frame, plane, strip)
            for selection, allowed in SELECTIONS:
                select_mask = valid_tt if allowed is None else np.logical_or.reduce([tt_masks.get(code, np.zeros(len(frame), dtype=bool)) for code in allowed])
                values = tdif[select_mask & hit]
                key = (plane, strip, selection)
                arrays[key] = values
                fit = fit_cdf(values)
                fit.update(n=len(values), plane=plane, strip=strip, selection=selection)
                results[key] = fit
                rows.append({k: v for k, v in fit.items() if k != "sorted_values"})
                print(f"P{plane} S{strip} {selection}: n={len(values):,} status={fit.get('status')} a={fit.get('a_ns', float('nan')):.6g} b={fit.get('b_ns', float('nan')):.6g} k={fit.get('k_per_ns', float('nan')):.6g} ns^-1 KS={fit.get('ks_statistic', float('nan')):.4g}", flush=True)
    for column in identity_cols:
        unique = frame[column].dropna().astype(str).unique()
        meta[column] = unique[0] if len(unique) == 1 else "MIXED_OR_MISSING"
        meta[f"{column}_unique_count"] = len(unique)
    meta.update(file=selected.name, rows=len(frame), tt_column=TT_COLUMN)
    pd.DataFrame(rows).to_csv(out / "softplus_cdf_fit_summary.csv", index=False)
    pd.DataFrame([meta]).to_csv(out / "input_parquet_manifest.csv", index=False)
    title = [selected.name]
    efficiencies = [meta.get(f"simulation_efficiency_p{i}") for i in range(1, 5)]
    if all(value is not None for value in efficiencies):
        title.append(", ".join(f"P{i} ε={float(value):.4f}" for i, value in enumerate(efficiencies, 1)))
    if meta.get("simulation_param_set_id"):
        title.append(f"simulation param_set_id={meta['simulation_param_set_id']}")
    title_suffix = " | ".join(title)
    _plot_results(results, out / "raw_tdif_softplus_cdf_16x3.png", mode="cdf", title_suffix=title_suffix)
    _plot_results(results, out / "raw_tdif_softplus_pdf_16x3.png", mode="pdf", title_suffix=title_suffix)
    _plot_results(results, out / "raw_tdif_softplus_offset_corrected_mm_16x3.png", mode="offset_mm", title_suffix=title_suffix)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake-dir", type=Path, default=DEFAULT_LAKE, help="MINGO00 Stage-1 products Parquet lake")
    parser.add_argument("--input-file", type=Path, default=None, help="One postprocessed MINGO00 Parquet; defaults to newest basename")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT, help="Output root; one input-named subdirectory is created")
    args = parser.parse_args()
    run(args.lake_dir, args.output_dir, args.input_file)
    selected = args.input_file.name if args.input_file else sorted(args.lake_dir.glob("postprocessed_mi00*.parquet"))[-1].name
    print(f"Single input file: {selected}")
    print(f"Outputs written to {args.output_dir / Path(selected).stem}")


if __name__ == "__main__":
    main()
