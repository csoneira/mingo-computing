# Task 2 C-009 ordinary coincidence replay

**Status: EXECUTED. Next actor: ChatGPT.** Local Codex ran a paired real-acquisition replay at pre-integration baseline `0ae1f84fbd86a5bee304f823271ba073eceda132` and candidate `dad4e16a73db440b003595cc73c55cf0bb1f41d3`. No source, tests, production data, or production configuration were modified.

## Validation and input provenance

- Audit worktree `/home/mingo/mingo-task2-contract`, branch `fix/task2-calibration-contract`, started at `d863817c3b9fb066b38b23946c5b5084bb9d00e6` after clean fast-forward from `0ae1f84fbd86a5bee304f823271ba073eceda132`. Latest code/test commit remains `dad4e16a73db440b003595cc73c55cf0bb1f41d3`; the rest of the starting commit's changes are handover documentation.
- GitHub CI for `dad4e16` run 47795913646 is completed with conclusion `success`.
- `py_compile` passed for the Task 2 entry point, `task2_slewing.py`, `test_task2_slewing.py`, and `test_reconstruction_audit.py`.
- `pytest -q .../test_task2_slewing.py`: **8 passed**. `pytest -q .../test_reconstruction_audit.py -k reject_rank_deficient_slewing_fit`: **1 passed, 62 deselected**.
- The C-006 normal make-mode Task 2 output was found at `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`: 12,137×438, Task 2 generation `05659a70c0e54548a24d807b3aab467e`, all five modes `make`, `write_if_enabled`, C-006 normal main-sample counts 12,137 / 12,134 / 4,968 / 4,968, and effective configuration SHA-256 `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`.
- The retained input was under the C-002 Task 2 completed-input directory, not the expected Task 1 output path: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet`. It is 12,137×183, has unique non-null event IDs and Stage 0–1 provenance (Stage 0 generation `866d48d1245c4521ad2ef01e3b5c0f81`, Stage 1 generation `d9d0243915804d0183675b161e50ecd6`), SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`.
- Because the exact historical input/config pairing could not be established from the C-006 scratch tree, I followed the packet and generated a fresh baseline and candidate from byte-identical copied input and C-006 configuration. This also directly compares the candidate against the saved C-006 output.

## Replay setup and commands

Scratch root: `/tmp/c009-task2-901rztim` (preserved). Detached worktrees:

- Baseline `/tmp/c009-task2-901rztim/baseline`, HEAD `0ae1f84fbd86a5bee304f823271ba073eceda132`.
- Candidate `/tmp/c009-task2-901rztim/candidate`, HEAD `dad4e16a73db440b003595cc73c55cf0bb1f41d3`.

Both worktrees received copies of the validated C-006 `SUPPORT/CONFIG_FILES` tree and Station 1 Task 1 metadata directory. Geometry dictionary copied to each worktree: `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv` (source SHA-256 `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`). The Task 2 YAML source was `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_task_2.yaml` (SHA-256 `a1808f49c35c5cbf0c28c7cfb59ad5dfaeddd43f456808278a5a9887cf78aa00`). Each worktree had its own `DATAFLOW_PATHS_CONFIG` YAML with `repo_root` set to that worktree; the path resolver preflight passed. Shared interpreter: `/home/mingo/mingo-computing/.venv/bin/python`; `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `MPLBACKEND=Agg`.

Actual command shape in each worktree (absolute copied input path substituted):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py 1 --input-file /tmp/c009-task2-901rztim/<baseline-or-candidate>/replay_input/cleaned_mi0126317171353.parquet
```

Both actual commands exited 0. Logs: `/tmp/c009-task2-901rztim/baseline.log` and `/tmp/c009-task2-901rztim/candidate.log`. The exact command arrays, isolated worktree roots, output paths and input hashes are retained in `/tmp/c009-task2-901rztim/runs.json`.

## Numerical and metadata results

- Baseline and candidate Task 2 outputs are exactly equal across all 12,137 rows and 438 ordered columns, including dtypes, index, values/NaNs, identity/order, activity masks, topology and calibrated observables. Stable artifact attrs also match after excluding only per-run Task 2 identity fields.
- Candidate output is also exactly equal by the same criteria to the saved C-006 normal output. All three effective Task 2 configuration hashes match the value above. Geometry resolved from `input_file_conf_17:exact_overlap_latest_start` to `[0, 90, 190, 420]` mm.
- For each artifact, the generation-specific calibration row was selected with `select_generation_calibration_row`; explicit assertions verified its generation and policy against the Parquet provenance and execution row, including the recorded support counts. Baseline, candidate and saved C-006 each report `write_if_enabled`; the five calibration modes are `make`; the main sample is nonempty with input/accepted-channel/topology/raw-Tsum counts 12,137 / 12,134 / 4,968 / 4,968.
- Baseline vs candidate calibration rows: 1,107 compared fields after excluding run timestamp and generation identity; 948 numeric fields; maximum absolute numeric difference `1.7208456881689926e-15`; zero differences (numeric tolerance `1e-12` absolute/relative, exact null placement and text). Candidate vs C-006: same 1,107 / 948 counts; maximum absolute numeric difference `2.1094237467877974e-15`; zero differences.
- The candidate log reports per-channel polynomial slewing fit support `rows_considered=22766`, `rows_used=22766`, 16 fitted channels, degree 1, `signed_log1p(Q_sum)` coordinate, 16 unknowns, rank 16, residual norm 91.1742. Generation-selected calibration metadata carries degree 1, that coordinate, and the 16 per-channel coefficient fields. Application diagnostics: 20,262 canonical calibration hits corrected (75 clipped); 40,451 working hits corrected (272 clipped); zero invalid-charge or missing-curve skips. All five modes and slewing diagnostics/application were enabled. No event-population or scientific discrepancy observed.

Machine-readable comparisons and all stable attrs are retained at `/tmp/c009-task2-901rztim/comparison.json`; compact provenance, hashes, outputs, metadata, config and model summary are at `/tmp/c009-task2-901rztim/evidence_summary.json`. Candidate, baseline and C-006 output, calibration CSV, execution CSV paths and SHA-256 values are included there. No performance claim was measured.
