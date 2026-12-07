# E-005 visible Task 2 calibration validation

**Status: EXECUTED. Next actor: ChatGPT.** E-005 validated code checkpoint `1344da52a0b913c1b84f947fb0aad460244abd3c` on experimental branch `rewrite/step1-essential`. The worktree fast-forwarded from `8d3e16d59840d91815f2680e58b035a5ffda4ec4`; no local source, test, or configuration changes were made.

## Compilation, tests, and replay

Compilation of the canonical Task 2 script and `test_essential_task2_flow.py` exited **0**. The ten focused suites prescribed by E-005 passed **105 tests in 6.43 s**, with two SciPy covariance `OptimizeWarning`s in the synthetic numerical-chain test. No test failed.

The first replay launch exited **1 before reconstruction** because the shell pre-created the output directory, while the script creates it with `exist_ok=False`. After confirming the directory was empty, `rmdir` exited 0 and the same replay command was run again. That replay exited **0** and reported `Essential Task 2: 12137 events saved`. The command, setup failure, recovery, tests, and artifact hashes are recorded in [machine evidence](E005_VISIBLE_TASK2_CALIBRATION_VALIDATION_EVIDENCE.json).

The replay used the original E-003 input and C-026 run dictionary:

- Input: `/home/mingo/e003-forward-activity-20261207/task1_output/cleaned_mi0126317171353.parquet`, SHA-256 `0359875fd3a8e1de9ab3840d64946116e510bb79c52cf3b1fde4193b46b64d59`. Its adjacent manifest is `complete.json`, SHA-256 `2b22dd23ef9ce894fe0dfbb5119f75489e80cd9f4865c0742d1b779688828673`. The input hash after replay is unchanged.
- Run dictionary: `/home/mingo/c026-linear-replay-20261207/task2_coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv`, SHA-256 `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`.
- E-005 output: `/home/mingo/e005-task2-visible-calibration-20261207/output/calibrated_mi0126317171353.parquet`; manifest `/home/mingo/e005-task2-visible-calibration-20261207/output/complete.json`; log `/home/mingo/e005-task2-visible-calibration-20261207/task2.log`.

## Exact comparison with E-004

The E-005 product is **12,137×160** and compares exactly with `/home/mingo/e004-task2-essential-20261207/output/calibrated_mi0126317171353.parquet` (SHA-256 `ae1ef50669e52e7fb11dbc620756cf75457343275a7eed15b5e661797d4fe6b6`). `pandas.testing.assert_frame_equal(check_exact=True)` passed for all ordered columns, dtypes, index, and values. The saved calibration object, geometry, effective configuration hash, source config hashes, row counts, and upstream generation are exact. The only `complete.json` difference is its fresh generation ID. In Task 2 reconstruction provenance, only code revision, generation ID, and script hash differ as expected; the effective configuration hash remains `a86e94c836569d1e719bed77006311514ffe6837e561508b457eb6fd96ac274a`.

This confirms the visible, task-local calibration-flow integration is behavior-preserving for this Station 1 coincidence replay. The distinct Parquet file hashes reflect run-specific provenance, not decoded reconstruction values.

## Bounded analysis of the four E-004 accepted-mask differences

The current and C-026 relation and gate limits were both resolved from their saved configuration directories; the effective limits match E-004's manifest exactly. The historical C-026 code checkpoint `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a` has the same `step1_shared.py` and `task2_strip_filtering.py` blobs as the inspected implementations, including the exact minimum vertex-cover tie-break objective. The analysis enumerated covers over the available fully reconstructible strip support and also checked the actual shared solver's selections.

For **each** affected event, candidate and reference have the same four failed pair edges, forming a 2×2 complete bipartite graph. There are two alternate minimum-cardinality covers. Both products choose one of those covers; each selected cover also covers the other product's graph. The old and new selected masks therefore satisfy the same relation constraints and are both optimal for their own recorded severity weights. The event-specific alternative selections are:

| Event ID | E-004/E-005 rejected cover | C-026 rejected cover |
|---:|---|---|
| 2,415 | P1s4, P2s3 | P4s1, P4s2 |
| 58,235 | P3s2, P4s2, plus forced P3s1, P3s3, P4s3 | P1s2, P2s2, plus the same three forced strips |
| 60,921 | P1s4, P4s4 | P2s4, P3s4 |
| 65,180 | P1s2, P2s1 | P3s2, P4s1 |

Across the alternative covers, the selected incident-severity sums tie exactly or differ by at most **4.44×10⁻¹⁶**. The tertiary severity objective and then lexicographic fallback select opposite covers in these near-tie cases. Thus the 16 differing accepted bits (eight lost/eight added) do not arise from changed failed-pair graphs or a nonoptimal cover on these events; they arise from floating-point-sensitive tie-breaking among alternate minimum covers. The calibration magnitudes remain numerically different from C-026 as recorded in E-004; this analysis explains the four mask changes without claiming the calibrations are identical.

The saved C-026 PRE mask contains extra endpoint-OR-only bits at these events: P2s4 (event 2,415), P4s1 (58,235), P3s3/P4s1/P4s3 (60,921), and P2s2 (65,180). All four calibrated fields for each such bit are stored as zero, so their pre-zero magnitudes and any graph involving those unavailable values cannot be reconstructed. The C-026 code at checkpoint `0cd3686` explicitly forms `candidate_strip_activity` from the reconstructible-strip and local-gate conditions, then passes that mask as `eligible_strips` to the relation filter (Task 2 script lines 11934–11948). The comparison therefore excludes these non-reconstructible bits, matching the legacy filter's actual relation-graph support; it does not infer their missing magnitudes.

Full event graphs, weights, forced conditions, alternate-cover ranks, cross-cover results, exact commands, code-blob identities, and hashes are preserved in the machine evidence JSON. The bounded analysis helper and its raw result are retained in `/home/mingo/e005-task2-visible-calibration-20261207/`.

## Handover and limits

No scientific code or configuration was changed locally. No Task 3 or Task 4 replay was run. This remains one MINGO01 coincidence sample; self-trigger and other stations remain unvalidated. The previously noted Task 2/Task 3 transverse geometry inconsistency remains unresolved and is not addressed by E-005. ChatGPT should review whether floating-point-sensitive tie-breaking merits a separately controlled policy or sensitivity packet, and resolve the authoritative Task 3 geometry before validating Task 3.
