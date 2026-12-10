"""Per-strip charge-dependent timing response and its masked application.

No task configuration or running entry point is imported. The caller supplies
fit coordinate, degree, selected residual column, application mask and snapshot
callback. The pair-difference sign and numerical operation ordering are retained.
"""

from collections import defaultdict

import numpy as np
import pandas as pd

from .task2_pedestal_application import build_task2_application_mask


def validate_slewing_application_mode(mode: object) -> None:
    """Only independent strip-local application is supported in reconstruction.

    Accept the historical spelling of the current algorithm for existing
    configurations; retired modes must not silently change reconstruction.
    """
    if str(mode).strip().lower() != "per_channel_polynomial":
        raise ValueError(
            f"Unsupported slewing_application_mode={mode!r}. "
            "Only per_channel_polynomial (strip-local correction) is supported; "
            "pair_event_solution is retired."
        )


def charge_coordinate(q_values: np.ndarray, *, use_log_qsum: bool) -> np.ndarray:
    q_values = np.asarray(q_values, dtype=float)
    if use_log_qsum:
        return np.sign(q_values) * np.log1p(np.abs(q_values))
    return q_values

def inverse_charge_coordinate(x_values: np.ndarray, *, use_log_qsum: bool) -> np.ndarray:
    x_values = np.asarray(x_values, dtype=float)
    if use_log_qsum:
        return np.sign(x_values) * np.expm1(np.abs(x_values))
    return x_values

def _evaluate_per_channel_polynomial_slewing(
    model: dict[str, object],
    label: str,
    q_value: float,
    *,
    outside_domain_mode: str,
) -> tuple[float | None, str]:
    """Evaluate the curve in the fitted model's recorded charge coordinate."""
    coefficients = model.get("coefficients", {})
    means = model.get("basis_means", {})
    domains = model.get("domains", {})
    degree = int(model.get("degree", 1))
    if not isinstance(coefficients, dict) or label not in coefficients:
        return None, "missing_curve"
    if not isinstance(means, dict) or label not in means:
        return None, "missing_curve"
    if not isinstance(domains, dict) or label not in domains:
        return None, "missing_curve"
    if not np.isfinite(q_value) or q_value == 0.0:
        return None, "invalid_charge"

    coordinate = model.get("charge_coordinate")
    if coordinate not in ("Q_sum", "signed_log1p(Q_sum)"):
        return None, "missing_curve"
    x_value = float(charge_coordinate(
        np.asarray([q_value], dtype=float),
        use_log_qsum=coordinate == "signed_log1p(Q_sum)",
    )[0])
    if not np.isfinite(x_value):
        return None, "invalid_charge"

    domain = domains[label]
    try:
        x_min = float(domain["min"])
        x_max = float(domain["max"])
    except (TypeError, KeyError, ValueError):
        return None, "missing_curve"
    if not np.isfinite(x_min) or not np.isfinite(x_max):
        return None, "missing_curve"
    if x_value < x_min or x_value > x_max:
        if outside_domain_mode == "skip":
            return None, "outside_domain_skipped"
        x_value = float(np.clip(x_value, x_min, x_max))
        status = "outside_domain_clipped"
    else:
        status = "ok"

    coeff_values = coefficients[label]
    mean_values = means[label]
    try:
        slewing_value = 0.0
        for power in range(1, degree + 1):
            coeff = float(coeff_values[power - 1])
            power_mean = float(mean_values[power])
            slewing_value += coeff * ((x_value ** power) - power_mean)
    except (TypeError, KeyError, IndexError, ValueError, FloatingPointError):
        return None, "missing_curve"
    if not np.isfinite(slewing_value):
        return None, "missing_curve"
    return float(slewing_value), status

