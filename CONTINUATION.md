# MINGO reconstruction audit — shared continuation

**Read this file after synchronizing the active development branch.** This is the single current handover between local Codex and GitHub-connected ChatGPT. See [AGENTS.md](AGENTS.md) for the operating protocol. The latest remote branch HEAD is authoritative.

## Current checkpoint — 2026-12-06

- Repository: `csoneira/mingo-computing`
- Branch: `fix/task2-calibration-contract`; [PR #5](https://github.com/csoneira/mingo-computing/pull/5), open, mergeable, not merged.
- Latest substantive reconstruction commit: `47ae3c2896c27a22ba25aa4cab0bb467be418aa6` (ChatGPT). New observation-free publication for nonempty acquisitions with zero accepted channels, including both trigger branches and configured Task 5 gating. Use remote HEAD for the actual synchronization target.
- Latest synchronized branch/code checkpoint: `28a10ed4870336b9a1f2267a604d9649f8b762d5`. C-002 is **EXECUTED** by local Codex; the report [NO_ACCEPTED_CHANNELS_VALIDATION.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_ACCEPTED_CHANNELS_VALIDATION.md) records real-entry-point results for nonempty inactive and valid empty populations, the Stage 2 coverage-union exercise, and exact normal replay comparisons. The report and handover were pushed, and local/remote branch heads were verified equal. Next actor: ChatGPT to review the evidence and decide the next bounded packet.
- Independently verified GitHub CI for the latest branch code: [run 47707876725](https://github.com/csoneira/mingo-computing/actions/runs/47707876725) at `28a10ed`, success. Its substantive ancestor `47ae3c2` passed run 47707520669 (637 passed, 13 skipped, 431 warnings in 47.59 s). C-002 local validation at `28a10ed` also passed 637 tests, with 13 skips and 431 warnings. Prior checkpoint `2aa0570` had 634 passed, 13 skipped, 399 warnings.
- GitHub also passed the handover/report commit in [run 47709775540](https://github.com/csoneira/mingo-computing/actions/runs/47709775540) (tests and recovery-manifest dry run). The follow-up handover-only commit may have a separate pending check; no code or configuration changed.
- Base `main` at last inspection: `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`. No merge or production change is authorized.
- C-001 was completed and committed by local Codex at `9aebcc3`. ChatGPT independently reviewed the evidence and implemented the narrow correction. C-002 has now locally validated it; see the report and execution record below.

## Active Codex execution packet — C-002

**Status: EXECUTED. Next actor: CHATGPT REVIEW.**

Applicable to substantive code checkpoint `47ae3c2896c27a22ba25aa4cab0bb467be418aa6` and documentation-only descendants. This is a validation packet, not an invitation to redesign. ChatGPT has already implemented the scientific decision. The completed C-001 evidence is preserved in [NO_CALIBRATION_FIXTURE_EVIDENCE.md][evidence].

### What changed (already implemented)

The shared module `SUPPORT/SHARED_CODE/empty_acquisition.py` now provides `no_accepted_channel_input`, `no_accepted_channel_stage`, `publish_no_accepted_channel_stage`, and `record_no_accepted_channel_stage`. The coincidence Tasks 2–5 and dedicated self-trigger Task 2 use the new path. Read the new "Recorded events without accepted channels" section of the [activity contract][contract]. The special path applies to nonempty validated Task 1 artifacts with authoritative `pos_channel_activity == 0` on every row; subsequent stages require the explicit state marker and verify upstream activity. It does NOT handle nonzero accepted channels with insufficient calibration statistics.

### Permitted scope

Safe synchronization, isolated local validation, fixture preparation, comparisons, report/diagnostic documentation and handover commits. No scientific changes or refactoring are required from Codex in C-002. Do not edit production reconstruction code, configurations in the development branch, rate semantics, calibration fallback, or gate expressions to make a test pass. Scratch configurations for isolated replays may match the saved baseline and must never affect production. Do not overwrite production data or commit raw data, Parquets, private absolute paths or large logs.

### Execute these steps in order

1. Fast-forward the clean intended audit worktree using AGENTS.md. Confirm the latest remote HEAD, read this READY packet, and check PR CI for the latest substantive code. Run the existing full local test command from the previous audit, once, with warnings enabled. The focused test file is `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_stage2_accumulation.py` (new tests named `test_no_accepted_channels_preserve_events_through_publication` and `test_no_accepted_channel_path_rejects_bad_envelope_and_active_measurements`). Expected: at least 637 passes, 13 historical skips, zero failures, unless later tests were added. Report actual warnings rather than suppressing them. A failed test is evidence; record it and do not weaken assertions. Continue independent feasible steps.
2. Reuse the saved 100-row Station 1 coincidence-only zero-measurement fixture from C-001 (or recreate it from a copied `mi0126317171353` acquisition as documented). Use an isolated worktree with the latest code. Reuse Task 0/1 outputs only if their acquisition envelopes and generations remain valid in that worktree; otherwise rerun those stages. Execute the actual Task 2, 3, 4 and 5 entry scripts with the same effective configuration. Check each output immediately before it is moved by the next stage. Keep the references and exact logs.
3. For that fixture, require all 100 original event IDs in original order, identical timestamps and trigger codes, unchanged upstream activity masks, unchanged acquisition envelope and recorded coverage (17:13:52–17:13:59 UTC, eight inclusive recorded seconds), provenance through the executing stage, and successful publication/completion status. At Task 2 require zero uint16 pre/pos strip and pass masks, zero topology and 16-zero strip pattern, typed inactive accepted values, and `task2_calibration_status=not_attempted_no_accepted_channels`. At Task 3 require zero uint8 pre/pos plane and pass masks, zero effective strip mask, zero measured topology and four-zero plane pattern; charge classification is missing, not a fitted streamer classification. At Task 4 require zero uint8 pre/pos event and pass masks, zero event charge, all four fit lifecycle flags false, and missing (NaN) event fit coordinates/uncertainties, not zero physical angles. Require `task4_fit_status=not_attempted_no_accepted_channels`. At Task 5 require zero `tt_task5_gated` and `tt_task5_post`, and actual checked-in gate evaluation: `gate_mask:uint64 == 1` and `gate == all_events` on every row, with no accepted topology-gate membership. The state marker is `acquisition_state=valid_no_accepted_channels` throughout. Execution metadata must record 100 retained, 0 active, 100 inactive, and no fitted calibration product from the current generation. The exceptional path intentionally preserves a typed handoff rather than fabricating full observation-dependent diagnostics; do not require exact column counts versus ordinary nonempty products.
4. In a separate isolated replay, construct a 100-row self-trigger-only fixture from the same copied acquisition's self-trigger records, with all measurement values zero, preserving timestamps/trigger codes. Run the actual dedicated Task 1 and Task 2 and shared Tasks 3–5 (Task 0 as necessary to create a valid source generation). Check the same invariants, using the actual recorded interval rather than imposing the coincidence fixture's interval. Verify the shared Task 2 handoff is current. No fabricated calibration constants.
5. Exercise the actual Stage 2 accumulation entry point on the resulting coincidence product with the checked-in accepted-rate schema. Require the eight seconds of recorded coverage, zero accepted counts/rates, and no duplicated exposure if the zero-row sibling is included in the same aggregation. Check that the inclusive diagnostic gate is not treated as accepted detector activity. Record the bins and output column names. If a custom configuration intentionally includes topology 0, report the exact configuration instead of changing it. The synthetic accumulation-kernel test is already implemented; this step must verify the production consumer.
6. Reuse or rerun the previous valid empty coincidence and empty self-trigger sibling fixtures, through Tasks 2–5 in an isolated worktree. Require zero recorded rows, typed handoffs, unchanged coverage and stage provenance. Keep the existing empty-acquisition behavior separate from the new nonempty state. Run one normal representative acquisition `mi0126317171353` (both trigger populations) through Tasks 2–5 from saved compatible Task 1 inputs, or through Tasks 0–5 if necessary for consistent generations. Compare to the saved `2aa0570`-equivalent normal baseline: exact stable Parquet values, schema/order/dtypes, event identity/order, masks, topologies and fit columns; calibration metadata within the existing justified `1e-12` absolute/relative tolerance. Exclude only the already documented run-specific provenance values. Report comparison counts and any differences. Do not repeat all earlier multi-station replays just for this narrow change.
7. Write a concise local technical report under the existing reconstruction documentation directory (suggested name `NO_ACCEPTED_CHANNELS_VALIDATION.md`). Include code checkpoint, commands/configuration, actual artifact shapes and typed invariants, completion state, metadata, recorded coverage and accepted counts, normal comparison results, full test results and warnings. Any real failure or unexpected difference must be reported with exact stage/trace and artifact state. Report whether any stale historical calibration CSV row remains visible and whether consumers can distinguish its generation; do not delete or reinterpret historical estimates in this packet.
8. Mark C-002 EXECUTED when the required tests and replays were performed and report their actual pass/fail results. Mark BLOCKED only if an actual access/runtime/data obstacle prevents completion, and finish independent steps where safe. In either case commit/push the report and CONTINUATION.md, verify local and remote heads agree, then return control to ChatGPT. The scientific implementation itself must not be changed by this packet. A failed software test is an observed result, not a reason to stop the handover.

### Success criteria and stop conditions

The new case is locally validated only if both 100-row trigger fixtures survive Tasks 2–5 with the stated semantics, Stage 2 retains recorded exposure without accepted counts, both earlier zero-row branches remain correct, and the normal acquisition is unchanged. If a required invariant fails, do not claim success or choose a new scientific policy. Record the discrepancy and hand it back to ChatGPT. Synchronization and factual documentation are always authorized when Git operations are safe.

### C-002 execution result — local Codex, 2026-12-06

Started at clean `28a10ed`, already synchronized with `origin/fix/task2-calibration-contract`; existing `stash@{0}` was preserved. PR #5 remained open/clean, and GitHub Simulation Checks run [47707876725](https://github.com/csoneira/mingo-computing/actions/runs/47707876725) passed on this code commit. The full tracked-test suite passed: 637 passed, 13 skipped, 431 warnings, zero failures. Recovery setup dry-run passed (330 directories and 50 cron jobs planned).

Both 100-row all-zero fixtures passed Tasks 2–5. Original event IDs, row order, timestamps, trigger code and authoritative zero channel activity were retained. Task 2–4 masks/topologies stayed zero and correctly typed; each stage recorded 100 retained, 0 active, 100 inactive. Calibration and fit statuses explicitly say not attempted, fit values remain unavailable, Task 5's inclusive all-events gate uses bit 0 without accepted detector topology, and accepted/gated topology labels stay zero. Coincidence coverage was 8 seconds, self-trigger coverage 1 second. The coincidence fixture reused valid Task 0–1 artifacts generated at `70325cb`; Tasks 2–5 ran at `28a10ed`. The self-trigger fixture ran all stages at `28a10ed`.

The actual Stage 2 entry point produced zero accepted counts/rates and an 8-second coverage bin for the 100-row inactive coincidence artifact. It also consumed both older zero-row sibling Task 5 products in a separate scratch worktree with scratch-only `cluster_of_files: 2`: input coverages sum to 1,017 seconds but overlap by 60 seconds; output coverage is their 957-second union across 17 minute bins, with zero accepted counts/rates. This validates recorded-interval union, not physical DAQ live time.

A fresh normal Station 1 replay processed 12,137 coincidence and 54,347 self-trigger events through Tasks 0–5. Its 12 Parquet artifacts matched the saved `cac1cb4` reference exactly in table values, schema, dtypes, order, IDs, masks, topologies and fit columns. That saved reference is an ancestor of the previously validated `2aa0570` line. The 1,105 calibration metadata fields differed by at most `1.2212453270876722e-15` (under the existing `1e-12` tolerance).

The bypass wrote no new Task 2 calibration CSV row. The station-local historical Station 1 calibration CSV has four rows for this acquisition basename, with no code commit, config snapshot or generation field; those rows remain visible but their generation cannot be determined from that CSV alone. Task 2 status/execution and current Parquet provenance distinguish the bypassed generation. Inspected Tasks 3–5 and Stage 2 code did not read the calibration CSV for constants; external consumers were not audited. No history was edited.

No reconstruction code or production data/output/configuration changed. Full evidence and limits are in [NO_ACCEPTED_CHANNELS_VALIDATION.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_ACCEPTED_CHANNELS_VALIDATION.md). Next ChatGPT action: review the calibration metadata caveat and prepare a narrow packet; keep the nonzero accepted-channel/insufficient-calibration case separate, and do not infer physical live time from timestamp coverage.

## ChatGPT reasoning queue — reference only for Codex

The C-001 defect is corrected for the narrow all-zero accepted channel population, and C-002 local validation is complete. ChatGPT should independently review the report, especially the legacy calibration metadata caveat, then prepare a bounded next packet.

Remaining separate scientific questions:

- Nonempty acquisitions with some accepted channels but no eligible calibration observations. The existing calibration-selection error remains intentionally active for this population. Investigate calibration support and approved provenance-aware historical fallback policies; never invent constants or silently reject usable measurements.
- The Station 1 historical Task 2 calibration CSV has four rows for the tested filename and does not encode commit/config/generation. The bypassed execution record and Parquet provenance distinguish the current non-calibrated generation, but the historical CSV alone cannot. Identify any external consumers and define safe generation association before relying on those rows.
- The inactive shortcut publishes a typed handoff with no fabricated calibration or fit diagnostics. C-002 verified Task 2–5 and the actual Stage 2 consumer for the tested population. Broader station/period validation remains outstanding.
- Multi-file per-acquisition partitioning remains unimplemented; keep the guard until scientifically coherent partitioned publication is tested.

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
