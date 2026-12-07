# Preparation: Stage 1 analysis-task boundary

User decision 2026-12-07: Step 1 is universal reconstruction (Tasks 0–4); Step 2 contains scientific gating, characterization and analysis-dependent plots, with its own metadata per task. The previous single-Step-2-entry-point requirement is superseded. Preserve event IDs, authoritative masks and calibrated observables; changing a scientific selection must not rerun calibration or track fitting.

**Isolated preparation only.** C-016 is active on fix/task2-calibration-contract. This branch is based on 27a64fe8bb974e80a60d2fa7f7c0f7cc78638f98; do not merge/cherry-pick before reviewing C-016. No active branch, handover, production service or station data has been changed.

## Implemented preparatory relocation

- Move the Task 5 executable, local helper modules, tests and four tracked config files into STEP_2/TASK_5 (commit fb0760188d6634fc6198a4d5638e0994f4cc4f2d). Keep continuous numbering to preserve existing task-5 provenance and downstream compatibility.
- Task 5 new status, execution, filtering, profiling and scientific metadata go under station STAGE_1/EVENT_DATA/STEP_2/TASK_5/METADATA. Do not copy or rewrite old Step 1 metadata. The shared configuration loader accepts an explicit step number, defaulting to the previous Step 1 behavior. Common calibration/parameter defaults still read from Step 1.
- The combined characterization driver temporarily owns Task 6 metadata under STEP_2/TASK_6/METADATA, including numerical acquisition JSON and separate execution/status/profiling CSV files. The existing derived record reader checks this directory first and uses former STEP_2/ACQUISITIONS as read-only fallback. Plot products use TASK_6/PLOTS. Existing files are not moved. This combined driver is transitional until scientific families are split. Operational CSVs use the current shared metadata writer and its policy; independent Step 2 publication policy and plot-run records remain to implement.
- Step 1 guide temporarily invokes the relocated Task 5 executable as a bridge. Existing queue and gated lake paths remain intact to avoid an unvalidated production-flow change. This is **not the final separation**. The old Task 5 queue still consumes fitted files; do not activate this preparation branch as the production pipeline. Further hard-coded path consumers/tests/config mirrors must be checked before activation. CI is not configured to run on arbitrary prep branch pushes.

## Target chain (proposed continuous task numbers)

| Step | Task | Responsibility | Source |
|---|---|---|---|
| 1 | 0–4 | Decode/calibrate/reconstruct tracks | Acquisition and reconstruction-required calibration |
| 2 | 5 | Configurable gate bits and study selections | Immutable fitted acquisition |
| 2 | 6 | Mask-derived topology, activation, migration | Fitted acquisition plus explicitly selected gating product |
| 2 | 7 | Telescope and robust efficiency | Fitted measured-plane sample, not the analysis-gated subset |
| 2 | 8 | Charge/time/spatial characterization | Explicit retained numerical observables and authoritative masks |
| 2 | 9 | Fit-quality/angular characterization | Fitted tracks, optionally explicit analysis gate |

One Step 2 guide schedules tasks in a chain; task-specific scripts have their own configuration, metadata, profiling/status and plot products. Dependencies are scientific, not artificial: e.g. changing an angular gate must not invalidate ungated detector efficiency. No per-event copies unless necessary; use durable event IDs and generation-bound products. Plotting stays in shared compact modules.

## Required cutover after C-016

