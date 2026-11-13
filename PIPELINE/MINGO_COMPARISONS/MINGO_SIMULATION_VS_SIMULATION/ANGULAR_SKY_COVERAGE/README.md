# Simulation angular sky coverage

This study compares the generated directions in STEP_FINAL sidecars with the
ideal geometrical plane crossings, the trigger pattern recorded by the
detector simulation, and the Task-5 fitted directions. Events are joined
one-to-one by `event_id`.

For each event in a sidecar, the script propagates `X_gen`, `Y_gen`,
`Theta_gen`, and `Phi_gen` through the plane positions recorded for that
simulation file. It adds the generation-plane Z from the STEP_1 physics
configuration (the sidecar does not carry `Z_gen`), uses the active-area
bounds from STEP_2, and follows the plane-intersection calculation in
`step_2_generated_to_crossing.py`. The
resulting ideal pattern is an `eff=1` geometrical classification. The
sidecar/fitted sample itself contains only events written by STEP_FINAL, so
the ideal maps describe geometrical crossings among that sample; they are not
an all-generated-event denominator and do not include events that produced no
output trigger at all.

The outputs contain Cartesian and polar theta–phi count maps in three columns:

1. generated truth grouped by ideal geometrical crossing pattern;
2. generated truth grouped by the recorded, efficiency-limited trigger;
3. fitted direction grouped by the recorded trigger.

The angular error figure shows mean signed theta and wrapped-phi residuals
over generated-angle bins for each recorded trigger pattern. CSV files provide
the event-level ideal-versus-observed trigger migration counts and per-trigger
error bias, RMS, and median absolute error.

Run the default MINGO00 sample with:

```bash
python3 PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/analyze_angular_sky_coverage.py
```

Select another basename with `--basename mi...`; outputs are written under
`ANGULAR_SKY_COVERAGE/PLOTS` by default.

The default sample is `mi0007265000000` (parameter set 2822). Its four plane
efficiencies are approximately 0.605, 0.605, 0.612, and 0.635. The analysis
joined 50,000 sidecar and fitted events; 8,631 have an ideal geometrical
`1234` crossing pattern, while 1,876 are recorded as `1234` by the
efficiency-limited simulation.

Current outputs:

- [Cartesian sky-coverage maps](PLOTS/mi0007265000000_sky_coverage_cartesian.png)
- [Polar sky-coverage maps](PLOTS/mi0007265000000_sky_coverage_polar.png)
- [Per-trigger angular-error maps](PLOTS/mi0007265000000_angular_error_maps.png)
- [Per-trigger error summary](PLOTS/mi0007265000000_angular_error_summary.csv)
- [Ideal-to-observed trigger migration counts](PLOTS/mi0007265000000_ideal_vs_observed_trigger_counts.csv)
- [Recommended MINGO04 regional correction matrix](PLOTS/mi0007265000000_angular_correction_factors_for_MINGO04_mi0426284104559.png)
- [Regional correction factors across the efficiency scan](PLOTS/mi0007265000000_angular_correction_factors_vs_efficiency.png)
- [Recommended MINGO04 correction values by region](PLOTS/mi0007265000000_angular_region_correction_factors_for_MINGO04_mi0426284104559.csv)
- [Recommended MINGO04 correction matrix by trigger](PLOTS/mi0007265000000_angular_correction_factors_by_trigger_for_MINGO04_mi0426284104559.png)
- [Trigger-specific correction factors across efficiency](PLOTS/mi0007265000000_angular_correction_factors_by_trigger_vs_efficiency.png)
- [Recommended trigger-specific correction values](PLOTS/mi0007265000000_angular_region_correction_factors_by_trigger_for_MINGO04_mi0426284104559.csv)

## Sector response and efficiency scan

`analyze_sector_response_efficiency_scan.py` adds an 80-sector response
matrix: 5 generated-theta bands (0–15, 15–30, 30–45, 45–60, 60–90°) by 16
generated-azimuth sectors (22.5° each), with reconstructed sector on the x
axis and generated sector on the y axis. It also plots the ideal geometric
crossing pattern to observed trigger-pattern migration as a 2D matrix.

