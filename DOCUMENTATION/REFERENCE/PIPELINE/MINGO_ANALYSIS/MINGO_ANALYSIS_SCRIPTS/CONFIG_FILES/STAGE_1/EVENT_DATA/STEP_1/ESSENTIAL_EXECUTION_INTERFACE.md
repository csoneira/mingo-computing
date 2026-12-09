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
