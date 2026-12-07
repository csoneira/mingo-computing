# E-004 essential Task 2 validation

**Status: EXECUTED. Next actor: ChatGPT.** Task 2 validation ran on experimental branch `rewrite/step1-essential`, code checkpoint `54049da81f7c03cf6827526b210438f3cf3794a6`. The worktree started at `d2b1de039b7d8290fc334a4bdedf1e1eeb00e60a` and fast-forwarded safely to that checkpoint. No source, test, or configuration files were changed locally.

## Commands and outcomes

Python compilation exited **0** for canonical and legacy Task 2 (legacy compile only), the five new essential Task 2 modules, their focused tests, and `test_reconstruction_audit.py`.

The ten prescribed focused suites exited **0**: **105 passed in 6.13 s**. Two SciPy `OptimizeWarning` messages report that covariance could not be estimated in the synthetic numerical-chain test. No test failed. The read-only test discovery/reference scan found pytest selectors use `test_*.py`; the archived entrypoint is not a test filename. The audit suite passed and its explicit legacy-source selection remains intact.

The canonical Task 2 replay exited **0**, printing `Essential Task 2: 12137 events saved`. It used the E-003 Task 1 output, default Task 2 config directory, and exact saved C-026 run dictionary with one BLAS/MKL/OMP thread. The actual command and all input, config, reference, output, manifest, and log hashes are in [machine evidence](E004_ESSENTIAL_TASK2_VALIDATION_EVIDENCE.json). The replay output is `/home/mingo/e004-task2-essential-20261207/output/calibrated_mi0126317171353.parquet`; log `/home/mingo/e004-task2-essential-20261207/task2.log`.

## Input, configuration, geometry, and provenance

- Input Task 1 parquet: `/home/mingo/e003-forward-activity-20261207/task1_output/cleaned_mi0126317171353.parquet`, SHA-256 `0359875fd3a8e1de9ab3840d64946116e510bb79c52cf3b1fde4193b46b64d59`. Its adjacent manifest SHA-256 is `2b22dd23ef9ce894fe0dfbb5119f75489e80cd9f4865c0742d1b779688828673`. The input hash was unchanged after execution.
- Run dictionary: `/home/mingo/c026-linear-replay-20261207/task2_coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv`, SHA-256 `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`.
- All four Task 2 configuration files were byte-identical to the operational audit checkout. Their hashes are recorded in machine evidence. The candidate artifact records effective-config hash `a86e94c836569d1e719bed77006311514ffe6837e561508b457eb6fd96ac274a`; C-026 legacy provenance records `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`. These serialized effective-config hashes differ even though the source config files match; the new and legacy entrypoints stamp different normalized config payloads, so the hash difference alone is not evidence that the underlying config values differ.
- Geometry resolved from configuration 17 by `exact_overlap_latest_start`: z positions `[0, 90, 190, 420]` mm. This matches the C-026 saved geometry. Candidate generation is `e34a8e90c4df420fa80176b905845eef`; reference generation is `c2e8f7797d6f4401b1dff48557f52b71`. Candidate provenance binds the run-dictionary hash and code checkpoint `54049da81f7c03cf6827526b210438f3cf3794a6`.

## Activity and output checks

The candidate is **12,137×160**; C-026 reference is 12,137×438 and the input is 12,137×91. Every input column, value, dtype, order, and event identity is exactly preserved in the candidate’s first 91 columns. Event IDs and order also match the C-026 reference.

An independent physical-bit implementation derives Task 2 PRE as front AND back from incoming Task 1 POS: **40,451 strip bits**, matching the output. It independently reproduces both Task 2 PRE forward OR projections (16→4 planes and 16→1 event). Task 2 POS equals PRE AND `passes_task_2`, no inactive bit is activated, and every untested condition bit is set. The C-026 legacy pre-strip OR mask has 49,279 bits, 8,828 more than the new complete-strip PRE; this is the expected endpoint-OR versus endpoint-AND support change.

