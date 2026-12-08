# E-009 Task 4 gate and S-001 empirical slewing metadata

Date: 2026-12-08. Branch: `rewrite/step1-essential`. Starting revision: `b9809ed0db15c00e88204daba7e7b905c3b3175d`. Applicable code checkpoint: `a3c1fd78e097e86a93dc389d4ffc828016a5594b`.

## S-001 — empirical slewing metadata (executed with a cohort limitation)

The calibration and execution metadata were read from the current MINGO01 product metadata tree. The two expected MINGO01 files were absent from the pre-offload archive directory. Current input paths and SHA-256 digests, the HV log identity, detailed aggregates, and per-strip counts/medians are in [machine evidence](E009_S001_VALIDATION_EVIDENCE.json). Analytical scratch outputs are under `/home/mingo/e009-s001-20261208/`; no event rows or production data were copied to Git.

Selection retained latest processing by input file, joined execution metadata on `(filename_base, execution_timestamp)`, collapsed repeated input-file records sharing one execution, and required `make` modes, degree 1, finite coefficients and basis/domain values, and `signed_log1p(Q_sum)`. There were 1,410 calibration rows and files, 1,034 distinct fit executions after deduplication (376 repeated-input rows removed), covering acquisitions from 2026-10-15 through 2026-12-05. All 16,544 valid channel-fit records had negative slopes; none were zero or positive. Execution provenance is present for 326 fits and missing for 708.

The HV log supplied a <=10-minute acquisition-time match for 454 fits: 109 tracked and 345 untracked. An initial scratch analysis used the lower/upper domain quantiles in reverse order; its resulting 20% boundary coverage exposed the error. That output was discarded. The final analysis uses the 80th percentile of lower endpoints and 20th percentile of upper endpoints, then checks coverage at the transformed physical charge bounds. A first scratch aggregation also stopped on a string field supplied to a numeric median; it was corrected before the final aggregate was generated. These scratch failures did not change repository source or validation inputs.

The required primary cohort is empty: **zero tracked fits** have all four planes within 15 V of 5.65 kV. A further 580 fits have no <=10-minute HV match (217 tracked, 363 untracked). The largest single tracked code/config matched-HV cohort has 29 fits, but its acquisitions span 2026-10-18 and the CAEN readings sweep roughly 5.398–5.800 kV. It is an HV-scan cohort and is not a normal-operation proxy.

Thus no defensible representative normal-HV estimate is available from the tracked data. For ChatGPT review only, the complete valid metadata population gives this explicitly exploratory, mixed-provenance/mixed-HV secondary estimate:

```yaml
# Exploratory metadata aggregate only; not a nominal-HV calibration recommendation.
# Mixed tracked/untracked provenance and unknown or varying HV; review before use.
slewing:
  model: strip_common_log1p_tot_v1
  slope_ns: -0.4503731069
  pivot_tot_ns: 11.77531798
  min_tot_ns: 0.0
  max_tot_ns: 54.51674041
```

This estimate uses the median fitted slope within each physical strip and then the median across 16 strips. Its fitted-slope interquartile range across the 16 strip medians is approximately -0.56 to -0.40 ns/log-unit; the exact per-strip values and counts are in the JSON evidence. The pivot comes from the median saved log-basis mean, transformed with `expm1`. Bounds use the 80th percentile of fitted lower log-domain endpoints and 20th percentile of upper endpoints, transformed back to charge; measured curve coverage is 98.55% at 0 ns and 80.00% at 54.52 ns. No extrapolation beyond those aggregate support limits is proposed.

| Mean endpoint ToT (ns) | Equal-strip median `S(Q)-S(Qref)` (ns) | Pooled median (ns) | Pooled 16th–84th percentile (ns) |
|---:|---:|---:|---:|
| 2 | 0.653 | 0.680 | 0.544 to 0.911 |
| 5 | 0.340 | 0.355 | 0.284 to 0.475 |
| 10 | 0.067 | 0.070 | 0.056 to 0.094 |
| 20 | -0.224 | -0.233 | -0.312 to -0.187 |
| 50 | -0.623 | -0.649 | -0.868 to -0.520 |

