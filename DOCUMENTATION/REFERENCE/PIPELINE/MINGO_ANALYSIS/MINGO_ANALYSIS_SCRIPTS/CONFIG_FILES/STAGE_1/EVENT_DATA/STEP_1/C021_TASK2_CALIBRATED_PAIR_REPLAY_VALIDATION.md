# C-021 Task 2 calibrated-domain pair replay validation

**Status: EXECUTED. Next actor: ChatGPT.** Validation only; no source or test edits. A dtype discrepancy was observed and handed back without repair.

## Revisions, inputs and commands

- Audit worktree started at `a11136dd7bb5c951a7011f7fe894bbc79cd2a822`; fetched and fast-forwarded to `1b88968bb4a9f2d068f0cddba5076f069893cb4d`. Local worktree was clean before synchronization. The substantive candidate is `8e44d2b82b9ea1c3ccb20806a9e825e94846c8bd`.
- CI for candidate code checkpoint: run [47851613105](https://github.com/csoneira/mingo-computing/actions/runs/47851613105) completed successfully. CI for synchronized documentation head at validation start: run 47851782272 was in progress when checked (not treated as a blocker).
- Compiled Task 2 script and `SUPPORT/SHARED_CODE/task2_tsum.py` with `/home/mingo/mingo-computing/.venv/bin/python -m py_compile`: exit 0.
- Ran `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_tsum.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_slewing_pairs.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_slewing.py`: **21 passed in 1.10 s**, exit 0.
- Created fresh detached worktree `/home/mingo/c021-task2-calibrated-source-20261207T/run` at `8e44d2b82b9ea1c3ccb20806a9e825e94846c8bd`. Reused C-020 candidate effective config and Task 1 metadata prerequisites. Input is `/home/mingo/c021-task2-calibrated-source-20261207T/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet`, SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`. Scratch config confirms `slewing_correction: true`, `apply_slewing_correction_from_pair_fit: true`, `slewing_application_mode: pair_event_solution`. `DATAFLOW_PATHS_CONFIG` points to `/home/mingo/c021-task2-calibrated-source-20261207T/paths.yaml`; numerical thread counts were set to one and `MPLBACKEND=Agg`; plotting is disabled in the effective task config.
- Actual reconstruction command exited **0**: `/home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py 1 --input-file /home/mingo/c021-task2-calibrated-source-20261207T/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet --verbose`, run from the detached worktree with its isolated paths config and one-thread environment. Full log: `/home/mingo/c021-task2-calibrated-source-20261207T/task2-verbose.log`; exit marker: `/home/mingo/c021-task2-calibrated-source-20261207T/task2.exit`.

## Pair support and calibration metadata

- Candidate verbose calibration-subsample diagnostics match C-020: 4,968 events considered, 1,932 with valid pair correction, 264 successful mean-zero solutions, 823 corrected strip T-sum values, 0 zero-charge skips and 27,323 missing-fit skips.
- On the 12,137-event full working sample, corrected calibrated-component sourcing now yields **2,932 events with valid pair correction, 570 successful mean-zero solutions and 1,447 corrected strip T-sum values**; 0 zero-charge skips and 44,106 missing-fit skips. C-020 candidate had 0, 0 and 0 respectively, with 47,898 missing-fit skips. The corrected calibrated-domain pair path has nonzero full-sample support on this acquisition.
- Calibration metadata remains 1×1,109 fields. After ignoring run timestamp and generation ID, all estimator/calibration values match C-020 within tolerance (maximum numeric difference 0). Specific metadata remains 1×173; after excluding timestamp and the expected scratch-specific calibration-filter-config path, all common values match. Calibration support remains 4,968 rows; the slewing stage retains 4,968 rows and 20,262 active strip blocks. T-sum fit metadata remains one connected component, 73 supported edges and `connected_fit`.

## Output comparison and activity invariants

C-020 candidate reference: `/home/mingo/c020-task2-pair-event-20261207T150402Z/candidate/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`. C-021 output: `/home/mingo/c021-task2-calibrated-source-20261207T/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`. Both decode to **12,137×438**, with identical ordered columns, index and dtypes except the twelve T-sum columns listed below. `event_id` is exactly equal and unique for all 12,137 rows (range 1–66,484). The only value-different columns are the six calibrated and six accepted T-sum columns for P1s4, P2s1, P2s3, P2s4, P3s1 and P3s4. All other decoded columns compare exactly; all upstream activity and Task 1 measurement columns are unchanged.

| Column | Changed values | Maximum absolute change (ns) | Old → new dtype |
|---|---:|---:|---|
| `p1_s4_tsum_cal` | 283 | 1.0439024093 | float32 → float64 |
| `p2_s1_tsum_cal` | 121 | 0.8419602127 | float32 → float64 |
| `p2_s3_tsum_cal` | 55 | 1.2854985422 | float32 → float64 |
| `p2_s4_tsum_cal` | 418 | 1.0657196109 | float32 → float64 |
| `p3_s1_tsum_cal` | 121 | 0.8419602127 | float32 → float64 |
| `p3_s4_tsum_cal` | 449 | 1.0078598501 | float32 → float64 |
| `p1_s4_tsum_task2` | 197 | 0.7709626225 | float32 → float64 |
| `p2_s1_tsum_task2` | 86 | 0.8419602127 | float32 → float64 |
| `p2_s3_tsum_task2` | 2 | 0.9788187393 | float32 → float64 |
| `p2_s4_tsum_task2` | 296 | 1.0657196109 | float32 → float64 |
| `p3_s1_tsum_task2` | 119 | 0.8419602127 | float32 → float64 |
| `p3_s4_tsum_task2` | 425 | 0.9992259299 | float32 → float64 |

Across the union of those T-sum columns, 570 event rows change. The new calibrated values are represented as float64 for the six strips where a correction was applied; the corresponding `_task2` columns are also promoted. This violates the packet’s same-dtypes comparison criterion. It is a real output-schema dtype discrepancy; no cast or code repair was attempted. The Parquet SHA-256 is `ec1451aa83dfe55315ccd9f7426212e310da368cfe686636f1f1437bfa764d42` (new); prior C-020 candidate reference SHA-256 is `cb14cce0eff5c35cb7c921b28a324d646331017310ae8bae8eeee81c44e08dc1`.

The authoritative `pos_strip_activity` masks are identical to C-020 and contain 25,057 active strip bits (pre-strip: 40,451). All column, channel and strip activity masks and `passes_task_2` are unchanged. Rechecking C-013 invariants against the final post-strip mask (not the preliminary per-strip diagnostic gates): 25,057 accepted strip entries; all 100,228 accepted component values (`Qsum/Qdif/Tsum/Tdif`) exactly copy their calibrated `_cal` values (0 mismatches); all rejected final component values are zero (0 nonzero rejected values); accepted nonzero Qsum count is 25,057. Thus correction did not change this acquisition’s final strip acceptance mask.

## Assessment and limits

The calibrated-source fix restores nonzero full-working-sample pair support and changes only the intended T-sum columns in this one Station 1 acquisition; upstream measurements, identities and the final activity mask remain stable. Calibration-subsample estimators/support are unchanged. The float32→float64 promotions in the twelve T-sum columns are an unresolved schema concern for ChatGPT to assess. This is one acquisition/configuration and does not establish other stations or samples. Run reported 100% data purity and approximately 0.26 minutes elapsed. No technical blocker prevented execution; no Task 3/4 replay or production write occurred.

Strict machine-readable evidence: [C021_TASK2_CALIBRATED_PAIR_REPLAY_EVIDENCE.json](C021_TASK2_CALIBRATED_PAIR_REPLAY_EVIDENCE.json).
