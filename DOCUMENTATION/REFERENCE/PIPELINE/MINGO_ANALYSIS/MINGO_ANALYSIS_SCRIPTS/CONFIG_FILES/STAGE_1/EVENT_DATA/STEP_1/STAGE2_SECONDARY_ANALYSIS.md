# Stage 2 Step 0: scientific secondary analysis

## Ownership and boundary

Stage 1 is responsible for reconstruction. Each task reads its upstream event table and binary pattern, constructs its new observables and candidate pattern, applies its centralized acceptance conditions, constructs the filtered pattern, and writes the result. Stage 1 must retain the event identity/order/population, authoritative activity and gate masks, reconstructed observables, geometry, calibration actually used and its provenance, exposure information, and operational status. These are reconstruction data or indispensable metadata; they are not optional diagnostic summaries.

Stage 2 Step 0 is responsible for scientific quantities derivable from the completed event data in the Parquet lake. It must not alter reconstruction results. A change to a derived estimator must not require rerunning reconstruction. The single entry point is `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_2/EVENT_DATA/STEP_0_DERIVED/lake_to_derived.py`; keep its calculations in cohesive importable modules.

## Inventory and migration status

| Existing task | Retain in Stage 1 | Move to Stage 2 Step 0 | Status |
| --- | --- | --- | --- |
| 0 | Acquisition decoding, event identity, measurement masks, observed time coverage | Raw pattern/plane occupancy counts and distributions | Plane counts implemented |
| 1 | Channel quantities, acceptance and channel masks | Conditional channel activation matrices, by-trigger-type matrices, contagion summaries, pattern counts, topology migration, trigger rates and noise summaries | Channel activation and plane migration implemented; remaining summaries and consumer migration pending |
| 2 | Charge/time calibration estimators required by reconstruction; applied constants and support; calibrated strips, masks and local decisions | Activation and topology summaries, efficiency/noise diagnostics, diagnostic CRT and spectra not used in calibration | Topology implemented; other families pending; retain calibration-internal estimates/support |
| 3 | Strip-to-plane reconstruction, measured plane charge/time/positions and masks | Strip multiplicity/pattern distributions, activation, plane migration, empirical efficiency, offender summaries, plane charge-spectrum FWHM by strip count | Mask-derived distributions and plane migration implemented; other families pending |
| 4 | Fit inputs, track parameters and residuals used in reconstruction/acceptance, fit lifecycle, final event mask, fit/calibration geometry and provenance | Telescope and robust efficiency, projection/ellipse diagnostics, fit-comparison and residual distributions, rates, topology migration | Telescope/robust efficiency and migration implemented; legacy output optional during transition; other diagnostics pending |
| 5 | Gate definitions, actual gate bits and accepted-event data | Gate population/rate summaries, topology migration, distributions | Plane migration implemented; gate summaries pending |

Distinguish diagnostic quantities from reconstruction dependencies before removing a producer. In particular, Task 4's empirical standardized chi-square is currently a persisted event quantity; check its use by filtering/consumers before moving it. Some historical diagnostics use raw or rejected numerical samples or intermediate calibration candidates absent from the compact lake. Do not silently substitute accepted data. Retain the minimum required reconstruction input/statistic or explicitly mark an analysis unavailable. Do not retain massive diagnostic tables simply to make a task self-contained.

## Mask semantics and derived statistics

- Channel, strip and plane labels are functions of authoritative masks, not charge/time nonzero tests. Keep Task 0's existing charge-only trigger topology convention. Task 4 measured plane topology is distinct from accepted-fit status; Task 5 gate topology is zero for rejected events.
- Use exact integer migration counts including the empty topology, and explicit plane label order. Each available pre/post or adjacent-stage matrix covers the same preserved event population.
- Channel activation stores the integer joint counts `N(i,j)`. Conditional activation is `N(i,j)/N(i,i)` with missing (not zero) when the denominator vanishes. The row is the conditioning channel and the column is the target. Preserve the existing plane/strip/F-B presentation order and map it to the authoritative bit indices. By-trigger-type selection matches the legacy Task 1 selection. The count representation permits exact pooling before normalization.
- Telescope/robust efficiency uses measured accepted-plane combinations and positions, reference-plane charge, and the actual acquisition-resolved Task 4 efficiency context. The scientific estimator was extracted from Task 4 without intentionally changing its definitions. It is not conditioned on successful track fit or global event acceptance merely because the latter is available.
- Exposure means recorded coverage, not measured live time unless documented. Do not fabricate exposure or geometry. Historical files lacking recorded efficiency settings remain eligible for supported mask summaries but report efficiency unavailable.

## Execution and publication

The job reads `STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE/postprocessed_*.parquet` under each existing station, projects needed columns, and atomically publishes one strict JSON record per acquisition under `STAGE_2/EVENT_DATA/STEP_0_DERIVED/ACQUISITIONS`. It does not write into the lake. A source signature and analysis revision permit skipping unchanged inputs; missing data is explicit. No large per-event secondary tables are added. The analysis-PC cron template schedules this script every ten minutes with a production gate, resource gate and flock; at most 32 changed acquisitions are attempted per station per invocation. This is committed scheduling configuration, not an installed or activated production cron.

```bash
python PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_2/EVENT_DATA/STEP_0_DERIVED/lake_to_derived.py 1
# isolated validation only:
python PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_2/EVENT_DATA/STEP_0_DERIVED/lake_to_derived.py --lake /scratch/lake --output-dir /scratch/derived --max-files 1
```

## Transitional compatibility and cutover

Task 1's `legacy_channel_activation_metadata_enabled` and Task 4's `legacy_efficiency_metadata_enabled` permit skipping the migrated calculations. Both default to true in this checkpoint to avoid silently depriving existing Stage 1 metadata readers (including QA steps 5/8 and ancillary plotters) of their inputs. This is a temporary dual-producer phase, not the target architecture. The next priority is simple real-acquisition equality, migrate readers to Step 0 with explicit historical fallback, set these defaults false and delete obsolete producer paths when no longer needed. No automatic rewriting of historical data or main/production activation. Subsequent families should be migrated in coherent groups, rather than expanding Step 0 into a monolith.

## Validation

Compare one saved acquisition before and after the changed tasks using exact decoded DataFrame equality. For the new derived outputs, compare the relocated numerical fields against the same acquisition's legacy metadata. Provenance timestamps and the new efficiency-context attribute are intentional metadata differences. No full-chain replay is needed except the minimum downstream step required to place the candidate in the lake. The code at `f5e85c9` passed CI (761 passed, 13 skipped, 441 warnings); real-acquisition comparison and scheduling integration on the actual host remain pending.
