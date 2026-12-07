# Stage 1 Step 1 source navigation and simplification register

User-directed priority: remove obsolete code first; understand the scientific and operational responsibility of active blocks before deeper changes. The governing sequence is [linear reconstruction execution](LINEAR_RECONSTRUCTION_EXECUTION.md). This is a source-navigation map, not a new execution framework.

## Verified baseline

Coincidence entry points inspected at immutable revision `5000ca1232d31ec5e364f1c819337bfcbb68107e`. Line anchors refer to that revision; use named symbols and source markers for future navigation. Paths relative to `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/`. Total baseline: 32,508 split lines. Dedicated self-trigger scripts need a separate detailed map.

| Task | File | Baseline split lines | Scientific responsibility |
|---|---|---:|---|
| 0 | script_0_acq_to_raw.py | 799 | Raw acquisition decoding, mapping and measurement presence |
| 1 | script_1_raw_to_clean.py | 5640 | Channel acceptance from measurement presence and Q/T relationships |
| 2 | script_2_clean_to_cal.py | 13820 | Global calibration and strip reconstruction |
| 3 | script_3_cal_to_list.py | 7075 | Plane reconstruction from accepted strips |
| 4 | script_4_list_to_fit.py | 5174 | Detector/event reconstruction and independent track fitting |

## Task 0: acquisition to raw

- Load, parse, physically map measurements. Preserve event identity and acquisition type; no added physics cut.
- `# MEASUREMENT ACTIVITY AFTER PHYSICAL CHANNEL MAPPING` (582): initialize 64-bit measurement mask, identity post-mask. Preserve separate historical charge-only topology.
- `validate_activity_transition(read_df, 0)` (628): validate masks and population, route coincidence/self-trigger/auxiliary streams, canonicalize and publish. Routing is not detector rejection.
- Next audit: distinguish essential decoding, exposure and publication from recoverable count diagnostics.

## Task 1: raw to clean

- Helpers and runtime setup through CLI/configuration and acquisition selection: load raw Parquet, resolve effective configuration and geometry, prepare channel names and preserve identities. Raw text decoding belongs to Task 0.
- Input assembly and geometry validation (3989–4126): preserve raw mask/exposure and mapped measurement columns. Identify operational versus scientific dependencies before extraction.
- `# INPUT: TASK 0 pos_column_activity.` (4157): infer channel presence by Q OR T. Q AND T defines coincidence-valid candidate channels. Raw channel pattern rates and counts are diagnostics, not acceptance.
- 4167–4679: configured limits, plotting/count and legacy threshold diagnostics. Some comments still describe historical zeroing; inspect operations rather than trusting headings.
- `# PRODUCTION FILTERS` (4680): evaluate mismatch/relationship filters using matched channel support; preserve selected offenders and configured relational criteria.
- `# LOCAL CHANNEL CONDITIONS` (4719): construct local pass bits from validity and offender masks; `finalize_component_activity` (4727) commits pre AND passes, derives topology and exposes accepted Q/T copies. This is the scientific boundary.
- 4750–5555: filter metadata, counts, monitoring and figures. Separate acquisition/calibration metadata from recoverable secondary studies.
- `validate_activity_transition(working_df, 1)` (5565): validate and publish cleaned Parquet; move input only under permitted routing policy. No further cut.
- First cleanup staged: 11 obsolete definitions; 5640 → 5481 split lines. FLOW comments identify major boundaries without reordering operations.

## Task 2: clean to calibrated (highest complexity)

