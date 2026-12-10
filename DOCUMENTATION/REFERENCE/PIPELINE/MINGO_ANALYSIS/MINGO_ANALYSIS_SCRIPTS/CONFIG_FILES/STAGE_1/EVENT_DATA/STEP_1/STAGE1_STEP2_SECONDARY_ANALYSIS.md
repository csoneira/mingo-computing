# Stage 1 reconstruction and analysis-task contract

## Current compact v3 boundary (2026-12-10)

**Deferred by user.** Immediate release ends at Step 1 Task 4. Step2 tasks, profiles, scheduling and consumer migration are not release gates and will be revisited independently. R003 fixed-default prototype validated 11 tests and exact YAML membership for 12,137 events at e74c1d150343b432cf93893f1731c3060ae47397; preserve existing source and evidence, do not extend or activate it now.

The accepted J006/M001/R001 Step 1 implementation supersedes the older single fitted-lake layout described below. An external station root contains `lake/PARQUET_LAKE/TASK_0..4` with task-local PRE/FILTER/POS masks, archive hard links and a Task4 SCIENCE sidecar. See [task lake design](ESSENTIAL_TASK_LAKE_DESIGN.md). The older FITTED_LAKE/generation-based Step2 guide is **not compatible** with this schema and remains disabled; do not activate or silently adapt with fabricated columns. Earlier sections are historical specifications of retained legacy behavior, not an installed compact interface.

R003 candidate `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/script_5_compact_gates.py` explicitly reads the completed acquisition's calibrated, listed and fitted identity/geometry/local masks, checks exact event-ID population and PRE transitions, and publishes a disjoint five-column gated Parquet (event_id, datetime, acquisition_type, param_hash, uint64 gate_mask). Six fixed default v1 gates correspond to config_gates_task_5.yaml: bit0 all rows, bits1–4 progressively bounded strip multiplicity/contiguity, bit5 nonadjacent strips. Topology is Task2 POS restricted to Task3 POS planes, gated by detector Task4 POS (not accepted track). No charge-nonzero inference, no filtering rows or rewriting inputs, no added inherited masks. Custom profiles or modified YAML are not supported by this fixed-default entry point; changing the default requires kernel/test review. Output is an independent scratch product, not the historical postprocessed Parquet or an operational lake publication. R003 validation accepted, with exhaustive 65,536-pattern YAML equivalence and exact real acquisition membership. No further Step2 work in this release. No plots.

Task6 and Task7 compact consumers are still pending. Raw trigger topology may use charge-only occupancy as historically defined; reconstruction channel Q AND T is not a substitute. Efficiency must use justified measured plane sample, actual geometry and resolved estimator context; missing exposure/context explicitly unavailable. Keep legacy consumers isolated and preserve original products. Source release is separate from operational activation.

## Historical reconstruction and analysis-task contract (pre-v3)

**Current development priority (user, 2026-12-07):** establish the scientifically correct, simple universal reconstruction and its fitted Parquet interface before expanding independent studies or ancillary infrastructure. Step 2 grows progressively by extracting recoverable studies from Step 1, not by imposing analysis-specific dependencies on reconstruction.

| Task | Reconstruction level |
| --- | --- |
| 0 | Column |
| 1 | Channel |
| 2 | Strip, with global calibration responsibility |
| 3 | Plane |
| 4 | Detector |

Each principal reconstruction script should visibly read input and incoming authoritative activity, reconstruct current-level observables, construct candidate activity, evaluate centralized reconstruction conditions, construct filtered activity and publish the next product. Task 0 establishes initial activity from decoded measurements. Task 2 has additional calibration orchestration (sample selection, estimation/retrieval, validation, application and provenance) but otherwise follows the common sequence. Task 4 publishes the ungated fitted product, retaining distinct detector and track-fit acceptance. Keep numerical algorithms in cohesive testable modules and preserve the estimator and population when relocating a study. The fitted schema must be sufficient for justified subsequent studies without retaining arbitrary diagnostic intermediates.

Stage 1 Step 1 (Tasks 0–4) produces the universal reconstructed event table and its authoritative activity masks, measured/calibrated observables, track fit, calibration provenance, event IDs, recorded exposure and reconstruction acceptance. Task 4 publishes the ungated fitted acquisition at station `STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE/fitted_*.parquet`. Step 2 does not move, delete, edit, or consume this source. A change of scientific gate or secondary estimator must not require reconstructing tracks or calibration.

Stage 1 Step 2 is a chain of scientific tasks, not another reconstruction stage. Task 5 is analysis-specific gating; Task 6 mask topology/activation/migration; Task 7 detector telescope/robust efficiency. Task 8 detector charge/timing/spatial characterization and Task 9 fit/angular characterization are proposed next work, not implemented. Sequential scheduling does not imply a scientific dependence: detector efficiency uses the measured-plane sample before study gating. Different profiles may have different gate bits while sharing identical fitted observables.

Task 5 default output remains the previous gated `PARQUET_LAKE` for downstream compatibility. Other named profiles have separate products and metadata, with resolved gate definitions and source Task 4 generation recorded. Same profile name represents its latest configuration; distinct study names coexist. Do not equate reconstruction event acceptance with a study gate. Task 6 uses `tt_task4_accepted` for the acceptance projection, and Task 5 owns counts of each independent, potentially overlapping gate.

Each Step 2 task owns station `STAGE_1/EVENT_DATA/STEP_2/TASK_n/METADATA` and `PLOTS`, plus configuration under script SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_n. Structured numerical JSON and tabular execution/status/profiling CSVs are separate. No writing of secondary magnitudes to Step 1 metadata; historical files read-only. QA may read native records or explicitly labeled historical fallback. Scientific statistics are calculated once and plots render those results. Keep only genuinely transient calibration/debug plots in Step 1.

Stage 2 accumulates and integrates explicitly identified Stage 1 products. No silent mixing of analysis profiles or reconstruction generations.

## Scheduling and validation

The new `STEP_2/guide_step_2.py` orchestrates Tasks 5/6/7 with independent caches and bounded work, under the existing production/resource/flock guards. `config_step_2.yaml` is disabled pending C-017 validation and cutover. No production service has been changed. The new fitted lake retention/offload policy and remaining direct consumers must be resolved before activation.

C-016 validated exact reconstructed tables and true gated lake plus secondary scientific statistics, plotting and QA reads. The first legacy Task 5 launch confirmed destructive input queue housekeeping. New architecture implemented at `f0e16f44`; C-017 validates exact results on the same saved acquisition and separate gate profiles. See [migration preparation and implementation record](https://github.com/csoneira/mingo-computing/blob/fix/task2-calibration-contract/DOCUMENTATION/STAGE1_STEP2_TASK_CHAIN_PREPARATION.md) and [C-016 report](C016_STAGE1_STEP2_LAKE_VALIDATION.md).

## Historical context: previous single-driver contract

The following text records the previous architecture, superseded by the current contract above.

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
