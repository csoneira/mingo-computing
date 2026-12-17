# MINGO scientific histogram rate-density contract

User specification 2026-12-17; normative scientific contract, implementation pending. Applies to generated charge histograms first, then all continuous scientific measurement spectra and compatible scientific plotters. Read-only presentation/summary change, not reconstruction or calibration.

## Definition and units

For edges x_i,x_(i+1), width w_i>0, selected count N_i, and verified acquisition exposure T_exp>0 seconds:

    rate_density[i] = N_i / (T_exp * w_i)

The integral sum(rate_density[i]*w_i) equals sum(N_i)/T_exp; full-support bins integrate to n_valid/T_exp, not one. For clipped ranges explicitly record underflow/overflow and displayed integral. Use physical coordinate width even for log-spaced bins; per-log-coordinate density is a separate observable. Ordinate is entries/s/unit, not probability density and not necessarily trigger rate if multiple entries per event. Use Hz/fC only when physical calibrated charge units verified; otherwise correct native charge/TOT unit, never infer from variable name. Timing Hz/ns, position Hz/mm, angle Hz/degree, dimensionless Hz/unit. Discrete categories counts/T_exp (Hz/category), no artificial width. Two-dimensional spectra counts/(T_exp*bin area). Preserve exact counts and optional explicitly labeled shape-only probability density, never use it as an implicit fallback.

## Exposure and population

Use original acquisition exposure established before filtering, trigger selection, or hit/track rejection. All PRE/POS/REJECTED/accepted populations of the same acquisition and exposure regime share denominator. Preserve existing activity masks, finite-value handling and valid zeros; do not indiscriminately import positive-only selection from prefilter study. Reuse acquisition_intervals_utc, acquisition_start_utc, acquisition_end_utc, acquisition_exposure_basis and acquisition_exposure_is_measured_live_time. Existing inclusive recorded-second interval union merges overlaps/adjacent seconds and excludes disjoint gaps. Distinguish recorded span from measured dead-time-corrected live time, and simulated exposure from measured. Never infer exposure from filtered timestamps, selected counts, nominal rates, processing duration, mtime or filename alone.

Inspect actual published Parquet metadata and canonical producers for Task0, selftrigger_raw, cleaned, calibrated, listed, fitted, fitted_science. Verify projected reads retain attrs; explicitly read relevant metadata/columns if needed. Matching immutable upstream recovery only with verified identity, regime, provenance; include dependency in cache signatures and verify unchanged. Selftrigger may require distinct exposure, no silent coincidence substitution. Simulation uses verified generated exposure. Missing/conflicting/nonpositive/nonfinite exposure yields explicit unavailable rate reason, preserves counts/statistics; no fabricated rate or probability fallback. Empty population with valid exposure gives zero rates over defined valid bins, or empty spectrum and zero total rate if no edges; no fabricated interval.

## Summary and display

Compute backend normalized arrays at histogram creation. Preserve counts, edges, categories, n_valid, n_inactive, n_nonfinite, existing statistics, population and parameter identities. Version summary schema; store exposure_seconds, exposure_basis, exposure_is_measured_live_time, provenance/unavailable reason, bin widths, rate_density, integrated selected rate, ordinate unit, normalization identifier rate_density_v1; discrete category_rate_hz. Optional sqrt(N_i)/(T_exp*w_i) is Poisson counting uncertainty only; not total uncertainty or interval estimate for empty bins.

Existing adaptive quantile bins compatible with formula; preserve initially, provide common versioned fixed bin-edge config by variable/unit/population comparison family for reproducible overlays. Log charge bins positive finite edges, explicit treatment of valid nonpositive measurements; no silent discards. Never sum/average heights on incompatible grids. Combined independent nonoverlapping acquisitions pool counts on identical edges over total verified exposure with deduplication; overlapping station exposures are not one detector.

Dashboard default ordinate Rate density [Hz/unit] (Hz/fC when verified); discrete Rate [Hz/category]. Show duration/basis, selected rate and n_valid; browser consumes stored normalized arrays without renormalizing. Label missing exposure, distinguish incompatible units/exposure bases. Invalidate old summary cache identities with schema bump; no old probability-density cache presented as rate. Preserve previous cache and rollback, bounded incremental refresh and existing disk/refresh budgets. Validate rendered browser and deployed worker, not only source. No reconstruction/raw-file changes or station hardware operations.

## Existing evidence

At 5c8f3eeaf5fab7c1e0072e712e06fcdda00b50d9:

- [Task2 prefilter plotter](../../PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/task3_tot_charge_calibration_order/task2_prefilter_plots.py#L34-L36) implements counts/(exposure_seconds*np.diff(edges)); same module supports 2D bin-area normalization and cluster spectra. [Study README](../../PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/task3_tot_charge_calibration_order/README.md#L45-L54) explicitly specifies counts/s/ΔQ (Hz/fC) and active-exposure denominator.
- [step1_shared.py](../../PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/step1_shared.py#L3247-L3390) defines canonical interval union and normalized count rates; reconstruction_input_metadata preserves exposure and explicitly distinguishes measured live time. test_acquisition_exposure.py verifies selection invariance and interval/count conservation.
- [Dashboard refresh](../../CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/refresh.py#L197-L286) stores counts and adaptive edges. index.html currently divides by n_valid*width; dashboard README and test_dashboard.py document/test unit-area density. Replace the default without changing masks; retain probability density only if explicitly optional.

## Acceptance

1. Equal underlying rates with doubled exposure/counts produce identical heights; same counts doubled exposure halves rate; double physical rate doubles height, not unit-area density.
2. Edges [0,1,3], counts [100,100], exposure100s => heights [1,0.5], integral2Hz. Log-spaced edges use actual linear width; validate finite positive widths and count conservation.
3. PRE/POS/REJECTED same original denominator, additivity on shared edges where masks partition support; accepted population does not reset exposure. Valid zero/nonfinite/inactive/empty and discrete cases.
4. Interval overlap/gap, all-rows-filtered, invalid/missing exposure; actual Parquet attrs/columns, self-trigger vs coincidence and simulation provenance, upstream fingerprint invalidation if used.
5. Actual published real and simulation summaries: independently verify selected entries/exposure integral and physical units, unchanged sources, compare acquisitions of different duration/rate in browser; cache migration and bounded resource use.
6. Implement shared helper, backend, renderer, focused tests and CI, then separately qualify and deploy existing private dashboard; preserve scientific data, processing schedules, and station controls.

This supersedes unit-area density as the default in the scientific dashboard program. Current installed dashboard is not yet compliant; implementation and rollout are outstanding.