1. Preserve a durable, authoritative **ungated fitted lake** before Task 5 consumes anything. Audit existing queue housekeeping: Task 5 currently moves Task 4 outputs into its queue, deletes duplicates, touches the input timestamp, and can move wrong-station explicit inputs. Remove these operations from the read-only fitted source. Do not use the already-gated lake as universal input or silently reconstruct missing intermediate quantities. Historical fitted artifacts in former Task 5 queue/completed directories need an explicit, generation-aware retention/migration decision.
2. Store gate configuration identity (resolved expressions and bit mapping, configuration/profile hash, source Task 4 generation) and output generations. Different studies must coexist, or at minimum never silently overwrite a different profile. Preserve existing downstream PARQUET_LAKE default-profile compatibility during transition; distinguish default gated products from the universal fitted lake. Keep independent gate bits and reconstruction acceptance. Audit Task 4's scientific selections and Task 5's optional angle corrections separately; a path migration does not establish that all current Task 4 cuts are reconstruction-only.
3. Move Task 5 queue and scheduler ownership to Step 2. Remove temporary bridge from Step 1 guide and remove Task 5 from Step 1 run matrix. Add one bounded Step 2 chain guide with resource/lock/production guards. Audit QA retry, metadata export/gating, traffic/status, recovery manifests, archival/retention, downstream accumulation and every direct script/config reference. Do not redirect new outputs into historical Step 1 metadata. QA should dynamically read new task metadata and label historical fallback, without blending generations.
4. Split current characterization driver by coherent scientific target (Task 6 topology, Task 7 efficiency, later Task 8/9 as inputs become available). Reuse numerical kernels and plot functions; each target owns its freshness, metadata and output. Avoid recomputing common statistics and avoid repeated scans or independent estimators for plots. Read from universal fitted data where possible; only gate-dependent quantities depend on a gate profile.
5. Validate with the C-016 saved fitted acquisition: same gate configuration, exact decoded gated output before/after; same gate profile and derived values; fitted source unchanged; two different gate profiles may produce different gate bits but identical reconstructed observables and ungated efficiencies. No repeat Tasks 0–4 solely for Step 2 changes. Verify new metadata paths, untouched old metadata, reader integration and scheduling in scratch. No production activation until explicitly authorized.

Next actor: ChatGPT after C-016. Do not send Codex a second packet during current replay.

## Implementation checkpoint after C-016

C-016 completed successfully: exact 12,137×183/745 reconstructed tables, actual 12,137×688 gated lake, 2,021 efficiency and 75 robust-efficiency scientific fields exactly matched, 38 plots, cache and QA-reader validation. The first Task 5 attempt confirmed that its legacy queue housekeeping moved the explicit fitted input. The prepared code removes this behavior rather than retrying a moved path.

Implemented on preparation branch:
- Task 4 publishes `STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE/fitted_*.parquet`. Existing `PARQUET_LAKE/postprocessed_*.parquet` remains the default gated product for downstream compatibility. Task 5 requires explicit fitted input with Task 4 generation and no Task 5 provenance; queue selection and file mutation removed. Named profiles write to separate Task 5 output and metadata directories, including resolved bit mapping and expressions in artifact attrs. The same profile name refers to its latest configuration; use distinct names for coexisting scientific studies.
- Step 1 guide and run matrix stop at Task 4. New bounded Step 2 guide runs default gating, topology and efficiency tasks, with independent caches. Gating checks fitted and output signatures, config/code fingerprint and matching generation. A gate failure does not invalidate ungated characterization. Cron template invokes the new guide; `config_step_2.yaml` remains disabled until verified. No installed cron changes.
- Task 6 topology/activation/fit-population metadata and Task 7 efficiency metadata are computed separately from the fitted lake; Task 6 explicitly labels the reconstruction acceptance projection `tt_task4_accepted` instead of falsely implying an analysis gate. Actual overlapping gate counts belong to Task 5. The previous combined driver is removed from scheduled code; shared computational kernels remain. Each task owns its METADATA and PLOTS directories, per-task plot configuration, and execution/status/profiling CSVs. Numerical JSON is authoritative; readers retain historical fallback. QA reads Task 5 current CSVs directly and existing efficiency QA steps read Task 7 records through the existing presentation adapter.
- Tests cover split estimator equality, metadata source selection, Step 2 write policy independence and gate scheduling with actual synthetic parquet generations. Code CI and real-acquisition validation are required before enabling the new guide.

Remaining: C-017 must compare new fitted/gated decoded tables and numerical metadata to C-016, validate profile independence and scheduler cache, and check Step 1 files unchanged by Step 2. Historical fitted archive migration, offload/retention, remaining direct Task 5 queue/config consumers, Stage 2 gated-profile accumulation, new generalized QA categories and Tasks 8/9 remain pending. A gate profile can depend on station/calibration external inputs; the scheduled fingerprint currently covers the common Task 1/5 config and shared code, not all external mutable QA/run-dictionary state. Do not claim production completeness until those dependencies are audited.

## Active branch integration

The preparation delta was integrated without conflicts onto C-016 evidence head `e24e827` in active commit `f0e16f44`. The old preparation branch is historical; do not cherry-pick again. C-017 in CONTINUATION.md is the sole next local validation packet. Scheduler stays disabled until validated; no deployment. The earlier preparatory-only bridge description above is superseded by the implemented chain.
