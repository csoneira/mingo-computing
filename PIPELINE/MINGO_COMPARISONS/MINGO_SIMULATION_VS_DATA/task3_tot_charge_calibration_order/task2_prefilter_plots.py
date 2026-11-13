"""Plots of coincidence charge before the Task-2 calibration filter river."""

from __future__ import annotations

from typing import Mapping

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D


CHANNELS = tuple((plane, strip) for plane in range(1, 5) for strip in range(1, 5))


def _positive(values) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    return values[np.isfinite(values) & (values > 0)]


def _log_edges(values, bins: int) -> np.ndarray:
    positive = [_positive(value) for value in values]
    positive = [value for value in positive if value.size]
    if not positive:
        return np.geomspace(1e-3, 1.0, max(2, bins + 1))
    pooled = np.concatenate(positive)
    low, high = float(np.min(pooled)), float(np.max(pooled))
    if high <= low:
        low = max(low / 1.1, np.finfo(float).tiny)
        high = high * 1.1
    return np.geomspace(low, high, max(2, bins + 1))


def _rate_density(values: np.ndarray, edges: np.ndarray, exposure_seconds: float) -> np.ndarray:
    counts, _ = np.histogram(_positive(values), bins=edges)
    return counts / (exposure_seconds * np.diff(edges))


def _draw_rate_hist(axis, values, edges, exposure_seconds, *, threshold, color="#2457a7"):
    density = _rate_density(np.asarray(values, dtype=float), edges, exposure_seconds)
    axis.stairs(np.where(density > 0, density, np.nan), edges, color=color, linewidth=1.3)
    # Set positive limits before adding reference lines so an empty sample does
    # not trigger log-scale autoscaling warnings.
    axis.set_xscale("log")
    axis.set_ylim(1e-8, 1.0)
    axis.set_yscale("log")
    if np.isfinite(threshold) and threshold > 0:
        axis.axvline(threshold, color="#c53030", linestyle="--", linewidth=1.2)
    axis.set_xlim(edges[0], edges[-1])
    axis.grid(alpha=0.2, which="both")


def _format_strip_figure(fig, axes, *, station, exposure_seconds, title, ylabel):
    for plane, strip in CHANNELS:
        axis = axes[plane - 1, strip - 1]
        axis.set_title(f"P{plane} · strip {strip}")
        if plane == 4:
            axis.set_xlabel("Calibrated strip charge [fC] · logarithmic bins")
        if strip == 1:
            axis.set_ylabel(ylabel)
    fig.suptitle(
        f"{title}\nMINGO{station:02d} coincidence data · exposure {exposure_seconds:g} s; "
        "red dashed line = per-strip crosstalk x90",
        fontsize=13,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))


def plot_prefilter_strip_charge_rate(
    strip_charge_fc: Mapping[tuple[int, int], np.ndarray],
    thresholds_fc: Mapping[tuple[int, int], float],
    *,
    station: int,
    coincidence_events: int,
    exposure_seconds: float,
    bins: int = 140,
):
    """All positive strip charges before Task-2 filters, shown as Hz/fC."""
    edges = _log_edges(strip_charge_fc.values(), bins)
    fig, axes = plt.subplots(4, 4, figsize=(15, 12), sharex=True, sharey=True)
    max_rate = 0.0
    for plane, strip in CHANNELS:
        axis = axes[plane - 1, strip - 1]
        values = np.asarray(strip_charge_fc.get((plane, strip), []), dtype=float)
        _draw_rate_hist(
            axis, values, edges, exposure_seconds,
            threshold=float(thresholds_fc.get((plane, strip), np.nan)),
        )
        density = _rate_density(values, edges, exposure_seconds)
        if np.any(density > 0):
            max_rate = max(max_rate, float(density.max()))
        axis.text(0.97, 0.91, f"N={_positive(values).size:,}", transform=axis.transAxes,
                  ha="right", va="top", fontsize=8)
    for axis in axes.ravel():
        if max_rate > 0:
            axis.set_ylim(max_rate * 1e-5, max_rate * 1.4)
        else:
            axis.text(0.5, 0.5, "No positive calibrated charge", transform=axis.transAxes,
                      ha="center", va="center", fontsize=8)
    _format_strip_figure(
        fig, axes, station=station, exposure_seconds=exposure_seconds,
        title=("Task-1-cleaned input before Task-2 filters · all calibrated strip charges\n"
               f"{coincidence_events:,} coincidence events; histogram = counts/s/ΔQ [Hz/fC]"),
        ylabel="Rate density [Hz/fC]",
    )
    return fig


