# Essential Step 1 rewrite: mixed logical reconstruction hierarchy

> **J-006 superseding contract (2026-12-09):** [Task-local Parquet lake](ESSENTIAL_TASK_LAKE_DESIGN.md) is authoritative for persisted schema, paths, residual sidecar, quality and column roles. The following historical schema descriptions are J005 baseline material; they do not prescribe current output widths, paths or inherited activity. Scientific algorithms otherwise remain unchanged.

User-approved 2026-12-07. Independent experimental branch `rewrite/step1-essential` from validated C-026 handover `6aae60c071fdeeef80882ca8a766b11fa6f398f4`. The existing development/PR #5 reconstruction remains operationally unchanged. This contract supersedes the pure-OR **reconstruction input** rule only for the rewrite. Pure-OR occupancy projections remain available for detector studies; never conflate them with reconstruction.

## Current binding interface (J-003 candidate, 2026-12-09)

The latest user decision supersedes the earlier interface descriptions below. The scientific masks and reconstruction order are unchanged. See [ESSENTIAL_EXECUTION_INTERFACE.md](ESSENTIAL_EXECUTION_INTERFACE.md) for the current ordinary-row geometry, common physical configuration, filename-only grouping, explicit calibration reuse and metadata-free normal task path. Historical descriptions of completion manifests, provenance attributes, full recorded-span joining and automatic stage reuse document older checkpoints only. The user-directed J005 compact products have 75, 81, 90, 46 and 83 columns by default; optional previous/ancillary retention gives 75/81/154/174/214. One authoritative mixed-rule activity matrix, no exposure fields, six resulting track parameters and actual TimTrack Cartesian X/Y/T residuals (X/Y mm, T ns; both ordinary and external; no Tdif residual in compact output). See [exact column lifecycle](ESSENTIAL_COLUMN_LIFECYCLE.md). No compulsory replacement exposure metadata. Current Task5 requires consumer migration before deployment. Four ordinary float64 longitudinal coordinates z1..z4 are introduced in Task2, not in a footer. Only calibration parameters and minimal execution observations are written as separate metadata. This is not deployment authorization.

## Scientific contract

Task 0 pre: finite nonzero mapped raw measurement. Filter: finite and inclusive configured range. Accepted: pre AND filter. Each following task reads its predecessor's accepted pattern and magnitudes. Task 1 pre: Q AND T for each channel. Task 2 pre: F AND B for each strip. Task 3 pre: OR of four strips. Task 4 pre: OR of four planes. Calculate current magnitudes only on reconstructible support; current numerical failures and configured conditions are included in one local filter mask. Post = pre AND filter. No separate authoritative validity mask. Zero at reconstructed levels may be physically valid (especially differences, positions, angles); do not infer missingness from numeric zero after Task 0. Preserve earlier masks and identity. Track eligibility and fit acceptance remain distinct from detector event presence. Dedicated self-trigger scientific characterization must preserve raw single-ended observations and use appropriate populations, not silently apply coincidence selection to efficiency estimates.

Physical bit order unchanged: plane 1–4, F1–F4 then B1–B4 within each plane, Q then T within each channel. Stored dtypes uint64/uint32/uint16/uint8/uint8; upper unused bits zero.

## Human-readable binary topology notation (user-directed, 2026-12-09)

Four-bit plane combinations are displayed/configured as strings in physical P1,P2,P3,P4 order (bit 0 first). "1100" means planes 1 and 2, packed value 3; "1101" means planes 1,2,4, packed value 11. No decimal tt labels in new scientific configs/reports/plots. Use the correct PRE row, POS projection or separately named inclusive OR occupancy; never infer a binary pattern from numerical charge or independently stored tt. Task4 event presence is one bit and does not encode plane membership. Its measured plane topology derives from Task3 POS; fit acceptance remains separate. Only legacy compatibility interfaces may materialize historical tt labels from authoritative masks. The essential Task2 river uses strict quoted binary allowlists; legacy river remains unchanged pending historical consumer migration.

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

## Forward activity matrix (authoritative user specification, 2026-12-07)

The five rows originate **exclusively from the PRE mask at each task**, not the POS mask. A local filter acts at the current width. Only after filtering does the accepted mask project to the next task's width. This is the exact user-approved sequence:

```text
---------------------------------------------------------------- TASK 0
TASK 0 PRE (64 bit)
    64->64 | 64->32 | 64->16 | 64->4 | 64->1
        |
        filter F0 (64 bit)
        |
TASK 0 POS (64 bit)
        |
---------------------------------------------------------------- TASK 1
        load Task 0 output
        projection (Q AND T): 64 -> 32
        |
TASK 1 PRE (32 bit)
    32->32 | 32->16 | 32->4 | 32->1
        |
        filter F1 (32 bit)
        |
TASK 1 POS (32 bit)
        |
---------------------------------------------------------------- TASK 2
        load Task 1 output
        projection (F AND B): 32 -> 16
        |
TASK 2 PRE (16 bit)
    16->16 | 16->4 | 16->1
        |
        filter F2 (16 bit)
        |
TASK 2 POS (16 bit)
        |
---------------------------------------------------------------- TASK 3
        load Task 2 output
        projection (OR of strips): 16 -> 4
        |
TASK 3 PRE (4 bit)
    4->4 | 4->1
        |
        filter F3 (4 bit)
        |
TASK 3 POS (4 bit)
        |
---------------------------------------------------------------- TASK 4
        load Task 3 output
        projection (OR of planes): 4 -> 1
        |
TASK 4 PRE (1 bit)
    1->1
        |
        filter F4 (1 bit)
        |
TASK 4 POS (1 bit)
```

