# Essential Step 1: minimal execution interface (candidate only)

The scientific unit is one acquisition through coincidence Tasks 0–4. The
runner is the existing guide_essential.py; no new scheduler, shell framework,
calibration mode, scientific output or metadata schema. It accepts a bounded
positive --max-files N (default 1), under one station lock for the invocation.
Each acquisition completes publication and archival before the next is
claimed. Ready files are chosen in lexicographic order; an existing working
acquisition is resumed first. A failure stops the invocation, preserving
working state and unclaimed inbox files. Completed stages can be reused;
partial outputs and duplicate names (including orphan fitted manifests)
require explicit review. No automatic deletion, overwrite or retry of
partial stages. Only ready DAT files atomically delivered by the producer
are eligible. Wrong-station and temporary files remain untouched.

## Central joined-analysis policy

The common `SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml`
is the sole grouping-policy source for the essential guide:

```yaml
joined_analysis_files: 1
joined_analysis_time_tolerance_hours: 2.0
```

The count is the maximum number of distinct acquisitions for a joint
analysis, not the queue-processing limit. The time tolerance will constrain
the inclusive span between the earliest and latest actual acquisition start
times in UTC; do not use modification times or chain adjacent short gaps.
Compatibility of station, run configuration, geometry, effective scientific
settings and source/event identity is mandatory. The historical per-task
join fields are retained for legacy consumers, not read as grouping controls
by the essential numerical configuration loaders.

**Current implementation boundary:** the guide validates this central policy.
Count 1 retains the validated independent path. Count greater than 1 is
rejected by the guide before any acquisition is claimed; automatic joined
scheduling is not yet implemented. Explicit experimental Task 2 can accept
repeated --input-file and corresponding --output-dir pairs with a central
--step1-config policy, fit once and preserve each acquisition's own output.
It requires validated guide-layout originals and Task0/1 artifacts, compatible
geometry/run configuration and effective upstream settings, actual UTC span,
distinct identities and no overlapping intervals beyond a shared boundary
second with distinct measured coincidence records. This is scratch-only and
does not yet implement group restart. Initialization alone is permitted for
a valid policy.
Changing the time tolerance does not currently change independent processing.
The eventual joined implementation must preserve each original source and
event identity, per-acquisition products, and calibration/lineage metadata.
Do not use --max-files as a substitute for joint analysis.

## Isolated candidate cron command

Set the following absolute paths explicitly for the experimental checkout
and external station root. Initialize the new root once using the same Python,
guide, station and path configuration, with --initialize. The root must not
exist before initialization. Supply a real station run dictionary, or the
explicit simulation registry for station 0. No automatic production adoption.

Example cron template (placeholders must be replaced with actual absolute
paths; do not install this template as-is):

```cron
SHELL=/bin/bash
PATH=/usr/bin:/bin
DATAFLOW_PATHS_CONFIG=/absolute/path/to/isolated-path-config.yaml
OPENBLAS_NUM_THREADS=1
BLAS_NUM_THREADS=1
MKL_NUM_THREADS=1
OMP_NUM_THREADS=1
* * * * * /absolute/venv/bin/python -u /absolute/checkout/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/guide_essential.py -s 1 --root /absolute/isolated/station1 --run-config /absolute/run-dictionary.csv --max-files 1
```

Use --max-files 2 or another explicit positive limit to process independent
acquisitions sequentially in a single invocation. The runner's station lock
prevents overlapping cooperating invocations; an already locked station
returns without processing. Keep cron stdout/stderr handling outside the
scientific pipeline. No PYTHONPATH or working-directory dependency is needed.
The existing source crontab and guide_raw_to_corrected.sh are unchanged:
the old guide also handles self-trigger and other historical callers, and its
coincidence CLI is not compatible with the new task CLIs. Do not run that old
coincidence flow on the rewrite. Do not install live cron or migrate upstream
ingest/downstream readers until separately approved. Tasks 5 onward own
secondary calculations and plots.

## Durable products

One fitted Parquet and existing completion manifest per acquisition in
lake/FITTED_LAKE; original DAT, raw trigger partitions and intermediate
products with lineage in completed/<acquisition>; existing calibration JSON
and five per-task CSV files in metadata. No extra metadata or batch report.
A successful batch is just the succession of individually completed
acquisitions. There is no batch-level transaction or cross-file calibration.
