# Canonical Step 1 source operations boundary

## Current operational priorities (2026-12-14)

Tasks 0–4 are the release endpoint. P017 confirmed a real Station 0 acquisition
completed all eight lake products and metadata; the production schedule remains
held. Validate each Stage 0 producer independently, then activate the same
reconstruction entry point, one station at a time. No Task 5–7 dependency.

The diagnostics dispatcher supports `--only plots`, `--only qar` and
`--only task-0` through `--only task-4`. Its existing default remains all
plotters followed by QAR. The inactive cron template now separates the plot
and QAR jobs. These are independent read-only consumers, not reconstruction
gates. QAR emits tables by default; optional QAR plots use its own CLI.
No installed schedule or producer owner has been changed. Physical station
publication closure and HLD source closure remain host validation prerequisites.

This document describes source behavior in `integration/step1-canonical`. It is
not a deployment instruction or an installed schedule. The checked-in cron
template's legacy coincidence, self-trigger and legacy QA entries are
commented out. No v3 job is enabled by this source change.

## Acquisition ownership and storage

`guide_raw_to_corrected.sh` is the public, bounded launcher for one station.
It requires one explicit **external, initialized** station root, a run CSV for
physical stations or simulation configuration CSV for station 0, and a positive
free byte reserve. The historical single-station invocation `-s N` (also bare
`N`) resolves those arguments only from an explicitly supplied external
operational YAML profile, via `--operations-config` or
`MINGO_STEP1_OPERATIONS_CONFIG`. No default activation or path discovery.
The profile has an independent global `activation_enabled` Boolean and
per-station `enabled` flags; an unconfigured station is an error when active.
An illustrative inert profile is [CANONICAL_STEP1_OPERATIONS.template.yaml](CANONICAL_STEP1_OPERATIONS.template.yaml). An explicitly closed DAT can be handed to `ingest_step1.py` only
with `--sealed-dat --confirm-exclusive-source`. The producer must have closed
the file, transferred exclusive ownership and reconciled the legacy queue;
the launcher never scans Stage 0 directories. The guide then owns one entire
acquisition group and Tasks 0–4. Unsupported task subsets, self-trigger and
lock-bypass arguments fail before delivery. The station-specific run matrix
when enabled must select exactly `[0,1,2,3,4]` or an empty list.
As in the original implementation, matrix `enabled: false` bypasses the
filter; it is NOT an activation switch. Operational activation is separate,
and direct explicit launcher arguments remain explicit invocation authority. The original loop launcher remains in
`EVENT_DATA/legacy/guide_raw_to_corrected_v2.sh` for historical inspection and
is never scheduled by the canonical template.

One v3 station root owns `lake/PARQUET_LAKE/TASK_0..4`,
`lake/PARQUET_LAKE/TASK_4/SCIENCE`, `metadata/calibration_*.json`, inbox,
working and completed hardlinks on **one device**. The guide verifies the
marker, hardlink relation, publication guard and device identity; it never
adopts existing flat or externally symlinked legacy lakes. The source does
not choose a live path or migrate any host data. A later canary must select a
station-specific external filesystem and verify its ownership, actual
available bytes and inodes, historical-product retention and rollback path.

## Independent diagnostics and QAR (Quality Assurance Reanalysis)

Respect the project-wide [README architecture](../../README.md). Essential is the reconstruction component of MINGO_ANALYSIS. Current QAR is observational and does not automatically invoke the architectural feedback/reanalysis path.

`plot_latest.py` accepts task, explicit station-root pairs, output root and
optional canonical task plot config. It selects only the latest completed
acquisition, checks all publication hardlinks, invokes one task renderer and
atomically publishes a versioned directory keyed to config, renderer and
input filesystem identity. The child receives an immutable snapshot of the
selected configuration. Correlation inventory is checked against independent
element/pattern/track support counts, not merely the renderer's figure index;
no dispatcher event-payload read is required. Repeated hourly calls reuse it; old versions are
retained for evidence. No automatic deletion is performed. Baseline PNG
groups are enabled, costly correlations disabled; PDF and correlations are
opt-in. A task may be disabled with `plot_mode: none`.

QAR uses only the five Task execution CSVs and per-acquisition Task 2
calibration JSON. It reports recorded execution state, calibration reference
statistics and configured parameter/acquisition judgments. No event product
publication checks, automatic retry or cleanup authority. The historical
QA stack is retired; existing manual Stage 0 registration is independent.
See [QAR documentation](../../PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/QUALITY_ASSURANCE/README.md) for the single configuration,
eligibility, criteria and optional plotting. Default criteria make no
numerical acceptance decisions. The diagnostic dispatcher remains the same.


Example commands for an **isolated** station root, to be scheduled only after
separate operational authorization:

