# Task-by-task station data vs MINGO00 simulation comparison

This is the canonical runner for task-by-task MINGO data versus MINGO00 simulation comparisons. One engine loads completed task products, applies the same configured event cuts to data and every simulation, and creates histogram/scatter diagnostics and shape metrics. Older one-observable FILEvFILE scripts are retained under [`../LEGACY_TASK_COMPARISONS/`](../LEGACY_TASK_COMPARISONS/); use this runner for new multi-variable, multi-simulation comparisons.

## Run profile and cuts

Edit [`comparison_config.json`](comparison_config.json), then run from the repository root:

```bash
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/compare_task_outputs.py
```

Pass `--config PATH` to use another profile. `data_basename` selects the MINGO01 file. Leave `simulation_basenames` empty to choose the nearest complete MINGO00 products in robust-efficiency space, or list exact basenames to define an envelope. Geometry, simulation trigger setup, displayed trigger classes, number of simulations, and output directory are all profile settings. The current `triggers` list is TT12, TT23, TT34, TT123, TT234, TT134, TT124, and TT1234. No profile means no hard-coded data file selection in the run logic.

The parallel MINGO02 profile is [`comparison_config_mingo02.json`](comparison_config_mingo02.json). Run it with:

```bash
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/compare_task_outputs.py \
  --config PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/comparison_config_mingo02.json
```

It compares MINGO02 data with MINGO00 files matching the MINGO02 layout (currently z = [0, 145, 290, 435] mm), uses TT12 and TT123 for a faster focused run, and writes to `MINGO02/` so the MINGO01 outputs are unaffected. Its configured position variables include plane X/Y, calibrated per-strip Tdif, and fitted XP/YP. Charge histograms are currently disabled in the complete PDF. The selected events must have finite reconstructed X, Y, theta, and phi. Set `data_basename` to the MINGO02 file to analyze. Task products must exist for that basename in MINGO02's completed directories; otherwise process the file through Tasks 0–5 first. The default profile currently selects `mi0226309011801`.

For quick iterations on the z=0 position-region figures and PDFs, use the focused runner instead of the full task-by-task runner:

```bash
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/generate_position_region_reports.py \
  --config PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/comparison_config_mingo02.json
```

It loads only Task 1/3/4/5 products needed by the region plots, then writes the complete and theta/phi PDFs, configured variable sheets, the shared tracker map, and TT12 angle/Qsum figures. It skips the full runner's task-stage grids, burst checks, strip-lineage plots, and calibration-history scans. Use `--station MINGO01` or `--station MINGO02` to run only one profile. Existing report PNGs/PDFs are rotated into that report folder's `LAST/` before replacement.

Charge histograms are disabled in the complete PDF. To remove charge panels from already-generated reports without reloading event data, run the focused runner with `--remove-charge-histograms-only`; it filters the saved PNGs and rebuilds the complete PDF using the existing output files.

`position_variable_comparisons` selects upstream observables to histogram in the same fixed z=0 x/y squares as the angle panels. Edit its `variables` list in `comparison_config.json`; current defaults are `plane_x`, `plane_y`, and `tdif_cal_per_strip` (MINGO02 also includes fitted XP/YP). Charge variables remain available as configurable inputs, but are currently omitted from the complete PDF. Plane variables produce one row per participating trigger plane; strip variables produce one row per participating plane-strip and include only active strips. Event-scope XP/YP use the fitted Task-5 slopes. `require_finite_event_columns` can require a shared valid fitted-event sample before filling any selected variable rows. `quantile_range` sets the shared display bounds. Within each region, `adaptive_binning` makes data-quantile edges sized to the local sample count; plotted values are probability density (bin probability divided by bin width), while Jensen–Shannon metrics use bin probability mass. `max_bins` and `target_samples_per_bin` control the adaptive resolution. To compare another stored scalar column, add a `custom_variables` record with `name`, source `task`, `scope` (`event`, `plane`, or `strip`), `column` (a literal column for event scope, a `{plane}` template for plane scope, or a `{plane}` and `{strip}` template for strip scope), `label`, and `unit`, then add its name to `variables`. The selected non-charge variables are plotted in the `MINGO0N/TASK_4/ANGLE_POSITION/` page sequence, with data, the simulation median, and the simulation 16–84% envelope. Per-region Jensen–Shannon distances and sample counts go to `127_position_variable_shape_metrics.csv`. `rows_per_page` and `dpi` control the PNG sheets (currently four rows at 200 dpi). The first sheet per TT has its title and legend; continuation sheets keep the same 9 aligned region columns without a repeated title, and the PDF embeds each saved PNG one at a time. Each histogram panel has an independent y-axis so a tall bin in one region does not flatten the distributions in other regions. This allows the same position cuts to trace a discrepancy back from fitted observables through plane quantities to calibrated strip Tdif.

