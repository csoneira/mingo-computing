# Task 3 efficiency and charge-spectrum width

This study pairs each plane's standard Task 3 empirical efficiency with the
FWHM of that same plane's calibrated total-charge spectrum:

| Plane | Missing-plane topology | Efficiency |
|---|---:|---|
| P1 | TT234 | `1 - N(TT234) / N(TT1234)` |
| P2 | TT134 | `1 - N(TT134) / N(TT1234)` |
| P3 | TT124 | `1 - N(TT124) / N(TT1234)` |
| P4 | TT123 | `1 - N(TT123) / N(TT1234)` |

Run `python analyze_task3_efficiency_charge_fwhm.py` from the repository root.
The script joins Task 3 specific and trigger-type metadata by filename, pools
the efficiencies and charge spectra in 12-hour acquisition bins, and compares
cluster sizes 1–4. Cluster size follows the Task 3 `active_strips_P*` pattern
(with positive calibrated ToT widths as the legacy fallback). The plotted
spectrum is the Task 3 `calibrate_then_sum_fc` plane charge, recreated from
the same ToT-to-fC calibration when historical fC columns are absent. Charge
spectra use a common 200-bin axis from 0 to 4000 fC.
FWHM uncertainty is estimated by multinomial bootstrap on pooled histogram
counts; bins with fewer than 1,000 in-range events are omitted from the
correlation plot.

When raw calibrated Task 3 inputs are available, their event charges are pooled
and the FWHM is calculated directly. For future data, if raw inputs are absent,
the script uses the new per-file Task 3 metadata FWHMs and entry counts to
produce an entry-weighted time-bin width and its between-file standard error.

Outputs:

- `efficiency_and_fwhm_time_series.png`: four panels, one per plane, with
  efficiency and the four pooled cluster-size widths over time.
- `0_efficiency_vs_fwhm_file_level.png`: same-file efficiency versus width,
  with one point per file/plane/cluster size and exploratory sigmoid fits.
- `efficiency_vs_fwhm_12h_binned.png`: secondary view after pooling into
  12-hour bins.
- `efficiency_charge_fwhm_records.csv`: per-file efficiencies, widths, errors,
  entries and provenance.
- `efficiency_fwhm_file_level_long.csv`: long-format same-file pairs, one row
  per file, plane and cluster size.
- `file_level_nonlinear_fit_summary.csv`: per-plane/size sigmoid and linear
  fit diagnostics.
- `efficiency_charge_fwhm_12h_bins.csv`: pooled efficiencies, FWHMs, bootstrap
  errors, event entries, and width provenance for each time bin.
- `efficiency_fwhm_correlations.csv`: descriptive per-plane/cluster Pearson
  correlations, p-values, 95% confidence intervals, and spectrum-entry minima.

## Current checkout result

This checkout contains 1,823 matching Task 3 metadata rows and calibrated
inputs for 305 files. Those inputs cover 24 12-hour bins with charge spectra;
the smallest included cluster-size spectra contain 1,006 events, and most
contain several thousand or more. The within-plane correlations vary by
cluster size (P1: r=-0.19–0.76, P2: 0.61–0.92, P3: -0.56–0.97,
P4: 0.20–0.88). P2 is consistently positive in this sample; P1/P3/P4 vary in
strength or sign. These are exploratory results: the manually
calculated widths use calibrated Task 3 **input** files before final Task 3
event selection, while the efficiencies come from Task 3's final list
metadata. Future metadata-based widths are calculated from final `working_df`
and will align the selected population, though the historical raw-input
comparison remains selection-mismatched.

## HV and environment extension (1 August through latest logs)

Run `python analyze_task3_hv_environment.py` to add the size-1/2-only scatter
and compare efficiency and spectrum width with HV and environmental variables.
The study merges 12-hour Task 3 bins with LAB_LOG temperature, pressure and RH,
and native CAEN monitor logs. The merged LAB_LOG HV fields are zero in recent
firmware, so the analysis uses the second value in each CAEN channel's
`Vset, Vmon, ...` record as `Vmon`. The repository's plane-by-plane CAEN scan
maps P1/P2/P3/P4 to channel pairs (0,4)/(1,5)/(2,6)/(3,7); each plane's HV is
the mean monitored magnitude for its own pair. Per-channel and per-plane CAEN
voltages and match provenance are retained in
`hv_environment_logs_aug_to_latest.csv`. Latest available environment log in
this checkout is 10 Nov 2026 00:10; latest CAEN monitor entries are 9 Nov.