```bash
guide_raw_to_corrected.sh --station 1 --root "$STEP1_V3_ROOT_1" --run-config "$RUN_CONFIG_1" --minimum-free-bytes "$RESERVE_BYTES_1" --sealed-dat "$CLOSED_DAT_1" --confirm-exclusive-source
python3 -B -m PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_latest --task 4 --station-root 1 "$STEP1_V3_ROOT_1" --output-root "$STEP1_PLOT_ROOT"
python3 -B -m PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration --station 1 --root "$STEP1_V3_ROOT_1" --output-root "$STEP1_PLOT_ROOT"
```

The existing `cron_run_logged.sh LOG -- COMMAND...` wrapper captures both
streams, preserves command exit status and writes `CRON_STATUS`. The inactive
[cron template](CANONICAL_STEP1_CRON.template) retains the original guide
log filenames and `-s N` calls for stations 0–4. Its source-only diagnostic
dispatcher can run Tasks 0–4 plots and QA sequentially; the current template
uses separate plotting and QAR jobs with distinct station-specific locks. Its resource gate uses the opt-in
`--skip-exit-code 75`; the wrapper therefore records a skip with code 75
rather than reporting successful reconstruction. Existing resource-gate
callers retain their original exit-zero skip behavior. These commands are
not installed. Ingestion needs exactly one closed-file owner.
The source run matrix still has `enabled: false` and stations 3/4 have
empty task lists. Those lists apply only when the filter is enabled; no
profile is activated by this source change. A source-level station 3/4 config and ingress fixture passed;
there is no real acquisition replay for either station. Do not equate this
with host readiness.

## Legacy consumers and cutover prerequisites

The opt-in `step1_producer_handoff.deliver_closed_output` accepts exactly one
canonical DAT, an external station profile, explicit producer closure and
exclusive-ownership and historical-reconciliation assertions, and the
expected legacy destination. It rejects reprocessing replacements and
existing legacy destinations before calling the guarded ingress. This
function is called only after explicit selection of canonical ownership.
A disabled operational profile or excluded run matrix raises a deferred
delivery error, never a fallback to the legacy queue. Legacy ownership
remains a separate explicit producer routing decision; pausing a migrated
station must not transfer its acquisitions to another owner. Busy writers, conflicting names,
invalid configuration and interrupted ingress guards propagate as failures;
the producer must not record a success or retry an ambiguous mutation blindly.
This callable alone cannot prove that a remote writer closed its file or that
another scheduled consumer has relinquished ownership.

Physical `NEW_FILES` is **blocked for v3**: rsync observes remote `*.dat`
without a close/rename acknowledgement and may register a basename after a
partial transfer. HLD unpacker is **blocked for v3**: its pre-unpack stale
drain, post-unpack `*.dat*` drain and optional replacement on
`reprocess_completed` do not isolate newly closed canonical outputs from
earlier outputs and the legacy queue. Station 0 simulation now has an
**opt-in source-level route, tested only in isolated fixtures**. The existing
simulation ingester accepts one explicit `--canonical-dat` with
`--canonical-profile`, `--canonical-repo-root` and `--source-dir`. It takes the
existing ingester lock, then a nonblocking shared Step Final publication lock,
requires the generator journal and staged DAT to be absent, matches the exact
DAT filename, header hash and geometry row in
`step_final_simulation_params.csv`, and excludes historical/live/retired and
legacy-queue identities. The configuration CSV is not ingestion history.
Once selected, a durable owner marker prevents a later default legacy
ingester invocation from moving any source file. Each attempted canonical
delivery writes a durable intent inside the ingress guard before transferring
data, then a separate durable receipt after destination bytes and configuration
hash agree, before releasing the station lock or clearing the guard. The
guide cannot claim the inbox file before receipt publication. A preflight
busy/refusal does not create an intent; an interrupted intent or receipt
requires manual review. A changed route during preflight is rejected.
No automatic retry or rollback
deletes evidence. The legacy route remains the default before selection.
The inactive [producer command](CANONICAL_STEP1_CRON.template) names one DAT
explicitly and must be invoked by an authorized publication owner; it is not
a periodic polling job. C011 adds a separate inactive bounded periodic
`--canonical-next --canonical-max-files N` mode (default one; maximum 16) in
the same ingester. At first canonical selection it records existing FILES as
an excluded baseline under the generator lock. Later invocations select only
new producer FILES in acquisition-time order, within the requested bound;
they require both historical identity CSVs with valid schema and block on any
unresolved intent, including explicit-DAT mode. Selection retains the
file identity for revalidation after the generator lock is reacquired.
The exact route used for owner validation must match every subsequent
delivery in the invocation, not merely the last preflight. A no-new-file invocation reports `delivered=0` explicitly.
The durable owner binds the profile path and, once enabled, the canonical root
and geometry registry; changing either fails closed. Earlier FILES require
separate explicit reconciliation, not silent batch adoption. A live cutover still requires exclusive schedule
replacement, initialized external v3 root and producer state, root/space
review, historical identity reconciliation and a manual rollback decision.
Digital Twin Step Final now checks a selected simulation owner's validated
canonical root at its initial, between-file and mid-batch backpressure gates. It
counts producer files, canonical inbox identities and historical task queues
without double-counting a file during transfer. An active station writer,
unresolved working entry, invalid inbox or changed route defers generation.
The retained FILES baseline still consumes capacity; if it saturates the
configured threshold, reconcile its ownership and retention manually before
cutover. The threshold must remain active for a selected canonical route.
Physical and HLD remain under historical ownership until separately reviewed
producer-specific cutovers prove closure and exclude competing consumers.

