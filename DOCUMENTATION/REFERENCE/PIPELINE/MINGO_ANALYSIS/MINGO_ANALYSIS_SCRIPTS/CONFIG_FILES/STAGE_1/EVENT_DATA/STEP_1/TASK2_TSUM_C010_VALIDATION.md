# Task 2 C-010 Tsum calibration replay

**Status: EXECUTED. Next actor: ChatGPT.** Local Codex ran one real Station 1 coincidence Task 2 replay at `598d787653b70823634becd3e7ccaa3654b6893f` and compared it with the verified C-009 candidate at `dad4e16a73db440b003595cc73c55cf0bb1f41d3`. The candidate command exited 0. No repository source, tests, production data or production configuration were modified.

## Validation and input provenance

- Audit worktree `/home/mingo/mingo-task2-contract`, branch `fix/task2-calibration-contract`, started at synchronized HEAD `e536cd1e59f851d4b9613a184d81622accf20824`. The applicable code/test checkpoint is `598d787653b70823634becd3e7ccaa3654b6893f`.
- GitHub CI run 47798789637 completed successfully.
- `py_compile` passed for the Task 2 entry point, `task2_tsum.py`, `test_task2_tsum.py`, and `test_reconstruction_audit.py`.
- Focused tests: `test_task2_tsum.py` **9 passed**; `test_reconstruction_audit.py -k task2_tsum_calibration_rejects_disconnected_graph` **1 passed, 62 deselected**.
- Input: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet`; 12,137×183, unique non-null IDs, Stage 0 generation `866d48d1245c4521ad2ef01e3b5c0f81`, Stage 1 generation `d9d0243915804d0183675b161e50ecd6`, SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`.
- The C-009 reference is `/tmp/c009-task2-901rztim/candidate/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`, generation `7e9b794a2c954c489c6ab901fb4dd350`, output SHA-256 `6bbd9f573603dc3d762483aa7a55f166583330d42e2dc20873274364087e18de`. Its C-009 input hash and Stage 0–1 generations match the input above; the effective configuration digest is `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`.

## Candidate replay

Fresh isolated detached worktree: `/home/mingo/c010-candidate-nd1lg87z/worktree`, HEAD `598d787653b70823634becd3e7ccaa3654b6893f`. It received copies of the C-006 validated configuration tree and Task 1 metadata directory, and a byte-identical copy of the input. Source config directory: `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES`; Task 1 metadata: `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_1/METADATA`; geometry dictionary: `.../SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv`. A per-worktree `DATAFLOW_PATHS_CONFIG` set `repo_root` to the isolated checkout; path-resolution preflight passed. The existing shared virtual environment and one BLAS/OMP/MKL thread were used.

Actual Task 2 command (exit 0):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py 1 --input-file /home/mingo/c010-candidate-nd1lg87z/worktree/replay_input/cleaned_mi0126317171353.parquet
```

Log: `/home/mingo/c010-candidate-nd1lg87z/candidate.log`. Candidate output: `/home/mingo/c010-candidate-nd1lg87z/worktree/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`, SHA-256 `9b7e206a6c74724d601a604bc6bcbbf8493f94a15962d2073ebc6246ff7a7623`; shape 12,137×438. Candidate Task 2 generation is `13211b04ce1e43d9ac3cde70939264bc`.

## Numerical, Tsum and metadata comparison

- Candidate and C-009 reference tables are exactly equal over all 12,137×438 values, ordered columns, dtypes, index, missing values, event identities/order, activity masks, topology and calibrated observables. Stable artifact attrs match after removing documented per-run Task 2 identity fields. Both effective configuration SHA-256 values match; geometry is conf 17 with z `[0,90,190,420]` mm.
- Both artifacts and their generation-selected calibration rows bind to their own Task 2 execution record and policy `write_if_enabled`. All five calibration modes are `make`; the main sample is 12,137 / 12,134 / 4,968 / 4,968 input / accepted-channel / topology / raw-Tsum rows.
- Generation-selected calibration rows: 1,107 compared fields after excluding generation and execution timestamp, 948 numeric; no differing fields, maximum absolute numeric difference `9.43689570931383e-16` (tolerance `1e-12` absolute/relative, exact null placement and text).
- Task 2 specific metadata comparison: 187 stable fields, 173 numeric, maximum numeric difference 0.0. The only differing text field is `task2_calibration_filter_config`, which records each run's different absolute isolated-worktree path to the copied `config_calibration_subsample_task_2.yaml`; this is an expected location difference, not a settings or scientific difference.
- Tsum diagnostic metadata agrees exactly: status `connected_fit`, 1 connected component, 73 supported graph edges; `CRT_avg` 521.075435292786 ps and `CRT_std` 61.149461073371526 ps; `CRT_valid_pair_rate_hz` 0.07628; Task 2 calibration rows before/after Tsum are 4,968/4,968 and before/after slewing 4,968/4,968. Candidate log reports 73 accepted single-strip CRT pairs. The candidate and reference specific metadata carry the same CRT values/rate and graph counts.
- Slewing fit support also agrees: 22,766 rows considered/used, 16 channels, degree 1, `signed_log1p(Q_sum)`, 16 unknowns/rank 16; the candidate's generation-selected metadata has the same 16 per-channel coefficient fields. Candidate log application counts are 20,262 canonical and 40,451 working hits; these match C-009 diagnostics.
- Neither run separately emits the raw pre-Tsum pair-residual table row count. The available, directly compared Tsum and slewing sample-stage row counts and graph edge support are reported above; no raw pair count is inferred from them. No scientific discrepancy observed in this acquisition.

Machine-readable run and comparison evidence (including artifact paths, hashes, stable attrs, metadata fields and execution records) is retained under `/home/mingo/c010-candidate-nd1lg87z`: `run.json`, `comparison.json`, and `evidence_summary.json`. Scratch worktree and log remain intact. No performance claim was measured.
