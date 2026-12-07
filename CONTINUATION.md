# MINGO reconstruction audit — shared continuation

**Read this file after synchronizing the active development branch.** This is the single current handover between local Codex and GitHub-connected ChatGPT. See [AGENTS.md](AGENTS.md) for the operating protocol. The latest remote branch HEAD is authoritative.

## Current checkpoint — 2026-12-07

- Repository: `csoneira/mingo-computing`; branch `fix/task2-calibration-contract`; [PR #5](https://github.com/csoneira/mingo-computing/pull/5), open, mergeable, not merged.
- Latest substantive code/test checkpoint: `cb97fd6001f472510bfeb7d04b593bca3fe22716` (ChatGPT). Six known artifact-dependent crosstalk comparison consumers migrated to embedded widths or exact-generation metadata; fitted provenance preserved through simulation joins. See follow-up section in [calibration provenance audit][calprov].
- CI for that substantive checkpoint: [run 47767750509](https://github.com/csoneira/mingo-computing/actions/runs/47767750509), in progress at last inspection. Prior verified CI at `1f95033` passed (run 47765672089); C-003 local full suite had 645 passes, 13 skips, 441 warnings. Nine new focused test cases have been added; expected total 654 passes if all pass, not yet a verified result at this inspection.
- C-003 locally validated the producer metadata changes at `c52b18b`: exact normal Task 2 table comparisons (12,137 coincidence and 54,347 self-trigger rows), 1,104 numerical calibration fields max absolute difference 1.4988010832439613e-15, all four empty/inactive paths retained generation/policy identity and historical CSVs unchanged. See [C-003 report][generationvalidation]. Initial scratch geometry lookup failed because an ignored local dictionary was absent; the retry used the existing local geometry dictionary and matched the reference effective configuration. C-002 previously validated the zero-accepted-channel lifecycle through Stage 2.
- Base `main` at last inspection: `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`. No merge or production change is authorized.
- Active packet: **C-004 READY, next actor LOCAL CODEX**. Use current remote HEAD, not the last substantive code hash, for synchronization.

## Active Codex execution packet — C-004

**Status: READY. Next actor: LOCAL CODEX. Start immediately.**

Applicable to `cb97fd6001f472510bfeb7d04b593bca3fe22716` and documentation-only descendants unless superseded. Validate the comparison consumer migration; no detector reconstruction changes or new scientific decision are required. The C-003 producer validation is complete, do not repeat it.

### Changes already implemented

Read the follow-up in [CALIBRATION_METADATA_PROVENANCE.md][calprov]. The previous basename-only `load_file_crosstalk_thresholds` is replaced by `load_artifact_crosstalk_thresholds(station, basename, frame)` in `PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/task5_cluster_gate.py`. The six known consumers now supply their actual charge-bearing frame; `analyze_angular_sky_coverage.load_and_join` preserves fitted attrs after the sidecar join. The numerical comparison formula and mask were not changed. This is a diagnostic comparison gate, not the production Task 5 gate. Missing width information is an explicit error, not a reason to use an unrelated historical calibration.

### Permitted scope

Safe synchronization, local test execution, syntax/import checks, inspection and comparisons of existing saved scratch artifacts, scratch-only fixtures/CSV manipulation, report and handover documentation. No production data writes, reconstruction edits, comparison code changes, new calibration fallback, or rerun of an expensive full detector pipeline. Do not copy raw data, Parquets, private absolute paths or large logs into Git. No scientific redesign by Codex.

### Execution steps

1. Fast-forward the clean intended audit worktree using AGENTS.md. Preserve stashes. Check CI for the latest substantive code and run the complete tracked-test suite once with warnings enabled. Focused test file: `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_comparison_crosstalk_provenance.py`. Expected total 654 passes, 13 historical skips if all tests pass; report actual results. If CI has failed, capture the failing assertion and continue independent feasible checks. Do not edit the implementation.
2. Run `git grep -n -F load_file_crosstalk_thresholds -- '*.py'` on the synchronized branch; expected no matches. Compile the eight changed comparison Python files (loader, six consumer programs, simulation join loader; paths listed in [calprov]) using `python -m py_compile` or `ast.parse` in the audit environment. Verify the six consumers pass the actual measurement frame to the new loader and no removed threshold-map variable remains referenced. Report any missed reference, do not invent a new interface. Import smoke tests where imports are side-effect-free and dependencies are available; do not execute report-generation mains against production paths.
3. Reuse the saved normal C-003 coincidence Task 2 artifact and its actual generation-bound calibration CSV. Read the actual embedded width mapping. For every plane/strip and endpoint, apply the old comparison precedence: positive finite three-strip sigmoid 10–90 width first, positive finite generic width second; take half the mean of available endpoint widths. The original comparison loader did not accept pooled-only widths. Compare the new resolver's sixteen thresholds to those derived independently from the CSV row of the exact generation, where all required widths exist. Use `np.testing.assert_allclose(..., rtol=1e-12, atol=1e-12)` and compare gate masks exactly on the same measurement frame; report counts and max threshold difference. If any strip has no usable endpoint widths, both implementations of the formula must report missing strips; the new resolver must fail explicitly. Do not substitute values. Report width completeness and the actual outcome, not a manufactured pass.
4. On a scratch copy of the normal artifact's attrs, remove `task2_crosstalk_widths` (do not alter actual saved artifact). Point the loader's `task2_metadata_path` to an isolated copy of the C-003 CSV; seed a newer distinct-generation row and a historical generation-less row with intentionally different widths. Require fallback to the normal exact-generation row only, if complete. With original embedded attrs, require the same result independently of CSV content. With embedded mapping present but empty/incomplete, require explicit failure even if an exact CSV row exists. Remove the exact-generation row and require failure in the no-embedded case. Test a duplicate exact-generation row and require ambiguity failure. Reuse the new unit tests for synthetic coverage; do not modify any station historical CSV.
5. Inspect saved C-002 Task 3 and Task 4/5 normal artifacts (if retained) for Task 2 provenance and embedded widths. Read the actual saved frames, and also a column-projected Parquet read as used by the comparison callers. When widths are complete, exercise the new loader and numerical cluster mask on the relevant charge columns, comparing to the same artifact-bound independent formula. Use the actual generation of each artifact, not C-003's newer generation. Older artifacts with generation and embedded widths but no new CSV policy remain valid. Older unbound products or incomplete widths must fail explicitly. Record all applicable paths and missing fields. No need to regenerate older files for this packet.
6. If a compatible existing simulation sidecar/fitted pair is locally available, invoke `analyze_angular_sky_coverage.load_and_join` for one saved basename with scratch or read-only inputs. Verify merged attrs equal the fitted artifact attrs, not sidecar attrs; check event IDs/row count against the existing one-to-one join contract. Run the new threshold resolver on the merged frame and compare its output/mask to the fitted artifact's own widths/charges. If no compatible pair is available, document that exact limitation and rely on the committed synthetic Parquet join test; do not launch simulation production. If an old simulation artifact lacks generation or widths, report the explicit rejection and required reprocessing, rather than weakening the provenance contract.
7. For the C-003 inactive and empty fixtures and configured self-trigger artifact, verify the comparison resolver rejects coincidence width lookup (even if a historical CSV has same-basename rows). Tests already cover these synthetic policies; inspect actual attrs when retained. No need for fresh Task 2 or Stage 2 replays.
8. Write `COMPARISON_CROSSTALK_GENERATION_VALIDATION.md` under the same documentation directory. Include test/CI counts, grep and compile results, artifact generation and policy/width completeness, exact mask comparisons and numerical differences where defined, failure cases and limitations. Mark C-004 EXECUTED when the required tests and feasible checks were performed, even if a scientific assertion failed. If required local resources prevent completion, mark BLOCKED with the exact missing resource and complete independent steps. An expected explicit rejection of an unbound artifact is an observed correct outcome, not a packet blocker. Commit/push the report and this handover, verify branch equality, and return control to ChatGPT. No changes to reconstruction or comparison implementation in this packet.

### Success criteria

All automated tests pass, no old loader call remains in tracked Python source, and complete calibration widths from an actual artifact give unchanged numerical thresholds and gate masks under the original formula. Different-generation and unbound legacy rows cannot be selected, explicit incomplete embedded maps fail, and fitted provenance survives truth joins. Local artifact completeness and external comparison compatibility must be reported honestly. Do not claim that every existing historical comparison product is usable without reprocessing.

## ChatGPT reasoning queue — reference only for Codex

C-003 producer metadata validation is complete. ChatGPT implemented the six known comparison threshold consumer migrations and C-004 is the validation packet. After C-004, review results and correct any specific integration defects. The original gate is diagnostic, not detector acceptance; do not conflate the two.

- **Next major scientific defect:** nonempty acquisitions with some accepted channels but no eligible calibration observations. The existing calibration selection exception remains intentionally active. Inspect calibration modes, estimator support requirements and approved historical fallback contracts, distinguish unavailable from configured calibration, and design a narrow scientifically justified policy before implementation. Never clear usable measurements or fabricate constants merely to avoid a failure. Return to this production blocker and modularization rather than indefinitely expanding comparison-tool scope.
- Further metadata consumer migration (historical timeline vs artifact-specific joins, robust-efficiency metadata, cross-task generation consistency) and transactionality are separate follow-ups. No historical generation backfill without actual evidence. Task 3's unused historical crosstalk helper remains unchanged.
- Broader station/period validation, controlled profiling, incremental modularization and joined processing remain pending.

## Subsequent ChatGPT reasoning priorities

| Priority | Task | Work remaining |
|---|---|---|
| P1 | Task 2 | Extract slewing calibration/application, calibration-stage orchestration, calibration metadata and remaining plot blocks. Reduce mutable globals. Batch accepted-strip/diagnostic column materialization without changing schema order or dtypes. |
| P1 | Task 3 | Extract position reconstruction, plane-combination filters, local orchestration and diagnostic plotting; batch column construction. |
| P1 | Task 4 | Extract detached and iterative TimTrack execution orchestration, leave-one-out residual orchestration and efficiency analysis. Preserve actual attempt and convergence semantics. |
| P2 | Joined processing | Preserve the intentional single-acquisition guard until per-acquisition partitioning and publication semantics are implemented and tested. Validate independent calibration and exposure, including empty partitions and overlaps. |
| P2 | Scientific validation | Expand across detector configurations and periods as local data permit; compare against the saved baselines after each major extraction. |
| P2 | Performance | Investigate Task 2/3 fragmentation warnings and Stage 2 timedelta deprecations. Use repeated controlled serial benchmarks; do not suppress warnings or claim speedup from one observation. |

Keep entry scripts readable scientific orchestrators, not merely wrappers around another monolith. No strict line-count target takes precedence over clarity or scientific validity.

## Completed work — do not repeat

The accumulated audit through `cac1cb4` introduced authoritative activity masks and event-conservation contracts, separated strip topology from charge classification, extracted Task 2 numerical estimators/activation/plot modules, Task 3 diagnostics, and Task 4 fitting kernels. See [activity contract][contract].

The local pass at `2edafd0` extracted Task 2 calibration-population selection and strip filtering, Task 3 strip-to-plane aggregation and Task 4 fit lifecycle state. Task 4 now records actual solver attempts, not merely enabled solver configuration, and batches handoff columns. See [first replay report][replay1].

The follow-up at `2aa0570` completed the valid zero-recorded-row lifecycle through Tasks 0–5 for both trigger branches, with acquisition-envelope validation and typed artifacts. C-001 later confirmed the separate nonempty zero-accepted-channel defect; its [evidence report][evidence] is committed. ChatGPT implemented the narrow correction through `47ae3c2`, and C-002 locally validated it; see [NO_ACCEPTED_CHANNELS_VALIDATION.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_ACCEPTED_CHANNELS_VALIDATION.md). The follow-up extracted Task 2 pedestal application and Task 4 projection diagnostics. Stage 2 retained 61 recorded seconds in the tested empty coincidence branch (59 + 2 seconds in two bins), with zero accepted events/rates. An entirely empty raw file and a malformed raw file failed distinctly without emitting valid acquisition artifacts. The single-acquisition joined guard remains intentionally active. See [follow-up replay report][replay2].

| Entry script | Latest reported physical lines |
|---|---:|
| Task 2 | 16,643 |
| Task 3 | 8,124 |
| Task 4 | 7,702 |

## Saved scientific reference and limitations

Local Codex follow-up reported 156,693 events from three acquisitions in Stations 1 and 2:

- `mi0126317171353`: 12,137 coincidence and 54,347 self-trigger.
- `mi0126317172949`: 38,299 coincidence and 19,343 self-trigger.
- `mi0226299061753`: 14,400 coincidence and 18,167 self-trigger.

All 36 full-chain before/after Parquet pairs matched exactly for stable table values, schema, dtypes, order, identities, activity masks, topologies and fit columns at the checkpoints detailed in the follow-up report. Four additional Task 4–5 pairs after projection extraction matched exactly, and 119 projection metadata fields matched within `1e-12`. Calibration metadata differences were at floating-point roundoff level. The earlier 36-versus-38 report discrepancy was resolved: 36 full-chain pairs plus two separate compact-output comparisons.

The reported serial benchmark was 46.05 s versus 50.05 s wall time at the tested checkpoints, with nearly unchanged peak RSS; no speedup is established. The 399 warnings remain a real technical-debt item (up from 379 in the preceding cycle). The remaining 13 test skips involve unavailable inference data. These are limited replays, not validation across all stations, operating periods or against every pre-audit production result. Local replay artifacts and worktrees were retained according to the reports; locate them on the local host rather than assuming they are committed or accessible remotely.

## Scientific invariants

- Each task constructs local physical observables, constructs candidate activity, evaluates local selection, constructs accepted activity, materializes accepted values, derives topology and validates before monitoring/publication.
- Retain event IDs, order, row population and acquisition coverage. Temporary calibration samples may use their own row selection. No downstream reactivation of rejected measurements.
- Mask bits, not numerical nonzero values, define activity. Keep detector acceptance distinct from fit eligibility/attempt/success/acceptance.
- Preserve Qdif/Tdif back-minus-front convention, validated historical pedestal median policy, per-strip charge conversion before plane summation, and existing production thresholds/units unless a demonstrated defect requires a separately documented correction.
- Keep diagnostics read-only. Do not change physical DAQ normalization or bypass per-acquisition calibration semantics.

## Handover log

### 2026-12-06 — ChatGPT, remote GitHub session

Started at `2aa05705f388e837e6ce8334a15b3a6ea54cbbfb`. Verified the latest PR and CI, read the follow-up report and activity contract. Created root `AGENTS.md` and this continuation file to establish a persistent sequential synchronization and communication protocol. No reconstruction code or production data changed in this setup. No local machine access or new real-data tests. Next session should synchronize to remote HEAD and read the protocol. Continue using this file rather than relaying chat messages.

### 2026-12-06 — ChatGPT, role allocation update

Started at `1c88e27d54313f75e55320fe286ad3738508ea41`. Per the user's explicit direction, updated AGENTS.md to make ChatGPT responsible for heavy scientific/architectural reasoning and local Codex responsible for bounded implementation, execution, testing and evidence collection. Verified the Task 2 zero-row shortcut and both empty-calibration selection exceptions remotely. Established ready packet C-001 for local evidence collection and reserved the scientific publication decision for ChatGPT. No reconstruction code, production data or scientific thresholds changed; no new tests or replays were necessary for this documentation-only protocol update. The substantive tested checkpoint remains `2aa0570`. The next Codex session may execute C-001; the next ChatGPT session should own the design and implementation and supersede C-001 if appropriate.

### 2026-12-06 — ChatGPT, execution-status clarification

Started at `d3fe79ce64d008657728d5b4f5d02f830a7219ae`. The user relayed a local Codex report that it fetched but did not fast-forward a clean worktree four commits behind remote, interpreted C-001 as BLOCKED, and stopped without collecting evidence or publishing a handover. Direct remote inspection confirmed C-001 was explicitly READY. The unresolved scientific publication policy is outside the authorized evidence-collection scope, not an obstacle to it. Clarified AGENTS.md and C-001: next actor is local Codex, safe synchronization is mandatory, an expected software failure is evidence, and documentation/commit/push remain authorized even when a genuine blocker occurs. No new reconstruction code or test results; the tested substantive checkpoint remains `2aa0570`.

[contract]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ACTIVITY_CONTRACT.md
[replay1]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/RECONSTRUCTION_REPLAY_2026_12_06.md
[replay2]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/RECONSTRUCTION_REPLAY_2026_12_06_FOLLOWUP.md


### 2026-12-06 — Local Codex, C-001 evidence packet

Started from `2aa0570`, fetched and fast-forwarded to remote head `23f4570`; branch was clean and the pre-existing stash was preserved. Reused the isolated 100-row fixture and retained Parquets/logs. Task 1 retained 100 ordered unique event IDs from 17:13:52 through 17:13:59 UTC, with `pos_channel_activity:uint32 == 0` for all rows, `tt_task1_clean:int16 == 0`, and provenance stages 0–1. Its filter metadata records 100 retained, 0 active and 100 inactive rows. Task 2's retained log exits 1 at `script_2_clean_to_cal.py:10496` after charge-zeroing failure counts of 0 at channel/strip/plane/detector levels; its exact-topology calibration sample is empty. The later T-sum window is not reached. No Task 2 product was emitted; the input remains in its processing directory and status completion fraction is 0.5. Effective selections and reference schemas are in [NO_CALIBRATION_FIXTURE_EVIDENCE.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_CALIBRATION_FIXTURE_EVIDENCE.md). Saved empty Task 3–5 handoffs exist for both coincidence and self-trigger paths, though the zero-row Task 2 outputs and final Task 5 outputs were not retained. Normal Task 2–5 references were inspected where retained. No code, calibration policy or production outputs changed. Tests/replays were not rerun because this packet requested evidence inspection and documentation only. C-001 is EXECUTED. Next actor: ChatGPT to decide and specify the no-usable-calibration publication behavior.

### 2026-12-06 — ChatGPT, nonempty zero-accepted-channel implementation

Started at `9aebcc3379f5f0fd6ebf3aa926720b3993cc056b` and reviewed the actual C-001 evidence report, acquisition envelope, activity transition validators, Stage 2 accumulator and configured Task 5 gate expressions. Implemented the narrow zero-accepted-channel publication policy with shared schema/validation, explicit unavailable calibration/fit states, preservation of every recorded event, and actual Task 5 configured gates. Commits: `5678fe4` (shared implementation), `08be5d2` (Task 2 coincidence), `2a72a7a` (Task 3), `dd88c7f` (Task 4), `b5f3651` (Task 5), `f82b794` (self-trigger Task 2), `fca363c` (three synthetic tests), `47ae3c2` (timestamp/type and row-retention metadata checks), `d2c5398` (activity contract). Independently verified run 47707373008: 637 passed, 13 skipped, 431 warnings, success. Verified final substantive code run 47707520669: 637 passed, 13 skipped, 431 warnings, success. No local acquisitions or production outputs were accessed by ChatGPT. The real 100-row fixture and Stage 2 integration are not yet certified; C-002 is READY for local validation. The nonzero-accepted-channel but insufficient-calibration case is deliberately unchanged. No merge or deployment.

[evidence]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_CALIBRATION_FIXTURE_EVIDENCE.md

### 2026-12-07 — ChatGPT, calibration metadata generation association

Started at `eb37883cd80d14b3ca01b843d19cbac3c1cd00b0`. Retrieved C-002 directly from GitHub and verified its report, the prior code and CI. C-002 completed both 100-row fixtures, both empty trigger populations and actual Stage 2 coverage/count validation; the normal 66,484-event replay matched 12 Parquet pairs. Independently inspected the Task 2 CSV write and subsequent Parquet stamp, the unused Task 3 crosstalk CSV loader, and comparison/monitoring consumers that select latest rows by basename. Implemented generation-bound producer metadata without changing scientific coefficients, write conditions or thresholds. Commits: `7091000` shared calibration metadata module and selector; `a4f55d3` reserved generation ID in provenance stamp; `996e283` normal coincidence Task 2 integration; `a2dfe20` empty/inactive execution linkage; `c98f1f5` self-trigger integration; `abf88ff` six selector/schema tests; `f89952d` two observation-free execution-record tests; `1f4044a` activity contract; `67efe94` provenance audit. CI at `f89952d` passed 645, skipped 13, warnings 441 (run 47713244414). No local real-data replay or production writes by ChatGPT. External comparison consumer migration and nonzero-channel insufficient-statistics policy remain separate. C-003 is READY for local validation; next actor LOCAL CODEX. No merge or deployment.

### 2026-12-07 — Local Codex, C-003 validation

Started in the clean main checkout at `4e9a1d0` and the clean audit worktree at `eb37883`, with `stash@{0}` preserved. Fetched and fast-forwarded the audit worktree to remote `c52b18b`; local and remote branch refs matched. PR #5 remained open/clean. Full tracked-test suite: 645 passed, 13 skipped, 441 warnings, zero failures (41.12 s). GitHub CI run 47713610154 passed on `c52b18b`.

Normal Task 2 coincidence and self-trigger outputs matched saved C-002 tables exactly: 12,137×438 and 54,347×351. Their task generation and policy in the Task 2 execution row matched Parquet provenance. Coincidence wrote a one-row calibration CSV with matching generation, basename and `write_if_enabled`; the exact-generation selector returned it. The self-trigger execution row matched `configured_selftrigger_calibration`, with no calibration measurement CSV. The calibration comparison covered 1,104 numerical fields plus filename identity, with maximum absolute numerical difference `1.4988010832439613e-15`.

Coincidence and self-trigger Task 2 entry points also processed both 100-row no-accepted-channel and zero-row fixtures. All four outputs retained their input rows/identity/coverage and reported generation-bound policies (`not_attempted_no_accepted_channels` or `not_attempted_empty_population`). In two isolated coincidence worktrees, seeded calibration CSVs containing one old generation-less row and the new normal row remained cell-for-cell unchanged after each bypass; no new calibration row appeared. The selector returned `None` for each bypass artifact. With a normal row, a newer unrelated generation, and a legacy row together, it returned only the normal artifact's exact generation.

The first normal coincidence attempt stopped before publication because its new scratch worktree lacked the local ignored Station 1 geometry dictionary. After copying the host-local configuration used by the prior replay, the run completed. The selected acquisition period was covered by both available dictionary copies with the same geometry; resulting Task 2 effective-configuration hash and numerical outputs matched the saved reference. No reconstruction code or production data/metadata changed. Full evidence is in [CALIBRATION_METADATA_GENERATION_VALIDATION.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/CALIBRATION_METADATA_GENERATION_VALIDATION.md). C-003 is EXECUTED; next actor ChatGPT to review the report and prepare the next bounded packet.

[calprov]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/CALIBRATION_METADATA_PROVENANCE.md
[inactivevalidation]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_ACCEPTED_CHANNELS_VALIDATION.md

### 2026-12-07 — ChatGPT, artifact-dependent crosstalk comparison migration

Started at `1f950332f11876fccb738844d288728a1203e642`. Reviewed C-003's committed report and successful GitHub state. Confirmed both normal Task 2 tables exactly matched, max calibration difference 1.4988010832439613e-15 over 1,104 numeric fields, and all four observation-free producer cases had correct Parquet/CSV identity. Inspected all search-discovered callers of the old latest-by-basename comparison loader. Implemented the artifact-bound resolver `de38b2f`, preserved fit provenance after simulation joins `35ef958`, migrated six consumer programs `e92cd90`, `ae8b113`, `1acb71a`, `c2bd82c`, `d0632c5`, `a11ddf4`, tightened policy rejection `c688452`, added nine test cases `cb97fd6`, and documented the migration `c892fe8`. Code CI run 47767750509 was pending at last inspection. No production reconstruction/calibration coefficients, acceptance semantics, actual comparison formula, production data or historical CSV rows were changed. No local real-data replay by ChatGPT. Legacy unbound products now require explicit reprocessing or verified provenance for this comparison gate. Other metadata consumers and active-channel insufficient-calibration policy remain separate. C-004 READY, next actor LOCAL CODEX. No merge or deployment.

[generationvalidation]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/CALIBRATION_METADATA_GENERATION_VALIDATION.md
