# MINGO reconstruction audit — shared continuation

**Read this file after synchronizing the active development branch.** This is the single current handover between local Codex and GitHub-connected ChatGPT. See [AGENTS.md](AGENTS.md) for the operating protocol. The latest remote branch HEAD is authoritative.

## Current checkpoint — 2026-12-07

- Repository: `csoneira/mingo-computing`; branch `fix/task2-calibration-contract`; [PR #5](https://github.com/csoneira/mingo-computing/pull/5), open, mergeable, not merged.
- Latest substantive code/test checkpoint: `f89952db1ddfab51e459e8fd318fca8b28773ac8` (ChatGPT); synchronized development HEAD: `c52b18b59a889eabfb2c1c4808967945fd829ab3`. Task 2 calibration metadata now binds the actual reconstruction generation to execution/measurement CSVs, with explicit policy and an exact-generation selector. C-003 local validation is complete; see [CALIBRATION_METADATA_GENERATION_VALIDATION.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/CALIBRATION_METADATA_GENERATION_VALIDATION.md).
- GitHub [run 47713610154](https://github.com/csoneira/mingo-computing/actions/runs/47713610154) at `c52b18b` passed. Local tracked-test suite: **645 passed, 13 skipped, 441 warnings, zero failures** (41.12 s). Intermediate run 47713188102 at `abf88ff` passed 643 tests. No new local replay was performed by ChatGPT; C-003 used local Station 1 artifacts.
- The report commit's GitHub Simulation Checks passed in [run 47765371218](https://github.com/csoneira/mingo-computing/actions/runs/47765371218). The final handover-only status refresh is newer; its CI may still be pending.
- Latest locally validated checkpoint: `c52b18b` (C-003). Normal coincidence and self-trigger Task 2 outputs matched the saved C-002 references exactly; 1,104 numerical calibration fields were within `1.5e-15` maximum absolute difference. Actual normal and bypass Parquet/CSV generation-policy associations passed, including both zero-activity and zero-row trigger branches and exact-generation selection with legacy/newer rows. See C-003 report above. C-002 is complete; do not repeat it in full.
- Base `main` at last inspection: `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`. No merge or production change is authorized.
- Active packet: **C-003 EXECUTED, next actor CHATGPT REVIEW**. The validation report and handover are published on the development branch; local and remote refs were verified equal after push. Use current remote HEAD for the next synchronization.

## Active Codex execution packet — C-003

**Status: EXECUTED. Next actor: CHATGPT REVIEW.**

Applicable to `f89952db1ddfab51e459e8fd318fca8b28773ac8` and documentation-only descendants. This packet validates the new metadata identity contract, not the unresolved calibration policy for active channels with insufficient statistics.

### Changes already implemented

Read [CALIBRATION_METADATA_PROVENANCE.md][calprov] and the new Task 2 calibration metadata identity section of [ACTIVITY_CONTRACT.md][contract]. The new module is `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/task2_calibration_metadata.py`. Both normal and observation-free Task 2 paths have explicit metadata policy. Normal coincidence Task 2 reserves a generation ID and uses it in both metadata records and the final Parquet stamp. The legacy calibration field predicate and numerical write condition are unchanged, apart from admitting two provenance columns. The dedicated self-trigger branch records its actual generation and configured-matrix policy. No other comparison consumers were changed.

### Permitted scope

Local synchronization, test execution, isolated fixture replays, artifact/CSV comparisons, evidence reporting, handover commits. No reconstruction or production configuration changes, no comparison-loader redesign, no calibration thresholds or fallback changes, no production outputs or historical metadata modification. All scratch CSV copies and replays must be isolated. Do not copy raw data, Parquets, private absolute paths or large logs into Git.

### Execution steps

1. Fast-forward the clean audit worktree using AGENTS.md; preserve stashes and unrelated work. Check the latest substantive code and CI. Run the previously used complete tracked-test suite once with warnings enabled. Expected at least 645 passed, 13 historical skips, zero failures; report actual results. New focused tests are `SUPPORT/SHARED_CODE/tests/test_task2_calibration_metadata.py` and `test_task2_observation_free_execution_metadata_links_published_generation` in `test_stage2_accumulation.py` (paths relative to MINGO_ANALYSIS_SCRIPTS). No additional scientific decisions are necessary to run them.
2. Run normal coincidence and dedicated self-trigger Task 2 on `mi0126317171353` in an isolated worktree using saved compatible Task 0/1 inputs or regenerate upstream artifacts if necessary. Use the same effective configuration as C-002. Save the Task 2 products before downstream moves. Compare the table data (all values, schema/order/dtypes, event IDs/order, masks and topology) to the saved normal C-002 Task 2 references, exactly; compare the 1,105 selected calibration fields within the existing 1e-12 absolute/relative tolerance. Exclude the two new traceability columns and run-specific timestamps/hashes from numerical equality, not from explicit identity checks. No need for a full normal Tasks 3–5 replay; run one Task 3 handoff if required to confirm policy and Task 2 provenance survive downstream.
3. For each normal Task 2 product, read `attrs["reconstruction_provenance"]["2"]["generation_id"]` and `attrs["task2_calibration_metadata_policy"]`. In the correct population's `task_2_metadata_execution.csv`, require `task2_generation_id` and `task2_calibration_metadata_policy` equal those values for that execution. Normal coincidence with the previously used make-mode settings should use `write_if_enabled`. If metadata output is enabled and the original write condition requests it, require one calibration CSV row with matching basename/generation/policy and unchanged scientific calibration values. Use `select_generation_calibration_row(pd.read_csv(...), basename=..., artifact_attrs=...)` from the new shared module; it must return that exact row. Normal self-trigger should use `configured_selftrigger_calibration` and must not create a fresh coincidence calibration measurement.
4. In a separate scratch replay directory seed the coincidence Task 2 calibration CSV with a COPY of the saved old legacy calibration row(s) for the fixture basename (no generation ID), plus the newly generated normal row from step 2 if feasible. Preserve the baseline copy. Reuse the C-002 100-row all-zero coincidence and self-trigger Task 1 fixtures and the two valid zero-row sibling Task 1 fixtures, regenerating upstream artifacts only where necessary for source-generation validation. Execute the relevant Task 2 scripts once per fixture. Require correct typed row counts (100 for inactive, zero for empty), unchanged input identity/order/coverage/masks, explicit policies `not_attempted_no_accepted_channels` or `not_attempted_empty_population`, and exact matching of each Task 2 execution CSV's generation/policy to its published Parquet. Require no new calibration row for these runs. The seeded historical calibration CSV rows must retain their original numerical values, with no manufactured generation assignment. Exact-generation selector must return None for each bypassed artifact, even with older same-basename rows present. Self-trigger uses its own metadata directory. Run Task 3 on one of the bypassed products if needed to verify policy propagation. Do not rerun Stage 2 or the full C-002 validation solely for this metadata-only change.
5. In the scratch data, also test the selector with the normal artifact, newer/different generation rows and legacy rows, using the existing synthetic tests as reference. Only the exact generation may match. Do not edit historical production files. If a local metadata writer drops new fields, if a zero-column read does not preserve attrs, or if the comparison mismatches, retain exact trace and artifact/CSV state. Do not change the code or weaken the assertion.
6. Write `CALIBRATION_METADATA_GENERATION_VALIDATION.md` under the same reconstruction documentation directory as the earlier reports. Include actual artifact shapes, comparison counts, relevant generation IDs/policies (scratch only), metadata CSV column presence and row counts, historical row preservation, selector outputs, normal numerical differences, local test/CI results and warnings. Report any observed difference or blocker precisely. No broad consumer inventory is required from Codex; ChatGPT owns that investigation.
7. Mark C-003 EXECUTED when the required tests/replays have been performed and actual results are recorded, even if a software assertion failed. Mark BLOCKED only for actual access/runtime/data obstacles; complete independent feasible steps. Update this root handover and push documentation commits, verify local/remote HEAD equality, then return control to ChatGPT. Do not request further approval for these authorized actions.

### Success criteria

All local tests pass, normal Task 2 numerical outputs remain identical, the expected generation and policy are present in actual Parquet attributes and appropriate CSV rows, and legacy or bypassed generations cannot be silently associated with a fresh calibration estimate. If the original write condition or metadata-output configuration prevents a normal calibration row, document the actual policy and absence; do not fabricate one. Expected new CSV columns are provenance only.

### C-003 execution result — local Codex, 2026-12-07

Started from `eb37883` in the clean main checkout while the dedicated audit worktree was clean and ten commits behind. Fast-forwarded the audit worktree to remote HEAD `c52b18b`; its local and origin refs matched. The existing stash was preserved. PR #5 remained open/clean, and GitHub Simulation Checks run [47713610154](https://github.com/csoneira/mingo-computing/actions/runs/47713610154) passed. Local full suite: 645 passed, 13 skipped, 441 warnings, zero failures.

Ran normal Task 2 coincidence and self-trigger entry points on saved C-002 Task 1 products. Both outputs matched saved Task 2 tables exactly: 12,137×438 and 54,347×351. Their policies and execution records matched Parquet Task 2 provenance. Coincidence wrote one calibration row with `write_if_enabled`, exact basename and generation; the selector returned that row. Self-trigger recorded `configured_selftrigger_calibration` in its execution row and produced no calibration measurement CSV. The calibration comparison covered 1,104 numerical fields plus filename identity; max absolute difference was `1.4988010832439613e-15`.

Ran coincidence and self-trigger Task 2 for both 100-row inactive and zero-row empty inputs. All four artifacts retained row identity/count, input coverage and typed handoffs, and each Task 2 execution row matched its artifact generation/policy. Coincidence bypass outputs did not add calibration rows to tables seeded with a legacy row plus the normal generation row; both tables remained exactly equal to their seeds. Exact-generation selection returned `None` for both bypass products and the normal generation for its artifact despite a newer unrelated generation and a legacy row.

The initial isolated normal coincidence invocation could not resolve the ignored local Station 1 geometry dictionary and stopped before publication. After the same local dictionary used in the saved replay was copied into scratch, the retry completed. Both config files covered the selected 2026-11-13 period with the same geometry; Task 2 effective-config hashes and outputs matched the saved baseline. No repository code, production data, or production metadata was changed. Scratch outputs remain outside Git. Full detail is in [CALIBRATION_METADATA_GENERATION_VALIDATION.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/CALIBRATION_METADATA_GENERATION_VALIDATION.md).

Next actor: ChatGPT to review the evidence and CI. The remaining metadata work is the separately queued migration of artifact-dependent crosstalk threshold comparison consumers; do not change their scientific comparison formula. The nonzero-accepted-channel/insufficient-calibration policy remains separate.

## ChatGPT reasoning queue — reference only for Codex

C-002 locally validated the narrow zero-accepted-channel correction. C-003 has now locally validated Task 2 calibration metadata provenance. ChatGPT should review the C-003 report and CI before preparing the next bounded packet.

- **Next scientific audit:** migrate the artifact-dependent comparison crosstalk threshold loader and its callers from latest-row-by-basename selection to embedded artifact widths or exact-generation lookup. The verified inventory is in [calibration provenance audit][calprov]. Distinguish the comparison threshold gate from production Task 5 activity masks; do not change comparison formula without justification. Historical timeline/stability studies legitimately analyze historical estimates but must not claim they represent a current product.
- **Unresolved scientific case:** nonempty acquisitions with some accepted channels but no eligible calibration observations. The existing calibration selection exception remains intentionally active. Decide support/fallback policy separately; never fabricate calibration or clear active measurements simply to avoid a failure.
- Audit stale metadata and orphan rows across actual consumer paths. Exact generation binding enables fail-closed lookup but does not make CSV/Parquet publication transactional or migrate all callers. No historical generation backfill without actual evidence.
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