For the efficiency scan, it finds completed MINGO00 files matching the
reference file's geometry, `cos_n`, and configured trigger combinations. This
sample has 12 matching files, from mean plane efficiency 0.518 to 0.913, each
with 50,000 sidecar/fitted rows. Each angular sector's normalized generated
direction share is divided by the highest-efficiency sample's share. The
azimuthal ratio plot integrates over theta; the high-angle trend compares the
share at theta 60–90°.

In this matched set, the 60–90° share is about **1.36–1.37×** the highest-
efficiency reference for the two lowest-efficiency samples (mean efficiency
about 0.52); their approximate counting-only 95% intervals are 1.29–1.43 and
1.31–1.44. By contrast, the azimuth-integrated sector-ratio RMS is 1.7–2.8%,
around the roughly 2.5% finite-sample counting variation. This suggests the
visible change is mainly in the high-theta population, without clear evidence
of a preferred azimuthal direction in this sample.

These are normalized angular compositions among events present in the
sidecar/fitted outputs. The sidecars do not include generated events that
failed every trigger, so these ratios describe how the output sample's angular
composition changes; they are not absolute per-sector detection efficiencies.

- [Generated-to-fitted sector response matrices](PLOTS/mi0007265000000_sector_response_matrix.png)
- [Ideal-to-observed trigger migration matrix](PLOTS/mi0007265000000_trigger_migration_matrix.png)
- [Sector-share ratios by efficiency](PLOTS/mi0007265000000_efficiency_sector_ratio_maps.png)
- [Azimuthal sector ratios](PLOTS/mi0007265000000_efficiency_sector_ratio_maps_azimuthal_ratios.png)
- [High-theta share vs efficiency](PLOTS/mi0007265000000_efficiency_sector_ratio_maps_high_theta_efficiency_trend.png)
- [Per-sector ratio data](PLOTS/mi0007265000000_efficiency_sector_ratios.csv)
- [Efficiency/asymmetry summary](PLOTS/mi0007265000000_efficiency_asymmetry_summary.csv)
- [Azimuthal ratio data](PLOTS/mi0007265000000_azimuthal_efficiency_ratios.csv)

### Regional correction factors for real-data angular distributions

The correction table uses 13 broad angular regions: one θ=0–30° band over all
azimuths, four 90° φ sectors for θ=30–60°, and eight 45° φ sectors for
θ=60–90°. The diagonal per-region correction is

```text
factor(region) = truth angular share(region) / fitted angular share(region)
```

For a real-data fitted θ–φ histogram, multiply each region's count by its
factor, then renormalize the corrected histogram. The recommended factor file
uses the MINGO00 simulation whose four **measured Task-4 robust efficiencies**
are closest in Euclidean distance to the requested real station's four robust
efficiencies. The default target is MINGO04 `mi0426284104559`; its geometry has
the same plane separations as the efficiency scan. The selected simulation is
`mi0007260000000`, with robust-efficiency vector distance 0.144 from the data.
All 13 recommended regions have at least 20 truth and 20 fitted events.

The CSV `mi0007265000000_angular_region_correction_factors_by_efficiency.csv`
contains these factors for every scan simulation, both pooled over all
observed trigger classes (`scope=ALL`) and split by observed trigger. The
efficiency matrix plots the 13 all-trigger factors against the mean configured
plane efficiency. The MINGO04-specific CSV has one directly usable factor per
region; the companion heatmap maps those regions onto their θ and φ ranges and
prints the factors in the cells. The earlier 80-cell outputs are retained with
`__80_regions` in their filenames.
The trigger-specific recommendation PNG compares the 13 factors across
observed trigger types, using the same nearest-efficiency simulation. The
trigger-by-efficiency PNG has one panel per observed trigger and shows how its
13 factors change across the 12 scan samples. The accompanying CSVs provide
the exact values; the efficiency-scan CSV includes both pooled (`ALL`) and
trigger-specific rows. White cells and em dashes mark regions with fewer than
20 truth or fitted events, where the factor is not recommended for use.
Jeffreys smoothing (0.5 count per cell) prevents zero-count cells from
producing infinite values; raw truth/fitted counts and `supported_20_each` are
included so weakly populated cells can be identified.

