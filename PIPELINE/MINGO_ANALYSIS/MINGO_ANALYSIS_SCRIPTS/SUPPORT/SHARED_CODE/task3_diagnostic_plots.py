"""Task 3 diagnostic rendering, independent of reconstruction and runtime state.

Rendering functions consume already-defined activity masks or diagnostic
payloads and return figures. The task entry point owns numbering, saving,
display and figure lifetime.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def plane_observable_populations(df: pd.DataFrame, plane: int, variable: str):
    """Return finite candidate and accepted values using their respective masks.

    Numerical zero is a measurement, not an occupancy criterion.
    """
    if plane not in range(1, 5):
        raise ValueError("Invalid plane")
    populations = []
    for mask_column, suffix in (("pre_plane_activity", "task3_input"),
                                ("pos_plane_activity", "task3")):
        if mask_column not in df or df[mask_column].dtype != np.uint8:
            raise ValueError(f"Task 3 plotting requires {mask_column} as uint8")
        activity = df[mask_column].to_numpy()
        if np.any(activity > 15):
            raise ValueError(f"{mask_column} contains invalid plane bits")
        active = (activity & (1 << (plane - 1))) != 0
        values = pd.to_numeric(df[f"p{plane}_{variable}_{suffix}"], errors="coerce").to_numpy(dtype=float)
        populations.append(values[active & np.isfinite(values)])
    return tuple(populations)


def render_plane_observable_histograms(
    df: pd.DataFrame, plane_cut_bounds: dict[str, tuple[float | None, float | None]]
):
    """Overlay prefilter and accepted Task-3 plane observables in one figure."""
    variables = ("qsum", "qdif", "tsum", "tdif", "xpos", "ypos")
    fig, axes = plt.subplots(len(variables), 4, figsize=(18, 20), squeeze=False)
    for row_index, variable in enumerate(variables):
        for plane in range(1, 5):
            input_column = f"p{plane}_{variable}_task3_input"
            output_column = f"p{plane}_{variable}_task3"
            ax = axes[row_index, plane - 1]
            required = (input_column, output_column)
            if not all(column in df.columns for column in required):
                ax.text(0.5, 0.5, "missing", ha="center", va="center", transform=ax.transAxes)
                continue
            before, after = plane_observable_populations(df, plane, variable)
            if before.size == 0 and after.size == 0:
                ax.text(0.5, 0.5, "no candidate or accepted data", ha="center", va="center", transform=ax.transAxes)
                ax.set_title(f"P{plane}")
                continue
            if after.size == 0:
                ax.text(0.98, 0.85, "no accepted data", ha="right", va="top", transform=ax.transAxes)
            # Retain the accepted quantile range, or show the candidate spectrum
            # when no measurement survives.
            reference = after if after.size else before
            lo, hi = (float(value) for value in np.quantile(reference, [0.005, 0.995]))
            if lo == hi:
                padding = max(abs(lo) * 0.05, 0.5)
                lo, hi = lo - padding, hi + padding
            bins = np.linspace(lo, hi, 61)
            ax.hist(before, bins=bins, histtype="step", linewidth=0.9, color="0.45", label="before filter")
            ax.hist(after, bins=bins, histtype="step", linewidth=1.0, color="tab:blue", label="accepted")
            if variable in plane_cut_bounds:
                for cut_index, cut_bound in enumerate(plane_cut_bounds[variable]):
                    if cut_bound is not None and np.isfinite(float(cut_bound)):
                        ax.axvline(
                            float(cut_bound), color="tab:red", linestyle="--", linewidth=0.9,
                            label="same-plane limit" if row_index == 0 and plane == 1 and cut_index == 0 else None,
                        )
            else:
                ax.text(
                    0.98, 0.96, "no direct Task-3 cut", ha="right", va="top",
                    fontsize=6, color="0.35", transform=ax.transAxes,
                )
            if variable in plane_cut_bounds:
                finite_bounds = [float(value) for value in plane_cut_bounds[variable] if value is not None and np.isfinite(float(value))]
                ax.set_xlim(min(lo, *finite_bounds), max(hi, *finite_bounds)) if finite_bounds else ax.set_xlim(lo, hi)
            else:
                ax.set_xlim(lo, hi)
            ax.set_yscale("log")
            ax.set_title(f"P{plane}")
            ax.grid(True, alpha=0.2)
            if plane == 1:
                ax.set_ylabel(f"{variable}\ncounts")
            if row_index == len(variables) - 1:
                ax.set_xlabel(variable)
            if row_index == 0 and plane == 1:
                ax.legend(fontsize=8)
    fig.suptitle("Task 3 plane observables before filtering and accepted by Task 3")
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    return fig


def render_detector_pair_cut_limits(
    payload: pd.DataFrame,
    limits_by_observable: dict[str, tuple[float | None, float | None]],
):
    """Plot detector-level plane-pair observables with their exact cut bounds."""
    observables = (
        ("q_sum_sum", "Q_sum mean"), ("q_sum_dif", "Q_sum difference"),
        ("q_dif_sum", "Q_dif mean"), ("q_dif_dif", "Q_dif difference"),
        ("t_sum_sum", "T_sum mean"), ("t_sum_dif", "T_sum difference"),
        ("t_dif_sum", "T_dif mean"), ("t_dif_dif", "T_dif difference"),
        ("y_sum", "Y mean"), ("y_dif", "Y difference"),
    )
    fig, axes = plt.subplots(2, 5, figsize=(17, 7), squeeze=False)
    for index, (column, label) in enumerate(observables):
        ax = axes.flat[index]
        ax.set_title(label, fontsize=9)
        if payload.empty or column not in payload.columns:
            ax.text(0.5, 0.5, "no detector-pair data", ha="center", va="center", transform=ax.transAxes)
            continue
        values = pd.to_numeric(payload[column], errors="coerce").to_numpy(dtype=float)
        values = values[np.isfinite(values)]
        if values.size == 0:
            ax.text(0.5, 0.5, "no finite data", ha="center", va="center", transform=ax.transAxes)
            continue
        low, high = limits_by_observable[column]
        qlo, qhi = np.quantile(values, [0.005, 0.995])
        if qlo == qhi:
            padding = max(abs(float(qlo)) * 0.05, 0.5)
            qlo, qhi = qlo - padding, qhi + padding
        xlo = min(float(qlo), float(low)) if low is not None else float(qlo)
        xhi = max(float(qhi), float(high)) if high is not None else float(qhi)
        if xlo == xhi:
            xlo, xhi = xlo - 0.5, xhi + 0.5
        ax.hist(values, bins=60, range=(xlo, xhi), histtype="step", color="0.45", linewidth=1.0)
        for cut_index, bound in enumerate((low, high)):
            if bound is not None and np.isfinite(float(bound)):
                ax.axvline(
                    float(bound), color="tab:red", linestyle="--", linewidth=1.0,
                    label="configured detector-pair limit" if index == 0 and cut_index == 0 else None,
                )
        ax.set_xlim(xlo, xhi)
        ax.set_yscale("log")
        ax.grid(True, alpha=0.2)
        ax.set_xlabel("plane-pair observable", fontsize=8)
        if index % 5 == 0:
            ax.set_ylabel("counts", fontsize=8)
    axes.flat[0].legend(fontsize=7)
    fig.suptitle("Task 3 detector plane-pair distributions and configured limits")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    return fig


def render_plane_activation_before_after(
    initial_snapshot: dict[str, object],
    filtered_snapshot: dict[str, object],
):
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

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), constrained_layout=True)
    last_im = None
    for ax, matrix, title_text in zip(
        axes,
        [matrix_initial, matrix_filtered],
        ["Initial plane activation", "Filtered plane activation"],
    ):
        last_im = ax.imshow(matrix, cmap="viridis", vmin=0, vmax=1, aspect="equal")
        ax.set_xticks(range(len(labels_initial)))
        ax.set_xticklabels(labels_initial, fontsize=9)
        ax.set_yticks(range(len(labels_initial)))
        ax.set_yticklabels(labels_initial, fontsize=9)
        ax.set_title(title_text, fontsize=11)
        ax.set_xlabel("Target plane active")
        ax.set_ylabel("Given plane active")
        for i in range(len(labels_initial)):
            for j in range(len(labels_initial)):
                value = matrix[i, j]
                if np.isfinite(value):
                    text_color = "white" if value > 0.6 else "black"
                    ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=9, color=text_color)

    if last_im is not None:
        fig.colorbar(last_im, ax=axes, label="P(target plane active | given plane active)", shrink=0.85)
    fig.suptitle("Plane activation matrix: initial to filtered", fontsize=13)
    return fig
