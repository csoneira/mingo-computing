# MINGO reconstruction audit — shared continuation

**Read this file after synchronizing the active development branch.** This is the single current handover between local Codex and GitHub-connected ChatGPT. See [AGENTS.md](AGENTS.md) for the operating protocol. The latest remote branch HEAD is authoritative.

## Current checkpoint — 2026-12-06

- Repository: `csoneira/mingo-computing`
- Branch: `fix/task2-calibration-contract`; [PR #5](https://github.com/csoneira/mingo-computing/pull/5), open, mergeable, not merged.
- Latest substantive reconstruction commit: `2aa05705f388e837e6ce8334a15b3a6ea54cbbfb` (local Codex). Subsequent handover setup is documentation-only. Use remote HEAD for the actual synchronization target.
- Independently verified GitHub [CI run 47704364374](https://github.com/csoneira/mingo-computing/actions/runs/47704364374): 634 passed, 13 skipped, 399 warnings, success. Local Codex reported the same results, recovery-manifest dry run and GitGuardian success.
- Base `main` at last inspection: `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`. No merge or production change is authorized.
- This handover was initialized by ChatGPT (GitHub-connected remote session). It independently inspected the latest PR, committed follow-up report, activity contract and CI logs. Local real-data results below are reported by Codex and documented in the repository; ChatGPT has not executed those acquisitions.

## Active Codex execution packet — C-001

**Status: EXECUTED. Completed by LOCAL CODEX on 2026-12-06. Next actor: CHATGPT.**

C-001 applied at substantive code checkpoint `2aa0570` and was executed after fast-forwarding the clean local branch to remote handover head `23f4570`. Codex reused the 100-row fixture and retained artifacts, reproduced the expected Task 2 failure from the saved trace, and documented the available schemas and missing artifacts. The detailed findings are in [NO_CALIBRATION_FIXTURE_EVIDENCE.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/NO_CALIBRATION_FIXTURE_EVIDENCE.md). No reconstruction code or scientific policy changed. The packet is complete; ChatGPT should determine the next scientific implementation packet.

The next ChatGPT session will replace this packet if it implements a fix before the local work is executed.

The user has assigned scientific and architectural reasoning to ChatGPT and local execution to Codex (using the user's selected lightweight model). Do not implement the open scientific reasoning queue below. In this packet, obtain the local evidence needed to make the nonempty/no-calibration publication design precise.

**Permitted scope:** local inspection, isolated fixture execution if required, report/diagnostic documentation only. No production reconstruction edits, changes to calibration policy, schema changes, new fallback constants, removal of errors or guardrails, or production output writes. Do not run a full expensive replay merely to verify documentation-only changes.

**Steps:**

1. (Completed) Synchronize safely using AGENTS.md. Confirm the branch, substantive code checkpoint, and existing isolated replay worktree/artifact locations. Reuse the already generated 100-row fixture and Task 1 result if available; otherwise recreate it using the procedure in the follow-up report, from a copied `mi0126317171353` acquisition in an isolated worktree.
2. (Completed) Collect the Task 1 artifact's shape, column names and dtypes, accepted channel mask counts, event-ID uniqueness/order, timestamp bounds, acquisition-envelope fields, stable scientific metadata keys and trigger population. Report only relevant aggregate values or small synthetic excerpts; do not commit raw acquisition files, Parquets, private absolute paths or large logs.
3. (Completed) If an existing Task 2 failure log is available, reuse it. Otherwise reproduce the failure once, with the same isolated configuration. Capture the precise failure location, effective topology/charge/Tsum selection settings, row counts before and after each available selection, exit status, output artifacts and whether input completion/archive occurred. Do not change selections to make the fixture pass.
4. (Completed) Inspect existing saved valid zero-row Task 2–5 artifacts and a nonempty normal Task 2–5 reference for the same trigger population. Record the stage-specific required activity, topology, acceptance and event-identity column names/dtypes, and relevant provenance/coverage and calibration status metadata. Inspect both trigger paths if saved artifacts exist; do not launch unnecessary full-chain replays to create missing references. Note missing evidence explicitly.
5. (Completed) Write a concise report under the existing reconstruction documentation directory (suggested name `NO_CALIBRATION_FIXTURE_EVIDENCE.md`), listing the fixture/checkpoint, exact observed fields, failure and publication behavior, and comparison references. No proposed new scientific policy is required.
6. (Completed) Complete every feasible evidence-collection step before handing off. The expected Task 2 exception is a successful reproduction, not a packet failure. Mark this packet EXECUTED if the evidence is available and the observed failure is reproduced or verified from a retained log; otherwise mark BLOCKED only for an actual obstacle and record the precise missing artifact/access condition. In either case, updating the report and CONTINUATION.md, committing and pushing these documentation changes, and verifying branch equality are explicitly authorized and required when Git operations are safe. Do not request further approval for these actions. Return control to ChatGPT after the push.

**Outcome:** all channel activity is zero in the 100-row Task 1 artifact. The exact Task 2 failure and reference handoff schemas, exposure and provenance are documented in the linked evidence report. The execution packet does not decide the scientific publication policy.

## ChatGPT reasoning queue — reference only for Codex

This section is not an active Codex task and does not determine the execution status of C-001. Codex does not need to resolve any of these questions to complete C-001.

**Resolve the nonempty acquisition with no usable calibration observations.** This is distinct from the already-corrected zero-recorded-row lifecycle.

Reproducer: local Codex copied Station 1 acquisition `mi0126317171353`, retained 100 recorded rows, and set all measurement values to zero. Task 1 retained all 100 rows and published zero accepted channel activity. Task 2 stopped because its exact-topology calibration selection contained no observations. The zero-row fast path must not be used by discarding those recorded rows.

1. Inspect Task 2's production and calibration-subsample control flow and the shared acquisition envelope; trace every downstream assumption that calibration products are available. Initial remote inspection at `2aa0570` confirms that the zero-row publication shortcut is near `script_2_clean_to_cal.py:10122–10137`, the authoritative `channel_bits = accepted_channels(working_df)` at line 10160, and calibration selection exceptions at lines 10495–10499 (exact topology) and 10519–10523 (raw T_sum). These line numbers are navigation aids, not stable interfaces. Review `SUPPORT/SHARED_CODE/empty_acquisition.py`, particularly `empty_stage`, `publish_empty_stage` and `record_empty_stage`; their zero-row semantics cannot simply be reused by dropping recorded rows.
2. Define explicit status and publication semantics for insufficient/no usable calibration data. At minimum, the demonstrated all-zero-accepted-channel case must retain all original event IDs and order, timestamp coverage, stage provenance, correct typed reconstruction columns and zero accepted downstream masks through Tasks 2–5. Distinguish genuinely unavailable calibration from a successful estimate; do not fabricate constants or label a bypass as a fitted calibration.
3. For nonempty populations that still contain usable detector measurements but have no eligible calibration observations, do not silently discard measurements or invent calibration. Examine existing validated historical fallback contracts and distinguish absent support from a legitimate fallback. If policy is not established, retain evidence and report the decision needed rather than extending a fallback without justification.
4. Implement a coherent path for coincidence and self-trigger populations, validate schema and activity-transition invariants, and ensure the stage-specific metadata makes bypassed/unavailable estimators explicit. Check downstream Stage 2 coverage/count/rate semantics: exposed bins with zero accepted events should have zero rate; shared trigger coverage must not be counted twice. Recorded timestamp coverage is not measured physical DAQ live time.
5. Add directly imported unit tests and isolated end-to-end regression fixtures. Locally rerun the 100-row fixture, both empty-trigger sibling fixtures, and the saved representative real-acquisition baseline. Compare stable scientific values, event order, masks, topologies, schemas, dtypes and provenance. Record any intentionally changed metadata.
6. Commit separately from unrelated refactoring. Run CI and update this file with exact results and the next remaining blocker.

ChatGPT owns the above design and should implement the scientifically sensitive correction remotely where feasible, with independent tests and CI. If local implementation is necessary, replace C-001 with an exact, bounded implementation packet after the scientific policy and interfaces are decided. Codex owns local replay and evidence, not the unresolved policy. Do not claim local validation from CI alone.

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

The follow-up at `2aa0570` completed the valid zero-recorded-row lifecycle through Tasks 0–5 for both trigger branches, with acquisition-envelope validation and typed artifacts. It extracted Task 2 pedestal application and Task 4 projection diagnostics. Stage 2 retained 61 recorded seconds in the tested empty coincidence branch (59 + 2 seconds in two bins), with zero accepted events/rates. An entirely empty raw file and a malformed raw file failed distinctly without emitting valid acquisition artifacts. The single-acquisition joined guard remains intentionally active. See [follow-up replay report][replay2].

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
