# Comparison crosstalk generation validation — C-004

**Date:** 2026-12-07  
**Branch:** `fix/task2-calibration-contract` (PR #5, open and unmerged)  
**Code under test:** `cb97fd6001f472510bfeb7d04b593bca3fe22716`  
**Synchronized branch head during validation:** `5bd32a40198cc6d42936cce508989a538f50b7e5`

## Result

The artifact-bound comparison loader and its callers passed local regression, syntax, source-search, and provenance failure-path checks. CI is successful at the synchronized head. The real artifact comparison could not produce thresholds or gate masks: the saved normal coincidence artifact has no usable endpoint crosstalk widths for three strips. Both the embedded-width path and exact-generation CSV path fail explicitly for those same strips. No values were substituted.

No reconstruction or comparison implementation was modified. No saved Parquet, historical calibration table, acquisition file, or production output was changed. Scratch CSV mutations were confined to a temporary directory.

## Automated and source checks

| Check | Result |
|---|---|
| Complete tracked test discovery (`77` modules), warnings enabled | **654 passed, 13 skipped, 0 failed**, 441 warnings, 40.70 s |
| Focused comparison provenance tests | **9 passed**, 0 failed, 0.68 s |
| GitHub Simulation Checks at synchronized head | **Success**, [run 47768182808](https://github.com/csoneira/mingo-computing/actions/runs/47768182808) |
| Search for removed `load_file_crosstalk_thresholds` in tracked Python source | No matches |
| Search for removed threshold-map references in six migrated consumers | No matches |
| `py_compile` on the loader, six consumer programs, and simulation join loader | Passed for all eight files |

The six callers pass the frame containing the measured strip charges to `load_artifact_crosstalk_thresholds`. The simulation join loader preserves the fitted frame attributes. Importing the loader and the focused tests also exercised the comparison and simulation-join modules without invoking report-generation entry points.

The 13 skips are the existing inference tests requiring unavailable dictionary/dataset CSV resources. Warnings remain visible; most in the suite concern generic NumPy timedelta units.

## Actual C-003 Task 2 artifact

The saved normal coincidence product `calibrated_mi0126317171353.parquet` contains 12,137 rows, Task 2 generation `0b1b8bc2dbab436e8cbdcc66920652c7`, policy `write_if_enabled`, and 68 embedded width metadata keys. Its calibration CSV contains exactly one row for that generation.

I independently applied the historical width precedence (positive finite three-strip sigmoid 10–90 width, otherwise positive finite generic 10–90 width, per endpoint; half the mean of usable endpoint widths). The embedded mapping and exact-generation CSV row both lack every usable endpoint width for:

- `P1s1`
- `P3s4`
- `P4s2`

The new loader rejected the artifact with those same three missing strips on both the embedded path and the CSV fallback path. Therefore there are no complete 16-strip thresholds to compare and no scientifically valid real-artifact gate mask to compare. The numeric threshold delta and mask counts are **not applicable**, rather than assumed equal.

## Generation-selection and failure-path checks

Using temporary copies of the saved CSV, I added a newer row for a different generation with deliberately altered, complete widths and a generation-less historical row with deliberately altered widths. The resolver selected the artifact's exact generation, then rejected its incomplete widths. Had it selected either decoy, it would have returned a different complete threshold map; it did not.

Additional outcomes:

- Embedded artifact widths were authoritative even when the configured CSV path was changed to a nonexistent file; the incomplete embedded map failed explicitly.
- A present but empty embedded mapping failed explicitly and did not fall through to CSV.
- Removing the exact-generation row while retaining the different-generation and unbound rows produced `no exact-generation crosstalk calibration row`.
- Duplicating the exact-generation row produced `ambiguous Task 2 calibration generation`.
- These scratch manipulations did not touch any station metadata CSV.

The complete-width threshold formula, fallback precedence, diagnostic gate mask, exact-generation selection, duplicate rejection, and synthetic sidecar/fitted join are covered by the nine focused tests. The synthetic join test verifies that joined attributes equal the fitted artifact's attributes and that the fitted provenance is used by the threshold resolver.

## Saved downstream artifacts

The C-002 normal Task 3, Task 4 and Task 5 artifacts were read in full and with the comparison callers' projected charge columns. Each projected read retained attributes exactly equal to the full read. All three are 12,137-row coincidence products carrying Task 2 generation `a5d019f93d2a44ba9dc3ef783d36715a`, and each embeds 68 width metadata keys. Their embedded maps have the same three missing strips (`P1s1`, `P3s4`, `P4s2`); the resolver rejects them explicitly. Their older absent calibration-policy field is accepted as intended when generation-bound embedded widths are available, but missing widths are not filled from a different run.

The saved C-003 observation-free artifacts were also checked:

| Artifact | Rows | Generation | Policy | Result |
|---|---:|---|---|---|
| Coincidence inactive | 100 | `df65c7de71f34615a7a1fb2c45894935` | `not_attempted_no_accepted_channels` | Rejected: no coincidence crosstalk calibration |
| Coincidence empty | 0 | `73bcf70601c74d5680002947819fb6eb` | `not_attempted_empty_population` | Rejected: no coincidence crosstalk calibration |
| Self-trigger | 54,347 | `03fa7f0b207a4b7494f1391662ad0cf0` | `configured_selftrigger_calibration` | Rejected: acquisition envelope identifies self-trigger |

Thus same-basename normal or historical CSV rows cannot provide coincidence widths to these bypass or self-trigger artifacts.

## Simulation pair availability and limitations

Generated simulation sidecars exist locally, but no corresponding fitted simulation products were present in the expected comparison product locations. The real `load_and_join` path could not be exercised on an existing simulation pair. The committed synthetic Parquet sidecar/fitted pair test passed and verified one-to-one event matching and fitted-attribute retention. No simulation was generated for this check.

The source migration is validated, but the incomplete saved crosstalk widths prevent a numerical comparison against the old real-data gate for this acquisition. Any comparison requiring all 16 thresholds must use an artifact whose own calibration contains valid endpoint widths, or report that the comparison is unavailable. This audit does not certify every historical external metadata consumer.
