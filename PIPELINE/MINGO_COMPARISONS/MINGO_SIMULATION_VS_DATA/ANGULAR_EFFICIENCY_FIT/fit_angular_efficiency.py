"""Exploratory real/MC angular efficiency fit using completed Essential Task 3.

No production writes, implicit sample discovery, target-inclusive track fits,
or magnitude-based reconstruction of activity. Explicit one-pair study.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import xlogy, xlog1py


def probability(theta_rad, epsilon0):
    """Normal-incidence parameter with the Digital Twin path-length law."""
    theta = np.asarray(theta_rad, dtype=float)
    if not np.isfinite(theta).all() or np.any((theta < 0) | (theta > np.pi / 2)):
        raise ValueError("Require finite downward zenith angles in radians")
    if not np.isfinite(epsilon0) or not 0 <= epsilon0 <= 1:
        raise ValueError("epsilon0 must be in [0, 1]")
    if epsilon0 == 1:
        return np.ones_like(theta)
    return -np.expm1(np.log1p(-epsilon0) / np.maximum(np.abs(np.cos(theta)), 1e-3))


def fit_efficiency(theta_rad, detected, *, min_tracks=100):
    """Event-wise Bernoulli MLE; profile likelihood interval for interior fits.

    The constant model has the same number of fitted parameters. Positive
    delta_aic favors the angular model; it is not a likelihood-ratio p-value.
    """
    theta = np.asarray(theta_rad, dtype=float)
    hit = np.asarray(detected)
    if theta.ndim != 1 or hit.shape != theta.shape or hit.dtype != bool:
        raise ValueError("Require aligned one-dimensional angles and boolean hits")
    probability(theta, .5)  # validate units/domain
    if type(min_tracks) is not int or min_tracks < 1:
        raise ValueError("min_tracks must be positive")
    n, k = len(hit), int(hit.sum())
    result = dict(n=n, k=k, observed=k/n if n else None, epsilon0=None,
                  ci95_low=None, ci95_high=None, log_likelihood=None,
                  constant_log_likelihood=None, delta_aic=None,
                  theta_min_deg=float(np.degrees(theta.min())) if n else None,
                  theta_max_deg=float(np.degrees(theta.max())) if n else None)
    if n < min_tracks:
        return {**result, "status": "insufficient_tracks"}
    if k in (0, n):
        # Boundary estimates are explicit, not artificially clipped to 0.001/0.999.
        return {**result, "status": "boundary", "epsilon0": float(k == n),
                "log_likelihood": 0., "constant_log_likelihood": 0., "delta_aic": 0.}
    w = 1 / np.maximum(np.abs(np.cos(theta)), 1e-3)
    wh = w[hit]
    wf = w[~hit].sum()

    def ll(lam):
        with np.errstate(divide="ignore", invalid="ignore"):
            return float(np.log(-np.expm1(-lam * wh)).sum() - lam * wf)

    def score(lam):
        with np.errstate(over="ignore", divide="ignore"):
            return float(np.sum(wh / np.expm1(lam * wh)) - wf)

    hi = 1.
    while score(hi) > 0:
        hi *= 2
    lam = brentq(score, np.finfo(float).tiny, hi, xtol=1e-13)
    best = ll(lam)
    # Nominal 95% profile interval (one parameter, asymptotic likelihood).
    cutoff = best - 1.920729410347062
    lower = brentq(lambda a: ll(a)-cutoff, 0., lam, xtol=1e-13)
    upper = max(hi, 2*lam)
    while ll(upper) > cutoff:
        upper *= 2
    upper = brentq(lambda a: ll(a)-cutoff, lam, upper, xtol=1e-13)
    constant = float(xlogy(k, k/n) + xlog1py(n-k, -k/n))
    return {**result, "status": "fit", "epsilon0": float(-np.expm1(-lam)),
            "ci95_low": float(-np.expm1(-lower)), "ci95_high": float(-np.expm1(-upper)),
            "log_likelihood": best, "constant_log_likelihood": constant,
            "delta_aic": 2*(best-constant)}


def trigger_sets(values):
    """Explicit coincidence OR of plane subsets, not trigger-code inference."""
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("Require explicit trigger combinations")
    combos = []
    for value in values:
        if not isinstance(value, str) or not value or any(c not in "1234" for c in value) or len(set(value)) != len(value):
            raise ValueError("Invalid trigger combination")
        combos.append(frozenset(int(c)-1 for c in value))
    return tuple(dict.fromkeys(combos))


def probe_selection(x, y, active, z, target, combos, *, halfwidth_mm=(100., 125.),
                    theta_max_deg=60., max_reference_residual_mm=None):
    """Return angles and original row indices using only three reference planes."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    active, z = np.asarray(active), np.asarray(z, dtype=float)
    half = np.asarray(halfwidth_mm, dtype=float)
    if (x.ndim != 2 or x.shape[1] != 4 or y.shape != x.shape or active.shape != x.shape
            or active.dtype != bool or z.shape != (4,) or not np.isfinite(z).all()
            or z[0] != 0 or np.any(np.diff(z) <= 0) or target not in range(4)):
        raise ValueError("Invalid four-plane inputs")
    if half.shape != (2,) or not np.isfinite(half).all() or np.any(half <= 0):
        raise ValueError("Require positive finite x/y fiducial halfwidths")
    if not np.isfinite(theta_max_deg) or not 0 < theta_max_deg <= 90:
        raise ValueError("Invalid maximum zenith angle")
    if max_reference_residual_mm is not None and (
            not np.isfinite(max_reference_residual_mm) or max_reference_residual_mm <= 0):
        raise ValueError("Invalid reference-only residual limit")
    refs = [p for p in range(4) if p != target]
    if combos is not None and not any(combo <= set(refs) for combo in combos):
        return None  # Trigger necessarily depends on the probe plane.
    ref_x, ref_y = x[:, refs], y[:, refs]
    eligible = active[:, refs].all(axis=1) & np.isfinite(ref_x).all(axis=1) & np.isfinite(ref_y).all(axis=1)
    ref_x, ref_y = ref_x[eligible], ref_y[eligible]
    zr = z[refs]
    dz = zr - zr.mean()
    sx, sy = ref_x @ dz / (dz @ dz), ref_y @ dz / (dz @ dz)
    mx, my = ref_x.mean(axis=1), ref_y.mean(axis=1)
    xp, yp = mx + sx*(z[target]-zr.mean()), my + sy*(z[target]-zr.mean())
    theta = np.arctan(np.hypot(sx, sy))
    selected = (np.isfinite(xp) & np.isfinite(yp) & np.isfinite(theta)
                & (np.abs(xp) <= half[0]) & (np.abs(yp) <= half[1])
                & (theta < np.radians(theta_max_deg)))
    if max_reference_residual_mm is not None:
        residual = np.hypot(ref_x-mx[:, None]-sx[:, None]*dz,
                            ref_y-my[:, None]-sy[:, None]*dz)
        selected &= (residual <= max_reference_residual_mm).all(axis=1)
    return theta[selected], np.flatnonzero(eligible)[selected]


