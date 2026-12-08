# E-009-R — Essential Task 4 validation

**Status: EXECUTED. Next reviewer: ChatGPT.** This documentation-only handover applies to branch `rewrite/step1-essential`, starting at `7e8da9795f61704fffe37d7084ceed9ce3bbc5e4`; validated code checkpoint `826810d449fd42e7e1668b6a7bb1399df8314cc2`. The final handover revision is the documentation commit that adds this report, its machine evidence and the continuation update.

## Execution and tests

Compilation passed (exit 0). The exact 17-suite E-009-R pytest invocation passed **162 tests, 0 failed, 0 errors** in 7.26 s. Two synthetic `OptimizeWarning` covariance warnings arose in the Task 2 numeric-chain test. The archived Task 4 script blob remained `bcbe10d9ff667be16edd683eee6110692137bd`. See raw output at `/home/mingo/e009-r-task4-essential-20261208/logs/py_compile.log` and `/home/mingo/e009-r-task4-essential-20261208/logs/pytest_17_suites.log`.

All six E-005/E-006-G/E-008 input artifacts matched their expected SHA-256 values before replay. The one authorized Task 4 replay exited 0 and saved **12,137 rows × 276 columns** at `/home/mingo/e009-task4-essential-20261208/output/fitted_mi0126317171353.parquet`; its SHA-256 is `0cb450f5971aa9ce3c7712b6bfae6dcfe29542710b1708589d41693336043457`. Completion manifest `/home/mingo/e009-task4-essential-20261208/output/complete.json` has SHA-256 `fe8237a3ebaf72b7970d47a5a597dec05405eedfebdc3a3cb2347b95c42b164a`, Task 4 generation `88778b3c954d47a7a9ed64f1857bc20c`, and upstream Task 3 generation `d3ef055297df48d6998797a387116b3a`. Exact replay command and output are preserved in `/home/mingo/e009-r-task4-essential-20261208/logs/task4_replay.log`.

An independent verifier first failed because of a syntax error in the temporary verifier itself (exit 1); after correcting that scratch-only script, validation passed (exit 0). No reconstruction rerun was needed. The corrected verifier reports:

- First 188 columns exactly equal Task 3 input, prior provenance stages exact, unique columns and event IDs, acquisition/geometry/exposure unchanged, and manifest generation links valid.
- Geometry is `digital-twin-1mm-v1`, with 1 mm gaps, conductor widths `[63,63,63,98]` mm on P1/P3 and reversed on P2/P4; free speed, `fit_method=both`, slowness units `ns/mm`.
- Event PRE and POS each contain 12,055 events; conditions pass on 12,137 rows because inactive events receive neutral condition state. Multiplicity counts are 0:82, 1:3,495, 2:5,688, 3:2,389, 4:483. All 3,495 one-plane events remain POS without track success.
- Event charge is NaN for 82 empty-PRE rows and positive for 12,055 rows; configured bounds are [0,1200].
- Eligible, attempted, successful and accepted track counts are each 8,560. Detached finite solutions, TimTrack finite/converged solutions and positive TimTrack iteration count are also each 8,560. Accepted fitted slowness spans −0.079440 to +0.074245 ns/mm (median +0.003400).
- Independent checks found zero violations in PRE projection, mask dtype/binary values, POS condition equation, reactivation, charge, lifecycle, eligibility, acceptance and finite-core requirements. Finite standard residual counts per plane (each of `res_ystr`, `res_tsum`, `res_tdif`) are P1 5,064; P2 6,518; P3 6,012; P4 2,881. LOO counts per residual type are P1 2,322; P2 2,595; P3 2,661; P4 1,521.

Full machine results: [E-009-R evidence](E009_R_TASK4_VALIDATION_EVIDENCE.json). Verifier files: `/home/mingo/e009-r-task4-essential-20261208/verify_task4.py`, `/home/mingo/e009-r-task4-essential-20261208/logs/task4_independent_validation.log`, and `/home/mingo/e009-r-task4-essential-20261208/logs/task4_independent_validation_retry.log`.

## FITTED_LAKE consumer audit

