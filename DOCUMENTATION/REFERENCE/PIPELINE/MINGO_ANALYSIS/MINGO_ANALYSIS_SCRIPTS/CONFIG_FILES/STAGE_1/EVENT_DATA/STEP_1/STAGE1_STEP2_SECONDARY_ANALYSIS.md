# Stage 1 Step 2: scientific secondary analysis

## Ownership and boundary

The reconstruction code now resides in `STAGES/STAGE_1/EVENT_DATA/STEP_1/` (both trigger branches and their guide). Detector characterization resides in `STAGES/STAGE_1/EVENT_DATA/STEP_2/`. Stage 2 is reserved for temporal accumulation and integration of the Stage 1 products. The existing Parquet lake and Step 1 station data/configuration paths are unchanged. The new characterization outputs are stored at station `STAGE_1/EVENT_DATA/STEP_2/ACQUISITIONS`. Stage 2's current independent accumulation schedule is unchanged; explicit integration of characterization products into downstream datasets is subsequent work, not a blocking dependency introduced by this relocation.

Stage 1 Step 1 is responsible for event reconstruction. Each task reads its upstream event table and binary pattern, constructs its new observables and candidate pattern, applies its centralized acceptance conditions, constructs the filtered pattern, and writes the result. Stage 1 must retain the event identity/order/population, authoritative activity and gate masks, reconstructed observables, geometry, calibration actually used and its provenance, exposure information, and operational status. These are reconstruction data or indispensable metadata; they are not optional diagnostic summaries.

Stage 1 Step 2 is responsible for scientific quantities derivable from the completed event data in the Parquet lake. It must not alter reconstruction results. A change to a derived estimator must not require rerunning reconstruction. The single entry point is `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/lake_to_derived.py`; keep its calculations in cohesive importable modules.

## Inventory and migration status

| Existing task | Retain in Stage 1 | Move to Stage 1 Step 2 | Status |
| --- | --- | --- | --- |
| 0 | Acquisition decoding, event identity, measurement masks, observed time coverage | Raw pattern/plane occupancy counts and distributions | Plane counts implemented |
| 1 | Channel quantities, acceptance and channel masks | Conditional channel activation matrices, by-trigger-type matrices, contagion summaries, pattern counts, topology migration, trigger rates and noise summaries | Channel activation and plane migration implemented; duplicate activation calculation/plotting removed; further summaries and QA routing pending |
| 2 | Charge/time calibration estimators required by reconstruction; applied constants and support; calibrated strips, masks and local decisions | Activation and topology summaries, efficiency/noise diagnostics, diagnostic CRT and spectra not used in calibration | Topology implemented; other families pending; retain calibration-internal estimates/support |
| 3 | Strip-to-plane reconstruction, measured plane charge/time/positions and masks | Strip multiplicity/pattern distributions, activation, plane migration, empirical efficiency, offender summaries, plane charge-spectrum FWHM by strip count | Mask-derived distributions and plane migration implemented; other families pending |
| 4 | Fit inputs, track parameters and residuals used in reconstruction/acceptance, fit lifecycle, final event mask, fit/calibration geometry and provenance | Telescope and robust efficiency, projection/ellipse diagnostics, fit-comparison and residual distributions, rates, topology migration | Telescope/robust efficiency and migration implemented; duplicate CSV producers removed; QA and main heatmap consumer routed to Step 2; other diagnostics pending |
| 5 | Gate definitions, actual gate bits and accepted-event data | Gate population/rate summaries, topology migration, distributions | Plane migration implemented; gate summaries pending |

Distinguish diagnostic quantities from reconstruction dependencies before removing a producer. In particular, Task 4's empirical standardized chi-square is currently a persisted event quantity; check its use by filtering/consumers before moving it. Some historical diagnostics use raw or rejected numerical samples or intermediate calibration candidates absent from the compact lake. Do not silently substitute accepted data. Retain the minimum required reconstruction input/statistic or explicitly mark an analysis unavailable. Do not retain massive diagnostic tables simply to make a task self-contained.

## Mask semantics and derived statistics