HLD `unpack.sh` runs Octave synchronously. An opt-in
`MINGO_HLD_STAGED_EXPORT=1` mode in `exportASCIData.m` checks the single
`MINGO_HLD_SOURCE_MAT`, writes a private stage and verifies `fclose`. The
`hld_export_publish.py` helper durably publishes that closed stage without
overwrite and records its bytes and caller-supplied HLD/MAT identity. An
isolated Octave fixture found identical DAT bytes to the legacy exporter.
The historical/default wrapper branch does not enable this mode or call the helper: it still
drains stale `*.dat*`, adds an alternate HLD filename, drains the post-run
glob and may replace legacy duplicates. It cannot yet prove which selected
HLD generated the MAT or separate old, failed and reprocessed outputs.
The helper receipt alone is not a canonical ingress authorization; reconcile
history and implement an exclusive producer-specific wrapper transaction
before HLD cutover (the inactive C014 source adapter below implements the isolated transaction). Physical NEW_FILES lists
remote `*.dat` and rsyncs without a remote close/rename acknowledgement; its
local basename registration can proceed after rsync error. A producer-side
atomic final rename plus authenticated identity/close manifest (or equivalent
readable remote acknowledgement) is needed before physical v3 delivery.

Legacy Task 5 expects the historical wide fitted schema and cannot consume
the compact 36-column v3 fitted product. The old QA cron route, self-trigger
guide route and coincidence guide lines are commented in the source cron
template. The self-trigger algorithm is preserved in history but its old
handoff into coincidence Tasks 3–5 is excluded until a separate migration.
Legacy tracker, cleaner, offload, consistency, reprocessing, processed-list
and downstream readers must remain on their historical roots; none receives
the new v3 root implicitly. Tracker/realtime deployed-blob comparison against
`4e9a1d0` is unresolved because that Git object is unavailable in this
independent clone. The canary owner must inspect the deployed files directly
before enabling any route. Stage 0 physical/simulation delivery requires an
exclusive closed-file handoff; no live queue ownership or service change was
performed. Separately authorize the chosen root, reserve, producer handoff,
historical data mapping, station scope, scheduling, monitors and rollback
before any production cutover.


### C013 strict HLD source review

The opt-in staged route now requires one exact selected HLD (no alternate timestamp copy), exact HLD/MAT/DAT stem, checked export write/close, exact station export script, and propagation of upstream unpack/raw2var exceptions. These are source prerequisites, not an installed wrapper or full HLD decode qualification. The existing wrapper still needs a separate isolated single-acquisition transaction. No production activation is authorized.

C013 added a noninteractive staged decode error path for configured FPGA/indexing failures, checked decoder read/close, semaphore release failure, raw-part count disagreement and exact private MAT validation. Isolated Octave control-flow tests use a **stub decoder**; an empty real HLD produces `No events` without stopping interactively. These tests do not establish valid physical HLD parity. The actual wrapper remains on shared configured directories, performs stale output drains and alternate-name copying, and has no producer-authenticated close receipt or exclusive selected-HLD-to-MAT transaction. Therefore no HLD route is enabled. Step Final checks the pending threshold between generated files for a selected canonical owner, so a multi-file simulation run cannot knowingly cross the gate merely because its run is unfinished. Existing already-pending capacity and retained baseline still require host reconciliation.


### C014 HLD isolation boundary

The staged Octave entrypoint requires `MINGO_HLD_WORKSPACE`, an existing canonical external directory disjoint from checkout, containing only `input/` (one private copy of the exact selected HLD) and `lookUpTables/` (explicit regular lookup/calibration files, including exact station export script). It initializes private `system/` before loading configuration; generated config/log/analysis/decoder paths are private, and staged raw/MAT evidence is retained. The wrapper must verify upstream closure, historical eligibility, source/lookup hashes and exclusive ownership before provisioning that workspace. This source interface does not itself authenticate HLD closure or constitute an actual delivery hook. Remote closure remains a separate deployment prerequisite; do not infer it from local queue names. No production activation is authorized.

