# Essential Step 1 rewrite: mixed logical reconstruction hierarchy

User-approved 2026-12-07. Independent experimental branch `rewrite/step1-essential` from validated C-026 handover `6aae60c071fdeeef80882ca8a766b11fa6f398f4`. The existing development/PR #5 reconstruction remains operationally unchanged. This contract supersedes the pure-OR **reconstruction input** rule only for the rewrite. Pure-OR occupancy projections remain available for detector studies; never conflate them with reconstruction.

## Scientific contract

Task 0 pre: finite nonzero mapped raw measurement. Filter: finite and inclusive configured range. Accepted: pre AND filter. Each following task reads its predecessor's accepted pattern and magnitudes. Task 1 pre: Q AND T for each channel. Task 2 pre: F AND B for each strip. Task 3 pre: OR of four strips. Task 4 pre: OR of four planes. Calculate current magnitudes only on reconstructible support; current numerical failures and configured conditions are included in one local filter mask. Post = pre AND filter. No separate authoritative validity mask. Zero at reconstructed levels may be physically valid (especially differences, positions, angles); do not infer missingness from numeric zero after Task 0. Preserve earlier masks and identity. Track eligibility and fit acceptance remain distinct from detector event presence. Dedicated self-trigger scientific characterization must preserve raw single-ended observations and use appropriate populations, not silently apply coincidence selection to efficiency estimates.

Physical bit order unchanged: plane 1–4, F1–F4 then B1–B4 within each plane, Q then T within each channel. Stored dtypes uint64/uint32/uint16/uint8/uint8; upper unused bits zero.

## Reference-driven implementation

Rename each original entry point to *_legacy.py as its replacement is developed. Preserve the reference byte-for-byte, do not call it as a fallback. Build new entry points from a blank, explicit orchestrator: load/map, infer, calculate magnitudes, evaluate configured local filter, AND, save and exit. Transfer only justified capabilities. Reuse tested domain-specific functions with explicit inputs. Do not copy entire monoliths or add an unnecessary execution framework. Existing operational scheduling, status, file moves and downstream schema adaptation are deferred until essential scientific reconstruction is validated.

## Task 0 first slice

Original script preserved verbatim as `script_0_acq_to_raw_legacy.py` (original blob 8f063c39729e2e1c1f3a376b8e7f2ef55ec8c740). New `script_0_acq_to_raw.py` requires explicit station, input and fresh scratch output directory outside the executing checkout. Path configuration must identify this isolated checkout so shared provenance cannot stamp the wrong Git revision. No production writes, file moves, legacy calls, plots or secondary studies. Reuses proven 71-column parser, original event IDs, acquisition timestamps, physical mapping, station-2 correction (explicit run dictionary required; missing mapping fails closed), simulation provenance lookup (station 0 requires explicit registry), acquisition exposure, atomic per-file Parquet publication and provenance. The source values are preserved even when rejected: masks define validity, not zero replacement. Three trigger partitions (including typed empty ones), completion manifest written last. No automatic discovery or operational status/generation marker; incomplete scratch output cannot be considered complete. New schema is experimental; legacy Task 1 is not an authorized reader. Essential Task 1 must verify contract marker and completion manifest before consuming input. New file names remain the conventional raw prefixes for simple comparisons in scratch only.

New separate `config_task_0_essential.yaml`: Q and T inclusive [-1000,+1000] as provisional broad acquisition bounds from user discussion, not validated detector physics cuts. Legacy Task 1 narrower charge/time thresholds remain untouched. Existing naming convention p{plane}_s{strip}_e{f/b}_{q/t} is retained to avoid introducing another naming dialect. Output: event identity, datetime, acquisition type, simulation param hash, three exposure fields, 64 mapped measurements, three packed masks (74 columns). Acquisition-level mapping/bounds/bit order and provenance in attributes. Do not materialize topology strings, charge-based trigger aliases, per-measurement condition booleans or plotting metadata. Parser rejects malformed rows; no additional event drops. Empty entire acquisitions without independent exposure fail explicitly.

## Validation and release boundary

This is not a production replacement. Test the new kernel and explicit experimental CLI on synthetic and one saved real acquisition; verify independent reference mapping, raw values, ids, timestamps, trigger counts, exposure, all packed masks and inclusive ranges. C-026 proves the previous implementation's event tables but not these new scientific rules. Differences in pre/pos semantics and schema are intentional; compare only overlapping scientific quantities under identical support, and quantify differences due to new cuts. Do not require old full table equality. Historical tests targeting retired operational entry points may need to be pointed to the byte-identical legacy script (do not weaken existing tests). Before switching normal scheduling, validate station-2 mapping, simulation registry, empty streams, generation compatibility, essential Task 1–4, and downstream consumers. No deployment/main merge.