- Channel, strip and plane labels are functions of authoritative masks, not charge/time nonzero tests. Keep Task 0's existing charge-only trigger topology convention. Task 4 measured plane topology is distinct from accepted-fit status; Task 5 gate topology is zero for rejected events.
- Use exact integer migration counts including the empty topology, and explicit plane label order. Each available pre/post or adjacent-stage matrix covers the same preserved event population.
- Channel activation stores the integer joint counts `N(i,j)`. Conditional activation is `N(i,j)/N(i,i)` with missing (not zero) when the denominator vanishes. The row is the conditioning channel and the column is the target. Preserve the existing plane/strip/F-B presentation order and map it to the authoritative bit indices. By-trigger-type selection matches the legacy Task 1 selection. The count representation permits exact pooling before normalization.
- Telescope/robust efficiency uses measured accepted-plane combinations and positions, reference-plane charge, and the actual acquisition-resolved Task 4 efficiency context. The scientific estimator was extracted from Task 4 without intentionally changing its definitions. It is not conditioned on successful track fit or global event acceptance merely because the latter is available.
- Exposure means recorded coverage, not measured live time unless documented. Do not fabricate exposure or geometry. Historical files lacking recorded efficiency settings remain eligible for supported mask summaries but report efficiency unavailable.

## Execution and publication

The job reads `STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE/postprocessed_*.parquet` under each existing station, projects needed columns, and atomically publishes one strict JSON record per acquisition under `STAGE_1/EVENT_DATA/STEP_2/ACQUISITIONS`. It does not write into the lake. A source signature and analysis revision permit skipping unchanged inputs; missing data is explicit. No large per-event secondary tables are added. The analysis-PC cron template schedules this script every ten minutes with a production gate, resource gate and flock; at most 32 changed acquisitions are attempted per station per invocation. This is committed scheduling configuration, not an installed or activated production cron.

```bash
python PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/lake_to_derived.py 1
# isolated validation only:
python PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/lake_to_derived.py --lake /scratch/lake --output-dir /scratch/derived --max-files 1
```

## Cutover and plotting

C-015 established exact Task 1/4 decoded table equality and matched 2,021 efficiency fields, 75 robust-efficiency fields and 1,024 clean activation entries plus six TT groups on one fitted acquisition. Actual Task 5 integration remains pending: C-015's explicit path pointed at a file already handed off by Task 4. The next packet uses the actual transferred input.

The duplicate Task 1 activation/contagion and Task 4 telescope/robust-efficiency producers have now been removed, including their two transitional flags. The Step 2 renderer consumes the same numerical JSON and provides plane/strip topology, migration, raw/clean activation (including legacy required TT124/134 panels), efficiency/robust-efficiency curves and fit counts. Configuration lives in `SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/config_plots.yaml`. The same scheduled CLI renders up to two new plot acquisitions per station per invocation into station `STAGE_1/EVENT_DATA/STEP_2/PLOTS/<source_stem>`, with independent manifest freshness. Use `--no-plots` for numerical-only operation. No reconstruction call is required for plot regeneration.

QA steps 5/8 and the main ancillary efficiency heatmap load Step 2 records directly. Historical CSVs are explicitly labeled fallback; no per-field merging across generations. Existing Task 1 scalar activation information is preserved in the numerical JSON; a generalized QA route for additional families is subsequent work. Other historical standalone tools can require adaptation. Keep only genuinely transient calibration/debug plots in reconstruction. See [plotting migration inventory](https://github.com/csoneira/mingo-computing/blob/fix/task2-calibration-contract/DOCUMENTATION/STAGE1_STEP2_PLOTTING_PREPARATION.md).

## Validation

Compare one saved acquisition before and after changed tasks using exact decoded DataFrame equality; compare relocated numerical values, not plot pixels. C-015 results are recorded in [the committed report](C015_STAGE1_STEP2_COINCIDENCE_VALIDATION.md). Code CI for the QA integration checkpoint `7b5f57d`: 768 passed, 13 skipped, 441 warnings. Latest code `75244f2` CI pending when prepared. C-016 will validate actual finalized lake, plotting cache and downstream readers; no production deployment or historical data rewrite.

## Directory migration checkpoint

Code commit `6318a3ab2f519d18967b91a65de5cc6ae46645ee` relocates 42 tracked files, updates executable paths in cron, operational status/audit utilities, comparison scripts, tests and runtime directory setup, and replaces fixed-depth import/test root discovery where needed. Scientific algorithms, thresholds and existing reconstruction data paths are unchanged. Existing Step 1 cron lock and log names remain stable. The new Step 2 job retains its 10-minute schedule and guard/lock policy. No production service or cron installation was performed. C-015 remains the numerical validation packet; use the pinned original revision if already running. A cached output at the former experimental Stage 2 Step 0 path is not automatically moved or deleted; the new path can regenerate from available lake inputs.