def plot_prefilter_strip_charge_by_cluster_size(
    strip_charge_fc: Mapping[int, Mapping[tuple[int, int], np.ndarray]],
    thresholds_fc: Mapping[tuple[int, int], float],
    *,
    station: int,
    plane_event_counts: Mapping[tuple[int, int], int],
    exposure_seconds: float,
    bins: int = 140,
):
    """Per-strip spectra, retaining only strips above x90 in x90-sized clusters."""
    all_values = [value for size_values in strip_charge_fc.values() for value in size_values.values()]
    edges = _log_edges(all_values, bins)
    figures = {}
    for size in range(1, 5):
        fig, axes = plt.subplots(4, 4, figsize=(15, 12), sharex=True, sharey=True)
        max_rate = 0.0
        for plane, strip in CHANNELS:
            axis = axes[plane - 1, strip - 1]
            values = np.asarray(strip_charge_fc.get(size, {}).get((plane, strip), []), dtype=float)
            _draw_rate_hist(
                axis, values, edges, exposure_seconds,
                threshold=float(thresholds_fc.get((plane, strip), np.nan)),
            )
            density = _rate_density(values, edges, exposure_seconds)
            if np.any(density > 0):
                max_rate = max(max_rate, float(density.max()))
            axis.text(0.97, 0.91, f"N={_positive(values).size:,}", transform=axis.transAxes,
                      ha="right", va="top", fontsize=8)
        for axis in axes.ravel():
            if max_rate > 0:
                axis.set_ylim(max_rate * 1e-5, max_rate * 1.4)
            else:
                axis.text(0.5, 0.5, "No entries above x90", transform=axis.transAxes,
                          ha="center", va="center", fontsize=8)
        event_count = sum(int(plane_event_counts.get((plane, size), 0)) for plane in range(1, 5))
        _format_strip_figure(
            fig, axes, station=station, exposure_seconds=exposure_seconds,
            title=(f"Task-1-cleaned input before Task-2 filters · x90-defined cluster size {size}\n"
                   f"{event_count:,} plane-event entries; only above-x90 strips shown; "
                   "histogram = counts/s/ΔQ [Hz/fC]"),
            ylabel="Rate density [Hz/fC]",
        )
        figures[size] = fig
    return figures


def plot_prefilter_asymmetry_maps(
    samples: Mapping[int, Mapping[str, tuple[np.ndarray, np.ndarray]]],
    *,
    station: int,
    exposure_seconds: float,
    bins_x: int = 80,
    bins_y: int = 80,
):
    """Per-plane adjacent-pair asymmetry versus total plane charge, before/after x90."""
    all_totals = [
        _positive(samples[p][state][0])
        for p in range(1, 5) for state in ("before_x90", "after_x90")
        if p in samples
    ]
    all_totals = [values for values in all_totals if values.size]
    x_edges = _log_edges(all_totals, bins_x)
    y_edges = np.linspace(-2.0, 2.0, bins_y + 1)
    histograms = {}
    maximum = 0.0
    bin_area = np.diff(x_edges)[:, None] * np.diff(y_edges)[None, :]
    for plane in range(1, 5):
        for state in ("before_x90", "after_x90"):
            x, y = samples.get(plane, {}).get(state, (np.array([]), np.array([])))
            x, y = np.asarray(x, float), np.asarray(y, float)
            valid = np.isfinite(x) & (x > 0) & np.isfinite(y) & (y >= -2) & (y <= 2)
            counts = np.histogram2d(x[valid], y[valid], bins=(x_edges, y_edges))[0]
            density = counts / (exposure_seconds * bin_area)
            histograms[(plane, state)] = density
            if np.any(density > 0):
                maximum = max(maximum, float(density.max()))
    if maximum <= 0:
        maximum = 1.0
    norm = mpl.colors.LogNorm(vmin=max(maximum * 1e-5, 1e-12), vmax=maximum)
    fig, axes = plt.subplots(4, 2, figsize=(14, 16), sharex=True, sharey=True)
    mesh = None
    for plane in range(1, 5):
        for col, state in enumerate(("before_x90", "after_x90")):
            axis = axes[plane - 1, col]
            density = histograms[(plane, state)]
            mesh = axis.pcolormesh(
                x_edges, y_edges, np.ma.masked_less_equal(density.T, 0),
                cmap="viridis", norm=norm, shading="auto",
            )
            axis.set_xscale("log")
            axis.axhline(0, color="white", linestyle="--", linewidth=0.8)
            axis.set_title(
                f"Plane {plane} · "
                + ("before Task-2 filters" if col == 0 else "both pair strips above x90"),
                fontsize=9,
            )
            axis.grid(alpha=0.15, which="both")
            if plane == 4:
                axis.set_xlabel("Total plane charge [fC] · logarithmic bins")
            if col == 0:
                axis.set_ylabel(r"Adjacent-pair asymmetry $2(Q_1-Q_2)/(Q_1+Q_2)$")
    fig.suptitle(
        "Adjacent-strip charge asymmetry versus total plane charge\n"
        f"Task-1-cleaned input · MINGO{station:02d} coincidences · "
        "color = pair rate density [Hz/(fC·asymmetry)]",
        fontsize=13,
    )
    fig.subplots_adjust(left=0.1, right=0.88, bottom=0.06, top=0.94, hspace=0.3, wspace=0.12)
    if mesh is not None:
        cax = fig.add_axes([0.91, 0.18, 0.018, 0.64])
        fig.colorbar(mesh, cax=cax, label="Pair rate density [Hz/(fC·asymmetry)]")
    return fig


