# E-007-H — conditional held-out timing validation

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.**

## Execution and provenance

Started from synchronized branch revision `ba8812042b08d2dd6da10601348e8c9977c4e77b`, on `rewrite/step1-essential`; local and remote were equal and the worktree was clean. The applicable scientific/driver checkpoint is `e2a0550b57e55ec6f697abe90e440b6804e40eed`; the commits after it were documentation and packet authorization. The pre-existing stash was preserved.

The E-005 baseline and E-006-G candidate files and manifests matched all four packet SHA-256 values before execution. The E-007 driver and E-006 comparator compiled successfully (exit 0). The designated scratch directory `/home/mingo/e007-h-timing-holdout-20261208` did not exist and was created for this run.

The driver was run **once**, read-only, with seed `20261208`, one thread, and the prescribed output. It exited **0**. Its exact full-sample model reproduction passed for both geometries: all recorded Tsum/slewing fit metadata matched the saved manifests within the driver’s declared tolerances, and both reconstructed calibrated Tsum arrays had maximum absolute difference **0.0 ns**. Each full-sample stage had 22,790 pair rows. The complete result, including exact held-out row indices and every per-pair statistic, is retained in [strict machine evidence](E007_H_TIMING_HOLDOUT_VALIDATION_EVIDENCE.json); the raw scratch result is `/home/mingo/e007-h-timing-holdout-20261208/heldout.json`.

## Split and fit support

The event-level split is 9,710 training and 2,427 evaluation events. Reconstructed private pre-Tsum calibration support contains 20,269 strip bits: 16,155 training and 4,114 evaluation. The evaluation uses matched PRE support and a fixed positive-calibrated-charge subset; it does not use POS from full-sample training or any post-timing acceptance selection.

Both geometries produce the same 66 Tsum graph edges, identical per-edge `fit_n` (102–600; sum 16,410), one connected component and gauge `P1s1=0`. The geometry-conditioned Tsum edge offsets differ: mean absolute shift **58.315 ps**, maximum **291.625 ps**; edge weight-scale shift is mean absolute **0.0690 ps**, maximum **0.8214 ps**. The resulting 4×4 offset matrix has RMS change **29.706 ps** and maximum absolute change **59.762 ps**.

Both training slewing fits succeed with 18,006 rows, rank 16 and 16 unknowns. All 16 coefficients change between geometries (maximum absolute coefficient change **0.007267** in the stored model coordinates). The degree, signed-log charge coordinate, basis means and all domain endpoints are unchanged. Training support and model identities are fully recorded in the machine evidence.

## Held-out matched timing comparison

All comparisons use identical held-out events and strip-pair support, with corrected geometry held fixed when comparing old versus new timing fits (`old_new` versus `new_new`). There are 96 pair identities and no excluded nonfinite pairs. PRE contributes 9,414 pair instances (20–323 per pair); fixed positive-charge PRE contributes 8,195 (17–292 per pair).

Pooled residual summaries (ps):

| Evaluation support | Applied timing fit | RMS old → corrected | Central-68 half-width old → corrected | Absolute p95 old → corrected |
|---|---|---:|---:|---:|
| PRE | Tsum only | 946.975 → 947.091 | 799.545 → 798.486 | 1,899.250 → 1,895.114 |
| PRE | Tsum + slewing | 752.421 → 752.601 | 610.064 → 610.431 | 1,502.143 → 1,506.322 |
| Positive-charge PRE | Tsum only | 902.316 → 902.093 | 750.903 → 749.559 | 1,802.634 → 1,801.790 |
| Positive-charge PRE | Tsum + slewing | 705.313 → 705.241 | 566.758 → 564.960 | 1,401.154 → 1,398.100 |

For Tsum alone, each pair’s standard deviation and central-68 width are unchanged across the 96 pairs; the Tsum change shifts pair centroids. After slewing, width effects vary by pair. Across the 96 pair identities, counts below are **improved / unchanged / worsened**:

| Support and fit | Absolute centroid magnitude | RMS | Standard deviation | Central-68 width | Absolute p95 |
|---|---:|---:|---:|---:|---:|
| PRE, Tsum only | 45 / 0 / 51 | 45 / 0 / 51 | 0 / 96 / 0 | 0 / 96 / 0 | 35 / 1 / 60 |
| PRE, Tsum + slewing | 39 / 0 / 57 | 44 / 0 / 52 | 51 / 0 / 45 | 55 / 0 / 41 | 36 / 0 / 60 |
| Positive-charge PRE, Tsum only | 44 / 0 / 52 | 44 / 0 / 52 | 0 / 96 / 0 | 0 / 96 / 0 | 43 / 3 / 50 |
| Positive-charge PRE, Tsum + slewing | 44 / 0 / 52 | 48 / 0 / 48 | 57 / 0 / 39 | 51 / 0 / 45 | 49 / 0 / 47 |

Triangle-closure RMS decreases from **278.159 to 181.579 ps** on held-out PRE (n=4,794) and from **254.369 to 161.558 ps** on positive-charge PRE (n=3,885). Closure is a deterministic geometric path-consistency statistic; it is not an independent timing-resolution estimator.

## Interpretation and limitations

This is a **conditional holdout of timing stages 5–6 only**. Pedestal, Tdif, QFB and Q-Tdif were already calibrated using the full acquisition, including evaluation events. It therefore is not an independent-acquisition or fully held-out reconstruction result.

Results are mixed. Pooled PRE after Tsum+slewing has slightly worse RMS, central-68 width and absolute p95; positive-charge PRE has small pooled improvements on those measures. Pairwise outcomes also contain both improvements and deteriorations. The large closure reduction is consistent with correcting the geometry’s path model, but cannot be presented as a measured CRT or intrinsic RPC timing-resolution gain. There is no basis here to prefer a geometry by detector resolution alone; ChatGPT should review the conditional evidence and determine the next scientific action.

No Task 2 replay, Tasks 3–4, additional fit, retry, code/test edit, production data/configuration operation, or `main` change occurred. No CI run was part of this packet. Scratch result and log remain under `/home/mingo/e007-h-timing-holdout-20261208`.
