# C-013 — Task 2 charge-polynomial replay validation

Date: 2026-12-07 UTC
Repository: `csoneira/mingo-computing`
Branch: `fix/task2-calibration-contract`
Code checkpoint: `40747b980d4cee71fd558f61922a9b50face473d`
Machine-readable evidence: [TASK2_CHARGE_POLYNOMIAL_C013_EVIDENCE.json](TASK2_CHARGE_POLYNOMIAL_C013_EVIDENCE.json)

## Execution

The audit branch started clean at `93f3b252041af17f5d9fdaa3a0e2e6e6b6e94778` and was current with its origin branch. CI run [47814276469](https://github.com/csoneira/mingo-computing/actions/runs/47814276469) completed successfully for code checkpoint `40747b980d4cee71fd558f61922a9b50face473d`. The prescribed compilation exited 0; `test_task2_charge_polynomial.py` passed 17 tests, and the focused `test_calibration_flow.py -k qfb_and_qtdif_share_broad_application_functions` passed 1 test (19 deselected).

Two fresh detached worktrees at the code checkpoint were created under `/home/mingo/c013-task2-20261207T120344Z/{normal,invalid}`. Both used the shared interpreter `/home/mingo/mingo-computing/.venv/bin/python`, isolated `DATAFLOW_PATHS_CONFIG`, one BLAS/OMP/MKL thread and `MPLBACKEND=Agg`. Resolver preflight confirmed each worktree as its own repository root; no symlinks were found. The exact input was copied into both worktrees and retained its expected SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da` (12,137×183).

The ordinary command exited **0** and wrote its full log to `/home/mingo/c013-task2-20261207T120344Z/normal-task2.log`. The invalid-file command exited **1** and wrote `/home/mingo/c013-task2-20261207T120344Z/invalid-task2.log`. One initial invalid-case launch used a mistyped script path and exited 2 before Python opened the script; the corrected run reached the intended decoder. No reconstruction or configuration change was made in response to that launch error.

Validation commands (run from `/home/mingo/mingo-task2-contract`):

```bash
/home/mingo/mingo-computing/.venv/bin/python -m py_compile \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/task2_charge_polynomial.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_charge_polynomial.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/test_calibration_flow.py
/home/mingo/mingo-computing/.venv/bin/python -m pytest -q \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_charge_polynomial.py
/home/mingo/mingo-computing/.venv/bin/python -m pytest -q \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/test_calibration_flow.py \
-k qfb_and_qtdif_share_broad_application_functions
```

The actual reconstruction command was run once from each corresponding scratch root, with the worktree-specific `DATAFLOW_PATHS_CONFIG`:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg \
DATAFLOW_PATHS_CONFIG=/home/mingo/c013-task2-20261207T120344Z/normal/CONTEXTUAL/CONFIG/c013_paths.yaml \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py \
1 --input-file /home/mingo/c013-task2-20261207T120344Z/normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet
```

The invalid invocation used the same command with both `normal` path segments replaced by `invalid` and its worktree-specific path config. Its exit status was 1 for the expected parser rejection.

## Normal coincidence result

Candidate output: `/home/mingo/c013-task2-20261207T120344Z/normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`
SHA-256: `def7437fd239a76723f91981f3f1bdccbc6524ad44fb313104b7b06320fdddb4`
Reference: `/home/mingo/c012-application-20261207T112722Z/worktree/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`
Reference SHA-256: `4e0fa92cac8d6f13b9fe630651a19946bfb7a0b75b2f16c988bad2f704c1da7b`.

The decoded candidate and reference DataFrames are exactly equal: **12,137×438**, identical ordered columns, dtypes, index, values, missing placements and event ordering. The normal effective Task 2 configuration digest is the expected `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`. Geometry came from input configuration 17 with z positions `[0, 90, 190, 420]` mm. Calibration support was 12,137 input rows, 12,134 accepted-channel rows, 4,968 topology rows and 4,968 raw-Tsum rows.

The pre-filter strip population was 40,451; final accepted strip entries were 25,057. Across all 16 strips and four calibrated components, accepted output values copied the calibrated values exactly (zero mismatches), and rejected final component values were zero (zero nonzero rejected values). The 25,057 accepted entries agree with the decoded post-strip activity masks.

Calibration metadata was written at `/home/mingo/c013-task2-20261207T120344Z/normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/METADATA/task_2_metadata_calibration.csv` (1,125 fields versus 1,109 in C-012). All 1,109 common fields agree within `1e-12`; the 16 added fields are the 16 `P*_s*_T_dif_FWHM_sample_count` values. Every count is a positive integer in `[531,1492]`, and every associated FWHM status is `ok`. No FWHM `sample_rate_hz` fields remain in the candidate calibration or specific metadata; the 16 erroneous legacy specific-metadata rate fields are absent. No other calibration or specific metadata field additions/removals were found. The 16 common numerical differences are fitted T-slewing coefficient/basis metadata, with maximum absolute delta `6.106226635438361e-16`; they are below the packet tolerance. Coefficient fields for Q_FB (80 values) and Q_TDIF (32 values) are finite, equal to the reference by field, and written in plane/strip/ascending-power order.

Candidate calibration and execution metadata both bind to generation `53db4a689dde4419a2594acff7d23b69`; the Parquet Task 2 provenance has the same generation and code checkpoint. All non-run-specific execution metadata agrees with C-012. Tsum diagnostics reported one connected component and 73 accepted CRT pairs (mean 521.1 ps, standard deviation 61.15 ps). Slewing diagnostics used 22,766/22,766 rows, fit 16 degree-1 channels at rank 16 (residual norm 91.1742), and reported 20,262 canonical and 40,451 deferred-working corrected hits. The run emitted pandas DataFrame fragmentation PerformanceWarnings; none were suppressed or changed.

## Deliberately invalid imported polynomial

The isolated invalid worktree changed only the Task 2 `charge_front_back` mode to scalar `file` and `working_sample.file_qdif_convention` to `back_minus_front`. Its test-only QA fixture is `/home/mingo/c013-task2-20261207T120344Z/invalid/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/ANCILLARY/QUALITY_ASSURANCE/STEP_1_CALIBRATIONS/TASK_2/STATIONS/MINGO01/OUTPUTS/FILES/calibrations_task_2.csv`. It contains one row selected from the real C-012 generation `5c13dcdcda1d41dc98b77d9fd770faa1`, all 16 measured five-power Q_FB coefficient sets except the deliberately omitted `P3_s2_Q_FB_coeffs__1` column (79 indexed fields total). The fixture SHA-256 is `fff83e638f5bb1d3b5ae684aa56d11989989a1b6396b9b574222e2c1706901e8`. This fixture is scratch-only and is not a successful calibration import.

The corrected Task 2 invocation failed at `read_charge_polynomial` exactly as intended:

```text
ValueError: P3_s2_Q_FB_coeffs: noncontiguous polynomial coefficient indices
```

Exit status was 1. The input remained present. No calibrated Parquet, calibration metadata or execution metadata was published. A status CSV recorded `completion_fraction=0.5`; this is incomplete, not a successful status.

## Assessment and limits

C-013 executed both authorized cases. The ordinary acquisition showed no decoded event-table discrepancy. It restored 16 real FWHM support counts and removed 16 spurious specific-metadata rates; common fitted T-slewing metadata differed only at approximately machine precision and within the specified tolerance. The invalid import failed closed on the exact missing-index defect. This validates one normal coincidence acquisition and one malformed indexed-vector encoding only. A successful real QA-file import, other stations/acquisitions, and downstream stages remain unvalidated. No source or test files were changed by Codex; only validation documentation and the continuation handover are being committed. Next responsible agent: ChatGPT.
