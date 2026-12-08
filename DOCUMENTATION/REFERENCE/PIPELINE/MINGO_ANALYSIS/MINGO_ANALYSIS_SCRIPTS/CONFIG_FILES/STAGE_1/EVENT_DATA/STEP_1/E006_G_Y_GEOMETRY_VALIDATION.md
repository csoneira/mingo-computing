# E-006-G — corrected Y-geometry Task 2 validation

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.**

## Scope and execution

Validated the corrected four-strip Y centers on one saved MINGO01 coincidence acquisition, `mi0126317171353`. The audit worktree `/home/mingo/mingo-step1-essential` was clean on `rewrite/step1-essential` at `2243104dbedeb3a88e5654cb163787f9d362a748`; fetch and fast-forward-only synchronization completed with no changes because local HEAD already equaled `origin/rewrite/step1-essential`. The implemented geometry code checkpoint is `0fc58fd8dc3a05afb1ba36f126a94d4f765fec9f` (documentation descendants only). No existing completed or running equivalent geometry replay/worktree/artifacts were present, so one fresh candidate replay was appropriate. The E-005 baseline was reused read-only; it was not rerun.

The exact E-005 focused suites plus `test_essential_geometry.py` passed: **114 passed**, exit 0, 6.22 s. Two synthetic SciPy covariance `OptimizeWarning`s occurred in the known numerical-chain test. `py_compile` passed (exit 0) for the canonical Task 2 entry point, `essential_geometry.py`, `essential_task2_config.py`, `test_essential_geometry.py`, and `E006_y_geometry_compare.py`.

The candidate replay used the saved cleaned input, run dictionary, source configuration, isolated `DATAFLOW_PATHS_CONFIG.yaml`, station 1 and one BLAS/MKL/OMP thread. It exited **0**, reporting 12,137 events saved. Output directory: `/home/mingo/e006-g-y-geometry-20261208/output`; stdout log: `/home/mingo/e006-g-y-geometry-20261208/task2.log`. The exact replay command and artifact hashes are in [strict machine evidence](E006_G_Y_GEOMETRY_VALIDATION_EVIDENCE.json).

The one-time matched timing comparator exited **0** and wrote `/home/mingo/e006-g-y-geometry-20261208/matched_timing.json`. The subsequent external summary script initially exited 1 because the repository package root was absent from `sys.path`; it was rerun unchanged with `PYTHONPATH=/home/mingo/mingo-step1-essential` and exited 0. No repository code was changed. Scratch summary: `/home/mingo/e006-g-y-geometry-20261208/e006_summary.json`.

## Provenance and calibration-stage integrity

- Input parquet `/home/mingo/e003-forward-activity-20261207/task1_output/cleaned_mi0126317171353.parquet` SHA-256: `0359875fd3a8e1de9ab3840d64946116e510bb79c52cf3b1fde4193b46b64d59`; the matching input manifest and C-026 run dictionary were verified. The run dictionary SHA-256 is `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`.
- E-005 baseline parquet `/home/mingo/e005-task2-visible-calibration-20261207/output/calibrated_mi0126317171353.parquet` SHA-256: `fee2567f6c9f92cda3ff409abf8e3bec57e21af3486f8b998d95ea28170cff84`; its `complete.json` SHA-256 is `9ba85f634cb04cb7404c9a87169367887b719fd2006463fa0c86e7e66b5af6fb`. Both were unchanged by validation.
- Candidate parquet SHA-256: `33c87e84a3f1d3109b6b460013ad0e87c65cc50787d8dc5283f8b5489a080fd8`; candidate manifest SHA-256: `f4cd481136ad01d5825e204bf7086482bfbd0ad6f137217ec526e112ebb3382c`.
- Both tables are **12,137×160**. All **91 inherited columns** are exactly equal. The calibrated `Qsum`, `Qdif`, and `Tdif` arrays are exactly equal over all 16 strips, including missing values. Pedestal values/fits, Tdif offsets/fits, QFB coefficients/fits and Q-Tdif coefficients/fits are exact between runs. This verifies preservation of every recorded calibration stage before Tsum.
- The effective Task 2 configuration differs only at `geometry_constants.y_mm`. Run dictionary identity, source configuration hashes, calibration modes, relation limits, charge bounds, topology, z positions `[0, 90, 190, 420] mm`, propagation scale `199.86163876659748`, and `c=299.792458 mm/ns` are unchanged. Baseline Y centers were the erroneous three-wide values; candidate centers are the corrected four-strip values in the manifest. The candidate generation ID is fresh and correctly bound in its output provenance.