Use the optional `limits` object to define physical/display ranges for selected variables. The default profile limits `tdif_cal_per_strip` to [−1, 1] ns. Out-of-range values are excluded from that variable's histogram; there are no separate overflow/outlier plots. Instead, an event with an out-of-range value in any limited variable is marked, and its in-range values appear as separate data and simulation populations in the other variable histograms. The usual data and simulation curves contain only events without such a clipped value. CSV metrics record the in-range, out-of-range, and flagged-population counts. Remove the `limits` entry for a variable to use the quantile-defined range and to stop that variable from flagging events.

`cuts` defines numeric event cuts. Each cut specifies the task product containing the column, its column name, an operator (`lt`, `le`, `gt`, `ge`, `eq`, or `ne`), and either `value` or a list of `values` to scan. A value scan creates one gate and one output figure set per threshold. For example, to compare several upper cuts on the fitted slowness, add:

```json
{"name":"slowness_lt", "task":5, "column":"s", "op":"lt", "values":[0.00020,0.00025,0.00030]}
```

For a multi-variable gate, use `conditions` as an AND of cut records. A condition can use `"value":"$value"` to sweep the parent `values` list while holding the other conditions fixed.

Task 1 also gets per-active-strip raw `Tdif vs Tsum` and `Tdif vs Qsum` scatters for every trigger/gate, overlaid for data and all simulations. `MINGO0N/TASK_1/11_raw_tdif_scatter_summary.csv` records Pearson/Spearman correlations and sample counts by source, trigger, gate, and plane-strip. These raw views complement the calibrated Task 2 scatters and help locate correlations already present before calibration. The runner also writes a per-second event-rate and burst check to `MINGO0N/TASK_1/`. It includes empty seconds over each file's elapsed span, reports the rate/Fano factor and seconds above a Poisson 99.9% threshold, and plots a rolling rate normalized to each file's mean. Since the real and simulated calendar timestamps differ, only within-file elapsed time is used; sub-second bursts cannot be resolved by these second-resolution timestamps.

For the plane-2 charge question, `MINGO0N/TASK_2/94_TT_...__plane2_tdif_vs_qsum.png` compares strip `Tdif vs Qsum` for P2 S1–S4 by trigger in both cleaned Task 2 and calibrated Task 3 products. `95_plane2_tdif_vs_qsum_summary.csv` reports per-source Spearman correlations and median/90th/99th-percentile absolute Tdif in four Qsum quartiles; quartile edges are defined by the matching data strip, then reused for simulations. `96_TT_...__plane2_low_charge_tdif_tails.png` plots the 99th percentile by strip and charge quartile to make rare low-charge tails visible even when the bulk scatter is dense.

Data-only calibrated Task 3 histograms after absolute strip charge cuts are in `97_TT_...__data_only_plane2_cal_tdif_charge_cuts.png`; `98_data_only_plane2_cal_tdif_charge_cut_counts.csv` reports event counts, acceptance, median Tdif, the 99th percentile of |Tdif|, and counts/fractions near Tdif = −0.5 and +0.5 for each strip/cut. The standard cuts are Qsum > 0, 5, 10, 20, and 30. Each figure has a full central-range panel and a separately rebinned [−1, 1] core panel with 0.02-unit bins. Core-bin heights are fractions per Tdif unit relative to the full selected sample, so the area in the core shows the fraction of selected events in that range. Shaded bands mark [−0.6, −0.4] and [0.4, 0.6]. These data-only plots show how removing low-charge samples changes the calibrated Tdif distribution, without a simulation overlay.

