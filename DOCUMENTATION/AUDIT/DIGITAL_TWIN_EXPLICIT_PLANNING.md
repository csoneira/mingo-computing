# Experimental explicit simulation planning

The production Digital Twin is unchanged. The new pure
`MASTER_STEPS/STEP_SHARED/simulation_plan.py` is a small prototype, not a second
scheduler or a replacement for STEP_FINAL. Its purpose is to test the identity
model before modifying execution.

## Contract

A request explicitly supplies the selected STEP 0 row values and a stable
request ID. Numeric legacy step IDs, row position, publication ID and date are
not used for identity. One batch contains an explicit implementation/environment
identity, master seed, and ten caller-resolved computation configurations.
The selected row provides flux, angular exponent, track count, geometry,
efficiencies and triggers at their respective stages. Other settings, including
effective runtime controls, must be supplied by the caller. STEP 8 requires a
calibration content SHA-256 if its inverse calibration model/path is selected.
The planner validates supported fields using existing config validators but
does not infer defaults, resolve external assets or certify completeness.

A node key hashes its stage, parent **planned node** ID, configuration, seed,
implementation, batch and sharing scope. Identical compatible prefixes within
an explicit share group are represented once. Requests are private by default;
new batches have distinct keys. Fixed seeds are preserved, missing seeds
resolved. Shared Monte Carlo samples are correlated by design. Distinct scopes
are not proof of statistical independence, especially with fixed seeds.

The result is canonical serialized JSON with a plan ID, node mapping and request
targets. It is not a product manifest. Before caching or running real products,
an executor must bind each node to the actual committed parent product and
record its own realization identity. No directory is trusted just because a
planned key exists. No physical hash, final DAT, CSV or publication contract
changes. Do not mix this experimental identity into the final parameter hash.

## Invocation

From the repository root, an explicit JSON specification can be rendered to
stdout without writing or executing any simulation:

```bash
python -m PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED.simulation_plan --spec /absolute/plan_spec.json
```

The specification contains `batch_id`, `implementation_id`, `master_seed`,
`stage_configs` (keys "1" through "10"), and `requests` (each with
`request_id`, `row`, optionally `share_group`). The existing tests include a
small synthetic example of all fields. This is not yet a production YAML/CSV
resolver or an execution-ready scientific configuration.

## Next bounded development

The existing configuration loader and selected pending mesh rows now feed the
planner through the read-only adapter below. Extend the bounded reference
execution from STEP 2 to subsequent scientific stages, then compare the full
seeded chain against the existing path. Only after numerical parity
and measured I/O/runtime benefit, replace selection logic incrementally. Do not
expand legacy mesh repair. P018 remains the sole local execution packet.


## Repository configuration adapter and first numerical execution

The adapter uses the existing YAML loader for all ten stages, discards named
legacy routing/plot controls, preserves chunk size and normalization, and loads
the selected STEP 8 calibration with the existing calibration reader. Its
content hash is captured; kernel defaults and other external dependencies are
not certified by this adapter. Row selection is explicit; published or
assigned rows are rejected. The caller supplies stable request names and an
implementation/environment label. Example (only read the selected CSV):

```bash
python -m PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED.simulation_plan_from_mesh \
  --mesh /absolute/param_mesh.csv --request A=0 --request B=1 \
  --batch-id demo --implementation-id verified-code-and-environment \
  --master-seed 42 --share-group geometry-study
```

The `simulation_reference_prefix.run_prefix(plan_json)` function calls the
existing generation and crossing kernels and returns ephemeral DataFrames
keyed by planned node ID. It uses no registry, directory search or simulation
selection. Each shared generation is computed once; each geometry consumes
its explicit parent. The hard bound of 100,000 total requested generation
plus crossing-input rows keeps it a small reference experiment, not a
production path. It preserves the final-second removal, active-area crossing,
geometry normalization and stage pruning. Tests compare its actual generated
and crossed frames with direct existing-kernel calls using seeded inputs.
The adapter and reference prefix do not write DAT, CSV, or intermediate
products. Persistent product identities, full-chain parity, and execution
integration remain future work.