def plot_cluster_asymmetry_maps(
    samples: Mapping[int, Mapping[int, tuple[np.ndarray, np.ndarray]]],
    *,
    station: int,
    cluster_size: int,
    exposure_seconds: float,
    bins_x: int = 80,
    bins_y: int = 80,
):
    """Show x90-selected smiles for exact-size clusters, split by adjacent pair."""
    all_totals = [
        _positive(samples[plane][pair][0])
        for plane in range(1, 5) for pair in range(1, 4)
        if plane in samples and pair in samples[plane]
    ]
    all_totals = [values for values in all_totals if values.size]
    x_edges = _log_edges(all_totals, bins_x)
    y_edges = np.linspace(-2.0, 2.0, bins_y + 1)
    areas = np.diff(x_edges)[:, None] * np.diff(y_edges)[None, :]
    histograms = {}
    maximum = 0.0
    for plane in range(1, 5):
        for pair in range(1, 4):
            x, y = samples.get(plane, {}).get(pair, (np.array([]), np.array([])))
            x, y = np.asarray(x, float), np.asarray(y, float)
            valid = np.isfinite(x) & (x > 0) & np.isfinite(y) & (y >= -2) & (y <= 2)
            counts = np.histogram2d(x[valid], y[valid], bins=(x_edges, y_edges))[0]
            density = counts / (exposure_seconds * areas)
            histograms[(plane, pair)] = density
            if np.any(density > 0):
                maximum = max(maximum, float(density.max()))
    if maximum <= 0:
        maximum = 1.0
    norm = mpl.colors.LogNorm(vmin=max(maximum * 1e-5, 1e-12), vmax=maximum)
    fig, axes = plt.subplots(4, 3, figsize=(16, 16), sharex=True, sharey=True)
    mesh = None
    for plane in range(1, 5):
        for pair in range(1, 4):
            axis = axes[plane - 1, pair - 1]
            density = histograms[(plane, pair)]
            mesh = axis.pcolormesh(
                x_edges, y_edges, np.ma.masked_less_equal(density.T, 0),
                cmap="viridis", norm=norm, shading="auto",
            )
            axis.set_xscale("log")
            axis.axhline(0, color="white", linestyle="--", linewidth=0.8)
            axis.set_title(f"P{plane} · strips {pair}–{pair + 1}", fontsize=10)
            pair_values = samples.get(plane, {}).get(pair, ([], []))[0]
            axis.text(0.97, 0.95, f"N={len(pair_values):,}", transform=axis.transAxes,
                      ha="right", va="top", fontsize=8)
            axis.grid(alpha=0.15, which="both")
            if plane == 4:
                axis.set_xlabel("Total x90-selected plane charge [fC] · log bins")
            if pair == 1:
                axis.set_ylabel(r"Pair asymmetry $2(Q_i-Q_{i+1})/(Q_i+Q_{i+1})$")
    fig.suptitle(
        f"Charge-sharing smiles · exact x90-defined cluster size {cluster_size}\n"
        f"Task-1-cleaned input before Task-2 filters · MINGO{station:02d} coincidences · "
        "each column is a different adjacent strip pair · "
        "color = pair rate density [Hz/(fC·asymmetry)]",
        fontsize=13,
    )
    fig.subplots_adjust(left=0.1, right=0.88, bottom=0.06, top=0.94, hspace=0.3, wspace=0.12)
    if mesh is not None:
        cax = fig.add_axes([0.91, 0.18, 0.018, 0.64])
        fig.colorbar(mesh, cax=cax, label="Pair rate density [Hz/(fC·asymmetry)]")
    return fig