`99_Tdif_calibration_offsets_last_7_days.png` tracks the Task 2 `P*_s*_T_dif` calibration offsets (the per-strip constants subtracted from Tdif) across all 16 strips. It uses the latest record per distinct input file, with daily medians and 10th–90th percentile bands. `99_Tdif_offset_last_7_days_daily_summary.csv` gives daily statistics; `99_Tdif_offset_last_7_days_file_summary.csv` gives file-to-file median, 10th–90th span, and full range by strip. These fitted offset trends help separate calibration drift from a stable offset with a poor residual distribution.

`100_Tdif_hist_actual_vs_median_offset_last_7_days.png` tests whether file-specific offsets distort pooled calibrated-Tdif histograms. It matches each Task-3 product to the latest Task-2 calibration record available before that Task-3 execution, then shifts the same active event samples to the median applied offset for each strip. `100_Tdif_hist_actual_vs_median_offset_summary.csv` reports the per-strip shape distance and changes in the ±0.5 ns bands. This is an offset-only counterfactual; event selection and all other calibrated quantities are held fixed.

## Read downstream differences by tracing upstream

**A downstream shape is not evidence of a downstream physical effect by itself.** If theta, X/Y, slowness, or another derived quantity differs between data and simulation, the discrepancy must be traced to the earliest stage where the relevant inputs diverge. It may originate in Task 1, even when the clearest diagnostic appears in Task 2 calibrated Tdif. Task 3 and Task 4 therefore repeat available upstream-stage figures in their own folders. Compare the same trigger and gate as you move from raw/cleaned strip signals through calibrated strips, listed planes, and fitted events.

Zero-valued Tdif and Qdif samples can be physical measurements. The comparison retains finite zeros and records their prevalence; do not interpret a zero as an invalid point without checking the detector and stage semantics. Task 1 and Task 2 include raw and calibrated Tdif scatter diagnostics. `TASK_2/92_strip_lineage_shapes.csv` reports per-strip Tdif/Tsum/Qsum/Qdif distributions and simulation-to-data shape distances from raw Task 1 through calibrated Task 3; `93_Tdif_lineage_correlations.csv` reports per-strip Pearson and Spearman correlations between Tdif and Tsum/Qsum/Qdif.

Cuts are evaluated separately for each file, then aligned across task products using `event_id`; the same rule is applied to data and all simulations. `base` may be `none` (default) or `cluster` to combine the cut with the Task-5 cluster-size ≤2 gate. The no-extra-gate and cluster-gate controls are generated by default. Task 2 crosstalk thresholds are also used to identify active strips in the calibrated strip distributions. `MINGO0N/gate_retention.csv` records retained event counts and acceptance for each gate and file.

The `cluster_size_1_from_task1` gate is also enabled by default. It keeps events with at least one above-crosstalk active strip and no more than one active strip on any plane. The gate is evaluated from the calibrated strip activity, then the identical event IDs are propagated to Task 1, cleaned Task 2, calibrated Task 3, listed Task 4, and fitted Task 5. This makes the cluster-size-1 theta distribution directly comparable across data and simulations at the earliest saved stage. It does not rerun calibration or reconstruction with a Task-1 filter; it applies an event selection consistently to existing stage products.

`MINGO0N/TASK_3/110_TT_*__cluster2_xpos_vs_strip_tdif_projection.png` shows plane X against the calibrated Tdif values of the two contributing strips for exactly two adjacent active strips. Marker shape identifies the strip pair; the right-hand Tdif projection shares the scatter's y axis and binning. `111_cluster2_xpos_tdif_sample_counts.csv` records the underlying event and strip-sample counts.

Task-5 angle-position figures are grouped under `MINGO0N/TASK_4/ANGLE_POSITION/`. The paginated `121_TT_*__comparison__*__page_*.png` sheets use the same 3 × 3 grid of x/y squares, with eight 255 × 255 mm surrounding squares and a configurable smaller central square (150 × 150 mm by default) and show configured variables in continuous pages. The nine cells tile the full shared extent x/y = [−330, 330] mm without gaps or overlaps; the outer cells extend beyond the detector plane footprint (about ±150 mm in X and ±178.5 mm in Y). Every cell cuts both reconstructed z=0 `event_x` and `event_y`. The shared colored-region map defines these same squares for every trigger and gate. Set `position_center_region_width_mm` in the config to change the central square width; the default is 150 mm, the eight surrounding squares expand symmetrically to preserve continuous coverage. Positive z follows the particle direction in the perspective view and points out of the screen in the zenithal view. Positions are reconstructed combined intercepts, not simulation truth. Both no-extra-gate and cluster-size-1 selections are shown. The complete report is `130_angle_position_complete.pdf`; the reduced `130_angle_position_theta_phi_only.pdf` contains only theta/phi pages per TT and gate. Its independent `pdf_generation.simple_triggers` list can include trigger types that are not enabled for the complete report or other task plots. In both reports, orange and purple curves show in-range values from data and simulation events, respectively, when another limited variable clipped a value in that event. The MINGO02 config controls the reports with `pdf_generation.simple` and `pdf_generation.complex`.