## Activity acceptance

The candidate obeys `POS = PRE AND conditions`, has no reactivated strips, no accepted nonfinite calibrated magnitudes, no accepted nonpositive Qsum, and zero relation violations in the independently recomputed same-strip, same-plane and any-plane checks. PRE remains **40,451 strip bits** and POS remains **25,057 strip bits** in both products. There were **0 lost bits, 0 added bits, and 0 changed events**; all 25,057 POS bits are common. The geometry correction and its refitted timing models did not change strip acceptance in this acquisition.

## Calibration refit changes

**Tsum:** all 73 fitted graph edges remain present, with identical per-edge `fit_n`; both fits retain one connected component and gauge `P1s1=0`. Edge residual centroids do change: mean absolute shift `63.506 ps`, maximum absolute shift `291.317 ps`. Per-edge weight-scale change has mean absolute `0.03790 ps` and maximum absolute `0.36481 ps`. The 4×4 Tsum offset matrix changes by RMS `30.161 ps`, maximum absolute `59.817 ps` (full matrix deltas are in machine evidence). Thus geometry changes fitted Tsum offsets materially while preserving support/connectivity.

**Slewing:** all 16 models still fit successfully with `fit_n=22,790`, rank 16 and 16 unknowns. All 16 coefficients change (maximum absolute coefficient delta `0.006269` in the stored model coordinate); basis means and all 32 domain endpoints are unchanged. PRE application eligibility is unchanged; per-strip clipping counts are retained in machine evidence. These are geometry-conditioned refits, not a change to the slewing estimator.

## Matched timing results

The comparator evaluates matched PRE and common POS support, with 96 interplane strip-pair identities in each. Same-numbered strip pairs have exactly zero geometry-only bias for all 24 pair identities. Across all pair instances, the geometry-only `new TOF − old TOF` bias has RMS `109.697 ps` (PRE, n=47,898; mean `−57.280 ps`) and RMS `104.206 ps` (POS, n=17,011; mean `−55.426 ps`); maximum absolute bias is about `318.3 ps` in each. This demonstrates that the old geometry materially displaced the modeled pair TOF.

For the primary comparison, the corrected geometry is held fixed and old versus new Tsum-corrected observations are compared (`old_new` versus `new_new`). Pooled PRE RMS changes from `745.109` to `745.471 ps` (slightly worse); central-68 half-width changes from `603.192` to `602.781 ps` (slightly better); absolute 95th percentile changes from `1487.409` to `1488.025 ps` (slightly worse). Pooled common POS RMS changes from `526.628` to `524.939 ps`, central-68 half-width from `466.379` to `466.275 ps`, and absolute 95th percentile from `1022.683` to `1015.973 ps` (small improvements on these pooled measures).

Individual pair results are mixed. On PRE support, absolute centroid magnitude improves/worsens for **46/50 of 96** pairs; standard deviation improves/worsens for **46/50**, and central-68 width for **55/41**. On common POS, absolute centroid improves/worsens for **50/46**; standard deviation for **57/39**; central-68 width for **48/48**. Per-pair centroids and widths, including extremes, are preserved in the evidence JSON. No pooled statistic hides the unfavorable pairs.

Triangle timing-graph closure improves descriptively: PRE closure RMS is `271.646 -> 166.123 ps` (n=24,686); common POS closure RMS is `174.073 -> 66.963 ps` (n=4,837). Closure mean magnitudes also decrease. This supports better internal geometric consistency on these matched observations.

## Interpretation and limits

The observed geometry-only TOF bias and closure change support correcting the physical Y-center model. They do **not** establish improved intrinsic detector timing resolution or CRT. The pooled residual-width changes are small and mixed by pair, and this one acquisition trained both Tsum and slewing; therefore these matched, post-calibration observations are not independent generalization evidence. The comparator does not expose private Tsum/slewing fit residual arrays, so their distributions cannot be inferred from `fit_n` or post-calibration output. A disjoint fit/evaluation partition or independent acquisition is required before claiming experimental timing-resolution improvement. No Tasks 3–4, operational PR #5, production data/configuration, or `main` were changed.

Full command records, hashes, per-pair statistics and limitations are in [E-006-G strict JSON evidence](E006_G_Y_GEOMETRY_VALIDATION_EVIDENCE.json). Historical evidence and replay artifacts remain outside Git under `/home/mingo/e006-g-y-geometry-20261208`.