def probe_sample(x, y, active, z, target, combos, *, halfwidth_mm=(100., 125.),
                 theta_max_deg=60., max_reference_residual_mm=None):
    """Fit reference tracks and measure target POS on the selected rows."""
    result = probe_selection(x, y, active, z, target, combos, halfwidth_mm=halfwidth_mm,
                             theta_max_deg=theta_max_deg,
                             max_reference_residual_mm=max_reference_residual_mm)
    if result is None:
        return None
    theta, rows = result
    return theta, np.asarray(active)[rows, target]


def bin_results(theta, hit, fit, edges_deg):
    """Wilson 95% intervals; model prediction averaged at actual event angles."""
    deg = np.degrees(theta)
    rows = []
    for lo, hi in zip(edges_deg[:-1], edges_deg[1:]):
        take = (deg >= lo) & (deg < hi)
        n = int(take.sum())
        k = int(hit[take].sum())
        row = dict(theta_low_deg=float(lo), theta_high_deg=float(hi), n=n, k=k,
                   mean_theta_deg=None, observed=None, wilson_low=None, wilson_high=None,
                   predicted=None, predicted_sd_count=None, standardized_residual=None)
        if n:
            q, z95 = k/n, 1.959963984540054
            den = 1+z95*z95/n
            center = (q+z95*z95/(2*n))/den
            half = z95*np.sqrt(q*(1-q)/n+z95*z95/(4*n*n))/den
            row.update(mean_theta_deg=float(deg[take].mean()), observed=q,
                       wilson_low=max(0., center-half), wilson_high=min(1., center+half))
            if fit["epsilon0"] is not None:
                p = probability(theta[take], fit["epsilon0"])
                sd = float(np.sqrt(np.sum(p*(1-p))))
                row.update(predicted=float(p.mean()), predicted_sd_count=sd,
                           standardized_residual=float((k-p.sum())/sd) if sd > 0 else None)
        rows.append(row)
    return rows


