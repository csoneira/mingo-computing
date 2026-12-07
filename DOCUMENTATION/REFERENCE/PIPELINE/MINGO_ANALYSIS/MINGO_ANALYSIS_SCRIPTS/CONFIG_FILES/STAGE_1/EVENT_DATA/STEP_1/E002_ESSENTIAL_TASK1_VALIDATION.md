# E-002 — essential coincidence Task 1 validation

Date: 2026-12-07. Executor: local Codex. Branch: `rewrite/step1-essential` (experimental). This execution changed no source, tests, or configuration.

## Checkpoint, compile and tests

- Fast-forwarded the isolated experimental worktree safely to `origin/rewrite/step1-essential` at `198a7f7488290f0032e5784bdc5b98429957cd7c`. The substantive Task 1 code checkpoint is `dcc97596b6b1deb571f1e496e7cb1470cda15bc5`; execution provenance records current branch HEAD `198a7f7`.
- Compiled the new and preserved legacy Task 1 entry points, `essential_channel.py`, and the three packet-listed tests; exit 0.
- Ran the six prescribed suites: **136 passed in 7.21 s**, exit 0.
- The audit worktree remained clean at `6aae60c071fdeeef80882ca8a766b11fa6f398f4`, equal to its remote. Production checkout and `main` were not changed; existing stashes were untouched.

## Threshold configuration

The active default relation CSV is byte-identical across the experimental checkout, C-026 replay checkout, and C-002 reference checkout: SHA-256 `a7a0428fe31bab9a4ee139a2e893a85ea6f857afad91757bc90eac2c8ab63055`. The C-026 Task 1 config selects this same CSV. The candidate completion manifest records the same effective limits for `self`, `same_strip`, `same_plane`, and `any`:

- Q semi-sum in `[85, 150]`; absolute Q semi-difference at most `40`.
- T semi-sum in `[-125, -100]`; absolute T semi-difference at most `4`.

No configuration difference was found.

## Replay and preservation

Ran the new coincidence Task 1 exactly once on the existing E-001 artifact, without copying or modifying it. The input Parquet SHA-256 before/after is `bbb7660d4a519b81283cc7cd99f69cd1263cf6a9b7ac6556927aabb4d8bc5b5f`; its adjacent `complete.json` remained SHA-256 `807ce6108eac212c7d4f039471cbcc4f4c1c9712b7064ee4f99667872fe98cb9`.

```bash
DATAFLOW_PATHS_CONFIG=/home/mingo/e002-task1-replay-20261207/DATAFLOW_PATHS_CONFIG.yaml \
OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_1/script_1_raw_to_clean.py 1 \
--input-file /home/mingo/e001-task0-replay-20261207/output/raw_mi0126317171353.parquet \
--output-dir /home/mingo/e002-task1-replay-20261207/output
```

Exit 0; terminal-reported wall time approximately 0.60 s. Log: `/home/mingo/e002-task1-replay-20261207/run.log`. Output: `/home/mingo/e002-task1-replay-20261207/output/cleaned_mi0126317171353.parquet`, 12,137 × 77, SHA-256 `c9842cae9d13489d5f2f5491b303df600da451d1e3d960f81f728e3570dff380`. Its completion manifest is `/home/mingo/e002-task1-replay-20261207/output/complete.json`, SHA-256 `6c856c4a494b2464cffd901d0443fb9a7981a222ed0ff7ea85fa12999544a289`. Task 1 generation is `bc730405b2194cc5a505163502fc51ec`; upstream Task 0 generation `838ecec83cad4231930b42e715728c98` is unchanged.

The first 74 ordered columns compare exactly to the Task 0 input (`assert_frame_equal`, exact values and dtypes). Event identity/order, exposure fields, acquisition envelope, all Task 0 attributes, mapping, bounds, and Task 0 provenance are preserved. The appended `pre_channel_activity`, `passes_task_1`, and `pos_channel_activity` are `uint32`.

## Independent activity and numerical checks

An independent calculation packed Task 1 pre-activity as Q AND T from the accepted Task 0 64-bit measurement mask in physical channel order. It exactly matches the output. `pos_channel_activity == pre_channel_activity & passes_task_1`; no channel activation occurred, accepted channels have complete Q/T support, and condition bits remain set for all untested channels.

- Task 0 accepted Q∧T input support: **101,206 channel bits**.
- Task 1 accepted support: **89,730 channel bits**, with **11,476** rejected bits across **4,245** rows; 12,134 rows retain at least one accepted channel.
- Independently evaluated 554,415 self/pair relation cases on the pre-mask: 101,206 self, 46,916 same-strip, 106,451 same-plane, and 299,842 cross-plane (`any`). Failed cases were 10,684, 4,711, 28,545, and 45,111 respectively.
- Every surviving self/pair satisfies the configured semi-sum and absolute semi-difference limits. **Zero accepted relation violations** were found.
- No exact-zero Q or T semi-sums occurred among the tested cases; zero-sum failures: **0**. Thus the changed zero-sum policy had no observed effect in this acquisition.

## Comparison to C-026 / C-002

C-026's saved coincidence output is `/home/mingo/c026-linear-replay-20261207/task1_coin_code/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_1/OUTPUT_FILES/cleaned_mi0126317171353.parquet` (12,137 × 183; SHA-256 `e8e8ac1434b1acc7686bd9fa001bf521fb91d50e3a23fbd63a18a4971757ac90`). C-026 recorded that table as exactly equal to the C-002 cleaned reference `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet` (SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`).

The candidate's accepted channel mask is **exactly equal** to C-026/C-002: zero added or removed accepted bits and zero rows differing. All 179,460 accepted Q/T values compare exactly with the C-026 cleaned table. All raw mapped measurements are also exact. The new Task 0 range cut removes 46 Q∧T channel bits from the pre-mask across 15 rows relative to C-026, but those bits were already absent from the C-026 accepted Task 1 mask, so the final accepted population is unchanged. On the common accepted raw support there is no Task 1 mask discrepancy. The mixed Q AND T rule produced the same accepted channel mask on this sample; configuration hashes match; no zero semi-sums were observed. No additional offender-set search was necessary because the accepted mask did not differ.

## Legacy discovery, limits, and handover

The inspected `test_reconstruction_audit.py` globs explicitly exclude stems ending `_legacy`, and the new CLI test selects the canonical new Task 1 entry point. No relevant test discovery collision was found. No scheduler or legacy CLI was run.

This validates one Station 1 coincidence acquisition. It does not validate self-trigger Task 1, station 0 simulation, station 2 wiring, other acquisitions, downstream Tasks 2–4, operational integration, or a full CI run. No failure or numerical discrepancy was found.

Machine-readable checks, exact paths, hashes, thresholds, mask counts, independent relation counts, and provenance: [E002_ESSENTIAL_TASK1_EVIDENCE.json](E002_ESSENTIAL_TASK1_EVIDENCE.json). E-002 is EXECUTED; next actor is ChatGPT to review the unchanged accepted mask, zero-sum policy, and raw range-cut impact before preparing the next packet.
