"""Self-trigger charge-spectrum diagnostics (read-only event inputs)."""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def plot_selftrigger_tt_charge_comparison(
    frame: pd.DataFrame,
    tt_codes: np.ndarray,
    active_by_plane: dict[int, np.ndarray],
    raw_qsum_by_plane: dict[int, np.ndarray],
    *,
    station: int,
    basename: str,
    out_dir: Path,
    fig_index: int,
) -> Path:
    """Plot charge spectra for strict one-plane self-trigger topology classes."""
    edges = np.linspace(80.0, 120.0, 161)
    single_plane_populations = (
        ("single_strip", "One strip", "tab:purple"),
        ("three_strips", "Three strips", "tab:pink"),
        ("four_strips", "Four strips", "tab:cyan"),
        ("three_strip_min", "Three strips · minimum only", "tab:olive"),
        ("four_strip_min", "Four strips · minimum only", "tab:gray"),
    )
    fig, axes = plt.subplots(4, 8, figsize=(28, 16), sharex=True, sharey=True, squeeze=False)
    legend_handles = [Line2D([], [], color=color, label=label)
                      for _, label, color in single_plane_populations]
    for plane in range(1, 5):
        plane_active = active_by_plane[plane]
        plane_qsum = raw_qsum_by_plane[plane]
        finite_active = plane_active & np.isfinite(plane_qsum)
        finite_active_count = np.count_nonzero(finite_active, axis=1)
        minimum = np.min(
            np.where(finite_active, plane_qsum, np.inf), axis=1
        )
        plane_tt = tt_codes == plane
        active_count = np.count_nonzero(plane_active, axis=1)
        single_plane_masks = {
            "single_strip": (
                plane_tt & (active_count == 1)
            )[:, np.newaxis] & plane_active,
            "three_strips": (
                plane_tt & (active_count == 3)
            )[:, np.newaxis] & plane_active,
            "four_strips": (
                plane_tt & (active_count == 4)
            )[:, np.newaxis] & plane_active,
            "three_strip_min": (
                plane_tt & (active_count == 3) & (finite_active_count == 3)
            )[:, np.newaxis]
            & finite_active
            & (plane_qsum == minimum[:, np.newaxis]),
            "four_strip_min": (
                plane_tt & (active_count == 4) & (finite_active_count == 4)
            )[:, np.newaxis]
            & finite_active
            & (plane_qsum == minimum[:, np.newaxis]),
        }
        for strip in range(1, 5):
            for side_index, (side, suffix) in enumerate((("F", "ef_q"), ("B", "eb_q"))):
                column_index = (strip - 1) * 2 + side_index
                ax = axes[plane - 1, column_index]
                ax.set_title(f"{side} · S{strip}", fontsize=8)
                # A strict TTn event has activity in plane n and none in the
                # other planes. Only plot it in that plane's row.
                channel = f"p{plane}_s{strip}_{suffix}"
                one_plane_histograms = {}
                one_plane_counts = {}
                if channel in frame.columns:
                    for key, _label, _color in single_plane_populations:
                        values = pd.to_numeric(
                            frame.loc[single_plane_masks[key][:, strip - 1], channel],
                            errors="coerce",
                        ).to_numpy(dtype=float)
                        values = values[np.isfinite(values) & (values != 0)]
                        counts, _ = np.histogram(values, bins=edges)
                        count = int(counts.sum())
                        normalized_counts = (
                            counts / counts.max()
                            if counts.size and counts.max()
                            else np.zeros_like(counts, dtype=float)
                        )
                        one_plane_histograms[key] = normalized_counts
                        one_plane_counts[key] = count
                for key, label, color in single_plane_populations:
                    normalized_counts = one_plane_histograms.get(key)
                    if normalized_counts is not None and one_plane_counts.get(key, 0):
                        ax.stairs(
                            normalized_counts,
                            edges,
                            color=color,
                            linewidth=1.2,
                        )
                if column_index == 0:
                    ax.set_ylabel(f"P{plane}\nCounts / max", fontsize=8)
                if plane == 4:
                    ax.set_xlabel("Raw charge (ADC)")
                ax.set_xlim(float(edges[0]), float(edges[-1]))
                ax.grid(True, alpha=0.2)
                count_lines = [
                    f"{label}: N={one_plane_counts.get(key, 0)}"
                    for key, label, _color in single_plane_populations
                ]
                ax.text(
                    0.98, 0.96,
                    "\n".join(count_lines),
                    ha="right", va="top", transform=ax.transAxes, fontsize=5,
                )

    fig.legend(
        handles=legend_handles,
        loc="upper center",
        ncol=4,
        frameon=False,
        bbox_to_anchor=(0.5, 0.965),
        fontsize=8,
    )
    fig.suptitle(
        f"One-plane self-trigger charge spectra by strip topology · MINGO{station:02d}\n"
        "Each channel is normalized to its own maximum count over 80–120 ADC; three/four-strip minimum curves retain only the "
        "minimum-charge strip. Every row uses only strict TT1, TT2, TT3 or TT4 events for that plane.",
        fontsize=12,
        y=0.995,
    )
    fig.tight_layout(rect=[0.02, 0.02, 0.99, 0.91])
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / (
        f"{fig_index:02d}_debug_TASK_2_SELFTRIGGER_"
        f"charge_spectra_selftrigger_one_plane_topologies_{basename}.png"
    )
    fig.savefig(output_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return output_path