C014 adds an explicit `unpack_reprocessing_files.sh <station> --canonical-hld ...` branch before any legacy queue scan or mutation. It calls `hld_canonical_transaction.py` and requires an external sealed HLD path, closure JSON, pre-provisioned owner state, fresh external workspace, exact three lookup/calibration files, operational profile/run config, historical and retired identity manifests, and legacy destination path. The owner JSON is version 1 and binds `station`, `route=canonical-step1`, `source_dir`, `profile`, `run_config`, v3 `root`, `legacy_destination`, `historical`, `retired`, and `lookup_dir`; the closure JSON is version 1 with `producer=sealed-hld-v1`, `station`, `route`, `source_path`, `file_name`, `size`, `sha256`, and true `closed`, `exclusive`, `historical_reconciled`. All paths and bytes are checked before a durable intent is written. A completed transaction invokes the real synchronous staged Octave entrypoint, verifies the exact private MAT and closed DAT stage, publishes a no-clobber DAT/hash receipt, then calls the guarded Step1 handoff under the station writer lock. The original HLD is retained. Any failed or interrupted transaction retains its intent and private evidence and cannot be automatically retried; a paused route does not fall back to the legacy queue.

This is an **inactive source adapter**. The closure and historical eligibility declarations are trusted inputs, not evidence generated by this adapter. A live producer must attest close/atomic rename and exact identity through a reviewed authenticated channel, and the historical/retired manifests must cover existing acquisitions, before the route can be deployed. Synthetic transaction tests can verify control flow but cannot establish a valid experimental HLD decode or remote closure. No live schedule, queue owner or production source was changed.


### C015 closeout corrections and scope

The HLD transaction must use the profile's Step 1 YAML run matrix for selection, not the physical run-configuration CSV. The diagnostic dispatcher attempts all five independent plots and calibration QA even when a subprocess fails, logs the individual failure and reports aggregate failure. Both corrections require regression validation. The HLD source adapter is the end of the currently authorized upstream work; real producer closure, valid experimental HLD parity and host cutover remain explicit separate prerequisites, not reasons to extend the source audit into more adjacent systems. Legacy self-trigger/downstream compatibility remains a documented boundary, not a new physics task. No installed jobs or production changes.


## Essential architecture and scope clarified, 2026-12-13

Keep one simple reconstruction path. Direct station DAT, reprocessing HLD through the existing unpacker to DAT, and simulation DAT converge at the common DAT input to Task 0. Producer origin does not select a different reconstruction. Tasks 0, 1, 2, 3, 4 run in order; each retains its own Parquet product(s) in the task-partitioned lake and has its own independently configurable plotting script. The Task 4 fitted and science products remain in the final lake; no automatic deletion, additional reconstruction stages or downstream processing are in scope. Retain the accepted full-group publication barrier; each task generates its own product in sequence, with the completed group exposed to readers after Task 4. Do not add a separate pipeline or change numerical algorithms. QA has exactly two logical input metadata families: task execution observations (currently the existing five task CSVs) and Task 2 calibration records (per-acquisition JSON). QA reads no event payloads, legacy scientific metadata, producer receipts or additional monitoring databases. Its primary outputs are per-file calibration-versus-historical-tendency tables and execution summaries; QA plots are optional and only generated when requested. QA is observational, never a reconstruction gate or automatic reprocessing trigger. Keep existing metadata schemas unless a demonstrated requirement makes a change necessary. Existing upstream deployment prerequisites and working legacy interfaces are separate from this source contract.

Direct DAT delivery is supported through the common explicit sealed-DAT ingress; the actual direct station retrieval schedule has not been connected/qualified for live canonical delivery. The optional HLD source adapter and automatic simulation route have been tested in isolated fixtures; no route has been activated in production. Preserve the existing Stage 0 dataflow and do not require the optional staged HLD decoder for ordinary already-produced DAT. Historical reprocessing may supply a DAT to the same input; do not silently overwrite an acquisition already present in the canonical lake. No new deployment or producer redesign is authorized by this clarification.


### Opt-in physical timing-support deferral

`defer_insufficient_calibration: true` in the explicit Step 1 YAML permits a physical single-acquisition run to archive the specific disconnected timing-graph outcome under that station root's `deferred/<acquisition>/`, with original DAT, private Task 0/1 evidence and a deferral receipt. Task 2 retains its last durably recorded completion fraction below 1 (historical runs may contain -1), and no calibrated or fitted lake products are published. The queue budget counts the attempt; other ready acquisitions can proceed. Default false. No automatic retry, historical calibration substitution, grouped or simulation deferral, or suppression of other errors. Deferred identities are protected against redelivery, including alternate station spelling. Any interrupted deferral retains the working guard; operator review is required. This is a source policy, not production activation.