Generate only these new outputs, without rebuilding the existing sky maps or
migration plots, with:

```bash
python3 PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/analyze_sector_response_efficiency_scan.py \
  --correction-only --data-station MINGO04 --data-basename mi0426284104559
```

These are shape corrections among events present in the sidecar/fitted output.
They do not correct total rate or account for generated particles that failed
to produce any output event. They are also a diagonal approximation: unlike
the full sector-response matrix, they do not unfold migration between angular
cells. Use them for a simple per-region correction; use the migration matrix
for a full unfolding.

## Fit errors over the z=0 position

The fitted `event_x` and `event_y` are the track intercept at z=0 after the
fitter normalizes the first plane to z=0. The script projects the sidecar truth
to that same reference plane using the STEP_1 generation-plane offset, then
maps angular separation and x/y position error over the true x-y position.
There are also separate spatial maps for each observed trigger pattern and a
trend plot across the 12 matching efficiency samples.

For the default sample, the position maps show localized high-error bands,
especially around y≈−125 to −75 mm and y≈75 to 150 mm. Some populated 25 mm
cells in those bands have a 90th-percentile angular separation of about 53–57°.
Across the efficiency scan, the global position-error RMSE changes only from
about 46.8 mm at mean efficiency 0.518 to 45.1 mm at 0.913; the 90th-percentile
angular separation shifts from about 37.9° to 35.6°. This suggests position
can localize poor fits more strongly than the global average changes with
efficiency.

## Opposite-sector asymmetry

The opposite-cell analysis uses coarse θ bands (0–30, 30–60, 60–90°) and eight
45° φ sectors. Each sector is paired with the sector 180° away at the same θ,
and plots (2(a_1-a_2)/(a_1+a_2)) against mean plane efficiency. The CSV also
includes pair counts and approximate counting errors. This coarser binning
keeps useful statistics in the high-θ tail; plotted error bars show an
approximate 95% counting interval using a Jeffreys-binomial variance, so a
zero-count opposite sector retains uncertainty. For this angular asymmetry
only, each event must also pass the Task-5 at-most-two-adjacent-strips gate,
with strip activity defined by calibrated qsum above its per-file Task-2
crosstalk threshold. The analysis now separates events by their
observed trigger type and writes a figure for each type with at least 1,000
events. The two azimuth conventions and three θ bands are shown in every
figure. Since the defined asymmetry ranges from -2 to +2, the plots show that
full range; sparse trigger/θ combinations have correspondingly large errors.

- [Fit errors over x-y at z=0](PLOTS/mi0007265000000_fit_error_vs_position_z0.png)
- [Spatial angular-error maps by trigger](PLOTS/mi0007265000000_fit_error_position_by_trigger.png)
- [Fit quality vs efficiency](PLOTS/mi0007265000000_fit_quality_vs_efficiency.png)
- [Per-trigger opposite-cell asymmetry figures, both azimuth conventions](PLOTS/BY_TRIGGER/)
- [Per-trigger opposite-cell asymmetry values and counts](PLOTS/mi0007232000000_opposite_sector_asymmetry.csv)
- [Task-5 cluster-gate selection counts by trigger](../../MINGO_SIMULATION_VS_DATA/ANGULAR_SKY_COVERAGE/PLOTS/task5_cluster_gate_selection_by_trigger.csv)

Each per-trigger opposite-sector figure has two rows. The first preserves the earlier φ edges (-180° to 180° in 45° steps). The second shifts the edges by 22.5° so sectors are centered on compass headings, assuming φ=0 points North. Each row shows the same three broad θ bands and four opposite-sector pairs. The asymmetry is bounded by -2 to +2 according to the stated `2(a1-a2)/(a1+a2)` definition.
- [Spatial error summaries by trigger](PLOTS/mi0007265000000_fit_error_position_by_trigger.csv)

Run with:

```bash
python3 PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/analyze_sector_response_efficiency_scan.py
```

Use `--reference-basename mi...` to choose another geometry group.
