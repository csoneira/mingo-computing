"""Task 4 diagnostic rendering, independent of reconstruction and runtime state.

The caller supplies histogram limits and a finish callback for plot publication.
These functions only read the event table.
"""

import numpy as np
import matplotlib.pyplot as plt


def plot_ts_with_side_hist(df, columns, time_col, title, width_ratios=(3, 1), *, hist_params, finish):
    """Plot time series with side histograms for each column."""
    if df.empty:
        return
    n_vars = len(columns)
    fig, axes = plt.subplots(
        n_vars, 2, figsize=(14, 2.2 * n_vars),
        gridspec_kw={"width_ratios": width_ratios},
        sharex="col"
    )
    if n_vars == 1:
        axes = np.array([axes])
    for row_idx, col in enumerate(columns):
        ts_ax, hist_ax = axes[row_idx]
        if col not in df.columns:
            ts_ax.set_visible(False)
            hist_ax.set_visible(False)
            continue
        series = df[col].dropna()
        series = series[np.isfinite(series)]
        if series.empty:
            ts_ax.set_visible(False)
            hist_ax.set_visible(False)
            continue
        ts_ax.plot(df[time_col], df[col], ".", ms=1, alpha=0.8)
        ts_ax.set_ylabel(col)
        ts_ax.grid(True, alpha=0.3)
        bins, hist_range = hist_params(series, max_bins=50)
        if bins is None:
            hist_ax.set_visible(False)
            continue
        hist_ax.hist(
            series,
            bins=bins,
            range=hist_range,
            orientation="horizontal",
            color="C1",
            alpha=0.8,
        )
        # Let each histogram choose its own x-limits so peaks don't compress other panels
        hist_ax.set_autoscale_on(True)
        hist_ax.autoscale_view()
        hist_ax.set_xlabel("count")
        hist_ax.grid(True, alpha=0.2)
    axes[-1, 0].set_xlabel(time_col)
    plt.suptitle(title, fontsize=12)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    finish(fig, title)
    plt.close(fig)


def plot_residuals_ts_hist(df, prefixes, time_col, title, *, hist_params, finish):
    """
    Plot residuals (usual and external variants) per plane with side histograms.
    *prefixes* is a list of (label, usual_prefix, ext_prefix) tuples.
    Each residual type gets its own column; rows are planes.
    """
    planes = [1, 2, 3, 4]
    n_cols = len(prefixes)
    fig, axes = plt.subplots(
        len(planes), n_cols * 2,
        figsize=(6 * n_cols, 2.0 * len(planes)),
        gridspec_kw={"width_ratios": sum([[3, 1] for _ in range(n_cols)], [])},
        sharex="col"
    )
    axes = np.atleast_2d(axes)
    axes = axes.reshape(len(planes), n_cols * 2)
    for row_idx, plane in enumerate(planes):
        for col_idx, (label, plane_prefix, ext_prefix) in enumerate(prefixes):
            ts_ax = axes[row_idx, col_idx * 2]
            hist_ax = axes[row_idx, col_idx * 2 + 1]
            col_usual = f"{plane_prefix}{plane}"
            col_ext = f"{ext_prefix}{plane}"
            if col_usual not in df.columns or col_ext not in df.columns:
                ts_ax.set_visible(False)
                hist_ax.set_visible(False)
                continue
            sub = df[[time_col, col_usual, col_ext]].dropna()
            # Drop rows where both residuals are zero (no data)
            sub = sub[(sub[col_usual] != 0) | (sub[col_ext] != 0)]
            if sub.empty:
                ts_ax.set_visible(False)
                hist_ax.set_visible(False)
                continue
            # Plot external first, then usual on top (usual narrower)
            ts_ax.plot(sub[time_col], sub[col_ext], ".", ms=1, label=f"{label}_ext", alpha=0.6)
            ts_ax.plot(sub[time_col], sub[col_usual], ".", ms=1, label=f"{label}", alpha=0.9)
            if col_idx == 0:
                ts_ax.set_ylabel(f"P{plane}")
            ts_ax.grid(True, alpha=0.3)
            ts_ax.legend(fontsize="x-small")
            ext_series = sub[col_ext][np.isfinite(sub[col_ext])]
            usual_series = sub[col_usual][np.isfinite(sub[col_usual])]
            ext_bins, ext_range = hist_params(ext_series, max_bins=50)
            usual_bins, usual_range = hist_params(usual_series, max_bins=50)
            if ext_bins is not None:
                hist_ax.hist(
                    ext_series,
                    bins=ext_bins,
                    range=ext_range,
                    orientation="horizontal",
                    alpha=0.5,
                    label=f"{label}_ext",
                )
            if usual_bins is not None:
                hist_ax.hist(
                    usual_series,
                    bins=usual_bins,
                    range=usual_range,
                    orientation="horizontal",
                    alpha=0.8,
                    label=f"{label}",
                )
            hist_ax.set_xlabel("count")
            hist_ax.grid(True, alpha=0.2)
    axes[-1, 0].set_xlabel(time_col)
    plt.suptitle(title, fontsize=12)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    finish(fig, title)
    plt.close(fig)