To run one or several stations, set `stations_to_run` in `comparison_config_mingo02.json` to a list such as `["MINGO01", "MINGO02"]`. `station_profiles` holds the data file, detector geometry, trigger list, and output directory for each station from MINGO01 through MINGO04. The current batch config selects MINGO01 and MINGO02. Outputs are station-scoped under `MINGO01/` and `MINGO02/`, each with `TASK_1` through `TASK_4` folders. MINGO03 and MINGO04 profiles are present, but their configured data products and matching simulation geometries must be available before those stations can run successfully. Each selected station gets its own output directory. Set either `pdf_generation.simple` or `pdf_generation.complex` to `false` to skip that report for all selected stations.

The TT12 theta/phi versus per-plane Qsum scatter-and-contour family is grouped under `MINGO0N/TASK_4/ANGLE_VS_PLANE_QSUM/` as `125_TT_01_12__angles_vs_plane_qsum__region_*.png`. It uses the same nine z=0 squares; faint event points sit beneath the normalized data and median-simulation density contours. `126_TT12_angle_qsum_region_correlations.csv` records Spearman correlations and event counts for the populated regions.

For each configured gate, the runner writes figures to `<station>/TASK_<stage>/`. This makes station and task stage the two main groupings. Within Task 4, `ANGLE_POSITION/` holds the position-region figure families and PDFs; `ANGLE_VS_PLANE_QSUM/` holds the separate charge-correlation family. Other stage figures and metrics are directly inside their task folder. Before writing a new run, it moves figures from each task or family directory into that directory's `LAST/`, replacing the previous `LAST/` snapshot. New figures stay outside `LAST/`. CSV metrics stay at task level and are refreshed. Downstream task folders include copies of available upstream-stage figures. Numeric filename prefixes sort trigger and gate outputs.

## Pair selection and event handling

- MINGO01 reference: `mi0126314063710` (one file only; no accumulated MINGO01 files are concatenated).
- Geometry and generated zenith setup are fixed to z = [0, 90, 190, 420] mm and `cos_n=2`, with the same configured trigger combinations.
- The four MINGO00 files with complete Task 2–5 products and nearest four-plane robust-efficiency vectors were selected: `mi0007241000000`, `mi0007257000000`, `mi0007217000000`, and `mi0007227000000`.
- Their Euclidean distances from the data robust-efficiency vector `[0.9160, 0.9563, 0.8494, 0.7436]` are 0.139, 0.166, 0.348, and 0.352. They are the nearest complete products available, but the latter two are not especially close; the file table records the values so the envelope is not mistaken for an exact efficiency match.
- Simulation files remain separate normalized curves, colored by mean robust plane efficiency. The shaded band shows the 16th–84th percentile across files.
- The Task 5 cluster-size rule (no more than two adjacent above-crosstalk strips per plane) is applied identically to data and each simulation as a second view. The no-extra-gate view is the control. Per-file crosstalk thresholds come from that file's Task 2 calibration metadata.
- Task 1/2 raw/cleaned strip distributions include only strips above the same per-file crosstalk threshold, derived from that file's Task 2 calibration. This avoids treating inactive-channel zero values as detector measurements. Tsum/Tdif/Qsum/Qdif are reconstructed from each strip's front/back values as `(front+back)/2`, `front-back`, `front+back`, and `front-back`, respectively. The number of plotted values is therefore a channel-sample count, not an event count.
- The current product directories label calibrated outputs as Task 3, listed plane outputs as Task 4, and fitted event outputs as Task 5. The generated `TASK_2`, `TASK_3`, and `TASK_4` directories follow the requested analysis grouping: calibrated strip Tdif/Tsum/Qdif/Qsum; listed plane Tsum, X/Y position, and Qsum/Qdif; fitted event theta, phi, xp/yp, x/y, slowness, and `event_tim_th_chi_sigmafit_1234`.
- Each prefixed figure is a source-stage grid for one trigger/gate. Task 1/2 raw/cleaned and Task 3 calibrated strips have per-strip rows; Task 4 listed outputs have per-plane rows; Task 5 fitted outputs show all event variables.
- Prefixed `TASK_2/` diagnostics include the calibrated Tdif gate comparison and cluster-size scatter figures, alongside the main per-gate comparison figures.
- All source-stage grids show binned counts divided by the selected file event count, including events in other trigger types. This keeps changes in trigger-type yields visible; the denominator for a gated view is the number of events passing that gate.
- Task 3 calibrated strip observables use Tsum/Tdif/Qsum/Qdif. Task 4 listed plane observables use Tsum, Qsum/Qdif, and X/Y position. Task 5 fitted event observables use theta, phi, X/Y, xp/yp, slowness, and `event_tim_th_chi_sigmafit_1234`. Angles are displayed in degrees, with phi wrapped to [−180°, 180°).
- Task 4's `pN_qsum_fc` exists in the MINGO01 listed file but is absent from the selected MINGO00 listed products, so it is excluded from the comparison.

