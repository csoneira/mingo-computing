"""Read-only Task 2 diagnostic rendering.

Input populations and configured cut limits are supplied explicitly. The
entry point retains figure publication and all production/calibration decisions.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from .reconstruction_activity import reconstructible_strip_activity


def strip_observable_populations(df: pd.DataFrame, plane: int, strip: int, variable: str):
    """Select finite candidate and accepted values by bit masks, including zero."""
    if plane not in range(1, 5) or strip not in range(1, 5):
        raise ValueError("Invalid plane or strip")
    bit = 1 << (4 * (plane - 1) + strip - 1)
    populations = []
    for mask_column, suffix in (("pre_strip_activity", "cal"), ("pos_strip_activity", "task2")):
        if mask_column not in df or df[mask_column].dtype != np.uint16:
            raise ValueError(f"Task 2 plotting requires {mask_column} as uint16")
        activity = (reconstructible_strip_activity(df) if suffix == "cal"
                    else df[mask_column].to_numpy())
        values = pd.to_numeric(df[f"p{plane}_s{strip}_{variable}_{suffix}"], errors="coerce").to_numpy(dtype=float)
        populations.append(values[((activity & bit) != 0) & np.isfinite(values)])
    return tuple(populations)


def render_strip_input_output(df: pd.DataFrame, limits: dict):
    """Overlay candidate calibrated and accepted strip measurements."""
    variables = ("qsum", "qdif", "tsum", "tdif")
    fig, axes = plt.subplots(4, 16, figsize=(32, 10), squeeze=False)
    plotted = 0
    for row_index, variable in enumerate(variables):
        for plane in range(1, 5):
            for strip in range(1, 5):
                column_index = (plane - 1) * 4 + strip - 1
                ax = axes[row_index, column_index]
                input_column = f"p{plane}_s{strip}_{variable}_cal"
                output_column = f"p{plane}_s{strip}_{variable}_task2"
                if input_column not in df.columns or output_column not in df.columns:
                    ax.text(0.5, 0.5, "missing", ha="center", va="center", transform=ax.transAxes)
                    continue
                before, after = strip_observable_populations(df, plane, strip, variable)
                if before.size == 0 and after.size == 0:
                    ax.text(0.5, 0.5, "no candidate or accepted data", ha="center", va="center", transform=ax.transAxes)
                    continue
                if after.size == 0:
                    ax.text(0.98, 0.85, "no accepted data", ha="right", va="top", transform=ax.transAxes, fontsize=6)
                reference = after if after.size else before
                lo, hi = (float(value) for value in np.quantile(reference, [0.005, 0.995]))
                if lo == hi:
                    padding = max(abs(lo) * 0.05, 0.5)
                    lo, hi = lo - padding, hi + padding
                bins = np.linspace(lo, hi, 61)
                ax.hist(before, bins=bins, histtype="step", linewidth=0.9, color="0.45", label="calibrated input")
                ax.hist(after, bins=bins, histtype="step", linewidth=1.0, color="tab:blue", label="Task-2 accepted")
                if variable == "qsum":
                    cut_bounds = (limits["q_sum_sum_left"], limits["q_sum_sum_right"])
                elif variable == "qdif":
                    cut = abs(float(limits["q_dif_sum_threshold"]))
                    cut_bounds = (-cut, cut)
                elif variable == "tsum":
                    cut_bounds = (limits["t_sum_sum_left"], limits["t_sum_sum_right"])
                else:
                    cut = abs(float(limits["t_dif_sum_threshold"]))
                    cut_bounds = (-cut, cut)
                for cut_index, cut_bound in enumerate(cut_bounds):
                    if cut_bound is not None and np.isfinite(float(cut_bound)):
                        ax.axvline(
                            float(cut_bound),
                            color="tab:red",
                            linestyle="--",
                            linewidth=0.9,
                            alpha=0.9,
                            label="same-strip limit" if plotted == 0 and cut_index == 0 else None,
                        )
                ax.set_yscale("log")
                if row_index == 0:
                    ax.set_title(f"P{plane} S{strip}", fontsize=8)
                if column_index == 0:
                    ax.set_ylabel(f"{variable}\ncounts", fontsize=8)
                if row_index == 3:
                    ax.set_xlabel(variable, fontsize=7)
                if plotted == 0:
                    ax.legend(fontsize=6)
                plotted += 1
    fig.suptitle("Task 2 calibrated strip inputs and accepted outputs (activity-selected finite values)")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    return fig


def render_strip_pair_cut_limits(payloads: dict[str, pd.DataFrame], limits_by_relation: dict):
    """Show pairwise Task-2 filter observables with their configured limits."""
    metric_specs = (
        ("q_sum_sum", "Q_sum mean", "q_sum_sum_left", "q_sum_sum_right"),
        ("q_sum_dif", "Q_sum difference", "q_sum_dif_threshold", None),
        ("q_dif_sum", "Q_dif mean", "q_dif_sum_threshold", None),
        ("q_dif_dif", "Q_dif difference", "q_dif_dif_threshold", None),
        ("t_sum_sum", "T_sum mean", "t_sum_sum_left", "t_sum_sum_right"),
        ("t_sum_dif", "T_sum difference", "t_sum_dif_threshold", None),
        ("t_dif_sum", "T_dif mean", "t_dif_sum_threshold", None),
        ("t_dif_dif", "T_dif difference", "t_dif_dif_threshold", None),
    )
    relations = (("same_plane", "Same-plane strip pairs"), ("any", "Cross-plane strip pairs"))
    fig, axes = plt.subplots(2, 8, figsize=(24, 7), squeeze=False)
    plotted = 0
    for row_index, (relation, relation_label) in enumerate(relations):
        payload = payloads.get(relation, pd.DataFrame())
        limits = limits_by_relation[relation]
        for col_index, (column, label, low_key, high_key) in enumerate(metric_specs):
            ax = axes[row_index, col_index]
            ax.set_title(label, fontsize=8)
            if payload.empty or column not in payload.columns:
                ax.text(0.5, 0.5, "no pair data", ha="center", va="center", transform=ax.transAxes)
                continue
            values = pd.to_numeric(payload[column], errors="coerce").to_numpy(dtype=float)
            values = values[np.isfinite(values)]
            if values.size == 0:
                ax.text(0.5, 0.5, "no finite data", ha="center", va="center", transform=ax.transAxes)
                continue
            low = limits[low_key]
            high = limits[high_key] if high_key else None
            if high_key is None:
                cut = abs(float(low))
                low, high = -cut, cut
            qlo, qhi = np.quantile(values, [0.005, 0.995])
            if not np.isfinite(qlo) or not np.isfinite(qhi) or qlo >= qhi:
                qlo, qhi = float(np.min(values)), float(np.max(values))
            if qlo == qhi:
                pad = max(abs(float(qlo)) * 0.05, 0.5)
                qlo, qhi = qlo - pad, qhi + pad
            finite_bounds = [float(bound) for bound in (low, high) if bound is not None and np.isfinite(float(bound))]
            lo = min([float(qlo), *finite_bounds])
            hi = max([float(qhi), *finite_bounds])
            if lo == hi:
                lo, hi = lo - 0.5, hi + 0.5
            ax.hist(values, bins=60, range=(lo, hi), color="0.55", histtype="step", linewidth=1.0)
            for bound_index, bound in enumerate((low, high)):
                if bound is not None and np.isfinite(float(bound)):
                    ax.axvline(
                        float(bound), color="tab:red", linestyle="--", linewidth=1.0,
                        label="configured cut" if plotted == 0 and bound_index == 0 else None,
                    )
            ax.set_xlim(lo, hi)
            ax.set_yscale("log")
            ax.grid(True, alpha=0.2)
            if col_index == 0:
                ax.set_ylabel(f"{relation_label}\ncounts", fontsize=8)
            if row_index == 1:
                ax.set_xlabel("pair observable", fontsize=7)
            plotted += 1
    if plotted:
        axes[0, 0].legend(fontsize=7)
    fig.suptitle("Task 2 pairwise strip-filter distributions and configured limits")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    return fig


def render_strip_activation_before_after(initial_snapshot: dict, filtered_snapshot: dict):
    labels_initial = initial_snapshot.get("labels", [])
    labels_filtered = filtered_snapshot.get("labels", [])
    matrix_initial = initial_snapshot.get("signal_matrix")
    matrix_filtered = filtered_snapshot.get("signal_matrix")

    if (
        not isinstance(labels_initial, list)
        or not isinstance(labels_filtered, list)
        or labels_initial != labels_filtered
        or not isinstance(matrix_initial, np.ndarray)
        or not isinstance(matrix_filtered, np.ndarray)
        or matrix_initial.size == 0
        or matrix_filtered.size == 0
        or matrix_initial.shape != (len(labels_initial), len(labels_initial))
        or matrix_filtered.shape != matrix_initial.shape
    ):
        return None

    fig, axes = plt.subplots(1, 2, figsize=(16, 7.5), constrained_layout=True)
    last_im = None
    for ax, matrix, title_text in zip(
        axes,
        [matrix_initial, matrix_filtered],
        ["Initial strip activation", "Filtered strip activation"],
    ):
        last_im = ax.imshow(matrix, cmap="viridis", vmin=0, vmax=1, aspect="equal")
        ax.set_xticks(range(len(labels_initial)))
        ax.set_xticklabels(labels_initial, fontsize=6, rotation=90)
        ax.set_yticks(range(len(labels_initial)))
        ax.set_yticklabels(labels_initial, fontsize=6)
        ax.set_title(title_text, fontsize=11)
        ax.set_xlabel("Target strip active")
        ax.set_ylabel("Given strip active")
        for boundary in range(4, len(labels_initial), 4):
            ax.axhline(boundary - 0.5, color="white", linewidth=0.8, alpha=0.6)
            ax.axvline(boundary - 0.5, color="white", linewidth=0.8, alpha=0.6)

    if last_im is not None:
        fig.colorbar(
            last_im,
            ax=axes,
            label="P(target strip active | given strip active)",
            shrink=0.85,
        )
    fig.suptitle("Task 2 strip activation matrix: initial to filtered", fontsize=13)
    return fig


def render_filtered_streamer_matrix(filtered_snapshot: dict):
    labels = filtered_snapshot.get("labels", [])
    matrix = filtered_snapshot.get("streamer_matrix")
    if (
        not isinstance(labels, list)
        or not isinstance(matrix, np.ndarray)
        or matrix.size == 0
        or matrix.shape != (len(labels), len(labels))
    ):
        return None

    fig, ax = plt.subplots(figsize=(10, 9))
    im = ax.imshow(matrix, cmap="YlOrRd", vmin=0, vmax=1, aspect="equal")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=7, rotation=90)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Target strip streamer")
    ax.set_ylabel("Given strip streamer")
    ax.set_title("Task 2 filtered strip streamer contagion matrix")
    for i in range(len(labels)):
        for j in range(len(labels)):
            value = matrix[i, j]
            if np.isfinite(value) and value > 0.005:
                text_color = "white" if value > 0.5 else "black"
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=6, color=text_color)
    for boundary in range(4, len(labels), 4):
        ax.axhline(boundary - 0.5, color="grey", linewidth=0.8, alpha=0.6)
        ax.axvline(boundary - 0.5, color="grey", linewidth=0.8, alpha=0.6)
    fig.colorbar(im, ax=ax, label="P(target streamer | given streamer)", shrink=0.8)
    fig.tight_layout()
    return fig


def render_calibration_sample_stages(sample, after_topology, after_tsum, active_maps, cut_bounds):
    """Render already-selected calibration subsets without performing selection."""
    fig, axes = plt.subplots(4, 4, figsize=(18, 13), squeeze=False)
    active_by_sample, active_by_topology, active_by_tsum = active_maps
    for plane in range(1, 5):
        for strip in range(1, 5):
            ax = axes[plane - 1, strip - 1]
            column = f"p{plane}_s{strip}_tsum"
            if column not in sample.columns:
                ax.text(0.5, 0.5, "T_sum unavailable", ha="center", va="center", transform=ax.transAxes)
                continue
            curves = []
            for frame, active_map, color, label in (
                (sample, active_by_sample, "0.45", "before topology"),
                (after_topology, active_by_topology, "tab:orange", "after topology"),
                (after_tsum, active_by_tsum, "tab:blue", "after raw T_sum"),
            ):
                values = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
                active = active_map.get(plane)
                if active is not None and len(active) == len(values):
                    values = values[active[:, strip - 1]]
                values = values[np.isfinite(values) & (values != 0)]
                curves.append((values, color, label))
            final_values = curves[-1][0]
            range_source = final_values if final_values.size else curves[0][0]
            if range_source.size:
                lo, hi = np.quantile(range_source, [0.005, 0.995])
                if lo == hi:
                    pad = max(abs(float(lo)) * 0.05, 0.5)
                    lo, hi = float(lo) - pad, float(hi) + pad
                finite_bounds = [float(value) for value in cut_bounds if value is not None and np.isfinite(float(value))]
                lo = min(float(lo), *finite_bounds) if finite_bounds else float(lo)
                hi = max(float(hi), *finite_bounds) if finite_bounds else float(hi)
                for values, color, label in curves:
                    if values.size:
                        ax.hist(values, bins=60, range=(lo, hi), histtype="step", color=color, label=label)
                for bound in cut_bounds:
                    if bound is not None and np.isfinite(float(bound)):
                        ax.axvline(float(bound), color="tab:red", linestyle="--", linewidth=0.9)
                ax.set_xlim(lo, hi)
                ax.set_yscale("log")
            else:
                ax.text(0.5, 0.5, "no active T_sum", ha="center", va="center", transform=ax.transAxes)
            ax.set_title(f"P{plane} S{strip}", fontsize=8)
            ax.grid(True, alpha=0.2)
            if strip == 1:
                ax.set_ylabel("counts")
            if plane == 4:
                ax.set_xlabel("raw T_sum")
            if plane == 1 and strip == 1:
                ax.legend(fontsize=7)

    fig.suptitle(
        "Task 2 calibration-sample row filters: exact topology, then raw T_sum window\n"
        f"rows in deterministic sample: {len(sample)} → {len(after_topology)} → {len(after_tsum)}; "
        f"raw T_sum limits {cut_bounds}"
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    return fig
