# Canonical Step 1 source operations boundary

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

## Independent diagnostics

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

`QUALITY_ASSURANCE/step1_calibration.py` reads only Task 2 calibration JSON
and publication filesystem metadata (all eight archive/lake links). Its output
has six stage fit inventories, pooled fit-group deduplication and
`not_assessed` status. Pooled member records must agree. File-mode records
are application groups, never new independent fits; the saved fit origin
is unresolved in the existing Task 2 record schema. It never reads event
payloads, invokes reconstruction, sets quality thresholds or reprocesses.
It can be run hourly using `cron_run_logged.sh` with an explicit station root.

Example commands for an **isolated** station root, to be scheduled only after
separate operational authorization:

```bash
guide_raw_to_corrected.sh --station 1 --root "$STEP1_V3_ROOT_1" --run-config "$RUN_CONFIG_1" --minimum-free-bytes "$RESERVE_BYTES_1" --sealed-dat "$CLOSED_DAT_1" --confirm-exclusive-source
python3 -B -m PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_latest --task 4 --station-root 1 "$STEP1_V3_ROOT_1" --output-root "$STEP1_PLOT_ROOT"
python3 -B -m PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration --station 1 --root "$STEP1_V3_ROOT_1"
```

The existing `cron_run_logged.sh LOG -- COMMAND...` wrapper captures both
streams, preserves command exit status and writes `CRON_STATUS`. A future
template must stagger or sequentially dispatch plot tasks under the existing
resource gate and diagnostics lock; ingestion needs exactly one closed-file
owner. The source run matrix still has `enabled: false` and stations 3/4 have
empty task lists. Those lists apply only when the filter is enabled; no
profile is activated by this source change. A source-level station 3/4 config and ingress fixture passed;
there is no real acquisition replay for either station. Do not equate this
with host readiness.

## Legacy consumers and cutover prerequisites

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
