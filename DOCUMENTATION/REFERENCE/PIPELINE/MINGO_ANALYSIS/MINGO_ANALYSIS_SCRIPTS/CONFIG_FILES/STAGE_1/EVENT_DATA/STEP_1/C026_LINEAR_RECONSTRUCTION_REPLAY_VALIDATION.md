# C-026 linear reconstruction replay validation

Date: 2026-12-07. Executor: local Codex. Branch: `fix/task2-calibration-contract`. Starting synchronized audit HEAD: `d3071991300c7605497a58238d1bef19090061d2`; synchronized handover HEAD before this report: `5000ca1232d31ec5e364f1c819337bfcbb68107e`. Code checkpoint exercised: `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a`. All validation work was read-only with respect to tracked source, tests and config. Full evidence is in [C026_LINEAR_RECONSTRUCTION_REPLAY_EVIDENCE.json](C026_LINEAR_RECONSTRUCTION_REPLAY_EVIDENCE.json).

## Preflight

- Fast-forwarded safely to synchronized branch HEAD `5000ca1`; existing stash `stash@{0}` remained untouched. PR #5 is OPEN. CI `47869724335` (`simulation-checks`) and GitGuardian both passed at synchronized HEAD.
- Python compilation exited 0 for the changed coincidence Task 1–4 entry points, self-trigger Task 1, shared `reconstruction_activity.py`, and `test_linear_reconstruction_conditions.py`.
- The eight packet test modules exited 0: **138 passed in 3.23 s**. They were `test_linear_reconstruction_conditions.py`, `test_hierarchical_activity.py`, `test_reconstruction_activity.py`, `test_task2_strip_sequence.py`, `test_task3_reconstruction.py`, `test_task4_timtrack.py`, `test_task4_fit_batches.py`, and `test_reconstruction_audit.py`.

The final replays ran from five fresh detached worktrees at code checkpoint `0cd3686`. Each used one BLAS/OMP/MKL thread and `MPLBACKEND=Agg`; the copied task configuration disabled plots. The isolated worktrees were retained under `/home/mingo/c026-linear-replay-20261207/`.

## Real-acquisition replays

Each command below exited **0**. Full logs, input/output/reference paths and SHA-256 values are in the JSON evidence. Each candidate/reference DataFrame passed exact decoded comparison (`check_exact=True`), including shape, ordered columns, dtypes, index, values, identities and masks.

| Replay | Input provenance | Reference → candidate | Exact decoded result |
|---|---|---|---|
| Coincidence Task 1 | C-002 raw acquisition, SHA `c8e8e7f0f7e79196eebb264a51436f41328055e0ba7e713b10c45174fb97731d`; C-002 Task 1 config | C-002 cleaned product → C-026 `TASK_1/OUTPUT_FILES/cleaned_mi0126317171353.parquet` | 12,137×183, exact |
| Self-trigger Task 1 | C-002 raw self-trigger acquisition, SHA `8916aa3c143d55c5f6cc4704acd16e3544af505ec2e8afce516f8f26e3cfc7b2`; C-002 Task 1 config | C-002 self-trigger cleaned product → C-026 `TASK_1_SELFTRIGGER/OUTPUT_FILES/selftrigger_cleaned_mi0126317171353.parquet` | 54,347×84, exact |
| Coincidence Task 2 | C-023 cleaned product, SHA `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`; C-023 effective Task 2 config (digest `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`) | C-025 calibrated candidate → C-026 `TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet` | 12,137×438, exact |
| Coincidence Task 3 | C-002 calibrated Task 2 input, SHA `d3c9b619be7665eb1eb9684d551174c6a161c55bdb5d10c1cff8bea6e86876e6`; C-007 Task 3 config | C-007 listed product → C-026 `TASK_3/OUTPUT_FILES/listed_mi0126317171353.parquet` | 12,137×490, exact |
| Coincidence Task 4 | C-017 listed input, SHA `4c3b3ba29c061d56ef8ada976be64c33c247fb57da08af5ace786137531419ad`; C-017 Task 4 config and C-024-R1 prerequisites | C-017 fitted lake → C-026 `STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE/fitted_mi0126317171353.parquet` | 12,137×745, exact |