The shape metric is Jensen–Shannon distance between normalized histograms (0 means identical binned shapes). Each task/trigger gets shared bins across the data and selected simulations; the plotted range spans the pooled 0.5th–99.5th percentiles, except phi, which uses the full circular range.

Finite zero values are retained: zero Tdif, balanced Qdif, and centered X/Y values can be physical. `MINGO0N/zero_value_audit.csv` records exact-zero and machine-near-zero prevalence by file, stage, gate, trigger, observable, and component. Pooled and component rows overlap, so do not add counts across scopes. Machine-near-zero uses `max(1e-12, max(abs(values))*1e-12)` and is reported for diagnosis, not used as a cut.

## Current upstream findings

The per-strip Jensen–Shannon distance shows a Tdif mismatch already in raw Task 1: median distances are 0.710 for TT12, 0.679 for TT13, 0.808 for TT23, and 0.784 for TT1234. Task 2 cleaned raw-channel distributions are identical for this comparison. Calibration reduces the median Tdif distance for TT12/TT23/TT1234 to 0.172/0.168/0.113, but TT13 remains at 0.485. In TT12, the largest raw per-strip distances are P2 S2 (0.991), P2 S3 (0.930), and P2 S4 (0.894); P1 S4 is also high (0.776).

Raw Tsum is also strongly shifted before reconstruction: for TT12, median per-strip data Tsum is −115.13 versus −126.82 for simulation. Calibrated Tsum remains highly discrepant (median shape distances near 0.98–1.00 across the selected triggers). The fitted theta distance is 0.246 for TT13, 0.138 for TT12, 0.076 for TT23, and 0.073 for TT1234. Thus plane 2 alone does not explain the current pattern; trigger selection and upstream timing/charge behavior need examination. These results are from one data file and four simulations and are diagnostic, not a population-wide conclusion.

## Outputs

Under `<station>/`, task figures and their metrics are grouped inside `TASK_1/` through `TASK_4/`, with the two Task 4 families called out above. At the top of each station's output directory:

- `selected_efficiency_matched_simulations.csv`: exact files, per-plane robust efficiencies, and match distances.
- `zero_value_audit.csv`: audit of zero prevalence; finite values, including zero, remain in plots.

Task 2 also records a per-strip calibrated Tdif FWHM estimate and sample count/status in its calibration metadata. The FWHM uses 0.05 ns bins over the central 99% of the selected calibration sample after subtracting the applied offset; it is computed with the same per-strip calibration fit mask. Metadata fields are `P1_s1_T_dif_FWHM_ns`, `P1_s1_T_dif_FWHM_sample_count`, and `P1_s1_T_dif_FWHM_status` (with corresponding plane/strip names). This measurement is produced during Task 2 processing and is not retroactively populated for existing products.

Run from the repository root:

```bash
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/compare_task_outputs.py
```