def _literal(value):
    return ast.literal_eval(value) if isinstance(value, str) else value


def read_sample(spec, *, simulation, max_rows, descriptive=False):
    """Read one explicitly identified completed acquisition and verify provenance."""
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import (
        CompletedAcquisition, IDENTITY, bit_support, masks,
    )
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import normalized_z
    import pyarrow.parquet as pq

    reader = CompletedAcquisition(spec["root"], spec["acquisition"], task=3)
    if (reader.station == "0") != simulation:
        raise ValueError("Real/MC station identity mismatch")
    path = reader.paths["listed"]
    if not 0 < pq.ParquetFile(path).metadata.num_rows <= max_rows:
        raise ValueError("Acquisition outside declared row bound")
    cols = (*IDENTITY, *(f"p{p}_{v}pos" for v in ("x", "y", "z") for p in range(1, 5)),
            "activity_4bit_pre", "activity_4bit_filter", "activity_4bit_pos")
    frame = reader.read("listed", cols)
    if frame.empty or not frame["acquisition_type"].eq(1).all():
        raise ValueError("Require nonempty coincidence population")
    _, _, pos = masks(frame, 3)
    active = bit_support(pos, 4)
    zrows = frame[[f"p{p}_zpos" for p in range(1, 5)]].to_numpy(dtype=float)
    z = normalized_z(zrows[0])
    if not np.all(zrows == z):
        raise ValueError("Mixed acquisition geometry")
    x = frame[[f"p{p}_xpos" for p in range(1, 5)]].to_numpy(dtype=float)
    y = frame[[f"p{p}_ypos" for p in range(1, 5)]].to_numpy(dtype=float)
    with path.open("rb") as stream:
        listed_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    provenance = dict(station=reader.station, acquisition=reader.name, rows=len(frame),
                      z_mm=z.tolist(), listed_sha256=listed_sha256)
    configured = None
    if simulation:
        registry = Path(spec["registry"]).resolve(strict=True)
        raw = registry.read_bytes()
        table = pd.read_csv(io.BytesIO(raw), dtype={"file_name": str, "param_hash": str})
        matched = table.loc[table["file_name"].eq(reader.name+".dat")]
        if len(matched) != 1:
            raise ValueError("Require exactly one registry row for this acquisition")
        row = matched.iloc[0]
        if (pd.isna(row["param_hash"]) or frame["param_hash"].isna().any()
                or not frame["param_hash"].eq(row["param_hash"]).all()):
            raise ValueError("Exact simulation acquisition/hash mismatch")
        rz = np.asarray([row[f"z_plane_{p}"] for p in range(1, 5)], dtype=float)
        if not np.isfinite(rz).all() or not np.allclose(rz-rz[0], z, rtol=0, atol=1e-9):
            raise ValueError("Registry geometry mismatch")
        triggers = _literal(row["trigger_combinations"])
        configured = np.asarray(_literal(row["efficiencies"]), dtype=float)
        if configured.shape != (4,) or not np.isfinite(configured).all() or np.any((configured < 0) | (configured > 1)):
            raise ValueError("Invalid configured simulation efficiencies")
        provenance.update(param_hash=str(row["param_hash"]), registry_sha256=hashlib.sha256(raw).hexdigest(),
                          configured_epsilon0=configured.tolist(), trigger_evidence="exact file_name + param_hash registry row")
    else:
        triggers = spec.get("trigger_combinations")
        if not descriptive:
            for key in ("trigger_evidence", "condition"):
                if not isinstance(spec.get(key), str) or not spec[key].strip():
                    raise ValueError(f"Real acquisition requires documented {key}")
        elif triggers is not None and not (isinstance(spec.get("trigger_evidence"), str)
                                          and spec["trigger_evidence"].strip()):
            raise ValueError("Do not supply guessed real trigger combinations")
        if triggers is None and not descriptive:
            raise ValueError("Real acquisition requires documented trigger combinations")
        provenance.update(trigger_evidence=spec.get("trigger_evidence"), condition=spec.get("condition"))
    combos = trigger_sets(triggers) if triggers is not None else None
    provenance["trigger_combinations"] = (["".join(str(p+1) for p in sorted(c)) for c in combos]
                                          if combos is not None else None)
    provenance["trigger_provenance"] = "declared" if combos is not None else "unknown"
    reader.verify_unchanged()
    return dict(x=x, y=y, active=active, z=z, combos=combos, configured=configured,
                provenance=provenance, reader=reader)