The read-only Task 5 source audit found a direct interface incompatibility. Task 5 reads `working_df["tt_task4_fit"]` and raises `ValueError("Task 5 requires the measured Task 4 topology")` when it is absent (near lines 1757 and 1851–1853). The essential Task 4 product has no `tt_task4_fit` column. Although it carries `pos_plane_activity`, Task 5 does not derive the required topology from it on this path. No compatibility alias was added and Task 5 was not executed. The offload utility targets `PARQUET_LAKE`, not `FITTED_LAKE`; no offload or production lake write occurred. ChatGPT should decide the scientific/interface contract before any compatibility work.

## Matched slowness comparison

The comparator ran once after product validation. It reconstructs the earlier E-005 timing in memory using the same corrected downstream geometry and compares against E-006-G timing on identical Task 3 plane-mask support and common successful fit support. This is a timing/calibration counterfactual with geometry held fixed at the downstream reconstruction step, not a pure geometry comparison. Plane masks matched for **12,137/12,137** events; track acceptance was **8,560 vs 8,560**, with zero lost or added events. Comparison output is `/home/mingo/e009-task4-essential-20261208/slowness_comparison.json`; raw command status is in `/home/mingo/e009-r-task4-essential-20261208/logs/slowness_comparison.log`.

Combined fitted slowness is in ns/m, `n=8,560`:

| Support | Mean old → new | Std old → new | RMS old → new | Central-68 halfwidth old → new |
|---|---:|---:|---:|---:|
| All common accepted | 3.718367 → 3.517617 | 3.548672 → 3.543459 (−0.147%) | 5.139974 → 4.992968 (−2.86%) | 2.511877 → 2.501837 (−0.400%) |
| Positive in both, n=7,701 | 4.379165 → 4.181244 | 2.857262 → 2.843859 (−0.469%) | 5.228866 → 5.056712 | 2.216717 → 2.187293 (−1.327%) |

The paired mean shift is −0.200751 ns/m over all events. Relative to `1/c = 3.33564095 ns/m` (a reference, not event-specific truth), fractional-error mean changes +0.114738 → +0.054555 and RMS 1.070035 → 1.063702.

| Zenith bin | n | Paired mean shift (ns/m) | Std old → new (ns/m) | Central-68 halfwidth old → new (ns/m) |
|---|---:|---:|---:|---:|
| 0–10° | 703 | −0.193503 | 3.264082 → 3.263638 | 2.268123 → 2.251594 |
| 10–20° | 1,757 | −0.200427 | 3.813007 → 3.807151 | 2.205756 → 2.181473 |
| 20–30° | 2,023 | −0.211529 | 3.854799 → 3.849430 | 2.651851 → 2.640323 |
| 30–45° | 2,509 | −0.204686 | 3.398435 → 3.394384 | 2.624882 → 2.616471 |
| 45–60° | 1,315 | −0.194255 | 3.117647 → 3.113281 | 2.582720 → 2.571043 |
| 60–90° | 253 | −0.131683 | 2.890310 → 2.888124 | 2.333985 → 2.344447 |

Widths narrow slightly in five bins; the 60–90° central-68 width widens by 0.010462 ns/m (0.448%), while its standard deviation changes by only −0.076%. The overall RMS improvement is substantially larger than the standard-deviation reduction and includes the mean/bias shift. The positive-both subset also shows a small spread reduction. These are reconstructed-slowness distribution changes on one real acquisition, **not evidence of an intrinsic detector timing-resolution improvement**; there is no event-specific truth here. The `1/c` comparison also is not event-specific truth.

All eight baseline/candidate/listed/fitted parquet and manifest hashes were unchanged after comparison; log: `/home/mingo/e009-r-task4-essential-20261208/logs/post_comparison_hash_recheck.log` (8 checked, 0 failed).

## Scope and handover

No Task 3 replay, simulation, Task 5 execution, production data/lake write, `main` operation, or PR #5 modification occurred. No scientific source, tests, or configuration were changed in this packet. One acquisition and one corrected downstream geometry were evaluated. Full commands, artifact hashes, compact independent checks and full comparison distributions are in the linked machine evidence. **E-009-R is EXECUTED; responsibility returns to ChatGPT for scientific review**, including the Task 5 topology interface and whether the modest fitted-slowness width changes merit follow-up.