def plot_ts_err_with_hist(df, base_cols, time_col, title, *, hist_params, finish):
    """Plot combined data: data TS+hist and error TS+hist (4 columns per variable)."""
    if df.empty:
        return
    n_vars = len(base_cols)
    fig, axes = plt.subplots(
        n_vars, 4, figsize=(18, 2.2 * n_vars),
        gridspec_kw={"width_ratios": [3, 1, 3, 1]},
        sharex="col"
    )
    if n_vars == 1:
        axes = np.array([axes])
    for idx, col in enumerate(base_cols):
        ts_ax, hist_ax, ts_err_ax, hist_err_ax = axes[idx]
        if col not in df.columns:
            for ax in (ts_ax, hist_ax, ts_err_ax, hist_err_ax):
                ax.set_visible(False)
            continue
        value_mask = df[col].notna() & np.isfinite(df[col].to_numpy(dtype=float, copy=False))
        plot_df = df.loc[value_mask, [time_col, col]].copy()
        series = plot_df[col]
        if series.empty:
            for ax in (ts_ax, hist_ax, ts_err_ax, hist_err_ax):
                ax.set_visible(False)
            continue
        err_col = f"{col}_err"
        err_series = None
        yerr = None
        if err_col in df.columns:
            err_mask = df[err_col].notna() & np.isfinite(df[err_col].to_numpy(dtype=float, copy=False))
            err_plot_df = df.loc[value_mask & err_mask, [time_col, col, err_col]].copy()
            if not err_plot_df.empty:
                err_series = err_plot_df[err_col]
                yerr = err_series.abs()
                ts_ax.errorbar(err_plot_df[time_col], err_plot_df[col], yerr=yerr, fmt=".", ms=1, alpha=0.85)
            else:
                ts_ax.plot(plot_df[time_col], plot_df[col], ".", ms=1, alpha=0.85)
        else:
            ts_ax.plot(plot_df[time_col], plot_df[col], ".", ms=1, alpha=0.85)
        ts_ax.set_ylabel(col)
        ts_ax.grid(True, alpha=0.3)
        bins, hist_range = hist_params(series, max_bins=50)
        if bins is not None:
            hist_ax.hist(
                series,
                bins=bins,
                range=hist_range,
                orientation="horizontal",
                color="C2",
                alpha=0.8,
            )
        hist_ax.set_xlabel("count")
        hist_ax.grid(True, alpha=0.2)
        if err_series is not None and not err_series.empty:
            ts_err_ax.plot(err_plot_df[time_col], err_series, ".", ms=1, alpha=0.8, label=f"{col}_err")
            ts_err_ax.grid(True, alpha=0.3)
            ts_err_ax.legend(fontsize="x-small")
            err_bins, err_range = hist_params(err_series, max_bins=50)
            if err_bins is not None:
                hist_err_ax.hist(
                    err_series,
                    bins=err_bins,
                    range=err_range,
                    orientation="horizontal",
                    color="C4",
                    alpha=0.7,
                )
            hist_err_ax.set_autoscale_on(True)
            hist_err_ax.autoscale_view()
            hist_err_ax.set_xscale("log")
            hist_err_ax.set_xlabel("count")
            hist_err_ax.grid(True, alpha=0.2)
        else:
            ts_err_ax.set_visible(False)
            hist_err_ax.set_visible(False)
    axes[-1, 0].set_xlabel(time_col)
    axes[-1, 2].set_xlabel(time_col)
    plt.suptitle(title, fontsize=12)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    finish(fig, title)
    plt.close(fig)