def plot_tdif_asymmetry_maps(
    samples: Mapping[int, Mapping[int, tuple[np.ndarray, np.ndarray, np.ndarray]]],
    *,
    station: int,
    cluster_size: int,
    exposure_seconds: float,
    tdif_limit_ns: float | None = None,
    subset: str = "all",
    bins_tdif: int = 90,
    bins_asymmetry: int = 80,
):
    """Plot pair charge asymmetry against mean and difference of calibrated TDIF.

    Each row is a plane. For each adjacent pair, the first panel uses the pair
    mean TDIF; the second block uses signed TDIF(left) - TDIF(right). The
    displayed TDIF range is symmetric and spans the pooled 99.5th percentile
    of absolute values; excluded tail counts are printed in each panel.
    """
    if subset not in {"all", "large", "central"}:
        raise ValueError("subset must be 'all', 'large', or 'central'")
    if subset != "all" and (tdif_limit_ns is None or not np.isfinite(tdif_limit_ns) or tdif_limit_ns <= 0):
        raise ValueError("large/central TDIF subsets require a positive tdif_limit_ns")

    modes = ("mean TDIF", "signed ΔTDIF")
    selected_samples = {}
    for plane in range(1, 5):
        for pair in range(1, 4):
            values = samples.get(plane, {}).get(pair, ([], [], []))
            mean_tdif, delta_tdif, asymmetry = (np.asarray(array, dtype=float) for array in values)
            left_tdif = mean_tdif + delta_tdif / 2.0
            right_tdif = mean_tdif - delta_tdif / 2.0
            valid_times = np.isfinite(left_tdif) & np.isfinite(right_tdif) & np.isfinite(asymmetry)
            if subset == "large":
                keep = valid_times & (
                    (np.abs(left_tdif) > tdif_limit_ns)
                    | (np.abs(right_tdif) > tdif_limit_ns)
                )
            elif subset == "central":
                keep = valid_times & (np.abs(left_tdif) <= tdif_limit_ns) & (np.abs(right_tdif) <= tdif_limit_ns)
            else:
                keep = valid_times
            selected_samples[(plane, pair)] = (
                mean_tdif[keep], delta_tdif[keep], asymmetry[keep]
            )

    pooled = [
        selected_samples[(plane, pair)][mode]
        for plane in range(1, 5)
        for pair in range(1, 4)
        for mode in (0, 1)
    ]
    pooled = [values[np.isfinite(values)] for values in pooled if values.size]
    abs_values = np.concatenate([np.abs(values) for values in pooled if values.size]) if pooled else np.array([])
    extent = float(np.quantile(abs_values, 0.995)) if abs_values.size else 1.0
    if not np.isfinite(extent) or extent <= 0:
        extent = 1.0
    tdif_edges = np.linspace(-extent, extent, bins_tdif + 1)
    asymmetry_edges = np.linspace(-2.0, 2.0, bins_asymmetry + 1)
    bin_area = np.diff(tdif_edges)[:, None] * np.diff(asymmetry_edges)[None, :]

    histograms = {}
    maximum = 0.0
    for plane in range(1, 5):
        for pair in range(1, 4):
            values = selected_samples[(plane, pair)]
            for mode_index, label in enumerate(modes):
                tdif = np.asarray(values[mode_index], dtype=float)
                asymmetry = np.asarray(values[2], dtype=float)
                valid = np.isfinite(tdif) & np.isfinite(asymmetry) & (asymmetry >= -2) & (asymmetry <= 2)
                in_range = valid & (tdif >= -extent) & (tdif <= extent)
                counts = np.histogram2d(
                    tdif[in_range], asymmetry[in_range],
                    bins=(tdif_edges, asymmetry_edges),
                )[0]
                density = counts / (exposure_seconds * bin_area)
                histograms[(plane, pair, mode_index)] = (
                    density, int(np.count_nonzero(in_range)),
                    int(np.count_nonzero(valid) - np.count_nonzero(in_range)),
                )
                if np.any(density > 0):
                    maximum = max(maximum, float(density.max()))

    if maximum <= 0:
        maximum = 1.0
    norm = mpl.colors.LogNorm(vmin=max(maximum * 1e-5, 1e-12), vmax=maximum)
    fig, axes = plt.subplots(4, 6, figsize=(22, 15), sharey=True)
    mesh = None
    for plane in range(1, 5):
        for pair in range(1, 4):
            for mode_index, mode_label in enumerate(modes):
                column = mode_index * 3 + pair - 1
                axis = axes[plane - 1, column]
                density, n_visible, n_outside = histograms[(plane, pair, mode_index)]
                mesh = axis.pcolormesh(
                    tdif_edges, asymmetry_edges,
                    np.ma.masked_less_equal(density.T, 0),
                    cmap="viridis", norm=norm, shading="auto",
                )
                axis.axvline(0, color="white", linestyle="--", linewidth=0.8, alpha=0.85)
                axis.axhline(0, color="white", linestyle=":", linewidth=0.8, alpha=0.85)
                axis.set_title(f"P{plane} · strips {pair}–{pair + 1}\n{mode_label}", fontsize=8)
                axis.text(
                    0.97, 0.95, f"N={n_visible:,}\nout={n_outside:,}",
                    transform=axis.transAxes, ha="right", va="top", fontsize=7,
                    color="white",
                )
                axis.set_xlim(-extent, extent)
                axis.set_ylim(-2, 2)
                axis.grid(alpha=0.12)
                if plane == 4:
                    axis.set_xlabel("Calibrated TDIF [ns]")
                if column == 0:
                    axis.set_ylabel(r"Charge asymmetry $2(Q_L-Q_R)/(Q_L+Q_R)$")

    subset_title = {
        "all": "all finite pair TDIF values",
        "large": f"either strip has |TDIF| > {tdif_limit_ns:g} ns",
        "central": f"both strips have |TDIF| ≤ {tdif_limit_ns:g} ns",
    }[subset]
    fig.suptitle(
        f"Charge asymmetry versus calibrated TDIF · exact x90 cluster size {cluster_size}\n"
        f"MINGO{station:02d} Task-1-cleaned coincidences before Task-2 filters; "
        f"{subset_title}; "
        "TDIF=(Tback−Tfront)/2−Task-2 offset; ΔTDIF=left−right; "
        "color=rate density [Hz/(ns·asymmetry)]",
        fontsize=13,
    )
    fig.subplots_adjust(left=0.07, right=0.91, bottom=0.07, top=0.92, hspace=0.34, wspace=0.22)
    if mesh is not None:
        cax = fig.add_axes([0.93, 0.18, 0.012, 0.64])
        fig.colorbar(mesh, cax=cax, label="Rate density [Hz/(ns·asymmetry)]")
    return fig


