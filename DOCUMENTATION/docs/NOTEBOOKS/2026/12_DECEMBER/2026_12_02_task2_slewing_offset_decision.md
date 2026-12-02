# Task 2 slewing: keep the separate Tsum offset and slope-only fit

**Decision (2026-12-02):** a free additive time offset per strip was considered and tested as a diagnostic, but is not added to the production slewing fit. Task 2 already estimates and applies the collective additive strip timing displacement in its preceding Tsum calibration. The slewing fit then describes the charge-dependent part of the timing response. Adding another free ordinate at that stage would duplicate that role and add parameters for a very small predictive gain.

This decision does **not** mean that the Tsum offset is physically irrelevant, or that the slewing slope must be identical at every operating point. It means the two quantities can be interpreted separately: Tsum offsets describe additive timing alignment; the slope describes the charge-dependent shape. In a model

\[
S(Q)=a[x(Q)-p]+b,
\]

an additive ordinate \(b\) changes the vertical reference, not the derivative \(dS/dx=a\). If the pivot changes from \(p\) to \(p'\), the intercept must transform as \(b'=b+a(p'-p)\) to preserve the same curve. Comparing slope-only fits with different pivots while silently fixing/dropping the intercept can create an artificial slope change.

## What was checked

1. The existing Task 2 model was compared with a diagnostic fit that included free additive strip time offsets. The diagnostic was evaluated on held-out events, keeping all pairs from one event in the same fold.
2. Moving the charge pivot among the tested mean, median and quantiles changed fitted slopes substantially when the intercept was constrained to zero. With free offsets, the slopes were invariant to numerical precision across those pivot choices, as expected from the reparameterization above.
3. At the production mean pivot, freeing the offsets changed the fitted slope by a median 0.27% (90th percentile 0.64%, maximum 2.32%). The pair-residual RMSE improvement was about 0.6–0.7% in event-held-out validation, approximately 0.004 ns. This is a real but small gain relative to introducing extra per-strip parameters and duplicating the offset calibration's responsibility.
4. Historical file comparisons matched all four plane HV values within 15 V, each strip's fitted signed-log charge mean within 0.10, and charge-domain overlap of at least 80%. The resulting slope changes had a median magnitude near 3% in both the same-code/config and legacy cohorts. Changes in Tsum offsets showed essentially no association with changes in slope (pooled Spearman \(\rho\) approximately -0.007 for same-code/config and -0.012 for legacy matches).

The matched historical evidence supports treating the offset as predominantly additive and comparing slopes across files under similar conditions. It does **not** establish universal slope invariance: HV changes alter gain and charge coverage, and those can change the fitted slope or make comparisons less reliable. The exact-code/config cohort is also smaller than the legacy cohort; legacy provenance is incomplete. Keep the charge definition, centering convention, fit selection and charge-domain coverage in view when comparing files.

## Interpretation and follow-up

The production separation is therefore:

- **Tsum calibration:** handles the collective additive timing displacement per strip (with the calibration's reference strip setting the time gauge).
- **Slewing fit:** handles the charge-dependent response with the centered per-strip slope.

The free-offset alternative is recorded as explored and rejected for production, not as an untested possibility. Revisit it only if a broader held-out sample shows a material predictive improvement, or residuals demonstrate a reproducible charge-independent strip component remaining after Tsum calibration. Any future comparison should use the same event-level validation and account for operating point and charge-domain overlap.

## Reproducible material

- Historical comparison method, definitions and detailed results: [Task 2 HV/slewing study README](../../../../../PIPELINE/MINGO_COMPARISONS/MINGO_DATA_VS_DATA/task2_hv_slewing_response/README.md).
- Pivot and free-offset diagnostics: `slewing_pivot_sensitivity.csv`, `slewing_pivot_slope_changes.csv`, `slewing_offset_cross_validation.csv`, and their figures in that study directory.
- Historical matched files: `historical_matched_slew_pairs.csv`, `historical_matched_slew_summary.csv`, and `historical_matched_slew_offset_*.png` in the same directory.
- Current Task 2 implementation and this rationale: `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py`, docstring of `fit_per_channel_polynomial_slewing_model`.
- Round in the Chamber report: `CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/TELEGRAM_BOT/GUN_CHAMBER/MINGO01_Task2_HV_scan_slewing_response_2026-12-02.pdf`.

No calibration behavior or configuration was changed for this documentation decision.