## Detector response reference (STEP 3 and STEP 4)

The same bounded reference now accepts `run_prefix(plan_json, through=4)`.
The default remains STEP 2 for compatibility. It calls the existing avalanche
and induced-signal kernels, preserving angle-dependent primary ionization,
charge amplification, active-area inheritance, readout geometry, noise,
induced charge fractions and stage-specific retained columns. Each node uses
one seeded RNG and its parent's packed output chunk boundaries, as the existing
manifest reader supplies them. A separate plotting RNG is not used. No
intermediate storage is written. Empty reference products retain a schema;
the legacy empty manifest may contain no chunks.

The work bound now includes every executed node's ancestor track count as a
conservative input-row upper bound. New tests force small distinct parent
chunk sizes, compare seeded frames to direct kernel invocations, verify event
identity retention and repeated execution. They do not prove exact equivalence
to legacy CLI RNG streams: the legacy selection logic can consume random
numbers before scientific calls. That distinction must be tested separately
before adopting this executor. Previous CI found a strict dtype mismatch in
the STEP 1 comparison (integer test Z versus floating production Z); the direct
test call now uses the same float arguments and arithmetic order as production.


## Signal and electronics reference (STEP 5 through STEP 8)

The reference accepts `through=8` and uses existing kernels for time/charge
differences, front/back signals, timing offsets, and front-end electronics.
STEP 8 resolves its conversion model, calibration, thresholds and provenance
through the same extracted function used by the legacy CLI; the calculation
order remains electronics noise/conversion, threshold, then charge offsets.
For planned inverse conversion, the actual calibration digest is checked
before any generation. Tests cover both conversion models, packed parent
chunks, exact direct-kernel frames, event identities, and changed calibration
rejection. The default reference depth is still 2. A child configured without
chunking receives the entire parent frame, rather than resetting RNG call
boundaries at parent chunks. This remains a bounded in-memory comparison, not
a publication or production executor. STEPS 9–10 and STEP_FINAL remain pending.


## Complete bounded numerical reference (STEP 9 and STEP 10)

`run_prefix(plan_json, through=10)` now covers all ten simulation stages.
It calls the original trigger and jitter kernels. Each STEP 9 node has its
own chunk-continuous geometric rate counter; STEP 10 inherits its summary.
The reference stores this summary in DataFrame attributes, including zero
accepted populations. It is not a durable publication metadata record.
Trigger-specific branches share earlier response products when explicitly
requested, and rejected events are not reintroduced during digitization.
Tests compare direct seeded kernel calls, both trigger branches, geometric
denominators, event identities, repeated results, jitter support and empty
trigger output. All previous STEP 1–8 tests passed CI at 1da9673.

The default depth remains 2. All frames are retained in memory and the
conservative 100,000 input-row work bound still applies. No DAT publication,
legacy scheduler replacement, production-scale streaming, durable realization
record or full legacy CLI statistical equivalence is established by this
reference. Next, bind the STEP 10 result and complete resolved physical
lineage to existing STEP_FINAL publication functions in an isolated fixture.


## Persistent reuse and shared-row defect correction

Simulation CI at ddbcce7 failed the two-trigger branch test: 971 passed,
21 skipped, one failed. Root cause was mutable dictionary aliasing when two
requests selected the same CSV row. Each request now receives a separate
snapshot; the regression checks both the adapter and the original full-chain
branch behavior. The conversion model label is also normalized consistently
with the existing STEP 8 resolver.

The bounded reference supports an opt-in `ReferenceProductStore` in an
existing private scratch directory. Pass it as `store=` to `run_prefix`.
The same plan, or an expanded plan using the same batch, implementation and
sharing scope, can reuse committed nodes in a new invocation. Lookup requires
the planned node and the actual parent product ID. A separate realization
UUID and payload digest are recorded; a receipt and pickle payload are
published together by directory rename. Reuse verifies identity, digest and
row count. No committed product is overwritten or automatically repaired.

