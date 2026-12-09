# Essential Step 1: minimal execution interface (J-003 candidate)

> **J-006 superseding contract (2026-12-09):** [Task-local Parquet lake](ESSENTIAL_TASK_LAKE_DESIGN.md) is authoritative for persisted schema, paths, residual sidecar, quality and column roles. The following historical schema descriptions are J005 baseline material; they do not prescribe current output widths, paths or inherited activity. Scientific algorithms otherwise remain unchanged.

This supersedes O004/J002 manifest-based execution interfaces. The experimental guide consumes only ready DATs delivered atomically to the station inbox. Tasks0–4 perform their scientific work, write Parquet, and exit. Only necessary explicit configuration and input tables are read. Task2 writes actual calibration JSON; explicitly selected file mode is the only calibration metadata read. No routine completion/identity manifests, acquisition hashes/generations, custom Parquet attrs, prior report reads, or auxiliary diagnostic files. The original source and all three Task0 trigger partitions are retained.

## Configuration and grouping

Common config_step_1.yaml:

```yaml
joined_analysis_files: 1
joined_analysis_time_tolerance_hours: 2.0
```

The guide selects up to count ready filenames in chronological order, same station and compatible configured run regime, with inclusive span of encoded starts <= tolerance. Dates are interpreted as year/day-of-year and clock fields; no mtime, event contents or metadata used for selection. This is filename proximity, not verification of true acquisition intervals or record uniqueness. Exact duplicate encoded timestamps in the ready queue are rejected. No adjacent-gap chaining. A smaller compatible group, including one member, is valid. --max-files caps total processed per invocation; defaults to count. Task2 checks the selected group again and fits pooled row-aligned numerical arrays once, preserving each member separately. Joined station0 is rejected pending validation. Physical run dictionary is explicit, station0 registry explicit. Station2 mapping and Task2 geometry use the same filename-date configured regime; missing exact regime is an error.

Common config_physics.yaml supplies c=299.792458 mm/ns, propagation factor=0.666666667, strip length=300 mm, narrow/wide conductors=63/98 mm, gap=1 mm. Task2 resolves longitudinal positions once per acquisition; z1,z2,z3,z4 are ordinary float64 columns, normalized to z1=0 mm, finite strictly increasing and homogeneous. Tasks3/4 consume these columns and the common physics file, not run dictionary/geometry metadata. The J-005 compact default schemas are 75/81/90/46/83 columns (75/81/154/174/214 with both optional flags). The three acquisition-level exposure fields are excluded at all stages. One mixed-rule forward matrix and uniform activity names, six track parameters and actual TimTrack Cartesian residuals (tim_res_{x,y,t}_{p}, tim_ext_res_{x,y,t}_{p}, p=1..4; X/Y mm, T ns); all plane X/Y/Z/Tsum and Qsum retained. See [exact column lifecycle](ESSENTIAL_COLUMN_LIFECYCLE.md). Set keep_previous and keep_ancillary in common config_step_1.yaml (both false by default); guide forwards them to relevant tasks. Historical 276-column products remain readable through the historical adapter, not as a fallback for new reconstruction.

Task2 default all-make mode retains the existing estimator sequence and private fit support. To reuse, set all five existing mode keys (charge_side, charge_front_back, q_dif_t_dif_correction, time_calibration, time_dif_calibration) to file and essential_calibration_file to an explicit compatible JSON path (absolute or relative to the Task2 config directory). No mixed modes or implicit fallback. The selected file must match station, configured regime, geometry and application policy; same correction sequence, no estimators. In both modes write actual calibration values and fit provenance with member names and mode. The shared fitted payload is repeated per acquisition so each can be selected explicitly for reuse. Preserve established numerical parameter/filter CSV precedence, including legacy-named plot parameter CSV settings consumed scientifically; do not run plots or load plot products.

## Isolated invocation

Initialize a new external station root with the absolute venv Python and guide path, -s 1 --root /absolute/scratch/station1 --initialize. Root must not exist; its parent must exist. Then run:

```sh
/absolute/venv/bin/python -u /absolute/checkout/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/guide_essential.py -s 1 --root /absolute/scratch/station1 --run-config /absolute/run-dictionary.csv
```

Use --step1-config for an explicit scratch grouping policy, --physics-config for an explicit physics YAML, --task2-config-dir for a scratch Task2 configuration including reuse mode. Station0 requires --simulation-registry instead of --run-config. For all five principal scripts, --input-file and --output-dir are explicit; Task2 supports repeated corresponding pairs and --calibration-dir. Task4 now writes to --output-dir only; guide owns fitted publication. No path-config environment override should be required for the new path.

## Safety and output

Station-specific empty initialization sentinel, station lock, inbox, working, completed, metadata and lake/FITTED_LAKE. Each task publishes its Parquet atomically. Guide checks expected product existence and exit status; no reread of products or reports. Fitted files are published using no-overwrite hard links, then working acquisitions renamed into completed. Same filesystem required. No group-wide transaction: interruption may leave partial publication, and any working entry blocks further processing until explicit review. Never automatically delete, overwrite, recover or retry. Duplicate published filenames rejected before claim. No automatic production adoption.

Metadata contains only calibration_<acquisition>.json and task_0.csv through task_4.csv, append-only acquisition/execution_date/completion_fraction observations. Completion fraction describes execution, not physics acceptance. All original DAT and intermediate products remain under completed/<acquisition>. No source.json, complete.json, fitted sidecars or routine rejected-lines log. Malformed counts may appear on stderr. Historical Task5 adapter remains available only for historical products. Compact fitted validation is supported; current Task5 consumer explicitly rejects the new compact schema pending migration of its configured gates and scientific inputs. This is a production blocker, not a legacy fallback.

J-004 stopped before test collection due to an incorrect guide-test path; J-005 is the replacement validation packet and remains unvalidated until executed. Do not modify production checkout, main, existing cron, upstream ingest or live services. No additional science, plots, or other station/simulation real replay within J-005.