- Helpers/configuration before `# Load dataframe(s)` (7404): calibration estimators, numerical algorithms, sample support, plotting, operational configuration. Classify by actual callers and purpose; optional does not imply unused.
- 7404–7470: read and validate cleaned inputs, calibration provenance, accepted channel masks and routing; join compatible inputs.
- `# INFER INPUT ACTIVITY BEFORE CALCULATING STRIP MAGNITUDES` (7471): endpoint OR determines pre-strip occupancy, endpoint AND determines double-ended reconstruction support. Raw/accepted endpoint copies are working inputs. Calibration estimation eligibility is not application eligibility.
- 7513–7896: snapshots, calibration sample selection, independent crosstalk-pedestal sample (7723), metadata/support counts. A private calibration population does not replace the event table. Audit every snapshot for use and recoverability.
- 7897–8141: geometry and calibration-source resolution, make/file/null modes, validation of sign convention and matrices. Keep required external calibration compatibility and explicit failures.
- `# ------------------- TASK_2: calibrations` (8142): charge-side/front-back calibration and associated estimation/application/diagnostics. Need finer symbol-level dataflow map of active estimators before numerical change.
- `# -------------------------- Semisums and semidifferences` (9820): construct strip Qsum/Qdif/Tsum/Tdif from paired endpoints, timing calibration, strip-local slewing and offsets. Preserve support and numerical provenance. 9901 contains separate diagnostic snapshot calculation; 10721 concerns pre-offset residuals; 11612 persists calibration validity provenance. Audit recoverable diagnostics versus irrecoverable estimator support.
- `# LOCAL STRIP ACCEPTANCE` (11932): evaluate calibrated magnitude conditions on double-ended support; combine with relational offender mask; `finalize_component_activity` (11955) and accepted observable publication. No single-ended accepted strips.
- 11958–13737: post-acceptance monitoring, calibration/execution metadata, activation/streamer summaries, diagnostic outputs. Identify actual repeated filter evaluations and data dependencies. Do not remove calibration support provenance with plot code.
- `validate_activity_transition(working_df, 2)` (13740): validate and publish calibrated acquisition(s) with routing/exposure preserved.
- Priority: distinguish estimator/sample construction, application to all valid measurements, local acceptance and metadata. Eliminate redundant work at its origin, not merely move it into a new monolith.

## Task 3: calibrated to listed

- Helpers/configuration and `# Load dataframe(s)` (4104): read accepted strips and exact upstream calibration/geometry provenance. Joined frame at 4171; validate geometry before reconstructing.
- `# INFER INPUT ACTIVITY BEFORE CALCULATING PLANE MAGNITUDES` (4429): OR strips to plane mask; decode per-plane strip activity. Pattern strings, numeric codes and adjacency/dispersal labels (4441–4482) are candidate recoverable diagnostic fields.
- 4483–5795: plane timing, charge and coordinates from accepted strip magnitudes; Y at 5545 and raw plane magnitude construction around 5622. Distinguish geometry, timing/charge weighting and validity from diagnostics. Do not confuse physical charge conversion with detector-level rejection.
- `# LOCAL PLANE ACCEPTANCE` (5796): evaluate finite reconstructed values, local/relational constraints and selected offenders. `component_condition_mask`, then `finalize_component_activity` (5837) commits pre AND passes; accepted plane quantities materialized.
- 5854–6984: diagnostics, filter reports, activation snapshots and metadata. Determine exact recoverability downstream.
- `validate_activity_transition(working_df, 3)` (6985): publication boundary.

## Task 4: listed to fitted

- Helpers/configuration and `# Load dataframe(s)` (2573): validate upstream activity and accepted observables, materialize working aliases, preserve per-source routing.
- `# INPUT: accepted Task 3 plane observations` (2772): infer event presence before fits; use authoritative accepted planes and measured coordinates.
- 2780–3011: event and geometry context, validation and metadata. 3012 extracts detector measurement arrays.
- 3069–3219: detached and TimTrack calculations; input artifacts must not supply stale solver results. Preserve independent fit algorithms and measured detector geometry. 3247 computes detector event charge separately from fitting.
- `combine_task4_fits` (around 3300), `# LOCAL EVENT ACCEPTANCE` (3304): explicit event pre-mask, fit eligibility/attempt/success, configured final conditions; detector event bit and fit acceptance differ. Currently `apply_task4_final_filter` both evaluates conditions and applies detector AND; separate these responsibilities next, preserving exact semantics.
- 3330–5089: monitoring, physics characterizations, metadata, compact/full output selection. Distinguish fitted lake essential fields from diagnostics. Step 2 owns recoverable studies; do not activate deferred alias format during cleanup.
- `validate_activity_transition(working_df, 4)` (5090): final validation and ungated fitted publication. Preserve earlier authoritative masks, event identity and fit status.

