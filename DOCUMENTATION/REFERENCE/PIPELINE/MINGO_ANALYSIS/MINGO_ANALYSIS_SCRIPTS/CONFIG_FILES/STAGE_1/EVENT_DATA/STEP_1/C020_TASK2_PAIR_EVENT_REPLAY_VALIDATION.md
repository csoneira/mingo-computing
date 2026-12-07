# C-020 Task 2 pair-event replay validation

**Status: EXECUTED. Next actor: ChatGPT.** Validation only; no source or test edits.

## Revisions and setup

- Audit branch start and synchronized code HEAD: `a3b8ed87a16f4f3cbe31e12d2910fe27e1486966` (candidate source checkpoint `9d19fbddfd04468deac39596a6110f48d7c7bb90`). `git fetch origin` and `git merge --ff-only origin/fix/task2-calibration-contract` completed; branch was already up to date and clean before evidence documentation.
- Baseline detached worktree: `/home/mingo/c020-task2-pair-event-20261207T150402Z/baseline/run`, commit `2e47f3897ecb939dc4c5151aa58ea9c63447784a`.
- Candidate detached worktree: `/home/mingo/c020-task2-pair-event-20261207T150402Z/candidate/run`, commit `9d19fbddfd04468deac39596a6110f48d7c7bb90`.
- Source acquisition: `/home/mingo/c013-task2-20261207T120344Z/normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet`; SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`. Both scratch copies have the same digest, at each worktree's corresponding `.../TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet` path. Task 1 metadata and effective C-013 configuration were copied into both isolated roots.
- Both scratch `config_task_2.yaml` files used `slewing_application_mode: pair_event_solution`, with `slewing_correction: true` and `apply_slewing_correction_from_pair_fit: true`. No other calibration setting was changed. Independent `paths.yaml` files selected each worktree. Runs used one BLAS/OMP/MKL thread and `MPLBACKEND=Agg`; plotting disabled.

## Commands and exit statuses

- `git fetch origin && git merge --ff-only origin/fix/task2-calibration-contract`: exit 0; already up to date.
- CI run 47848217740 (candidate checkpoint) and CI run 47848582943 (synchronized branch head): both completed `success`.
- `/home/mingo/mingo-computing/.venv/bin/python -m py_compile <Task 2 script> <SUPPORT/SHARED_CODE/task2_slewing_pairs.py>`: exit 0.
- Focused tests: `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q .../SUPPORT/SHARED_CODE/tests/test_task2_slewing_pairs.py .../SUPPORT/SHARED_CODE/tests/test_task2_slewing.py`: **11 passed in 0.43 s**, exit 0. An initial command used an incorrect `TASK_2/tests/test_task2_slewing.py` path and exited 4 (“file not found; no tests ran”); it was immediately corrected to the actual shared test directory. No test was altered.
- Actual reconstruction in each detached worktree: `/home/mingo/mingo-computing/.venv/bin/python STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py 1 --input-file <that worktree's copied cleaned_mi0126317171353.parquet>`, with its scratch `DATAFLOW_PATHS_CONFIG`, one-thread numerical-library environment, `MPLBACKEND=Agg`, and plotting disabled. Baseline exit 0; candidate exit 0. Logs and exit markers are retained at `/home/mingo/c020-task2-pair-event-20261207T150402Z/baseline-task2.log`, `baseline-task2.exit`, `candidate-task2.log`, and `candidate-task2.exit` (both marker files contain `0`).
- Decoded result comparison used pandas `read_parquet` and `pd.testing.assert_frame_equal(check_exact=True)`: exit 0, exact match. Calibration metadata comparison excluded run identity and applied the required 1e-12 numeric tolerance.

## Numerical and scientific evidence

- Both calibrated outputs have shape **12,137 × 438**, identical ordered columns and dtypes, and are exactly equal after decoding. Output paths are:
  - `/home/mingo/c020-task2-pair-event-20261207T150402Z/baseline/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`
  - `/home/mingo/c020-task2-pair-event-20261207T150402Z/candidate/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`
- Parquet file SHA-256 differs (`17df0416c5538ae666c8e211110d66f58b96241e2ba7eec0e917382bfe96026a` baseline, `cb14cce0eff5c35cb7c921b28a324d646331017310ae8bae8eeee81c44e08dc1` candidate) despite exact decoded equality. This is a serialization-level difference; no decoded table difference was found.
- Calibration metadata has 1 row × 1,109 fields. Its only differing fields are run-specific `execution_timestamp` and `task2_generation_id`. All other fields match exactly after decoding (there are no numeric differences, therefore maximum numeric difference is 0, within 1e-12).
- Specific metadata has 1 row × 173 fields. Its only differing fields are `execution_timestamp` and the absolute `task2_calibration_filter_config` path, which correctly names the separate scratch worktree. Other compared values, including the calibration population and stage counters, match.
- Both `task2_metadata_specific.csv` records report 12,137 initial working rows and 4,968 calibration-subsample rows. Slewing-stage counters for that subsample match: 4,968 rows before/after, 20,262 active strip blocks before/after, zero values zeroed, and stable index hashes. T-sum calibration reports one connected component, 73 supported edges, `connected_fit` in both runs.
- Candidate verbose diagnostics explicitly confirm pair-event mode and show the pair solver ran on the calibration subsample: 4,968 events considered; 1,932 with valid pair correction; 264 with successful mean-zero solution; 823 corrected strip T-sum values; zero skipped for zero charge and 27,323 skipped for missing fits. On the 12,137-row full working sample, the candidate reported zero valid pair corrections, zero successful mean-zero solutions, zero corrected strip T-sum values, and 47,898 skipped pairs for missing fits. Thus nonzero pair-solver support is established only for the calibration subsample; full-sample application had no usable fit support in this acquisition.
- Baseline was run without verbose diagnostics as specified by its invocation. Its metadata does not persist event-level pair solver support counters, so a baseline diagnostic count comparison is unavailable. The exact final decoded table, matching common calibration metadata, and the candidate's logged support are the available evidence. This replay validates behavior equivalence for this one acquisition/configuration and demonstrates candidate calibration-subsample solver activity; it does not establish support or generality across stations/acquisitions.
- Both runs reported 100% data purity and approximately 0.25 minutes elapsed. Baseline emitted pandas incompatible-dtype `FutureWarning`s and DataFrame fragmentation `PerformanceWarning`s; these did not prevent successful output. No numerical discrepancy in the decoded fitted product was observed.

## Artifacts and limitations

The complete isolated inputs, configs, outputs and logs are retained under `/home/mingo/c020-task2-pair-event-20261207T150402Z`. The C-013 source remains under `/home/mingo/c013-task2-20261207T120344Z/normal`. No repair, source change, test change, production configuration change, downstream replay or plot generation was performed. No technical blocker remains for C-020. One acquisition and one station do not establish detector-wide behavior; baseline event-level diagnostic counts were not persisted/captured.

Strict machine-readable evidence: [C020_TASK2_PAIR_EVENT_REPLAY_EVIDENCE.json](C020_TASK2_PAIR_EVENT_REPLAY_EVIDENCE.json).
