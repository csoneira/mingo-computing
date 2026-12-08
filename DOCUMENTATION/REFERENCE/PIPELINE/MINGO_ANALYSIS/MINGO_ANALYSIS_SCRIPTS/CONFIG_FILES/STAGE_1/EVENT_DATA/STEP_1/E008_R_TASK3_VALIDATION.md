# E-008-R — essential Task 3 replay and matched verification

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.**

## Synchronization and gates

Started from `dd4ff923d55147385a4d987709f30ff36862e6e1`; fetched and fast-forwarded cleanly to `02f148f5b5495919a60c818449058022a0af9562`. Applicable Task 3 code/test checkpoint: `a762d8b2e33ff5df61b3f25dd66f05677fcc8a8d` (packet authorization is a documentation-only descendant). The existing stash was preserved. The archived Task 3 file still hashes to the original Git blob `747e9033b647f2a63ded33bc1e22dbbe0089621b`.

The read-only entrypoint-reference scan found expected canonical consumers in the guide, offload script, runtime split test and boundary test; the three historical Task 3 AST helpers and old source-shape checks now explicitly target the byte-identical archived script. No source/test changes were made locally.

Compilation passed (exit 0) for the canonical and archived Task 3 scripts, Task 3 plane/config/boundary modules, their tests and `E008_task3_compare.py`. The prescribed 13 suites passed: **128 passed, 2 synthetic SciPy covariance `OptimizeWarning`s, 6.78 s, exit 0**. The two warnings remain in the established Task 2 numerical-chain test.

The saved E-005 baseline and E-006-G corrected Task 2 candidate parquet/manifests matched all packet hashes. A fresh scratch root was used; the replay output directory was not pre-created. Exactly one corrected Task 3 replay ran and exited **0**, saving 12,137 events. The independent E008 verifier ran once and exited **0**.

## Product, masks and independent numerical checks

The Task 3 output is **12,137×188**. All **160 inherited columns** are exact relative to the E-006-G Task 2 product. The independent scalar plane reference agrees with all six stored components (`Qsum`, `Qdif`, `Tsum`, `Tdif`, `X`, `Y`) with maximum absolute difference **0.0** for each. The corrected geometry in the Task 3 manifest matches Task 2: 63/98 mm conductors, explicit 1.0 mm gaps, `z=[0,90,190,420] mm`, matching propagation scale and run-configuration provenance.

Plane PRE is independently reproduced as the OR of accepted strip bits; POS exactly equals PRE AND the local conditions. Masks are four-bit `uint8`, no high bits/reactivation were found, accepted magnitudes are finite, inactive PRE magnitudes are NaN, and **15,753 accepted plane-pair checks found zero relation violations**. PRE/POS plane-bit counts are **23,975/23,970** (five plane bits rejected by local Task 3 conditions; this is not a Task 2 strip-acceptance change).

Plane multiplicity counts by number of active planes (0 through 4): PRE `[82, 3491, 5691, 2390, 483]`; POS `[82, 3495, 5688, 2389, 483]`. All 24 PRE-supported magnitudes are retained through Task 3 filtering, including rejected-plane values; the verifier confirms the first-PRE reference convention and no re-reference after plane rejection. Task 3 output generation/provenance binds to upstream E-006-G generation `d0df194dbd8748c2878a1cfcc9d875ec`. The independent scalar reference uses the same deterministic event-uniform key function for single-strip Y reconstruction; it independently checks plane arithmetic and stored values, but is not an independent RNG proof.

## Matched timing-only difference

The verifier compares E-005 historical timing calibration and E-006-G corrected timing calibration in memory using the same corrected downstream geometry and matched Task 3 PRE support. Non-Tsum plane magnitudes are identical. Per-plane `new Tsum − old Tsum` shifts (ps) are:

| Plane | Matched PRE count | Mean | RMS | Absolute p95 | Maximum absolute |
|---:|---:|---:|---:|---:|---:|
| 1 | 5,524 | 0.000 | 0.000 | 0.000 | 0.000 |
| 2 | 7,799 | −16.774 | 28.506 | 58.694 | 67.565 |
| 3 | 7,104 | −30.703 | 41.539 | 83.112 | 88.608 |
| 4 | 3,548 | −35.232 | 49.487 | 102.832 | 116.314 |

These are timing shifts, not resolution or CRT measurements. There was no Task 4 detector/track fit, slowness estimate or legacy Task 3 execution. The E-005 artifact remained a read-only in-memory counterfactual and was not admitted by the normal Task 3 input reader.

## Artifacts and limits

- Input Task 2 product: `/home/mingo/e006-g-y-geometry-20261208/output/calibrated_mi0126317171353.parquet`, SHA-256 `33c87e84a3f1d3109b6b460013ad0e87c65cc50787d8dc5283f8b5489a080fd8`.
- Task 3 output: `/home/mingo/e008-task3-essential-20261208/output/listed_mi0126317171353.parquet`, SHA-256 `0d00e0471030874a15c8087a7b017323df70cd87aa800a37b5c0a0110b192bb1`.
- Output manifest: `/home/mingo/e008-task3-essential-20261208/output/complete.json`, SHA-256 `9e7957a582ed2ef11bdde9361a4dde469240091dd6314a017694ea8a1f05774a`.
- Exact verifier result: `/home/mingo/e008-task3-essential-20261208/plane_comparison.json`, SHA-256 `3061810ea5b6947c66be7cc865a5f1e94acb881f833fd0237adce3191b53fdda`.
- Replay log: `/home/mingo/e008-task3-essential-20261208/task3.log`; verifier log: `/home/mingo/e008-task3-essential-20261208/verifier.log` (the verifier log is empty because successful output is the JSON artifact).

Exact commands, baseline and candidate hashes, source hashes, verifier result and scope limitations are preserved in [strict machine evidence](E008_R_TASK3_VALIDATION_EVIDENCE.json). No applicable GitHub Actions runs were listed for `rewrite/step1-essential`; PR #5 remains OPEN on the separate operational branch. This validation is one Station 1 coincidence acquisition and does not establish other stations, populations or Task 4 behavior. No Task 2 replay, Task 4, production operation, or `main` change occurred.