def plot_fit(fits, bins, output, theta_max, *, descriptive=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex=True, sharey=True)
    colors = {"real": "C0", "simulation": "C1"}
    for plane, ax in enumerate(axes.flat, 1):
        for label in ("real", "simulation"):
            fit = fits[(fits.dataset == label) & (fits.plane == plane)].iloc[0]
            rows = bins[(bins.dataset == label) & (bins.plane == plane) & (bins.n > 0)]
            if not rows.empty:
                vals = rows.observed.to_numpy(float)
                errors = np.maximum(0., np.vstack([vals-rows.wilson_low, rows.wilson_high-vals]))
                ax.errorbar(rows.mean_theta_deg, vals, yerr=errors, fmt="o", capsize=2,
                            color=colors[label], label=f"{label}, N={int(fit.n)}")
            if pd.notna(fit.epsilon0):
                deg = np.linspace(fit.theta_min_deg, fit.theta_max_deg, 300)
                ax.plot(deg, probability(np.radians(deg), fit.epsilon0), color=colors[label],
                        label=f"{label} fit e0={fit.epsilon0:.3f}")
                ax.axhline(fit.observed, color=colors[label], linestyle=":", alpha=.5)
            if pd.notna(fit.configured_epsilon0) and int(fit.n) > 0:
                deg = np.linspace(fit.theta_min_deg, fit.theta_max_deg, 300)
                ax.plot(deg, probability(np.radians(deg), fit.configured_epsilon0),
                        color=colors[label], linestyle="--", alpha=.6, label="MC input model")
        ax.set(title=f"Probe plane {plane}", xlim=(0, theta_max), ylim=(0, 1.025),
               xlabel="Reference-track zenith angle (deg)", ylabel="Conditional hit fraction")
        ax.grid(alpha=.2)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=8, loc="best")
    fig.suptitle("Conditional hit fractions: trigger/HV comparability NOT established\nDescriptive fits only, not intrinsic efficiencies" if descriptive else
                 "Angular efficiency: reconstructed real and simulated acquisitions")
    fig.tight_layout()
    fig.savefig(output, dpi=160)
    plt.close(fig)


