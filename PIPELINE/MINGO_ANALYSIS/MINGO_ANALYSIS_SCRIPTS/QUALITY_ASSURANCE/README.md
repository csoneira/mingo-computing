# Quality Assurance Reanalysis (QAR)

One read-only analysis, one YAML configuration, two CSV tables and optional
plots. This is not a reconstruction stage or an automated retry/cleanup service.

Inputs: the explicit station root's `metadata/task_0.csv` through
`task_4.csv`, and `metadata/calibration_*.json`. No event data, Parquet
publication checks, legacy summaries or working/completed directory scans.
Execution states are metadata observations, not proof of publication.

Run from repository root (substitute initialized external paths):

```bash
python -m PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration \
  --station 1 --root /absolute/station1 --output-root /absolute/qar
```

Optional `--config` selects a criteria YAML; `--plot-family qf_pedestal`
requests a plot of the same table values and limits. Default: tables only.

- `station_N_execution.csv`: latest execution state per acquisition/task,
  with calibration record status. -1 failed, 0 started, 1 completed.
- `station_N_calibration.csv`: per-acquisition parameter values, earlier
  comparable reference median/count, difference, selected rule, limits,
  parameter judgment and aggregate acquisition judgment.

Reference fits are finite, independent make-mode groups with complete,
  mutually consistent member JSON and recorded successful Task 2 execution
  for every member; the latest member must predate the assessed acquisition.
  Comparability uses recorded station/configuration/geometry/conventions and
  parameter definition (including polynomial basis/domain when recorded).
  File-mode applications do not contribute independent fits. An incomplete
  group or a missing/failed Task 2 state cannot pass. This does not independently
  establish that execution and calibration came from the same retry, since
  the JSON has no execution-attempt identifier.

`config.yaml` selects `ignore` (omit family), `plot_only` (descriptive
  table, available to an explicitly requested plot), or `quality` (judgment,
  also available to plot). Quality requires one tolerance: absolute in the
  parameter's units or percentage of the absolute historical median. Limits
  are inclusive; a zero relative reference is unassessed. Minimum reference
  count refers to independent fit groups. Missing/nonfinite values, unavailable
  or insufficient history and incomplete records cannot pass. A file fails
  if any selected parameter fails, passes only if all selected parameters
  pass, otherwise is not assessed. Default configuration selects no numerical
  cuts; the illustrative minimum count is 8, not a validated acceptance policy.
  Choose actual criteria before interpreting pass/fail.

Outputs are observational. No data are deleted, modified, moved or admitted
  for reprocessing. Retired historical QA and retry mechanisms are not QAR.
