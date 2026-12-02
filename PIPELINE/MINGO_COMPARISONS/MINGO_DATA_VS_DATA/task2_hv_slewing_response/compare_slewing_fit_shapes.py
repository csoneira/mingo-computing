"""Event-held-out comparison of alternative Task 2 slewing response shapes."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FOLDS = 5
SEED = 20261129


def model_basis(name: str, q: np.ndarray, x: np.ndarray, knots: np.ndarray,
                floors: np.ndarray) -> np.ndarray:
    if name in {"signed_log_linear", "signed_log_low_charge_weighted"}:
        return x[:, None]
    if name == "signed_log_quadratic":
        return np.column_stack((x, x * x))
    if name == "low_charge_hinge":
        return np.column_stack((x, np.maximum(knots[:, 0] - x, 0.0)))
    if name == "signed_log_power_0.5":
        return (np.sign(x) * np.sqrt(np.abs(x)))[:, None]
    if name == "positive_log1p":
        return np.log1p(np.maximum(q, 0.0))[:, None]
    if name == "inverse_sqrt_charge":
        return (1.0 / np.sqrt(np.maximum(q, floors)))[:, None]
    if name == "low_charge_spline":
        return np.column_stack((x, np.maximum(knots[:, 0] - x, 0.0),
                                np.maximum(knots[:, 1] - x, 0.0)))
    parts = name.split("_")
    if parts[0] == "shiftedpower":
        exponent, offset = float(parts[1]), float(parts[2])
        return (np.maximum(q, 0.0) + offset)[:, None] ** exponent
    if parts[0] == "inversepoly":
        offset = float(parts[1])
        shifted = np.maximum(q, 0.0) + offset
        return np.column_stack((shifted ** -1, shifted ** -2, shifted ** -3))
    if parts[0] == "positivelog":
        scale = float(parts[1])
        return np.log1p(np.maximum(q, 0.0) / scale)[:, None]
    if parts[0] == "gaussianrise":
        threshold = float(parts[1])
        return np.sqrt(np.log1p(np.maximum(q, 0.0) / threshold))[:, None]
    raise ValueError(name)


def fit_predict(frame: pd.DataFrame, train: np.ndarray, test: np.ndarray,
                name: str) -> tuple[np.ndarray, np.ndarray]:
    labels = sorted(set(frame.label1) | set(frame.label2))
    label_index = {value: index for index, value in enumerate(labels)}
    label1 = frame.label1.map(label_index).to_numpy(dtype=int)
    label2 = frame.label2.map(label_index).to_numpy(dtype=int)
    q1, q2 = frame.Q_sum_1.to_numpy(float), frame.Q_sum_2.to_numpy(float)
    x1, x2 = frame.Q_sum_1_log.to_numpy(float), frame.Q_sum_2_log.to_numpy(float)

    q20 = np.empty(len(labels))
    q20_positive = np.empty(len(labels))
    knots = np.empty((len(labels), 2))
    floors = np.empty(len(labels))
    for i, label in enumerate(labels):
        charge = np.r_[q1[train & (label1 == i)], q2[train & (label2 == i)]]
        coord = np.r_[x1[train & (label1 == i)], x2[train & (label2 == i)]]
        q20[i] = np.quantile(coord, .20)
        knots[i] = np.quantile(coord, [.20, .50])
        positive = charge[charge > 0]
        q20_positive[i] = np.quantile(positive, .20) if len(positive) else 0.0
        floors[i] = max(float(np.quantile(positive, .05)) if len(positive) else 0.1, 0.1)

    raw_features_1 = model_basis(name, q1, x1, knots[label1], floors[label1])
    raw_features_2 = model_basis(name, q2, x2, knots[label2], floors[label2])
    n_features = raw_features_1.shape[1]
    centers = np.empty((len(labels), n_features))
    for i in range(len(labels)):
        centers[i] = np.mean(np.vstack((
            raw_features_1[train & (label1 == i)],
            raw_features_2[train & (label2 == i)],
        )), axis=0)
    phi1 = raw_features_1 - centers[label1]
    phi2 = raw_features_2 - centers[label2]

    design = np.zeros((len(frame), len(labels) * n_features), dtype=float)
    for i in range(len(labels)):
        cols = slice(i * n_features, (i + 1) * n_features)
        design[:, cols] = np.where((label2 == i)[:, None], phi2, 0.0) - np.where(
            (label1 == i)[:, None], phi1, 0.0
        )
    response = frame.delta_t_corrected.to_numpy(float)
    weights = np.ones(len(frame))
    if name == "signed_log_low_charge_weighted":
        weights = 1.0 / np.sqrt(1.0 + np.maximum(np.minimum(q1, q2), 0.0))
        weights /= weights[train].mean()
    root_weight = np.sqrt(weights[train])
    beta, _, rank, _ = np.linalg.lstsq(
        design[train] * root_weight[:, None], response[train] * root_weight, rcond=None
    )
    if rank != design.shape[1]:
        raise ValueError(f"{name} design is rank deficient ({rank}/{design.shape[1]})")
    prediction = design[test] @ beta
    low = (x1[test] <= q20[label1[test]]) | (x2[test] <= q20[label2[test]])
    low_positive = (
        ((q1[test] > 0) & (q1[test] <= q20_positive[label1[test]]))
        | ((q2[test] > 0) & (q2[test] <= q20_positive[label2[test]]))
    )
    return response[test] - prediction, low, low_positive


def summarize(path: Path) -> list[dict[str, object]]:
    frame = pd.read_parquet(path)
    run = path.name.split("_")[0]
    events = np.unique(frame.row_index.to_numpy())
    shuffled = np.random.default_rng(SEED).permutation(events)
    event_fold = {event: i % FOLDS for i, event in enumerate(shuffled)}
    folds = frame.row_index.map(event_fold).to_numpy()
    models = (
        "signed_log_linear", "signed_log_low_charge_weighted",
        "signed_log_quadratic", "low_charge_hinge",
        "signed_log_power_0.5", "inverse_sqrt_charge",
        "low_charge_spline",
        *(f"shiftedpower_{power}_{offset}" for power in (-0.204, -0.5, -1.0)
          for offset in (0.5, 2.0, 5.0)),
        *(f"inversepoly_{offset}" for offset in (0.5, 2.0, 5.0)),
        *(f"positivelog_{scale}" for scale in (0.25, 1.0, 4.0)),
        *(f"gaussianrise_{threshold}" for threshold in (0.25, 1.0, 4.0)),
    )
    rows = []
    for name in models:
        oof = np.full(len(frame), np.nan)
        low = np.zeros(len(frame), dtype=bool)
        low_positive = np.zeros(len(frame), dtype=bool)
        for fold in range(FOLDS):
            train, test = folds != fold, folds == fold
            oof[test], low[test], low_positive[test] = fit_predict(frame, train, test, name)
        for region, mask in (("all", np.ones(len(frame), dtype=bool)),
                             ("low_charge_endpoint", low),
                             ("positive_low_charge_endpoint", low_positive),
                             ("other_charge", ~low)):
            values = oof[mask]
            rows.append({
                "run": run, "model": name, "region": region,
                "pairs": len(values), "events": frame.loc[mask, "row_index"].nunique(),
                "rmse_ns": float(np.sqrt(np.mean(values ** 2))),
                "mae_ns": float(np.mean(np.abs(values))),
                "median_abs_ns": float(np.median(np.abs(values))),
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair_tables", nargs=4, type=Path,
                        help="Current Task 2 pair exports for the P1, P2, P3 and P4 scan samples")
    args = parser.parse_args()
    result = pd.DataFrame(row for path in args.pair_tables for row in summarize(path))
    output = HERE / "slewing_fit_shape_cv.csv"
    result.to_csv(output, index=False)
    average = result.groupby(["model", "region"], as_index=False)["rmse_ns"].mean()
    print(average.pivot(index="model", columns="region", values="rmse_ns").round(4).to_string())
    run_scores = result.pivot(index=["run", "region"], columns="model", values="rmse_ns")
    models = [name for name in run_scores.columns if name != "signed_log_linear"]
    improvements = {}
    for region in ("low_charge_endpoint", "positive_low_charge_endpoint", "all"):
        region_scores = run_scores.xs(region, level="region")
        improvements[region] = 100 * (
            1 - region_scores[models].div(region_scores.signed_log_linear, axis=0)
        ).mean(axis=0)
    ranked = improvements["positive_low_charge_endpoint"].sort_values(ascending=False).index[:12]
    labels = [name.replace("_", " ") for name in ranked]
    fig, axes = plt.subplots(1, 3, figsize=(18, 8), sharey=True, layout="constrained")
    for ax, region, title in zip(
        axes,
        ("low_charge_endpoint", "positive_low_charge_endpoint", "all"),
        ("Either endpoint in its lowest charge quintile",
         "Positive charge, lowest strip quintile", "All held-out pairs"),
    ):
        improvement = improvements[region].loc[ranked]
        y = np.arange(len(ranked))
        ax.barh(y, improvement, color="#438a76")
        ax.axvline(0, color="0.25", lw=1)
        ax.set_yticks(y, labels, fontsize=8)
        ax.invert_yaxis()
        ax.set_title(title)
        ax.set_xlabel("RMSE improvement vs signed-log line (%)")
        ax.grid(axis="x", alpha=.2)
    fig.suptitle("Event-held-out comparison of Task 2 slewing shapes · five folds per scan sample")
    figure = HERE / "slewing_fit_shape_cv.png"
    fig.savefig(figure, dpi=180)
    plt.close(fig)
    print(f"\nWrote {output} and {figure} (figure shows top 12 by positive low-charge score)")


if __name__ == "__main__":
    main()