def run(spec_path, output):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import fresh_output

    spec_path = Path(spec_path).resolve(strict=True)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    mode = spec.get("mode", "strict")
    if mode not in ("strict", "descriptive"):
        raise ValueError("mode must be strict or descriptive")
    descriptive = mode == "descriptive"
    max_rows = spec.get("max_rows_per_acquisition", 250000)
    min_tracks = spec.get("min_tracks", 100)
    if type(max_rows) is not int or max_rows <= 0 or type(min_tracks) is not int or min_tracks <= 0:
        raise ValueError("Require positive integer row limits")
    theta_max = float(spec.get("theta_max_deg", 60.))
    width = float(spec.get("bin_width_deg", 5.))
    if not np.isfinite([theta_max, width]).all() or not 0 < theta_max <= 90 or not 0 < width <= theta_max or theta_max/width > 180:
        raise ValueError("Invalid angular bins")
    interior = np.arange(0., theta_max, width)
    edges = np.r_[interior[interior < theta_max], theta_max]
    half = spec.get("fiducial_halfwidth_mm", [100., 125.])
    residual = spec.get("max_reference_residual_mm")
    output = fresh_output(output, spec_path, spec["real"]["root"], spec["simulation"]["root"],
                          spec["simulation"]["registry"], "/home/mingo/mingo-computing")
    samples = {label: read_sample(spec[label], simulation=label=="simulation", max_rows=max_rows, descriptive=descriptive)
               for label in ("real", "simulation")}
    if not np.allclose(samples["real"]["z"], samples["simulation"]["z"], rtol=0, atol=1e-9):
        raise ValueError("Real/simulated plane geometry differs")
    if not descriptive and set(samples["real"]["combos"]) != set(samples["simulation"]["combos"]):
        raise ValueError("Real/simulated declared trigger combinations differ")
    fits, bins = [], []
    for label, sample in samples.items():
        for target in range(4):
            probe = probe_sample(sample["x"], sample["y"], sample["active"], sample["z"],
                                 target, sample["combos"], halfwidth_mm=half,
                                 theta_max_deg=theta_max, max_reference_residual_mm=residual)
            configured = float(sample["configured"][target]) if sample["configured"] is not None else None
            if probe is None:
                theta, hit = np.array([], dtype=float), np.array([], dtype=bool)
                fit = fit_efficiency(theta, hit, min_tracks=min_tracks)
                fit["status"] = "probe_required_by_trigger"
            else:
                theta, hit = probe
                fit = fit_efficiency(theta, hit, min_tracks=min_tracks)
            info = dict(dataset=label, plane=target+1, acquisition=sample["provenance"]["acquisition"],
                        comparison_mode=mode, trigger_provenance=sample["provenance"]["trigger_provenance"])
            fit["configured_epsilon0"] = configured
            fit["occupied_angle_bins"] = int(np.count_nonzero(np.histogram(np.degrees(theta), bins=edges)[0]))
            fits.append({**info, **fit})
            bins.extend({**info, **row} for row in bin_results(theta, hit, fit, edges))
    for sample in samples.values():
        sample["reader"].verify_unchanged()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    fit_table, bin_table = pd.DataFrame(fits), pd.DataFrame(bins)
    fit_table.to_csv(output/"fits.csv", index=False)
    bin_table.to_csv(output/"angular_bins.csv", index=False)
    plot_fit(fit_table, bin_table, output/"angular_efficiency.png", theta_max, descriptive=descriptive)
    checkout = next(p.parent for p in Path(__file__).resolve().parents if p.name == "PIPELINE")
    revision = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    (output/"study.json").write_text(json.dumps({
        "source_revision": revision, "comparison_mode": mode, "input_spec": spec, "effective_selection": {
            "fiducial_halfwidth_mm": half, "theta_max_deg": theta_max, "bin_width_deg": width,
            "max_reference_residual_mm": residual, "min_tracks": min_tracks, "max_rows_per_acquisition": max_rows},
        "samples": {label: item["provenance"] for label, item in samples.items()},
        "estimator": "Task3 POS conditional probe; three other planes define theta and fiducial",
        "limitations": ("Trigger/HV comparability NOT established; descriptive conditional hit fractions only. " if descriptive else "") +
            "Offline reference trigger proxy, reconstructed angles, selection and within-acquisition correlations; not intrinsic efficiency measurement."
    }, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(fit_table.to_string(index=False))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.spec, args.output)


if __name__ == "__main__":
    main()