def plot_tsum_reference_and_strip_asymmetry(
    samples: Mapping[str, Mapping[str, object]],
    *,
    station: int,
    trigger: str,
    max_points_per_panel: int = 12000,
):
    """Show plane Tsum against the first active plane and adjacent-strip Tsum pairs.

    The first active plane is selected event-by-event from the charge-nonzero
    Task-1-cleaned input. Its plane Tsum is the reference for the other plane
    panels. The lower row compares adjacent strips using their Tsum average and
    the signed fractional asymmetry 2(Tsum_left-Tsum_right)/(Tsum_left+Tsum_right).
    No additional Tsum selection is applied.
    """
    fig, axes = plt.subplots(2, 4, figsize=(18, 8), sharex="row")
    cmap = plt.get_cmap("tab10")
    for plane in range(1, 5):
        axis = axes[0, plane - 1]
        x, y = samples["reference"][plane]
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        valid = np.isfinite(x) & np.isfinite(y)
        x, y = x[valid], y[valid]
        if x.size > max_points_per_panel:
            keep = np.random.default_rng(20261110 + plane).choice(
                x.size, max_points_per_panel, replace=False
            )
            x, y = x[keep], y[keep]
        if x.size:
            axis.scatter(x, y, s=3, alpha=0.16, color=cmap(plane - 1), rasterized=True)
            low = float(np.nanpercentile(np.concatenate((x, y)), 0.5))
            high = float(np.nanpercentile(np.concatenate((x, y)), 99.5))
            if high > low:
                axis.plot([low, high], [low, high], "k--", lw=0.9, label="equal Tsum")
                axis.set_xlim(low, high)
                axis.set_ylim(low, high)
            axis.text(
                0.03, 0.97, f"N={valid.sum():,}", transform=axis.transAxes,
                va="top", fontsize=8,
            )
        else:
            axis.text(0.5, 0.5, "No valid reference pairs", transform=axis.transAxes,
                      ha="center", va="center", fontsize=8)
        axis.set_title(f"Plane {plane} vs first active plane")
        axis.set_ylabel("Plane Tsum [ns]")
        axis.grid(alpha=0.2)

        axis = axes[1, plane - 1]
        for pair in range(1, 4):
            average, asymmetry = samples["pairs"][plane][pair]
            average = np.asarray(average, dtype=float)
            asymmetry = np.asarray(asymmetry, dtype=float)
            valid_pair = np.isfinite(average) & np.isfinite(asymmetry)
            average, asymmetry = average[valid_pair], asymmetry[valid_pair]
            if average.size > max_points_per_panel:
                keep = np.random.default_rng(20261200 + plane * 10 + pair).choice(
                    average.size, max_points_per_panel, replace=False
                )
                average, asymmetry = average[keep], asymmetry[keep]
            if average.size:
                axis.scatter(
                    average, asymmetry, s=3, alpha=0.16,
                    color=cmap((plane + pair) % 10), label=f"strips {pair}–{pair + 1}",
                    rasterized=True,
                )
        axis.axhline(0, color="black", lw=0.8, ls="--")
        axis.set_title(f"Plane {plane} · adjacent strips")
        axis.set_xlabel("Tsum average [ns]")
        axis.set_ylabel(r"Tsum asymmetry $2(T_L-T_R)/(T_L+T_R)$")
        axis.grid(alpha=0.2)
        if axis.collections:
            axis.legend(fontsize=7, loc="best", markerscale=2)

    axes[0, 0].set_xlabel("First active plane Tsum [ns]")
    fig.suptitle(
        f"Task-1-cleaned Tsum diagnostic · MINGO{station:02d} · acquisition TT {trigger}\n"
        "Reference = Tsum of the lowest-numbered plane with nonzero charge; "
        "no Tsum cut applied",
        fontsize=13,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    return fig


def plot_tsum_vs_tdif_pair_differences(
    samples: Mapping[int, Mapping[int, Mapping[str, np.ndarray]]],
    *,
    station: int,
    trigger: str,
    tsum_average_below_ns: float,
    tsum_absolute_asymmetry_below: float,
    central_percentile: float = 99.5,
    delta_tsum_xlim_ns: tuple[float, float] | None = None,
    max_abs_delta_tdif_ns: float | None = None,
):
    """Compare adjacent-pair ΔTsum and ΔTDIF, coloring by total pair charge."""
    if not 50 < central_percentile < 100:
        raise ValueError("central_percentile must be between 50 and 100")
    if delta_tsum_xlim_ns is not None:
        if (len(delta_tsum_xlim_ns) != 2 or not np.all(np.isfinite(delta_tsum_xlim_ns))
                or delta_tsum_xlim_ns[0] >= delta_tsum_xlim_ns[1]):
            raise ValueError("delta_tsum_xlim_ns must be an increasing finite pair")
    for name, value in (("max_abs_delta_tdif_ns", max_abs_delta_tdif_ns),):
        if value is not None and (not np.isfinite(value) or value <= 0):
            raise ValueError(f"{name} must be finite and positive")
    fig, axes = plt.subplots(4, 1, figsize=(10, 15), sharex=True, sharey=True)
    pair_markers = {1: "o", 2: "^", 3: "s"}
    all_charges = [
        np.asarray(data.get("total_charge_fc", []), dtype=float)
        for plane_data in samples.values() for data in plane_data.values()
    ]
    all_charges = [values[np.isfinite(values) & (values > 0)] for values in all_charges]
    all_charges = [values for values in all_charges if values.size]
    if all_charges:
        pooled_charge = np.concatenate(all_charges)
        color_norm = mpl.colors.LogNorm(
            vmin=max(float(np.nanpercentile(pooled_charge, 0.5)), np.finfo(float).tiny),
            vmax=max(float(np.nanpercentile(pooled_charge, 99.5)),
                     float(np.nanpercentile(pooled_charge, 0.5)) * 1.001),
        )
    else:
        color_norm = mpl.colors.LogNorm(vmin=1e-3, vmax=1.0)
    pooled_x, pooled_y = [], []
    meshes = []

    for plane in range(1, 5):
        axis = axes[plane - 1]
        for pair in range(1, 4):
            data = samples.get(plane, {}).get(pair, {})
            delta_tsum = np.asarray(data.get("delta_tsum_ns", []), dtype=float)
            delta_tdif = np.asarray(data.get("delta_tdif_ns", []), dtype=float)
            total_charge = np.asarray(data.get("total_charge_fc", []), dtype=float)
            asymmetry = np.asarray(data.get("tsum_asymmetry", []), dtype=float)
            valid = (
                np.isfinite(delta_tsum) & np.isfinite(delta_tdif)
                & np.isfinite(total_charge) & (total_charge > 0)
                & np.isfinite(asymmetry)
            )
            x, y, charge, asymmetry = (
                array[valid] for array in (delta_tsum, delta_tdif, total_charge, asymmetry)
            )
            if not x.size:
                continue
            pooled_x.append(x)
            pooled_y.append(y)
            mesh = axis.scatter(
                x, y, c=charge, cmap="viridis", norm=color_norm,
                marker=pair_markers[pair], s=8, alpha=0.45, linewidths=0,
                label=f"strips {pair}–{pair + 1}", rasterized=True,
            )
            meshes.append(mesh)
            tsum_average = np.asarray(data.get("tsum_average_ns", []), dtype=float)[valid]
            candidate = (
                (tsum_average < tsum_average_below_ns)
                & (np.abs(asymmetry) < tsum_absolute_asymmetry_below)
            )
            if np.any(candidate):
                axis.scatter(
                    x[candidate], y[candidate], marker="o", facecolors="none",
                    edgecolors="#d62728", s=30, linewidths=0.9,
                    label="Tsum warning region" if plane == 1 and pair == 1 else None,
                    rasterized=True,
                )
        axis.axvline(0, color="black", lw=0.7, ls="--")
        axis.axhline(0, color="black", lw=0.7, ls="--")
        axis.set_ylabel(f"P{plane}\nΔTDIF [ns]")
        axis.grid(alpha=0.18)
        if axis.collections:
            axis.legend(fontsize=8, loc="best", ncol=2)

    if pooled_x and pooled_y:
        all_x, all_y = np.concatenate(pooled_x), np.concatenate(pooled_y)
        x_limit = float(np.nanpercentile(np.abs(all_x), central_percentile))
        y_limit = float(np.nanpercentile(np.abs(all_y), central_percentile))
        x_lower, x_upper = -x_limit, x_limit
        if delta_tsum_xlim_ns is not None:
            x_lower, x_upper = map(float, delta_tsum_xlim_ns)
        if max_abs_delta_tdif_ns is not None:
            y_limit = min(y_limit, max_abs_delta_tdif_ns)
        if delta_tsum_xlim_ns is not None or (np.isfinite(x_limit) and x_limit > 0):
            for axis in axes:
                axis.set_xlim(x_lower, x_upper)
        if np.isfinite(y_limit) and y_limit > 0:
            for axis in axes:
                axis.set_ylim(-y_limit, y_limit)
        visible = (
            (all_x >= x_lower) & (all_x <= x_upper) & (np.abs(all_y) <= y_limit)
            if x_upper > x_lower and y_limit > 0 else np.ones(all_x.size, dtype=bool)
        )
        clipped = int(np.count_nonzero(~visible))
    else:
        x_limit = 0.0
        x_lower, x_upper = 0.0, 0.0
        y_limit = 0.0
        clipped = 0

    axes[-1].set_xlabel("Adjacent-strip ΔTsum = Tsum_left − Tsum_right [ns]")
    fig.supylabel("Adjacent-strip ΔTDIF = TDIF_left − TDIF_right [ns]")
    fig.suptitle(
        f"Adjacent-strip timing differences · MINGO{station:02d} · acquisition TT {trigger}\n"
        f"Color = pair total charge [fC]; red outline = Tsum average < {tsum_average_below_ns:g} ns "
        f"and |Tsum asymmetry| < {tsum_absolute_asymmetry_below:g}; "
        f"ΔTsum view [{x_lower:g}, {x_upper:g}] ns; central {central_percentile:g}% "
        f"ΔTDIF view ±{y_limit:g} ns "
        f"(off-range points={clipped:,})",
        fontsize=12,
    )
    fig.tight_layout(rect=(0.07, 0.02, 0.88, 0.92))
    if meshes:
        cax = fig.add_axes([0.90, 0.18, 0.018, 0.64])
        fig.colorbar(meshes[0], cax=cax, label="Total adjacent-pair charge [fC]")
    return fig


def plot_cluster2_tsum_filter_stages(
    samples: Mapping[int, Mapping[int, Mapping[str, np.ndarray]]],
    *,
    station: int,
    exposure_seconds: float,
    tdif_limit_ns: float,
    minimum_adjacent_charge_ratio: float,
    tsum_average_below_ns: float,
    tsum_absolute_asymmetry_below: float,
    delta_tsum_xlim_ns: tuple[float, float] = (-5.0, 5.0),
    tsum_asymmetry_ylim: tuple[float, float] = (-0.1, 0.1),
):
    """Show the sequential Task-2 study filters for exact two-strip pairs."""
    colors = {
        "x90": "#9aa0a6",
        "tdif": "#e69f00",
        "topology": "#7b61a8",
        "tsum": "#d62728",
        "ratio": "#1f77b4",
        "keep": "#2ca02c",
    }
    labels = {
        "x90": "fails per-strip x90 charge threshold",
        "tdif": "fails |TDIF| limit",
        "topology": "not exactly this 2-strip topology after x90/TDIF",
        "tsum": "Tsum warning: weaker strip zeroed",
        "ratio": "fails adjacent charge ratio",
        "keep": "survives all filters as cluster size 2",
    }
    visible_counts = {key: 0 for key in labels}
    for plane_samples in samples.values():
        for pair_samples in plane_samples.values():
            x = np.asarray(pair_samples.get("delta_tsum_ns", []), dtype=float)
            y = np.asarray(pair_samples.get("tsum_asymmetry", []), dtype=float)
            category = np.asarray(pair_samples.get("category", []), dtype=int)
            visible = (
                np.isfinite(x) & np.isfinite(y)
                & (x >= delta_tsum_xlim_ns[0]) & (x <= delta_tsum_xlim_ns[1])
                & (y >= tsum_asymmetry_ylim[0]) & (y <= tsum_asymmetry_ylim[1])
            )
            for code, key in enumerate(labels):
                visible_counts[key] += int(np.count_nonzero(visible & (category == code)))
    legend_text = {
        key: f"{label} (n={visible_counts[key]:,})"
        for key, label in labels.items()
    }
    fig, axes = plt.subplots(4, 3, figsize=(17, 16), sharex=True, sharey=True)
    total_clipped = 0
    for plane in range(1, 5):
        for pair in range(1, 4):
            axis = axes[plane - 1, pair - 1]
            data = samples.get(plane, {}).get(pair, {})
            x = np.asarray(data.get("delta_tsum_ns", []), dtype=float)
            y = np.asarray(data.get("tsum_asymmetry", []), dtype=float)
            category = np.asarray(data.get("category", []), dtype=int)
            valid = np.isfinite(x) & np.isfinite(y)
            clipped = valid & (
                (x < delta_tsum_xlim_ns[0]) | (x > delta_tsum_xlim_ns[1])
                | (y < tsum_asymmetry_ylim[0]) | (y > tsum_asymmetry_ylim[1])
            )
            total_clipped += int(np.count_nonzero(clipped))
            visible = valid & ~clipped

            # Shade the Tsum-rule region derived in (ΔTsum, asymmetry):
            # mean Tsum = ΔTsum/asymmetry < configured threshold and small |asymmetry|.
            y_positive = np.linspace(0.0, tsum_absolute_asymmetry_below, 100)
            y_negative = np.linspace(-tsum_absolute_asymmetry_below, 0.0, 100)
            boundary_positive = tsum_average_below_ns * y_positive
            boundary_negative = tsum_average_below_ns * y_negative
            axis.fill_betweenx(
                y_positive, delta_tsum_xlim_ns[0], boundary_positive,
                color=colors["tsum"], alpha=0.09, linewidth=0,
            )
            axis.fill_betweenx(
                y_negative, boundary_negative, delta_tsum_xlim_ns[1],
                color=colors["tsum"], alpha=0.09, linewidth=0,
            )
            axis.axhline(tsum_absolute_asymmetry_below, color=colors["tsum"], ls=":", lw=0.9)
            axis.axhline(-tsum_absolute_asymmetry_below, color=colors["tsum"], ls=":", lw=0.9)
            asym_line = np.linspace(tsum_asymmetry_ylim[0], tsum_asymmetry_ylim[1], 300)
            axis.plot(
                tsum_average_below_ns * asym_line, asym_line,
                color=colors["tsum"], ls="--", lw=1.0,
                label="mean Tsum = threshold" if plane == 1 and pair == 1 else None,
            )

            for code, key in enumerate(labels):
                selected = visible & (category == code)
                if np.any(selected):
                    label = legend_text[key] if plane == 1 and pair == 1 else None
                    axis.scatter(
                        x[selected], y[selected], s=10, alpha=0.65,
                        color=colors[key], edgecolors="none",
                        label=label, rasterized=True,
                    )
            axis.set_xlim(*delta_tsum_xlim_ns)
            axis.set_ylim(*tsum_asymmetry_ylim)
            axis.set_title(f"P{plane} · strips {pair}–{pair + 1} · N={valid.sum():,}", fontsize=9)
            if plane == 4:
                axis.set_xlabel("ΔTsum = Tsum_left − Tsum_right [ns]")
            if pair == 1:
                axis.set_ylabel("Tsum asymmetry 2(Tleft−Tright)/(Tleft+Tright)")
            axis.grid(alpha=0.18)

    fig.suptitle(
        f"Exact 2-strip candidates through Task-2 study filters · MINGO{station:02d}\n"
        f"Base: both strips pass per-channel x90 charge and |TDIF| ≤ {tdif_limit_ns:g} ns; "
        f"then Tsum veto (mean < {tsum_average_below_ns:g} ns, |asym| < "
        f"{tsum_absolute_asymmetry_below:g}) and charge ratio ≥ "
        f"{minimum_adjacent_charge_ratio:g}; exposure {exposure_seconds:g} s; "
        f"off-zoom pairs={total_clipped:,}",
        fontsize=12,
    )
    handles, legend_labels = axes[0, 0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, legend_labels, loc="lower center", ncol=3, fontsize=8, frameon=False)
    fig.supxlabel("ΔTsum [ns]", y=0.035)
    fig.tight_layout(rect=(0.04, 0.07, 1, 0.94))
    return fig


def plot_quality_cluster_charge_spectra(
    samples: Mapping[int, Mapping[int, Mapping[str, np.ndarray]]],
    *,
    station: int,
    trigger_basis: str,
    exposure_seconds: float,
    minimum_adjacent_charge_ratio: float,
    tdif_limit_ns: float,
    tsum_average_below_ns: float | None = None,
    tsum_absolute_asymmetry_below: float | None = None,
    selected_trigger_codes: tuple[str, ...] | None = None,
    bins: int = 90,
):
    """Plot quality-selected cluster-size spectra in plane-by-TT panels.

    Rows are planes, columns are trigger combinations, and each panel overlays
    contiguous cluster sizes 1–4. Values are rate densities in Hz/fC.
    """
    if exposure_seconds <= 0 or not np.isfinite(exposure_seconds):
        raise ValueError("exposure_seconds must be finite and positive")
    if not 0 < minimum_adjacent_charge_ratio <= 1:
        raise ValueError("minimum_adjacent_charge_ratio must be in (0, 1]")

    trigger_codes = sorted(
        {
            str(trigger)
            for plane_data in samples.values()
            for size_data in plane_data.values()
            for trigger, values in size_data.items()
            if np.asarray(values, dtype=float).size
        },
        key=lambda value: int(value),
    )
    if selected_trigger_codes is not None:
        selected = {str(code) for code in selected_trigger_codes}
        trigger_codes = [code for code in trigger_codes if code in selected]
    if not trigger_codes:
        trigger_codes = ["none"]
    fig, axes = plt.subplots(
        4,
        len(trigger_codes),
        figsize=(max(16, 2.3 * len(trigger_codes)), 15),
        sharex="row",
        sharey="row",
        squeeze=False,
    )
    colors = {1: "#2864a5", 2: "#e07a1f", 3: "#26934a", 4: "#ad3c8c"}
    handles = [
        Line2D([0], [0], color=colors[size], linewidth=1.6, label=f"{size} strip{'s' if size != 1 else ''}")
        for size in range(1, 5)
    ]
    any_entries = False

    for plane in range(1, 5):
        plane_data = samples.get(plane, {})
        all_values = [
            np.asarray(values, dtype=float)
            for size_data in plane_data.values()
            for values in size_data.values()
        ]
        edges = _log_edges(all_values, bins)
        max_density = 0.0
        panel_data = {}
        for trigger_index, trigger in enumerate(trigger_codes):
            for size in range(1, 5):
                values = np.asarray(
                    plane_data.get(size, {}).get(trigger, []), dtype=float
                )
                values = values[np.isfinite(values) & (values > 0)]
                counts, _ = np.histogram(values, bins=edges)
                density = counts / (exposure_seconds * np.diff(edges))
                panel_data[(trigger_index, size)] = (density, int(values.size))
                if density.size and np.any(density > 0):
                    max_density = max(max_density, float(density.max()))
                any_entries |= bool(values.size)

        for trigger_index, trigger in enumerate(trigger_codes):
            axis = axes[plane - 1, trigger_index]
            size_counts = []
            for size in range(1, 5):
                density, count = panel_data[(trigger_index, size)]
                size_counts.append(count)
                if count:
                    axis.stairs(
                        np.where(density > 0, density, np.nan),
                        edges,
                        color=colors[size],
                        linewidth=1.35,
                    )
            axis.set_xscale("log")
            axis.set_yscale("log")
            if max_density > 0:
                axis.set_ylim(max(max_density * 1e-5, 1e-8), max_density * 1.4)
            else:
                axis.set_ylim(1e-8, 1.0)
            if plane == 1:
                trigger_title = f"TT {trigger}" if trigger != "none" else "No qualified TTs"
                axis.set_title(trigger_title, fontsize=8, pad=3)
            axis.text(
                0.97,
                0.95,
                f"N={sum(size_counts):,}",
                transform=axis.transAxes,
                ha="right",
                va="top",
                fontsize=6,
            )
            axis.grid(alpha=0.18, which="both")
            if trigger_index == 0:
                axis.set_ylabel(f"P{plane}\nRate density [Hz/fC]")

    tsum_text = (
        f"Tsum candidate veto: average < {tsum_average_below_ns:g} ns and "
        f"|asymmetry| < {tsum_absolute_asymmetry_below:g}; "
        if tsum_average_below_ns is not None and tsum_absolute_asymmetry_below is not None
        else ""
    )
    title = (
        f"Plane charge by quality-selected cluster size · MINGO{station:02d}\n"
        f"Grouped by {trigger_basis}; per-strip x90 charge cut and |TDIF| ≤ {tdif_limit_ns:g} ns; "
        f"adjacent-pair charge ratio ≥ {minimum_adjacent_charge_ratio:g}; "
        f"{tsum_text}non-contiguous patterns and topology 0 omitted; "
        "columns=TT, curves=cluster size"
    )
    fig.suptitle(title, fontsize=13)
    fig.supxlabel("Quality-selected total plane charge [fC]", y=0.08)
    if handles:
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=4,
            fontsize=8,
            frameon=False,
        )
    elif not any_entries:
        fig.text(0.5, 0.5, "No quality-selected clusters", ha="center", va="center")
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.11, top=0.92, hspace=0.3, wspace=0.2)
    return fig