## Retired Task 1 code (staged, not validated)

Original definitions preserved at immutable [source revision](https://github.com/csoneira/mingo-computing/blob/5000ca1232d31ec5e364f1c819337bfcbb68107e/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_1/script_1_raw_to_clean.py).

| Definition | Reason |
|---|---|
| `get_tt_color` | Unused local plotting color lookup (3 definition lines) |
| `build_task1_channel_pattern_series` | Superseded charge-inferred activity; authoritative mask provides pattern (21 definition lines) |
| `process_line` | Obsolete local raw-text parser; Task 1 reads Task 0 Parquet (7 definition lines) |
| `contains_malformed_numbers` | Obsolete local raw-text parser; Task 1 reads Task 0 Parquet (2 definition lines) |
| `_parse_raw_line_fast` | Obsolete local raw-text parser; Task 1 reads Task 0 Parquet (11 definition lines) |
| `_build_task1_input_dataframe` | Obsolete local raw-text parser; Task 1 reads Task 0 Parquet (8 definition lines) |
| `append_removed_rows_from_mask` | Unused historical rejected-row or filter-stage reconstruction helper (6 definition lines) |
| `build_task1_channel_filter_stage_frames` | Unused historical rejected-row or filter-stage reconstruction helper (25 definition lines) |
| `compute_tt` | Superseded charge-inferred activity; authoritative mask provides pattern (18 definition lines) |
| `is_valid_date` | Obsolete local raw-text parser; Task 1 reads Task 0 Parquet (12 definition lines) |
| `_normalize_line_for_numpy` | Obsolete local raw-text parser; Task 1 reads Task 0 Parquet (10 definition lines) |

Also removed their exclusively associated parser regex/year definitions, dead raw parser import, local color-map initialization, old channel-pattern ordering and excess blank lines. Retained TT_COLOR_LABELS because an active plot still uses its ordering. No intentional numerical or publication-schema change. No active test removed or weakened.

Reference audit: current principal-script exact identifier scan; active-branch inspection of eight relevant shared tests (reconstruction audit/activity, raw parser, runtime/final plot split, pipeline inventory, reprocessing options, periodic plotting, acquisition exposure); default-branch GitHub code search for retired identifiers. Same-name results in legacy, shared parser or other task modules are not evidence of calls into this Task 1 script. Default-branch search is not an exhaustive active-branch proof; branch-wide tracked-text and AST/import/config consumer check required before integration. Remaining restoration functions deliberately retained pending independent checks. No top-level definition with just one identifier occurrence was found in baseline Tasks 0, 2, 3 or 4; this does not prove that branches, imports or transitively dead helpers are live.

## Integration and validation

The active C-026 handover was still READY at preparation time, although CI completed successfully; user reported Codex finished locally. Do not overwrite that packet. This staging commit is independent and not a READY execution packet. After reviewing published C-026 evidence, integrate only if the touched source is unchanged or safely reconciled. Compile Task 1, run reconstruction/activity/raw-parser and runtime-final plot tests, inspect branch-wide references (including string-based AST loaders), then one real coincidence Task 1 replay on the same saved input/config/reference as C-026 if available. Require decoded table equality, accepted-mask and metadata equality (excluding generation/run provenance), no production changes. If missing references or unexpected failures, return exact evidence rather than repair tests to suit the deletion.

Next map each major active block with explicit input, output, masks, calibration/config dependency, side effects, consumers and disposition. Prioritize Task 2, then Task 3. Remove genuinely unused imports/constants/branches transitively only after reference checks. This register is intentionally a first navigation pass, not an exhaustive call graph.
