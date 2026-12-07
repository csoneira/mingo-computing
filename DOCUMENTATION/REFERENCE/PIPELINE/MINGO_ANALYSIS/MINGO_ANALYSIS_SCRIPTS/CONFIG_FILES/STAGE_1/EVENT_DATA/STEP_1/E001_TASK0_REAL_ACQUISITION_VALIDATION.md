# E-001 — essential Task 0 real acquisition validation

Date: 2026-12-07. Executor: local Codex. Branch: `rewrite/step1-essential` (experimental). No source, test, or configuration files were changed by this execution; this report and its JSON evidence are the only repository changes.

## Checkpoint and execution

- Audit worktree `/home/mingo/mingo-task2-contract` remained on `fix/task2-calibration-contract`, clean at `6aae60c071fdeeef80882ca8a766b11fa6f398f4`; `origin/fix/task2-calibration-contract` agreed. Its existing stash was untouched.
- E-001 was read from the separate remote branch `origin/rewrite/step1-essential`. A detached worktree was created at `/home/mingo/mingo-step1-essential` and checked out as the local tracking branch `rewrite/step1-essential`.
- Starting branch revision: `5a6ff1cc46098af4df92c690d399bfb123df9af0`. The packet's substantive code checkpoint is `13ef8278b3422fc88e18a8331f71c8158dfba649`; `5a6ff1c` is a documentation-only descendant. The run provenance correctly identifies executing HEAD `5a6ff1cc46098af4df92c690d399bfb123df9af0`.
- Python compilation of the new and legacy Task 0 scripts, `essential_reconstruction.py`, `test_essential_reconstruction.py`, and `test_reconstruction_audit.py` succeeded (exit 0).
- The prescribed six focused suites passed: **133 passed in 5.10 s** (exit 0): `test_essential_reconstruction.py`, `test_step1_raw_parser.py`, `test_hierarchical_activity.py`, `test_reconstruction_activity.py`, `test_reconstruction_audit.py`, and `test_step1_runtime_final_plot_split.py`.
- Two setup-only attempts were corrected: the first compile command used paths prefixed as if run from repository root while its working directory was the scripts directory (exit 1, no files found); the first pytest ran from that nested directory and failed collection because `PIPELINE` was not importable (exit 2). The same compile set then completed, and pytest from the worktree root passed. These were invocation errors, not product or test failures.

## Real acquisition and references

