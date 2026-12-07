# C-024-R1 unreachable-helper validation

**Status: EXECUTED. Next actor: ChatGPT.** Validation only; no source, test, calibration, or production artifacts changed. The authorized code checkpoint was `a897467f5a656411edf06cb29d79520dac2da372`. The synchronized audit worktree started at `3b74f07ab48e974034789c260596df39390bc12d` on `fix/task2-calibration-contract`; PR #5 remains open. Corrected-head CI run [47861361222](https://github.com/csoneira/mingo-computing/actions/runs/47861361222) succeeded: 779 passed, 13 skipped, 441 warnings. The local worktree was clean before validation and its pre-existing stash was preserved.

## Build and tests

Python compilation of the Task 2, Task 3, and Task 4 principal scripts exited 0. The nine prescribed focused suites exited 0 with **176 passed in 7.46 s**. They covered Task 2 calibration flow, slewing and strip sequence; Task 3 reconstruction and activity; Task 4 TimTrack, fit batches and fit closure; and `test_reconstruction_audit.py`. No test assertion was weakened or skipped in this validation.

The tracked source/config/test cross-reference audit against the retired-helper manifest found no active consumer of the deleted Task 2–4 helper definitions and no active `old_timing_method` consumer. Same-spelled definitions in Task 1 and Task 5, simulation `hist_1d`, and the fiducial-area utility are independent. The only active test string hit for a deleted identifier is the existing negative assertion that Task 4 does not invoke `round_array_to_significant_digits`. Retired names in legacy documentation/archive are historical records. This audit supports the stated runtime/test reference scope; it is not evidence that the retired historical studies are scientifically reproduced elsewhere.

## Independent real-acquisition replays

Three fresh detached worktrees at `a897467f5a656411edf06cb29d79520dac2da372` used the saved task-specific effective config trees, one BLAS/OMP/MKL thread, an isolated `DATAFLOW_PATHS_CONFIG`, and `MPLBACKEND=Agg`. Each actual reconstruction command exited 0. Complete decoded DataFrames compare exactly with `pd.testing.assert_frame_equal(check_exact=True)`, including shape, ordered columns, dtypes, index, values, missing placements, identities and masks. The incoming stage provenance is unchanged; each new output records a new stage generation and the same effective config digest as its reference.

| Task | Exact source input | Saved output reference | Candidate result |
|---|---|---|---|
| 2 | `/home/mingo/c023-task2-strip-local-20261207T154112Z/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet` | C-023 calibrated product at the corresponding `TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet` | 12,137×438, exact; candidate SHA-256 `0403640513529966e1416e15b0fa03d494860f9dcbba5bbcf659bcb392686820` |
| 3 | `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_3/INPUT_FILES/COMPLETED_DIRECTORY/calibrated_mi0126317171353.parquet` | C-007 listed product at `/home/mingo/c007-coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_3/OUTPUT_FILES/listed_mi0126317171353.parquet` | 12,137×490, exact; candidate SHA-256 `3f662b892ad5502dafe807419ae93a45e3e51544ff2f55dc4c7594c262abcb85` |
| 4 | `/home/mingo/c017-stage1-chain-20261207Tyd8QMV/run/replay_inputs/listed_mi0126317171353.parquet` | C-017 fitted lake at `/home/mingo/c017-stage1-chain-20261207Tyd8QMV/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE/fitted_mi0126317171353.parquet` | 12,137×745, exact; candidate SHA-256 `9e09341588cc085d5a8a87b8a32e1fa6409c53e101c2af677e62cefbc306358f` |

Task 2 support in the new run is complete for both application populations: 20,262/20,262 calibration-sample hits and 40,451/40,451 working-sample hits corrected; no missing strips/curves or invalid-charge skips. The configured `clip` policy handled 75 calibration-sample and 272 working-sample out-of-domain hits, with zero skipped. The mask popcount is 40,451 pre-strip and 25,057 post-strip. Across 100,228 accepted calibrated components, there are zero accepted-copy mismatches; rejected final components contain zero nonzero values. These are replay support and publication invariants for this acquisition, not independent validation of clipping's physical accuracy.

Task 4 publishes the ungated fitted product: no gate columns occur in the 12,137×745 table. The fit lifecycle counts are 8,560 eligible, attempted, successful, accepted, and TimTrack-converged. Task 4 logged 82 rows flagged by its final filter with zero values zeroed; the complete product remains exactly equal to its saved reference.

## Observations and limits

No numerical discrepancy was observed. Task 2 and Task 3 emitted nonfatal pandas fragmentation warnings while publishing columns; Task 3's final-filter dry run reported no effect. The validation covers one Station 1 coincidence acquisition only. It does not validate all stations, self-trigger populations, out-of-domain physical validity, or the full Task 0–7 chain. No repair or parameter change was attempted.

Commands, exits, all input/output/reference paths and hashes, per-stage provenance, effective configuration digests, fit/support counts, and comparison results are in [machine-readable evidence](C024_R1_UNREACHABLE_HELPERS_EVIDENCE.json). Scratch worktrees and logs remain under `/home/mingo/c024-r1-replay-u93xheax`. This documentation handover is the only repository change in this validation. C-024-R1 is EXECUTED; the next responsible agent is ChatGPT.