Reduced-field figures use `E/N [Td] = 0.13806 * V[V] * T[K] / (P[hPa] * d[mm])`
with `d=2 mm`, accounting for two 1 mm RPC gas gaps in each plane. Since
humidity contributes water vapor to total pressure, both total-pressure and
dry-gas-pressure variants are plotted; dry pressure subtracts vapor pressure
estimated from RH and temperature with the Buck saturation formula. Pressure,
temperature, RH and water-vapor pressure are also plotted as separate
predictors. These are exploratory time-series correlations: common drift over
time can produce strong relationships, and the channel-pair aggregation
should be checked against detector operating documentation before using E/N
as a calibrated physical value.

Additional outputs:

- `efficiency_vs_fwhm_12h_cluster_sizes_1_2.png`: binned same-plane
  efficiency versus width for cluster sizes 1 and 2.
- `0_efficiency_vs_reduced_field.png`: each plane's efficiency against its
  own plane-specific reduced field, with total-pressure and dry-pressure
  variants.
- `hv_environment_reduced_field_time_series.png`: CAEN HV, sensor environment,
  and total/dry-pressure E/N from August through the newest log.
- `efficiency_vs_hv_environment_reduced_field.png`: each plane's efficiency
  versus its own plane HV and environmental candidates.
- `width_vs_hv.png`, `width_vs_e_n_*.png`, and the temperature, pressure,
  humidity and water-vapor-pressure width figures: plane/cluster width
  comparisons, each with shared point-derived x/y limits.
- `efficiency_width_environment_12h.csv` and
  `efficiency_width_environment_correlations.csv`: merged binned values and
  descriptive Pearson statistics with sample sizes and confidence intervals.

The August–November log interval has 180 Task 3 time bins, with CAEN HV matched
to 179. Widths remain available in only 24 bins (23 with matched HV), so width
correlations are low-statistics and should not be interpreted as evidence of
a stable proxy yet. The updated HV and reduced-field correlations use
plane-specific CAEN readings and the corrected 2 mm gap; consult the generated
correlations CSV for updated coefficients. Width–HV and width–E/N results
vary substantially by plane and cluster size and may be time-confounded.

## One-variable HV correction comparison

Run `python compare_hv_correction_candidates.py` to compare raw applied HV
against separate temperature-only and pressure-only corrections, the full
ideal-gas correction, and the RPC-specific `alpha=0.8` correction. The
single-variable candidates are:

```text
temperature only: HV × T/T0
pressure only:    HV × P0/P
full ideal gas:   HV × (P0/P) × (T/T0)
RPC alpha=0.8:    HV / [(1-alpha) + alpha × (P/P0) × (T0/T)]
```