A separate E-006-G manifest cross-check (one acquisition, not the population estimate) has a successful 16-parameter slew fit on 22,790 samples. Its 16-strip median slope is -0.401844 ns/log-unit, pivot 12.4780 ns and aggregate support 0–53.8704 ns; response quantiles are included in the JSON evidence. This single acquisition is consistent in sign and scale with the broad metadata aggregate but cannot establish a representative cohort. Task 2 computes strip Q-sum as the arithmetic mean of the front/back endpoint Q values after endpoint pedestal correction. The matching tracked secondary snapshot has `calibrate_charge_ns_to_fc: true`; source inspection shows this writes separate `_fC` sidecar columns on `charge_test` and does not replace endpoint Q used by Q-sum or the slew fit. The slew coordinate therefore remains mean endpoint ToT in ns. The primary normal-HV cohort is empty, and exact config snapshots are not recoverable for untracked fits. The recorded slope is the empirical Task 2 fit output, not an isolated electronics-only measurement. Task 2 subtracts its fitted `S(Q)`; a simulator that applies this same signed response should add it. `none` remains the control. This report does not edit simulation configuration.

## E-009 — essential Task 4 validation (blocked at the prescribed test gate)

The active branch was synchronized by `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential`; the branch was already up to date at `b9809ed0db15c00e88204daba7e7b905c3b3175d`. The prescribed Task 4 compilation exited 0. `git hash-object` confirmed archived `script_4_list_to_fit_legacy.py` is exactly `bcbe10d9ff667be16edd683eee6110692137bd`.

The one-thread validation command covered the 13 E-008-R suites, `test_essential_task4.py`, Task 4 fit-batch and TimTrack suites, and Task 4 fit-closure suite. Pytest exited 1: **143 passed, 1 failed, 16 errors in 6.86 s**, with two synthetic SciPy covariance warnings. All errors and the failure arise in `TASK_4/tests/test_task4_fit_closure.py`:

- Sixteen fixture setups raise `StopIteration` because the AST loader expects `normalize_task4_event_component_blocks` to remain defined in the canonical Task 4 script after extraction.
- `test_input_completion_follows_fitted_output_publication` expects two inline `atomic_write_parquet` calls in that script and finds zero.

The other listed suites passed. No source or tests were changed. Per the packet stop condition, Task 4 replay, product validation, FITTED_LAKE consumer audit, and matched slowness comparison were **not run**. Their input hashes were not rechecked, and no fitted output or comparison artifact was produced. The pytest output was captured in the execution session but not redirected to a raw disk log; the traceback signatures and summary above are transcribed in the evidence JSON. GitHub lists no pull request for `rewrite/step1-essential` and no recent workflow runs on the branch. PR #5 is OPEN on the separate `fix/task2-calibration-contract` branch.

A read-only Python reference scan found canonical Task 4 consumers in the lake offload utility, pipeline-state audit, and slowness comparison; the Task 4 tests also use AST inspection. Consumer schema compatibility remains unassessed because the replay gate did not pass.

## Handover

- S-001: **EXECUTED_WITH_LIMITATION** — observed aggregates are complete, but there is no tracked, nominal-HV primary cohort. The mixed population estimate is explicitly exploratory.
- E-009: **BLOCKED** — Task 4 test expectations stop the packet before real-acquisition replay.
- No Task 2/3/4 replay, simulation, source/test/config edit, production write, or `main` operation occurred.
- Next actor: **ChatGPT**, to review the metadata cohort/units limitation and decide how to update the Task 4 AST/layout assertions. After that review, issue a replacement local packet for validation and replay.

Commands, statuses, paths, input hashes, test suite names, aggregate cohort summaries, and detailed channel estimates are recorded in [machine evidence](E009_S001_VALIDATION_EVIDENCE.json). No raw detector-event rows are included.