## Next steps

1. Validate Task 0 first slice, report actual real range rejections and all three partitions, confirm source mapping and raw values against legacy.
2. Task 1: strict reader of essential Task 0, AND Q/T, calculate necessary channel magnitudes, transfer configured relational conditions and publish accepted channels.
3. Task 2: AND endpoints; transfer estimators/calibration support and application individually, retain valid zeros, local calibrated/relational filters. Then Tasks 3 and 4.
4. Only after these scientific slices are validated, restore necessary operational integration and migrate recoverable studies. No automatic reuse of old filters or duplicate schema aliases.

## Task 1 first slice (E-002)

E-001: 133 tests, exact raw mapping/identity/exposure and independent masks on 66,484 Station 1 events. Retain provisional broad bounds: 114 outliers, all of order far outside the normal range, with values preserved; not a station-wide threshold optimization. See E001_TASK0_REAL_ACQUISITION_VALIDATION.md.

Preserve original coincidence Task 1 verbatim (blob c2f99da0f08047387690b051aa86607b3fa43cae). New Task 1 reads only completed essential Task 0 coincidence artifacts, verifies generation, row count, acquisition, station, envelope, exposure and masks. Q AND T defines pre. Channel Q/T are measured, not newly calibrated, so do not duplicate the original 64 columns; use their paired support for every calculation. Evaluate self, same_strip, same_plane and any (cross-plane) pair semisums and semidifferences, apply the six existing active relational CSV thresholds with station-specific values and explicit relation overrides if present. No transfer of inactive legacy pre-calibrated clips, noise learning, plotting or historical diagnostic metadata. Self-relations enforce limits on individual Q/T. Forced self offenders plus exact deterministic minimum vertex cover of remaining failed edges are the retained scientific algorithm, using the existing solver. Evaluate every active pair once; no numerical zero-as-missing test on pair sums. Unlike legacy, a calculated zero sum is subject to configured bounds; this deliberate correction must be quantified separately if it changes accepted masks. Severity uses normalized Q/T sum/difference excess and preserves the legacy addition order and channel ordering; real replay remains required. Task 1 publishes 77 columns (all 74 Task 0 columns plus three uint32 masks); no additional Q/T copies. Task 2 must read raw Q/T on accepted channel support only. No geometry estimation in Task 1; transfer required geometry resolution to Task 2 before calibration. Independent self-trigger reconstruction remains unimplemented on essential branch; do not apply coincidence relation cuts to self-trigger artifacts. Operational joined analysis remains deferred. No legacy fallback.

## Raw activation baseline extension (user-directed, 2026-12-07)

Compute the following seven packed patterns in Task 0, exclusively from the original finite-nonzero `pre_column_activity`, before any configured bounds. Never feed these diagnostic patterns into reconstruction acceptance. Physical bit order and units unchanged.

| Column | Width | Logic |
|---|---:|---|
| raw_channel_activity_and | 32 | Q AND T |
| raw_channel_activity_or | 32 | Q OR T |
| raw_strip_activity_and_and | 16 | all Q/T at both endpoints |
| raw_strip_activity_or_or | 16 | at least one of the four measurements |
| raw_plane_activity_and_and_or | 4 | at least one complete strip |
| raw_plane_activity_or_or_or | 4 | at least one measurement on the plane |
| raw_plane_activity_and_and_and | 4 | all four strips complete |

These are explicit original acquisition baseline fields, not independent accepted masks. The 16 strip bits preserve individual strip activation and therefore all strip combinations. A plane combination is the packed code 0–15, bit 0 = plane 1. Manifest contains per-component raw activity counts and all sixteen plane-combination counts for each of the three raw plane definitions, separately for coincidence, self-trigger and auxiliary. Local filter impact in Task 0 and Task 1 manifests records before/after/rejected bits, per-component counts and events with any local rejection; do not attribute interlevel prerequisite loss to a configured filter. Counts of overlapping relational constraints are not additive, and minimum-cover decisions cannot be uniquely attributed to each individual failing relation without an explicit counterfactual analysis.

Schema extension marker `raw-activation-v1` in attrs and manifest. Task 0 now publishes 81 columns and Task 1 84. Old 74/77-column E-001/E-002 products are historical and must not silently be mixed with the new reader. Task 1 validates raw baseline at load and before save, carries it unchanged, and still derives its reconstruction pre-mask solely from Task 0 accepted measurement mask. No change to numerical filtering conditions. Other tasks must preserve baseline unchanged as they are rewritten. This extension is independently staged pending E-002 evidence; validate before integration.
