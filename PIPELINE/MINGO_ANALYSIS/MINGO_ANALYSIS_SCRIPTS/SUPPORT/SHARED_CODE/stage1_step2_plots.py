"""Render acquisition-level Step 2 figures from published scientific statistics.

No event reconstruction, occupancy inference, fitting or independent estimators.
The caller owns scheduling, output location, and publication freshness.
"""
from __future__ import annotations

from pathlib import Path
import hashlib
import json
import re
import tempfile
import os

from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
import numpy as np

from .stage1_step2_activation import conditional_from_counts

FAMILIES = ("topology", "activation", "efficiency", "fit")


def _figure(title, size=(9, 5)):
    fig = Figure(figsize=size, layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    ax.set_title(title)
    return fig, ax


def _matrix(values, labels, title, *, probability=False):
    fig, ax = _figure(title, (10, 9))
    values = np.ma.masked_invalid(np.asarray(values, dtype=float))
    image = ax.imshow(values, vmin=0, vmax=1 if probability else None,
                      interpolation="nearest", aspect="equal")
    ax.set_xticks(range(len(labels)), labels, rotation=90, fontsize=7)
    ax.set_yticks(range(len(labels)), labels, fontsize=7)
    fig.colorbar(image, ax=ax, label="Conditional probability" if probability else "Events")
    return fig, ax


def _topology_figures(topology):
    labels = [str(x) for x in topology.get("plane_labels", [])]
    for stage, counts in topology.get("plane_counts", {}).items():
        fig, ax = _figure(f"Plane combinations: {stage}")
        ax.bar(labels, [counts.get(label, 0) for label in labels])
        ax.set(xlabel="Plane combination (0 = empty)", ylabel="Events")
        yield f"topology_{stage}", fig
    for name, counts in topology.get("migration_counts", {}).items():
        fig, ax = _matrix(counts, labels, f"Plane migration: {name}")
        ax.set(xlabel="After", ylabel="Before")
        yield f"migration_{name}", fig
    for name, item in topology.get("strip_patterns", {}).items():
        fig = Figure(figsize=(10, 7), layout="constrained")
        FigureCanvasAgg(fig)
        fig.suptitle(f"Strip activity: {name}")
        for plane, ax in enumerate(fig.subplots(2, 2).flat, 1):
            counts = item["per_plane_mask_counts"][str(plane)]
            ax.bar(range(16), [counts.get(str(i), 0) for i in range(16)])
            ax.set(title=f"Plane {plane}", xlabel="Four-bit strip mask", ylabel="Events")
            ax.set_xticks(range(16))
        yield f"strip_patterns_{name}", fig


def _activation_figures(activation, include_by_tt):
    labels = activation.get("labels", [])
    for variant in ("raw", "clean"):
        if variant not in activation:
            continue
        item = activation[variant]
        samples = [(variant, item["joint_counts"])]
        if include_by_tt:
            groups = {**item.get("by_tt", {}), **item.get("additional_plot_by_tt", {})}
            samples.extend((f"{variant}_tt{tt}", groups[str(tt)]["joint_counts"])
                           for tt in item.get("plot_tts", list(groups)))
        for name, counts in samples:
            fig, ax = _matrix(conditional_from_counts(counts), labels,
                              f"Channel activation: {name}", probability=True)
            ax.set(xlabel="Target channel j", ylabel="Reference channel i")
            yield f"activation_{name}", fig


def _number(value):
    if value is None or value == "":
        return np.nan
    return float(value)


def _efficiency_figures(result):
    if not result.get("efficiency_status", {}).get("available", False):
        return
    row = result.get("efficiency", {})
    for axis in ("x", "y", "theta", "phi"):
        unit = "deg" if axis in ("theta", "phi") else "mm"
        fig, ax = _figure(f"Track-based efficiency versus {axis}")
        available = False
        for plane in range(1, 5):
            prefix = f"efficiency_vector_p{plane}_{axis}_bin_"
            suffix = f"_center_{unit}"
            keys = sorted(k for k in row if k.startswith(prefix) and k.endswith(suffix))
            stems = [k[:-len(suffix)] for k in keys]
            if not stems:
                continue
            def values(field):
                return np.array([_number(row.get(f"{stem}_{field}")) for stem in stems])
            x, y = values(f"center_{unit}"), values("eff")
            den = values("n_denom")
            valid = np.isfinite(x) & np.isfinite(y) & (den > 0)
            if not valid.any():
                continue
            available = True
            y = np.where(valid, y, np.nan)
            line, = ax.plot(x, y, "o-", label=f"P{plane}")
            low, high = values("ci_low"), values("ci_high")
            ax.fill_between(x, low, high, where=valid & np.isfinite(low) & np.isfinite(high),
                            color=line.get_color(), alpha=0.15)
        if available:
            ax.set(xlabel=f"{axis} ({unit})", ylabel="Efficiency (fraction)", ylim=(0, 1.05))
            ax.legend()
            yield f"efficiency_{axis}", fig
    row = result.get("robust_efficiency", {})
    overall = np.array([_number(row.get(f"eff{p}_overall")) for p in range(1, 5)])
    robust = np.array([_number(row.get(f"eff{p}_robust")) for p in range(1, 5)])
    if np.isfinite(overall).any() or np.isfinite(robust).any():
        fig, ax = _figure("Track-based overall and robust efficiencies")
        planes = np.arange(1, 5)
        ax.bar(planes - .18, overall, width=.36, label="Overall")
        ax.bar(planes + .18, robust, width=.36, label="Robust")
        ax.set(xlabel="Plane", ylabel="Efficiency (fraction)", ylim=(0, 1.05), xticks=planes)
        ax.legend()
        yield "efficiency_robust", fig


def _fit_figures(counts):
    if counts:
        fig, ax = _figure("Track-fit populations")
        ax.bar([k.removeprefix("track_fit_") for k in counts], list(counts.values()))
        ax.set(ylabel="Events")
        yield "fit_counts", fig


def iter_acquisition_figures(result, families=FAMILIES, *, include_by_tt=False):
    """Yield named figures in scientific order; missing data produce no substitute plot."""
    families = set(families)
    if families - set(FAMILIES):
        raise ValueError(f"Unknown plot families: {sorted(families - set(FAMILIES))}")
    if "topology" in families:
        yield from _topology_figures(result.get("topology", {}))
    if "activation" in families:
        yield from _activation_figures(result.get("channel_activation", {}), include_by_tt)
    if "efficiency" in families:
        yield from _efficiency_figures(result)
    if "fit" in families:
        yield from _fit_figures(result.get("fit_counts", {}))


def render_acquisition_plots(result, output_dir, families=FAMILIES, *, include_by_tt=False):
    """Publish PNGs individually, atomically; do not modify the scientific result."""
    output = Path(output_dir)
    written = []
    for name, fig in iter_acquisition_figures(result, families, include_by_tt=include_by_tt):
        if not re.fullmatch(r"[A-Za-z0-9_]+", name):
            raise ValueError(f"Unsafe plot name: {name}")
        output.mkdir(parents=True, exist_ok=True)
        destination = output / f"{name}.png"
        with tempfile.NamedTemporaryFile(dir=output, suffix=".png", delete=False) as handle:
            temp = Path(handle.name)
        try:
            fig.savefig(temp, dpi=120, format="png")
            os.replace(temp, destination)
            written.append(destination)
        finally:
            temp.unlink(missing_ok=True)
            fig.clear()
    return written

def plot_revision(settings):
    digest = hashlib.sha256(Path(__file__).read_bytes())
    visual_settings = {key: settings[key] for key in ("families", "include_by_tt")}
    digest.update(json.dumps(visual_settings, sort_keys=True).encode())
    return digest.hexdigest()


def plot_signature(numerical_path, settings):
    return {"numerical_sha256": hashlib.sha256(Path(numerical_path).read_bytes()).hexdigest(),
            "renderer_revision": plot_revision(settings)}


def plots_current(output_dir, signature):
    output = Path(output_dir)
    try:
        record = json.loads((output / "manifest.json").read_text())
        return (record["signature"] == signature
                and all((output / name).is_file() for name in record["files"]))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def publish_plots(numerical_path, output_dir, settings, signature):
    """Render from JSON only; commit a separate manifest after all images succeed."""
    output = Path(output_dir)
    result = json.loads(Path(numerical_path).read_text())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output, prefix=".render-") as work:
        paths = render_acquisition_plots(result, work, settings["families"],
                                         include_by_tt=settings["include_by_tt"])
        if plot_signature(numerical_path, settings) != signature:
            raise RuntimeError("Numerical result changed during plotting")
        files = [path.name for path in paths]
        # Only retire files previously published by this renderer.
        try:
            old_files = json.loads((output / "manifest.json").read_text()).get("files", [])
        except (OSError, ValueError):
            old_files = []
        for path in paths:
            os.replace(path, output / path.name)
        for name in set(old_files) - set(files):
            if re.fullmatch(r"[A-Za-z0-9_]+\.png", name):
                (output / name).unlink(missing_ok=True)
        manifest = Path(work) / "manifest.json"
        manifest.write_text(json.dumps({"signature": signature, "files": files}) + "\n")
        os.replace(manifest, output / "manifest.json")
    return len(files)
