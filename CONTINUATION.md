# MINGO reconstruction audit — shared continuation

**Read this file after synchronizing the active development branch.** This is the single current handover between local Codex and GitHub-connected ChatGPT. See [AGENTS.md](AGENTS.md) for the operating protocol. The latest remote branch HEAD is authoritative.

## Current checkpoint — 2026-12-06

- Repository: `csoneira/mingo-computing`
- Branch: `fix/task2-calibration-contract`; [PR #5](https://github.com/csoneira/mingo-computing/pull/5), open, mergeable, not merged.
- Latest substantive reconstruction commit: `2aa05705f388e837e6ce8334a15b3a6ea54cbbfb` (local Codex). Subsequent handover setup is documentation-only. Use remote HEAD for the actual synchronization target.
- Independently verified GitHub [CI run 47704364374](https://github.com/csoneira/mingo-computing/actions/runs/47704364374): 634 passed, 13 skipped, 399 warnings, success. Local Codex reported the same results, recovery-manifest dry run and GitGuardian success.
- Base `main` at last inspection: `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`. No merge or production change is authorized.
- This handover was initialized by ChatGPT (GitHub-connected remote session). It independently inspected the latest PR, committed follow-up report, activity contract and CI logs. Local real-data results below are reported by Codex and documented in the repository; ChatGPT has not executed those acquisitions.

## Next action — highest priority

**Resolve the nonempty acquisition with no usable calibration observations.** This is distinct from the already-corrected zero-recorded-row lifecycle.

Reproducer: local Codex copied Station 1 acquisition `mi0126317171353`, retained 100 recorded rows, and set all measurement values to zero. Task 1 retained all 100 rows and published zero accepted channel activity. Task 2 stopped because its exact-topology calibration selection contained no observations. The zero-row fast path must not be used by discarding those recorded rows.

1. Inspect Task 2's production and calibration-subsample control flow and the shared acquisition envelope; trace every downstream assumption that calibration products are available.
2. Define explicit status and publication semantics for insufficient/no usable calibration data. At minimum, the demonstrated all-zero-accepted-channel case must retain all original event IDs and order, timestamp coverage, stage provenance, correct typed reconstruction columns and zero accepted downstream masks through Tasks 2–5. Distinguish genuinely unavailable calibration from a successful estimate; do not fabricate constants or label a bypass as a fitted calibration.
3. For nonempty populations that still contain usable detector measurements but have no eligible calibration observations, do not silently discard measurements or invent calibration. Examine existing validated historical fallback contracts and distinguish absent support from a legitimate fallback. If policy is not established, retain evidence and report the decision needed rather than extending a fallback without justification.
4. Implement a coherent path for coincidence and self-trigger populations, validate schema and activity-transition invariants, and ensure the stage-specific metadata makes bypassed/unavailable estimators explicit. Check downstream Stage 2 coverage/count/rate semantics: exposed bins with zero accepted events should have zero rate; shared trigger coverage must not be counted twice. Recorded timestamp coverage is not measured physical DAQ live time.
5. Add directly imported unit tests and isolated end-to-end regression fixtures. Locally rerun the 100-row fixture, both empty-trigger sibling fixtures, and the saved representative real-acquisition baseline. Compare stable scientific values, event order, masks, topologies, schemas, dtypes and provenance. Record any intentionally changed metadata.
6. Commit separately from unrelated refactoring. Run CI and update this file with exact results and the next remaining blocker.

A remote-only agent may inspect the code, implement a narrowly justified/testable correction, or review the contract; real replay remains a local-agent responsibility. Do not claim local validation from CI alone.

## Subsequent priorities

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

Started at `2aa05705f388e837e6ce8334a15b3a6ea54cbbfb`. Verified the latest PR and CI, read the follow-up report and activity contract. Created root `AGENTS.md` and this continuation file to establish a persistent sequential synchronization and communication protocol. No reconstruction code or production data changed in this setup. No local machine access or new real-data tests. Next session should synchronize to remote HEAD, read the protocol and execute the highest-priority unresolved task above. Continue using this file rather than relaying chat messages.

[contract]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ACTIVITY_CONTRACT.md
[replay1]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/RECONSTRUCTION_REPLAY_2026_12_06.md
[replay2]: DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/RECONSTRUCTION_REPLAY_2026_12_06_FOLLOWUP.md
