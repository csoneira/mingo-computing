# Reconstruction replay follow-up, 6 December 2026

PR #5 started at `2edafd0ec858c185c63dbcd0c80d661351e13f7c`. The preceding replay report covers 36 pairs from complete Tasks 0–5 runs and two further pairs from a separate Task 4 compact-output experiment. The compact fit and Task 5 outputs were checked again and match exactly. All new replays used copied raw files and isolated worktrees.

## Empty trigger populations

A copy of Station 1 acquisition `mi0126317171353` containing only its 54,347 self-trigger records reproduced the previous Task 1 failure to publish its empty coincidence branch. Tasks 0–5 now carry a zero-row artifact for a valid empty trigger branch. A second copy containing only the 12,137 coincidence records exercises the empty self-trigger branch. Both bypass estimators on the empty branch. The Task 0 envelope holds the recorded coverage and source population. Upstream generation and envelope validation run before publication.

Stage 2 read the zero-row coincidence artifact and produced two exposed minute bins with 59 and 2 recorded seconds, zero accepted events and zero rates. The synthetic lifecycle tests also join its coverage with an overlapping nonempty population to verify that shared exposure is counted once. Rates still use recorded timestamp coverage. Physical DAQ live time remains unmeasured.

Empty publications retain a typed reconstruction interface and stage provenance. Diagnostics that require observations, including calibration fit products and detailed fit diagnostics, are absent. An entirely empty raw file supplies no acquisition timestamps. A malformed raw file or downstream artifact with missing or inconsistent coverage cannot produce a valid empty result. Nonempty event populations use the existing reconstruction path. An isolated fixture from the same raw acquisition set all measurement values to zero on 100 recorded rows. Task 1 preserved all 100 rows and published zero accepted channel bits for each. Task 2 then stopped after its exact-topology calibration selection found no observations. The zero-recorded-row path is complete. A recorded acquisition with no usable calibration observations still needs an explicit publication policy that preserves row identity without fabricating calibration.

## Task 2 and Task 4 extractions

`task2_pedestal_application.py` owns endpoint eligibility, pedestal subtraction, pedestal fit/fallback selection and strip component construction. The production script supplies the effective configuration and passes the resulting observables to its existing calibration and filtering sequence. Tests import the extracted production functions directly. The extraction preserves the back-minus-front convention, calibration populations and fitted median fallback policy.

| Entry script | Baseline lines | Current lines |
|---|---:|---:|
| Task 2 | 16,743 | 16,643 |
| Task 3 | 8,107 | 8,124 |
| Task 4 | 7,958 | 7,702 |

Task 4 delegates projected slope selection, binned density estimation and ellipse diagnostics to `task4_projection_diagnostics.py`. The module takes the topology column and plotting configuration explicitly. The fit, output and metadata publication stay in the entry script. A deterministic test checks the recovered axis ratio and verifies that the diagnostic leaves its input frame unchanged. The Task 3 change is the empty-artifact handoff. Its planned position/filtering extraction, Task 4 fit orchestration, and Task 2 slewing and calibration metadata extraction remain open.

## Scientific replay

The Station 1 serial replay compared all 12 artifacts produced for `mi0126317171353` between `2edafd0` and `c1afa39`. The 12,137 coincidence rows and 54,347 self-trigger rows matched exactly at every stage, including event identity and order, schema, dtypes, numerical values, acceptance masks, topologies and fit columns. Coverage and stable scientific metadata keys matched. Run-specific provenance values were excluded from equality. All 1,105 selected calibration metadata fields agreed within absolute and relative tolerances of `1e-12`. The largest observed absolute difference was `2.11e-15`.

Station 2 acquisition `mi0226299061753` added a second detector configuration. Its 14,400 coincidence rows and 18,167 self-trigger rows matched exactly across all 12 before/after Parquet pairs at `2edafd0` and `70325cb`. The largest absolute calibration metadata difference was `2.22e-15` across 1,105 selected fields.

The second Station 1 acquisition, `mi0126317172949`, matched all 12 artifacts against the saved `e099eeb` reference. The intervening changes through `2edafd0` affect the report and trailing file whitespace only. The replay preserved 38,299 coincidence and 19,343 self-trigger rows. The maximum calibration metadata difference was `7.77e-16`. Across both stations, this follow-up compared 36 exact Parquet pairs covering 156,693 recorded events.

After the Task 4 diagnostic extraction, both populations of `mi0126317171353` were replayed through Tasks 4 and 5 from the saved Task 3 inputs. All four resulting Parquet pairs matched exactly. The 119 ellipse and projection-scaling metadata fields agreed within `1e-12` on both populations.

## Serial performance

The Station 1 pair was run back to back with the same Python environment and one OpenBLAS/OMP thread. GNU time measured each invocation. The table sums wall and CPU time across the 11 invocations and reports the maximum of their individual peak RSS values. Warning counts are occurrences printed in the logs.

| Checkout | Wall (s) | User + system CPU (s) | Peak RSS (KiB) | Warnings logged |
|---|---:|---:|---:|---:|
| `2edafd0` | 46.05 | 45.76 | 2,845,524 | 35 |
| `c1afa39` | 50.05 | 49.12 | 2,845,572 | 35 |

A single pair gives an observed runtime difference and no demonstrated speedup or stable regression estimate. The updated replay logged 31 pandas fragmentation warnings. Task 2 emitted 26 while inserting accepted strip copies one by one. Task 3 and its charge-order comparison helper emitted five while adding diagnostic columns and the timing-weighting flag. Batched construction remains a separate change to validate against the saved schemas and numerical outputs.

## Joined analysis

Two-file replays in the preceding cycle stopped at the single-acquisition guard. The updated activity contract documents the proposed partition boundary, calibration provenance, interval handling and output invariants. The guard remains in effect while the partitioned publication path is unimplemented.

## Automated verification

The full local suite collected 647 tests. It passed 634, skipped 13 because inference data were unavailable, and reported 399 warnings. The recovery manifest dry run reported 330 structural directories and 50 scheduled jobs. The warning summary is dominated by the installed pandas/NumPy timedelta deprecation in the Stage 2 coverage tests. The new tests exercise the same time bins and overlap handling.