### Ownership of the incoming projection (mandatory script boundary)

The horizontal separators above are actual task-script boundaries. The **receiving task**, never the producing task, performs the authoritative width-reducing transition immediately after loading and validating its input. Task 0 initializes 64-bit PRE from raw measurements and publishes 64-bit POS; it does not prepare an authoritative Task 1 PRE. Task 1 reads Task 0 POS, reduces it to 32-bit PRE at entry, and thereafter performs its own channel calculations and filtering using 32-bit activity only. Task 2 similarly consumes 32-bit POS, establishes 16-bit PRE at entry, then uses 16-bit activity only. Tasks 3 and 4 follow the same rule at widths 4 and 1.

Each task has one local reconstruction width. Its scientific kernel receives current-level PRE and the necessary numerical quantities/configuration, not an earlier or later authoritative mask. Inherited measurements, masks, and projection columns may be carried forward unchanged for provenance, independent detector characterization and required numerical inputs. Boundary validation may inspect those inherited masks; neither that validation nor the passive preservation of historical data authorizes their use as competing local reconstruction masks.

The forward activity row is a separate, read-only calculation from current PRE. It may internally perform the same logical reductions to lower bit widths, but its results are only stored projections with future filters disabled. They are never used as the next task's authoritative input, because they omit the current filter. The next task derives its PRE afresh from the preceding task's POS. This is how Task 0 can have a 64-bit-only reconstruction kernel while still recording 64->32, 64->16, 64->4 and 64->1 projections.

The normal task sequence is: load and validate predecessor -> incoming projection (except Task 0, which initializes PRE) -> calculate forward activity row from PRE -> calculate local physical magnitudes -> evaluate local conditions -> POS = PRE AND conditions -> save and exit. No next-task reconstruction or filtering in the producer, no reverse projection, no diagnostic counts, no reactivation. Tests must distinguish the read-only forward row from the actual receiving-task PRE when the current local filter rejects activity.

Let w=(64,32,16,4,1), and P_k be the width-reducing transition into task k. At each task, B_k^pos = B_k^pre AND F_k and B_(k+1)^pre = P_(k+1)(B_k^pos). The diagonal A_(k,k)=B_k^pre. For j>k, A_(k,j)=P_j(...P_(k+1)(B_k^pre)...). Equivalently, A_(k,j) is the result if F_k through F_(j-1) are all ones, with the actual prior tasks unchanged. No downstream numerical cuts or backward inference are part of these projections.

| Producer | 64 bits | 32 bits | 16 bits | 4 bits | 1 bit |
|---|---|---|---|---|---|
| Task 0 PRE | 64->64 | 64->32 | 64->16 | 64->4 | 64->1 |
| Task 1 PRE | | 32->32 | 32->16 | 32->4 | 32->1 |
| Task 2 PRE | | | 16->16 | 16->4 | 16->1 |
| Task 3 PRE | | | | 4->4 | 4->1 |
| Task 4 PRE | | | | | 1->1 |

Names: `activity_<source width>bit_<target width>bit`. The five logical diagonal names (activity_64bit_64bit, activity_32bit_32bit, activity_16bit_16bit, activity_4bit_4bit, activity_1bit_1bit) designate the existing authoritative pre_column_activity, pre_channel_activity, pre_strip_activity, pre_plane_activity and pre_event_activity respectively; they are not duplicated as separate physical columns. Store ten off-diagonal cells under the width-based names. The unsuffixed projection follows AND, AND, OR, OR. Optional inclusive pure-OR occupancy patterns use the _or suffix only for source 64 or 32, as previously agreed; from strip level onward both paths coincide. No full-plane AND extra field. Each strip retains its own bit. Earlier source rows remain unchanged throughout the chain.

Only packed bit patterns. No counts, histograms, filter-loss summaries or other diagnostics. Shared activity_patterns(pre, task) and activity_columns(task) implement all levels; validate_activity_patterns(frame, through_task) checks each stored row against its PRE source. Task 0 and Task 1 call this API before local filtering; Tasks 2–4 must do so as they are rewritten. The Task 1 projection must remain unchanged if F1 is changed while PRE is held fixed; Task 2 PRE and its row can then change. The schema marker activity-projections-v2 explicitly supersedes the earlier mixed PRE/POS staging semantics. Experimental Task 0 publishes 82 columns and Task 1 91 (unchanged counts relative to v1). The old 74/77-column and earlier staged schemas are not interchangeable. No numerical filter changes. Keep pre/pos and condition masks at their original widths.

### Calibration orchestration is visible in the owning task

Calibration is a principal scientific operation, not a diagnostic. In Task 2 the six production stages (charge pedestal, Tdif, QFB, Q-Tdif, Tsum, slewing) must be individually visible, in actual execution order, in the principal task script. Each stage explicitly estimates parameters, applies them on working PRE, and where configured restricts only temporary estimator support. Shared modules implement the individual numerical methods; do not hide the full scientific sequence behind a generic shared calibrate-all wrapper. A clearly named, task-local scientific function within the entrypoint is acceptable, provided it exposes every calibration stage, the single final filter and PRE AND condition acceptance. Necessary calibration configuration and coefficient provenance are retained; secondary diagnostics remain excluded. This rule takes precedence over arbitrary script-length reduction.