**Accepted-mask discrepancy:** candidate and C-026 each accept 25,057 strip bits, but they are not bitwise equal. Sixteen bit decisions differ across four event IDs: 2,415; 58,235; 60,921; and 65,180. Eight C-026 accepted bits are lost and eight different bits are added. Exact per-event strip identities and masks are recorded in `accepted_pair_checks.json` and the evidence JSON. Independently checking every accepted self, same-plane, and cross-plane relation against the recorded effective limits finds zero violations in both candidate and reference masks. The differing selection among these events remains a scientific discrepancy; no repair or roundoff-only attribution was attempted.

All four candidate magnitudes on accepted strips are finite and Qsum is positive. Inactive PRE magnitudes are NaN. Three accepted Tdif values are exactly zero and remain valid; no accepted Qsum or Qdif is zero. Candidate and reference accepted pair-inequality checks both pass.

## Calibration and numerical comparisons

The candidate calibration manifest reports 26 successful and six fallback pedestal offsets. All 32 per-endpoint fit counts exactly match the C-026 three-strip minimum-count fields; pedestal constants differ in six entries by at most `1.42e-14`. All 16 Tdif fit counts exactly match C-026 sample counts; 12 offsets match exactly and the other four differ by at most `4.45e-16`. Twelve candidate Tdif fits use the documented median fallback and four use plateau midpoints.

All 16 QFB and 16 Q-Tdif fits succeeded; selected sample sizes are 330–1,020 per strip. The candidate Tsum graph is connected with 73 supported edges and 101–760 observations per edge. Direct same-grain legacy support counts for the QFB/Q-Tdif fits and Tsum edges are not available in the saved C-026 calibration row, so those support changes cannot be fully isolated.

The degree-1 strip-local slewing fit has rank 16 and uses **22,790** pair rows, 24 more than the saved C-023/C-026 reference count of 22,766. It has 16 models. An independent calculation from the recorded model and saved Task 1 measurements reproduces every one of the candidate’s 40,451 corrected working-strip Tsum values exactly (maximum difference 0.0); 260 working-strip charges fall outside their model domains and are clipped. The earlier reference recorded 272 clipped working hits. The 12-hit clipping difference and 24-row fit-support increase are observed; their individual causes are not separated here. The candidate has 2,986 negative, nonzero calibrated Qsum values on PRE, which are handled by the recorded signed-log1p model; none are silently converted to positive values.

On the **25,049 common accepted strips**:

| Component | Candidate dtype | Reference dtype | Different values | Maximum absolute difference |
|---|---:|---:|---:|---:|
| Qsum | float64 | float32 | 25,049 | `1.427e-6` |
| Qdif | float64 | float64 | 25,049 | `7.477e-3` |
| Tsum | float64 | float32 | 25,049 | `5.435e-3` |
| Tdif | float64 | float32 | 2,596 | `3.110e-8` |

Against the calibration row matching C-026 generation `c2e8f7797d6f4401b1dff48557f52b71`, all 80 QFB coefficients differ (maximum absolute delta `1.101e-3`); all 32 Q-Tdif coefficients differ (`4.074e-4` max); 15/16 Tsum offsets differ (`1.691e-3` max); and all 16 slewing coefficients differ (`1.756e-3` max). Slewing basis means differ by at most `2.117e-3`, and domains by `2.076e-6`. These are not treated as precision-only changes: complete-strip private fit support, valid-zero handling, float64 calibration arithmetic, and downstream fits are coupled. The current single replay does not isolate their individual causal contributions.

## Evidence, limitations, and handover

Machine evidence contains strict JSON results and SHA-256/size records for source, run config, all active Task 2 config files, output parquet and manifest, logs, C-026 parquet and calibration CSV, and independent comparison artifacts. The experimental branch had no GitHub Actions runs listed at validation time; PR #5 remains open on the separate operational branch, so its successful check is not a check of this rewrite checkpoint.

Initial read-only comparison-helper attempts had local harness errors (array shaping, query syntax, and key naming), then were corrected. A slow pandas-indexing comparison process was stopped with exit 143 and replaced by vectorized calculations; the corrected calculations completed and passed the independent checks. The reconstruction itself completed once with exit 0. No validation failure was bypassed and no code was repaired.

This is one MINGO01 coincidence acquisition. Self-trigger Task 2, other stations, alternate calibration modes, and downstream Tasks 3–4 are not validated. The changed accepted strips and calibration deltas require ChatGPT scientific review. No main merge, production operation, or PR #5 change was made.