For all five products, the original upstream provenance entries and non-provenance artifact attributes match the saved reference. The candidate adds a fresh stage generation whose `code_commit_id` is `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a`; no upstream generation was rewritten. Coincidence Task 1 geometry also matches the saved reference exactly: `[0, 90, 190, 420]` mm from `input_file_conf_17:exact_overlap_latest_start`.

### Task 2 invariants and calibration support

An independent projection from the C-023 accepted channel mask confirmed `pre_strip_activity == OR(channel endpoints)`. It contained 49,279 strip bits; 8,828 were partial strips. Every partial strip failed the local condition, zero partial strips were accepted, and `pos_strip_activity == pre_strip_activity & passes_task_2`. The accepted mask had 25,057 bits. Across 100,228 accepted component values, calibrated-to-accepted copies had zero mismatches; rejected Task 2 component values had zero nonzero values.

The run fitted 16 per-strip slewing models on all 22,766/22,766 selected calibration rows (rank 16). Calibration application covered all 20,262/20,262 eligible calibration hits and all 40,451/40,451 eligible working hits, with no missing models, invalid charge hits or skipped hits. Out-of-domain clipping remained 75 calibration hits and 272 working hits. Against the C-025 calibration metadata, all 1,125 fields match within `1e-12`; the only non-timestamp difference is the fresh `task2_generation_id`.

Task 4 emitted the same ungated fitted table as C-017. It has no `gate`/`gate_mask` columns and retains all five authoritative `pos_*_activity` masks. Its runtime reported 82 rows flagged by the existing final-filter diagnostic; the full resulting table remains exactly equal to the saved fitted reference, including its fit and detector acceptance values.

## Metadata observations

- Task 1 coincidence: saved and candidate specific metadata share every common field; numeric differences are zero. The current row has 227 columns versus 239 in the C-002 row, omitting 12 legacy channel-activation summary fields (`max_`/`mean_off_diagonal_*`). The decoded event table and geometry/provenance checks above are exact. This metadata difference is recorded for ChatGPT review; no metadata producer was changed.
- Task 1 self-trigger: specific metadata values match the C-002 row aside from execution time.
- Task 3: all 278 common specific-metadata fields match within `1e-12`; the current row has 21 additional zero-valued `charge_topology_code_*_rate_hz` fields compared with C-007. This is a metadata-column difference only; the listed event table is exact.
- Task 4: all 383 common specific-metadata fields match within `1e-12`; no non-timestamp field difference was observed.

## Setup failures and recoveries

The first trial roots exposed missing prerequisite files in the copied scratch setup; they were corrected by copying the existing inputs byte-for-byte, then the prescribed programs were run successfully in proper detached worktrees. No scientific defaults were substituted.

- A preliminary Task 2 run exited 1 because the Stage 0 geometry CSV was absent. The exact C-023 `input_file_mingo01.csv` was copied (SHA `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`); the final detached-worktree replay exited 0.
- A preliminary Task 3 run exited 1 because `tot_to_charge_calibration.csv` was absent. The exact C-007 file was copied (SHA `87cc1abd4f0a5271008fdb5febda78b87f499f31d43596438045d6957e7cda2a`); the final replay exited 0.
- Early self-trigger Task 1 staging trials rejected a completed-directory input and then encountered duplicate scratch staging files. After staging only the original raw bytes in `UNPROCESSED_DIRECTORY` in a fresh detached worktree, the final replay exited 0.
- A first isolated Task 1 coincidence trial omitted the Stage 0 geometry CSV; the final replay included the saved C-002 geometry config and exited 0.

An initial set of trial outputs used data-only scratch roots and therefore left the new stage `code_commit_id` blank. Those outputs were not used as final evidence. All reported final outputs were regenerated in detached worktrees at the authorized code checkpoint with complete provenance.

## Handover

C-026 is **EXECUTED**. No output-table numerical discrepancy was found. ChatGPT should review the two metadata-column observations (12 omitted Task 1 activation summary fields and 21 additional zero Task 3 topology-rate fields) and continue the linear execution-flow audit. No source, test, production, or `main` files were modified. The complete comparison record and artifact hashes are in the linked JSON evidence; logs remain in `/home/mingo/c026-linear-replay-20261207/`.