This is a trusted-local pickle reference store, not an untrusted-input
format, production cache or a substitute for bounded streaming. All frames
still reside in memory and the existing conservative work bound applies
even to cache hits. It does not import historical products or share across
unrelated batches. No automatic retention or deletion policy is introduced.
Tests cover independent row snapshots, reuse during a second invocation with
a new geometry branch, exact parent binding and corrupt payload rejection.


## Disk-backed chunk execution

The small reference and the new `run_stream(plan_json, store=..., max_work=...)`
share the same stage-call functions. The latter consumes and persists one
chunked intermediate product at a time. It returns receipt handles, not all
event DataFrames. Compatible cached products are verified and reused, and
each child's receipt identifies its actual committed parent. Chunked and
whole-frame reference storage have distinct receipt schemas/addresses.
No existing cache conversion or deletion occurs.

Every executed stage must specify positive chunk_rows <= 100,000; callers
must supply a positive explicit cumulative requested-work bound. The chunk
packer preserves row order and an empty schema, and trigger summaries are
committed even for zero accepted events. The existing STEP 1 generator may
also buffer a final time second; this is not a strict process-memory guarantee.
A reused product is verified before reuse and its chunks are checked again
when read; I/O overhead must be measured. Only trusted private scratch
directories are supported. No production reserve/scheduler or publication
integration is claimed. Tests compare all ten stage products and metadata
with the bounded in-memory reference, verify reuse, work bounds, interrupted
writes and corrupt chunks. Previous complete reference and reuse CI passed.


## Existing-kernel resource defects

STEP 1 previously retained a list of whole event batches until it could
exclude the final occupied time second. At high rates that list could grow
with the entire requested population. Now a scalar Poisson-count lookahead
on a copy of the time RNG determines the retained count before generation.
It replays the original time RNG for retained events and generates only
retained coordinates. The final occupied second is still removed even if
fully filled; empty output retains schema. This trades an additional pass
over occupied/empty seconds for bounded event-batch memory, and avoids
generating discarded coordinates. Existing exact full-frame comparisons
remain; additional edge-case tests cover high/low rates and empty output.

STEP 10's headless CLI previously resolved plotting-only upstream datasets,
loaded diagnostic samples, parsed STEP 7 plotting settings and sampled
plotting rows even with --no-plots. All those operations now occur only
when plotting is enabled. Both storage modes have focused headless tests.
No science algorithms, production schedules, final DAT/hash/registry or
historical products change. Production resource improvement is not yet
benchmarked.


## Scratch STEP_FINAL bridge and early physical validation

The existing master CSV row construction is now shared by the legacy publisher
and an explicit scratch-only bridge. `simulation_reference_publication.publish_example`
loads the committed actual product chain, resolves supported physical settings
using the existing geometry and electronics helpers, samples a bounded contiguous
interval without wrapping, and uses the existing v2 hash, DAT formatter,
truth sidecar, interval-rate calculations and ordered publication transaction.
The CSV retains the existing fields; the extra scratch evidence JSON records
the actual plan/product identities and publication seed. No production parameter
ID allocation, mesh mutation, scheduler/backpressure integration or existing
registry append is attempted. Only the current supported resolved YAML field
sets and normalized increasing publication geometry are accepted. Unknown
settings fail closed, rather than being silently omitted from the physics hash.
The current production hash algorithm is unchanged; cross-architecture hash
equivalence still requires an independently checked native lineage comparison.

Shared config validation now rejects invalid generation dimensions, propagation
speed, Townsend coefficient, induced fraction, charge-difference width, thresholds
and malformed offset matrices before calculation. The previous generation and
headless STEP 10 changes passed both CI workflows. New tests exercise real
stream-to-DAT/CSV/sidecar compatibility, parser and geometry lookup, payload and
truth alignment, duplicate output rejection and missing product rejection.
No production publication or release has been authorized.