def plot_true_cluster_rate_summary(counts: np.ndarray, *, station: int, exposure_seconds: float):
    """Show observed x90-defined cluster-size event rates by plane."""
    counts = np.asarray(counts, dtype=int)
    rates = counts / exposure_seconds
    positive = rates[rates > 0]
    vmin = float(np.min(positive)) if positive.size else 1e-6
    vmax = float(np.max(positive)) if positive.size else 1.0
    norm = mpl.colors.LogNorm(vmin=max(vmin, vmax * 1e-5), vmax=max(vmax, vmin * 1.01))
    fig, axis = plt.subplots(figsize=(9, 6))
    mesh = axis.imshow(np.ma.masked_less_equal(rates, 0), cmap="viridis", norm=norm, aspect="auto")
    axis.set_xticks(range(4), labels=["1 strip", "2 strips", "3 strips", "4 strips"])
    axis.set_yticks(range(4), labels=[f"Plane {plane}" for plane in range(1, 5)])
    median = float(np.median(positive)) if positive.size else 0.0
    for plane in range(4):
        for size in range(4):
            color = "white" if rates[plane, size] > median else "black"
            axis.text(size, plane, f"N={counts[plane, size]:,}\n{rates[plane, size]:.3g} Hz",
                      ha="center", va="center", fontsize=9, color=color)
    axis.set_title(
        "MINGO coincidence events classified by calibrated per-strip x90\n"
        f"Task-1-cleaned input before Task-2 filters · exposure {exposure_seconds:g} s"
    )
    fig.colorbar(mesh, ax=axis, label="Cluster event rate [Hz]")
    fig.tight_layout()
    return fig