Input source: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_0_TO_1/mi0126317171353.dat`. The byte-identical scratch copy used by the command is `/home/mingo/e001-task0-replay-20261207/input/mi0126317171353.dat`. SHA-256 before and after replay: `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a`; the source copy was unchanged.

Saved Task 0 references from C-002, both with producer revision `28a10ed4870336b9a1f2267a604d9649f8b762d5`:

- Coincidence: `/home/mingo/mingo-c002-normal-current/reference/raw_mi0126317171353.parquet` (12,137 × 78; SHA-256 `c8e8e7f0f7e79196eebb264a51436f41328055e0ba7e713b10c45174fb97731d`).
- Self-trigger: `/home/mingo/mingo-c002-normal-current/reference/selftrigger_raw_mi0126317171353.parquet` (54,347 × 78; SHA-256 `8916aa3c143d55c5f6cc4704acd16e3544af505ec2e8afce516f8f26e3cfc7b2`).

The original source file in that C-002 worktree has the same SHA-256 as the replay copy. The references' provenance records the original Task 0 script, generations `866d48d1245c4521ad2ef01e3b5c0f81` and `b1817969cf6548339156ce2435f20e3c`, and the same effective configuration hash.

## Actual replay

Executed from `/home/mingo/mingo-step1-essential` with the shared interpreter and isolated `DATAFLOW_PATHS_CONFIG`:

```bash
DATAFLOW_PATHS_CONFIG=/home/mingo/e001-task0-replay-20261207/DATAFLOW_PATHS_CONFIG.yaml \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py 1 \
--input-file /home/mingo/e001-task0-replay-20261207/input/mi0126317171353.dat \
--output-dir /home/mingo/e001-task0-replay-20261207/output
```

Exit 0. Log: `/home/mingo/e001-task0-replay-20261207/run.log`. Completion manifest: `/home/mingo/e001-task0-replay-20261207/output/complete.json`. Parsed 66,484 lines; all 66,484 were valid. Three products were written, retaining all rows: coincidence 12,137, self-trigger 54,347, auxiliary 0. Every product has 74 ordered columns; the empty auxiliary Parquet retains float32 measurement columns and uint64 activity masks.

- `/home/mingo/e001-task0-replay-20261207/output/raw_mi0126317171353.parquet` (12,137 × 74; SHA-256 `bbb7660d4a519b81283cc7cd99f69cd1263cf6a9b7ac6556927aabb4d8bc5b5f`)
- `/home/mingo/e001-task0-replay-20261207/output/selftrigger_raw_mi0126317171353.parquet` (54,347 × 74; SHA-256 `3c83a4632c213efee63c2dcd7c2931503790d4fb8cb36d627f577e85d165ce3d`)
- `/home/mingo/e001-task0-replay-20261207/output/auxiliary_mi0126317171353.parquet` (0 × 74; SHA-256 `7fedfbddd5c8806c166682f958e1a3135b183770fdcaa46cd4d204bf745b4e15`)

## Numerical evidence

An independent calculation used the specified physical bit order (plane, F/B endpoint, strip, Q/T) and packed each finite, nonzero raw measurement into the 64-bit pre-mask; it separately applied finite inclusive `[-1000, 1000]` checks and formed accepted = pre AND filter. For both nonempty partitions, all three independently calculated masks exactly matched the written `pre_column_activity`, `passes_task_0`, and `pos_column_activity`. No measurement value was non-finite. Exact row identity/order, timestamps, trigger classes, all 64 mapped measurement values, parameter hashes, and the three exposure fields match the saved legacy references. Old `pos_column_activity` is bit-for-bit equal to the new pre-mask in both populations.

| Population | Raw rows | Nonzero finite Q/T measurements | Q rejected (events) | T rejected (events) | Accepted Q∧T channel bits vs old accepted presence |
|---|---:|---:|---:|---:|---:|
| Coincidence | 12,137 | 202,489 | 38 (11) | 30 (9) | 31 fewer bits across 10 events; no added bits |
| Self-trigger | 54,347 | 273,570 | 27 (13) | 19 (8) | 19 fewer bits across 8 events; no added bits |
| Auxiliary | 0 | 0 | 0 | 0 | no rows |

Before the new range filter, the Q∧T channel inputs are exactly equal to those reconstructed from the old accepted raw presence: 101,237 coincidence channel bits and 136,781 self-trigger bits, with zero differing event masks. After range acceptance, counts are 101,206 and 136,762. The range filter introduces no new channel bits. It rejects 68 coincidence and 46 self-trigger nonzero raw measurements while retaining every event row and preserving the rejected raw values in the output.

The rejected values are extreme relative to the provisional configured bounds: coincidence Q ranges `[-1.7916e12, 6.9201e11]` among rejected values and T `[-2.2768e12, 8.2080e11]`; self-trigger Q `[-2.5394e12, 1.4156e10]` and T `[-2.4366e12, -1.6211e12]`. These exact values also occur in the saved legacy measurements, so they predate this rewrite. The current evidence establishes what the configured cut would remove, not whether `[-1000, 1000]` is the correct physical validity policy. ChatGPT should review these observations and choose whether to retain or revise the provisional bounds; Codex made no scientific adjustment.

## Discovery and integration scan

The active AST selectors in `test_reconstruction_audit.py` use `script_{task}_*.py` globs but exclude stems ending in `_legacy`; the six relevant suites passed. No test discovery collision with the adjacent legacy Task 0 filename was found in the inspected selectors.

The existing operational `guide_raw_to_corrected.sh` still explicitly invokes `COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py` as `python3 -u <script> <station>` (plus optional `--verbose`). The essential entry point instead requires `--input-file` and `--output-dir`, so the experimental branch is not scheduler-compatible. The guide and scheduler were not run, consistent with the packet; operational integration remains deferred and must be addressed before use outside isolated validation. No main/PR #5 change, migration, production write, or deployment occurred.

## Evidence and limits

Machine-readable independent mask/reference results: [E001_TASK0_REAL_ACQUISITION_EVIDENCE.json](E001_TASK0_REAL_ACQUISITION_EVIDENCE.json). Full local artifact inventory and rejected-value examples: `/home/mingo/e001-task0-replay-20261207/artifact_evidence.json`; independent comparison details: `/home/mingo/e001-task0-replay-20261207/analysis.json`.

This validates one Station 1 acquisition only. Station 2 wiring, station 0 simulation provenance, other stations, downstream essential Task 1–4, empty whole-acquisition exposure policy, and operational scheduling remain unvalidated. No broad CI run was part of E-001. No scientific discrepancy was repaired.