def _robust_slewing_width(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    q25, q75 = np.nanpercentile(values, [25, 75])
    return float(q75 - q25)

def _print_per_channel_slewing_residual_validation(
    residuals_before: np.ndarray,
    residuals_after: np.ndarray,
    q_min_values: np.ndarray,
    *,
    context_label: str,
) -> None:
    residuals_before = np.asarray(residuals_before, dtype=float)
    residuals_after = np.asarray(residuals_after, dtype=float)
    q_min_values = np.asarray(q_min_values, dtype=float)
    valid = (
        np.isfinite(residuals_before)
        & np.isfinite(residuals_after)
        & np.isfinite(q_min_values)
    )
    if not np.any(valid):
        print(f"{context_label}: per-channel polynomial validation has no valid residual rows.")
        return
    residuals_before = residuals_before[valid]
    residuals_after = residuals_after[valid]
    q_min_values = q_min_values[valid]
    q_split = float(np.nanmedian(q_min_values))
    low_mask = q_min_values <= q_split
    high_mask = q_min_values > q_split
    print(
        f"{context_label}: per-channel polynomial residual validation "
        f"n={len(residuals_before)} "
        f"median_before={float(np.nanmedian(residuals_before)):.6g} "
        f"median_after={float(np.nanmedian(residuals_after)):.6g} "
        f"iqr_before={_robust_slewing_width(residuals_before):.6g} "
        f"iqr_after={_robust_slewing_width(residuals_after):.6g} "
        f"low_charge_iqr_before={_robust_slewing_width(residuals_before[low_mask]):.6g} "
        f"low_charge_iqr_after={_robust_slewing_width(residuals_after[low_mask]):.6g} "
        f"high_charge_iqr_before={_robust_slewing_width(residuals_before[high_mask]):.6g} "
        f"high_charge_iqr_after={_robust_slewing_width(residuals_after[high_mask]):.6g}"
    )

def fit_per_channel_polynomial_slewing_model(
    pair_residuals_df: pd.DataFrame,
    *,
    context_label: str,
    degree: int,
    use_log_qsum: bool,
    residual_column: str | None,
    max_partial_points_per_channel: int,
) -> tuple[dict[str, object], dict[str, object]]:
    """Fit the charge-dependent, per-strip part of the Task 2 timing response.

    Modeling decision (2026-12-02): do not add a free per-strip time intercept
    here. The preceding T_sum calibration estimates/applies the collective
    additive strip timing offsets; this fit is intended to capture the
    charge-dependent slope. Its centered basis sets the slewing correction to
    zero mean on the channel's centering sample (for degree one, zero at its
    mean charge coordinate). An additive ordinate is mathematically independent
    of the slope, but in this
    pair-difference fit it would add another set of parameters on top of the
    T_sum calibration. Historical comparisons at matched HV and charge
    coverage show no measurable correlation between T_sum-offset changes and
    slope changes, and event-held-out tests found only a small (~0.6-0.7%)
    residual-width gain from free strip offsets. We therefore tested that
    option diagnostically and did not adopt it in production.

    Slopes remain comparable across files when the charge coordinate,
    centering convention, fit selection, HV and charge coverage are comparable.
    This is not a claim that slopes are invariant under changed detector
    operating conditions or extrapolations beyond the observed charge range.
    See the Task 2 slewing notebook dated 2026-12-02 for the evidence and
    limitations. This docstring records the model rationale; it does not alter
    the fit.
    """
    diagnostics: dict[str, object] = {
        "context": context_label,
        "pair_residual_rows_considered": int(len(pair_residuals_df.index)),
        "pair_residual_rows_used": 0,
        "fitted_channels": [],
        "degree": degree,
        "charge_coordinate": "signed_log1p(Q_sum)" if use_log_qsum else "Q_sum",
        "unknowns": 0,
        "rank": 0,
        "residual_norm": np.nan,
        "rank_deficient": False,
        "per_channel_counts": {},
        "per_channel_domain": {},
    }
    if pair_residuals_df.empty:
        print(f"{context_label}: no pair residual rows available for per-channel slewing fit.")
        return {}, diagnostics

    if residual_column is None:
        print(f"{context_label}: no residual column available for per-channel slewing fit.")
        return {}, diagnostics
    q_fit_1_column = "Q_sum_1_log" if use_log_qsum else "Q_sum_1"
    q_fit_2_column = "Q_sum_2_log" if use_log_qsum else "Q_sum_2"
    required_columns = {
        "label1", "label2", "Q_sum_1", "Q_sum_2", residual_column,
    }
    missing_columns = required_columns.difference(pair_residuals_df.columns)
    if missing_columns:
        print(
            f"{context_label}: per-channel slewing fit skipped; missing columns "
            f"{sorted(missing_columns)}."
        )
        return {}, diagnostics

    work_df = pair_residuals_df.loc[:, list(required_columns)].copy()
    for column in ["Q_sum_1", "Q_sum_2", residual_column]:
        work_df[column] = pd.to_numeric(work_df[column], errors="coerce")
    # The estimator owns the coordinate recorded in its model. Plotting tables
    # may contain absent or stale transformed columns; never fit those instead.
    if use_log_qsum:
        for raw, transformed in (("Q_sum_1", q_fit_1_column), ("Q_sum_2", q_fit_2_column)):
            work_df[transformed] = charge_coordinate(
                work_df[raw].to_numpy(dtype=float), use_log_qsum=True,
            )
    valid = (
        np.isfinite(work_df["Q_sum_1"])
        & np.isfinite(work_df["Q_sum_2"])
        & np.isfinite(work_df[q_fit_1_column])
        & np.isfinite(work_df[q_fit_2_column])
        & np.isfinite(work_df[residual_column])
        & (work_df["Q_sum_1"] != 0.0)
        & (work_df["Q_sum_2"] != 0.0)
    )
    work_df = work_df.loc[valid].copy()
    if work_df.empty:
        print(f"{context_label}: no valid event-level pair rows for per-channel slewing fit.")
        return {}, diagnostics

    x_values_by_label: dict[str, list[float]] = defaultdict(list)
    for row in work_df.itertuples(index=False):
        label1 = str(row.label1)
        label2 = str(row.label2)
        x_values_by_label[label1].append(float(getattr(row, q_fit_1_column)))
        x_values_by_label[label2].append(float(getattr(row, q_fit_2_column)))

    basis_means: dict[str, dict[int, float]] = {}
    domains: dict[str, dict[str, float]] = {}
    per_channel_counts: dict[str, int] = {}
    fitted_labels: list[str] = []
    for label, values in sorted(x_values_by_label.items()):
        x_values = np.asarray(values, dtype=float)
        x_values = x_values[np.isfinite(x_values)]
        if x_values.size < degree + 1:
            continue
        fitted_labels.append(label)
        per_channel_counts[label] = int(x_values.size)
        basis_means[label] = {
            power: float(np.mean(x_values ** power))
            for power in range(1, degree + 1)
        }
        domains[label] = {
            "min": float(np.min(x_values)),
            "max": float(np.max(x_values)),
        }

    if len(fitted_labels) < 2:
        print(f"{context_label}: fewer than two channels have enough hits for per-channel slewing fit.")
        return {}, diagnostics

    unknown_keys = [
        (label, power)
        for label in fitted_labels
        for power in range(1, degree + 1)
    ]
    unknown_index = {key: idx for idx, key in enumerate(unknown_keys)}
    matrix_rows: list[np.ndarray] = []
    rhs_values: list[float] = []
    q_min_for_validation: list[float] = []
    for row in work_df.itertuples(index=False):
        label1 = str(row.label1)
        label2 = str(row.label2)
        if label1 not in fitted_labels or label2 not in fitted_labels:
            continue
        x1 = float(getattr(row, q_fit_1_column))
        x2 = float(getattr(row, q_fit_2_column))
        residual_value = float(getattr(row, residual_column))
        if not np.isfinite(x1) or not np.isfinite(x2) or not np.isfinite(residual_value):
            continue
        matrix_row = np.zeros(len(unknown_keys), dtype=float)
        # The Task 2 residual is T_sum_2 - T_sum_1 - travel_time, so its
        # charge-dependent part is s_label2(Q2) - s_label1(Q1).
        for power in range(1, degree + 1):
            matrix_row[unknown_index[(label2, power)]] += (x2 ** power) - basis_means[label2][power]
            matrix_row[unknown_index[(label1, power)]] -= (x1 ** power) - basis_means[label1][power]
        matrix_rows.append(matrix_row)
        rhs_values.append(residual_value)
        q_min_for_validation.append(min(float(row.Q_sum_1), float(row.Q_sum_2)))

    if not matrix_rows:
        print(f"{context_label}: no usable rows remained after channel coverage checks.")
        return {}, diagnostics

    matrix = np.vstack(matrix_rows)
    vector = np.asarray(rhs_values, dtype=float)
    try:
        solution, lstsq_residuals, rank, singular_values = np.linalg.lstsq(matrix, vector, rcond=None)
    except np.linalg.LinAlgError:
        print(f"{context_label}: per-channel polynomial least-squares fit failed.")
        return {}, diagnostics
    if not np.all(np.isfinite(solution)):
        print(f"{context_label}: per-channel polynomial fit produced non-finite coefficients.")
        return {}, diagnostics

    if rank < len(unknown_keys):
        diagnostics.update(rank=int(rank), unknowns=len(unknown_keys), rank_deficient=True,
                           fitted_channels=fitted_labels, pair_residual_rows_used=len(vector))
        print(f"Warning: {context_label} rejects rank-deficient slewing coefficients "
              f"(rank={rank}, unknowns={len(unknown_keys)}).")
        return {}, diagnostics

    coefficients: dict[str, list[float]] = {
        label: [0.0] * degree
        for label in fitted_labels
    }
    for (label, power), idx in unknown_index.items():
        coefficients[label][power - 1] = float(solution[idx])

    fitted_values = matrix @ solution
    residuals_after = vector - fitted_values
    residual_norm = float(np.linalg.norm(residuals_after))
    model: dict[str, object] = {
        "degree": degree,
        "charge_coordinate": diagnostics["charge_coordinate"],
        "residual_column": residual_column,
        "coefficients": coefficients,
        "basis_means": basis_means,
        "domains": domains,
    }
    partial_residual_points: dict[str, dict[str, list[float]]] = {
        label: {"q": [], "s": []}
        for label in fitted_labels
    }
    for row in work_df.itertuples(index=False):
        label1 = str(row.label1)
        label2 = str(row.label2)
        if label1 not in fitted_labels or label2 not in fitted_labels:
            continue
        q1 = float(row.Q_sum_1)
        q2 = float(row.Q_sum_2)
        residual_value = float(getattr(row, residual_column))
        if not np.isfinite(q1) or not np.isfinite(q2) or not np.isfinite(residual_value):
            continue
        s1, status1 = _evaluate_per_channel_polynomial_slewing(
            model,
            label1,
            q1,
            outside_domain_mode="skip",
        )
        s2, status2 = _evaluate_per_channel_polynomial_slewing(
            model,
            label2,
            q2,
            outside_domain_mode="skip",
        )
        if s1 is None or s2 is None or status1 != "ok" or status2 != "ok":
            continue
        # Partial residuals project the pair residual R=s2-s1 onto each
        # channel's fitted curve while keeping the other channel fixed.
        partial_residual_points[label1]["q"].append(q1)
        partial_residual_points[label1]["s"].append(float(s2 - residual_value))
        partial_residual_points[label2]["q"].append(q2)
        partial_residual_points[label2]["s"].append(float(residual_value + s1))

    rng = np.random.default_rng(0)
    for label, points in partial_residual_points.items():
        point_count = len(points["q"])
        if point_count <= max_partial_points_per_channel:
            continue
        keep_indices = rng.choice(
            np.arange(point_count),
            size=max_partial_points_per_channel,
            replace=False,
        )
        keep_indices.sort()
        q_values = np.asarray(points["q"], dtype=float)[keep_indices]
        s_values = np.asarray(points["s"], dtype=float)[keep_indices]
        partial_residual_points[label] = {
            "q": q_values.tolist(),
            "s": s_values.tolist(),
        }
    model["partial_residual_points"] = partial_residual_points
    diagnostics.update({
        "pair_residual_rows_used": int(len(vector)),
        "fitted_channels": fitted_labels,
        "unknowns": int(len(unknown_keys)),
        "rank": int(rank),
        "residual_norm": residual_norm,
        "rank_deficient": False,
        "per_channel_counts": per_channel_counts,
        "per_channel_domain": domains,
    })
    print(
        f"{context_label}: per-channel polynomial slewing fit "
        f"rows_considered={diagnostics['pair_residual_rows_considered']} "
        f"rows_used={diagnostics['pair_residual_rows_used']} "
        f"fitted_channels={len(fitted_labels)} degree={degree} "
        f"charge_coordinate={diagnostics['charge_coordinate']} "
        f"unknowns={diagnostics['unknowns']} rank={diagnostics['rank']} "
        f"residual_norm={residual_norm:.6g}"
    )
    for label in fitted_labels:
        domain = domains[label]
        print(
            f"{context_label}: {label} per-channel fit hits={per_channel_counts[label]} "
            f"x_min={domain['min']:.6g} x_max={domain['max']:.6g}"
        )
    _print_per_channel_slewing_residual_validation(
        vector,
        residuals_after,
        np.asarray(q_min_for_validation, dtype=float),
        context_label=context_label,
    )
    return model, diagnostics

def apply_per_channel_polynomial_slewing_to_dataframe(
    target_df: pd.DataFrame,
    model: dict[str, object],
    application_config: dict[str, object],
    *,
    context_label: str,
    outside_domain_mode: str,
    snapshot_changes,
) -> dict[str, object]:
    diagnostics: dict[str, object] = {
        "context": context_label,
        "working_df_hits_corrected": 0,
        "eligible_strip_hits": 0,
        "per_strip_eligible_counts": {},
        "missing_component_strips": [],
        "coverage_complete": False,
        "skipped_invalid_charge_hits": 0,
        "skipped_missing_curve_hits": 0,
        "outside_domain_clipped_hits": 0,
        "outside_domain_skipped_hits": 0,
        "per_channel_counts": {},
    }
    if target_df.empty or not model:
        print(f"{context_label}: per-channel polynomial slewing application skipped; no model or empty dataframe.")
        return diagnostics

    corrected_by_label: dict[str, int] = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            label = f"P{plane}s{strip}"
            q_column = f"p{plane}_s{strip}_qsum"
            t_column = f"p{plane}_s{strip}_tsum"
            q_cal_column = f"{q_column}_cal"
            t_cal_column = f"{t_column}_cal"
            if q_cal_column in target_df.columns:
                q_column = q_cal_column
            if t_cal_column in target_df.columns:
                t_column = t_cal_column
            if q_column not in target_df.columns or t_column not in target_df.columns:
                diagnostics["missing_component_strips"].append(label)
                diagnostics["skipped_missing_curve_hits"] = (
                    int(diagnostics["skipped_missing_curve_hits"]) + len(target_df.index)
                )
                continue
            q_values = pd.to_numeric(target_df[q_column], errors="coerce")
            t_values = pd.to_numeric(target_df[t_column], errors="coerce")
            candidate_mask = build_task2_application_mask(
                target_df, application_config, plane, strip, qsum_column=q_column
            ) & np.isfinite(t_values)
            eligible = candidate_mask & np.isfinite(q_values) & (q_values != 0) & (t_values != 0)
            eligible_count = int(np.count_nonzero(eligible))
            diagnostics["per_strip_eligible_counts"][label] = eligible_count
            diagnostics["eligible_strip_hits"] += eligible_count
            if not bool(candidate_mask.any()):
                continue

            valid_indices: list[object] = []
            correction_values: list[float] = []
            for row_index, q_value in q_values.loc[candidate_mask].items():
                current_t = t_values.at[row_index]
                if not np.isfinite(current_t) or current_t == 0:
                    continue
                slewing_value, status = _evaluate_per_channel_polynomial_slewing(
                    model,
                    label,
                    float(q_value),
                    outside_domain_mode=outside_domain_mode,
                )
                if status == "invalid_charge":
                    diagnostics["skipped_invalid_charge_hits"] = int(diagnostics["skipped_invalid_charge_hits"]) + 1
                    continue
                if status == "missing_curve":
                    diagnostics["skipped_missing_curve_hits"] = int(diagnostics["skipped_missing_curve_hits"]) + 1
                    continue
                if status == "outside_domain_skipped":
                    diagnostics["outside_domain_skipped_hits"] = int(diagnostics["outside_domain_skipped_hits"]) + 1
                    continue
                if status == "outside_domain_clipped":
                    diagnostics["outside_domain_clipped_hits"] = int(diagnostics["outside_domain_clipped_hits"]) + 1
                if slewing_value is None or not np.isfinite(slewing_value):
                    diagnostics["skipped_missing_curve_hits"] = int(diagnostics["skipped_missing_curve_hits"]) + 1
                    continue
                valid_indices.append(row_index)
                correction_values.append(float(slewing_value))

            if not valid_indices:
                continue
            change_mask = pd.Series(False, index=target_df.index)
            change_mask.loc[valid_indices] = True
            snapshot_changes(target_df, t_column, change_mask)
            current_values = pd.to_numeric(target_df.loc[valid_indices, t_column], errors="coerce").to_numpy(dtype=float)
            corrections = np.asarray(correction_values, dtype=float)
            new_values = current_values - corrections
            target_dtype = target_df[t_column].dtype
            if pd.api.types.is_float_dtype(target_dtype):
                new_values = np.asarray(new_values, dtype=target_dtype)
            target_df.loc[valid_indices, t_column] = new_values
            corrected_by_label[label] = len(valid_indices)
            diagnostics["working_df_hits_corrected"] = int(diagnostics["working_df_hits_corrected"]) + len(valid_indices)

    diagnostics["per_channel_counts"] = corrected_by_label
    diagnostics["coverage_complete"] = (
        not diagnostics["missing_component_strips"]
        and diagnostics["working_df_hits_corrected"] == diagnostics["eligible_strip_hits"]
    )
    print(
        f"{context_label}: per-channel polynomial slewing application "
        f"hits_corrected={diagnostics['working_df_hits_corrected']} "
        f"eligible_strip_hits={diagnostics['eligible_strip_hits']} "
        f"coverage_complete={diagnostics['coverage_complete']} "
        f"missing_component_strips={diagnostics['missing_component_strips']} "
        f"skipped_invalid_charge_hits={diagnostics['skipped_invalid_charge_hits']} "
        f"skipped_missing_curve_hits={diagnostics['skipped_missing_curve_hits']} "
        f"outside_domain_clipped_hits={diagnostics['outside_domain_clipped_hits']} "
        f"outside_domain_skipped_hits={diagnostics['outside_domain_skipped_hits']} "
        f"outside_domain_mode={outside_domain_mode}"
    )
    for label in sorted(corrected_by_label):
        print(f"{context_label}: {label} per-channel polynomial corrected_hits={corrected_by_label[label]}")
    return diagnostics