The comparison uses external sensors, `T0=293.15 K`, and `P0=1013.25 hPa`.
The full ideal-gas expression is the same environmental dependence as the
reduced-field calculation; a fixed gap and reference constants only rescale
its x axis. The `alpha=0.8` form is reported for a 2 mm CMS RPC gap, while the
CMS gas-gain monitoring paper also reports a chamber-specific temperature
coefficient `alpha_T=0.40±0.05`; neither coefficient is calibrated for MINGO.
See the [CMS gas-gain monitoring study](https://arxiv.org/abs/1209.3893) and
[CMS iRPC gas-gain study](https://indico.cern.ch/event/1123140/contributions/4994374/attachments/2518195/4329777/Gas%20gain%20properties%20of%20CMS%20iRPC%20poster.pdf).

Outputs are `hv_correction_candidates_efficiency.png`,
`hv_correction_candidates_width_size_1.png` through
`hv_correction_candidates_width_size_4.png`, and
`hv_correction_candidate_correlations.csv`. In this interval the pressure-only
correction generally tracks efficiency and size-1 width better than the
temperature-only correction. For size-1 width, Pearson r across the 23
available matched bins is raw HV `(0.90, 0.99, 0.99, 0.87)`, temperature-only
`(0.89, 0.98, 0.98, 0.84)`, and pressure-only `(0.96, 0.99, 0.99, 0.99)` for
P1–P4. These are descriptive time-series correlations, not validation of a
causal environmental correction; in particular, the apparent P4 efficiency
trend still uses the negative standard estimator noted above.

## Power-law pressure and temperature exponents

Run `python fit_hv_environmental_exponents.py` to scan a shared correction
family over `0 ≤ a,b ≤ 2` in steps of 0.1:

```text
HV_corrected = HV × (P0/P)^a × (T/T0)^b
```

`(a,b)=(0,0)` is raw HV, `(1,0)` is pressure-only, `(0,1)` is
temperature-only, and `(1,1)` is the ideal-gas correction. The scan reports
the exponent pair maximizing mean correlation for efficiency, all widths, and
their combined Fisher-z score. Outputs are `hv_environmental_exponent_grid.png`,
`hv_environmental_exponent_grid.csv`, and
`hv_environmental_exponent_best_fits.csv`.

The combined objective peaks at `(a,b)=(0.7,0.3)`, but its score is only 0.831
versus 0.825 for pressure-only and 0.820 for full ideal-gas scaling. The
efficiency-only and width-only optima differ: `(0.8,0.4)` and `(0.4,0.3)`.
The heatmap is broad, so these exponents are not uniquely identified. Since
the same time series is used to choose and evaluate the exponents—and width
has only 23 matched bins—the fitted pair is descriptive, not a correction to
adopt. A dedicated environmental/HV scan or held-out time period is needed to
validate exponent values.

## Per-file nonlinear width-efficiency comparison

Run `python analyze_task3_efficiency_charge_fwhm.py` to calculate a separate
width histogram for each calibrated input file, then pair it with that same
file's Task 3 efficiency. `python plot_file_level_efficiency_width.py` writes
the primary per-file scatter and compares an exploratory sigmoid with a
straight-line fit:

```text
efficiency(width) = baseline + amplitude / (1 + exp(-(width - midpoint)/scale))
```

The sigmoid is motivated by the usual RPC efficiency turn-on versus effective
voltage, but that does not establish the same functional form versus charge
width. Colored points have at least 1,000 spectrum entries and are used for
the sigmoid/linear fit comparison; lower-statistics file widths remain visible
as gray points. The common figure limits use points alone, excluding error
bars. This preserves the file-level measurements; the 12-hour aggregate plots
remain separate for later comparison.

There are widths for 309 files in the current output. For sizes 1 and 2,
sigmoid fits are notably better than linear fits for P2 (R² 0.98 vs 0.87 for
size 1; 0.80 vs 0.69 for size 2) and P3 (0.99 vs 0.95; 0.93 vs 0.84). P1's
improvement is modest and P4 does not show a reliable sigmoid trend. Sizes 3
and 4 are mostly low-statistics and do not support a useful sigmoid fit yet.
These are in-sample fit diagnostics, not predictive validation.

The historical manual widths still come from calibrated Task 3 **input**
files before final Task 3 event selection, while the paired efficiencies come
from final list metadata. Future cached Task 3 widths should align the selected
population; their per-file metadata values and source are carried through the
same long-form table.

The first P1 scan is present in CAEN logs: from 20–28 Oct 2026, P1 moved from
about 5.398 to 5.699 kV while P2–P4 stayed near 5.649 kV. However, the current
Task-3 metadata has 37 acquisition files in that window and only one has a
calibrated spectrum in the study input; there are no calibrated input spectra
for 20–27 Oct. Consequently the efficiency-versus-HV time-bin plots include
the scan's efficiency data, but the file-level width-versus-HV plot has only
one width point from that scan. The limiting factor is missing calibrated
charge spectra in the local Task-3 input set, not absent CAEN voltage readings.
The P2 scan (29 Oct onward) is represented much more fully in the available
width sample.

## Per-file width versus alpha-corrected plane HV

Run `python fit_file_width_vs_alpha08_hv.py` to join each file's acquisition
time to its nearest plane-specific CAEN HV sample (within 10 minutes) and
nearest external temperature/pressure sample (within 20 minutes). It computes
`HV_eff = HV_app / [(1-alpha) + alpha(P/P0)(T0/T)]` with `alpha=0.8`,
`P0=1013.25 hPa`, and `T0=293.15 K`, then fits width against that corrected
plane voltage. The output `width_vs_alpha08_corrected_plane_hv_fits.png`
overlays linear and sigmoid fits; low-statistics points remain visible in
gray, and the fit summary reports both in-sample R² and grouped-by-day CV RMSE.
The matched file-level rows are saved as
`file_width_and_hv_alpha08_long.csv`, with fit metrics in
`width_vs_alpha08_hv_fit_summary.csv`.

For cluster-size-1 widths, the sigmoid improves the P2 in-sample R² from
0.987 to 0.994 and the grouped CV RMSE from 17.6 to 10.8 fC. For P1/P3/P4
size 1, both fits describe strong trends, but linear has lower grouped CV RMSE
for P1, P3 and P4. P2 cluster size 2 and P3 cluster size 2 also favor the
sigmoid in this comparison. These fits describe a limited historical voltage
range and are not a calibration; most cluster-size-3/4 spectra lack 1,000
entries per file.
