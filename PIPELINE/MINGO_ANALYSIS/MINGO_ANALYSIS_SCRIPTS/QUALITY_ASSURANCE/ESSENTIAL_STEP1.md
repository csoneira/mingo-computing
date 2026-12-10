# Essential Step 1 QA (explicit isolated mode)

The legacy QA orchestrator reads completed legacy product metadata and uses its
own statistical reference and reprocessing rules. It does not consume the
essential guide's station root automatically. Do not point legacy QA or the
legacy scheduler at an essential lake.

For one explicit initialized, completed essential station root, run:

```bash
python PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/QUALITY_ASSURANCE/orchestrate_quality_assurance.py \
  --mode often --stations 1 --essential-root /path/to/essential/station1 \
  --essential-output-dir /path/to/fresh/qa
```

The output must be fresh, external to the checkout and disjoint from the
station root. The reader obtains a shared lock on the guide's existing lock
file, validates the completed archive/lake inode pairs and refuses a busy,
interrupted, empty or inconsistent snapshot. It never writes to the station
or legacy QA trees. The source guide's five execution CSVs must each have one
start and one matching success row for every completed acquisition. The
execution timestamp is the recorded task start, not an elapsed duration.

The report contains Tasks 0–4 status and activity CSVs plus a Task 2
calibration CSV. Each status/activity row represents a completed coincidence
acquisition; Task 0 additionally counts the self-trigger and auxiliary
partitions. Activity counts are popcounts of each task's own PRE/POS masks,
and retention is POS/PRE, undefined when PRE is empty. Task 4 track acceptance
is distinct from detector POS. Calibration matrices and group membership are
read from the actual Task 2 JSON, with one row per calibration group rather
than treating joined members as independent fits. The original JSON remains
the authority for detailed fit coefficients and provenance.

The reader checks exact event identity/order, predecessor POS-to-PRE
projection, local mask/schema contracts, Task 0 disjoint population identities,
Task 4 fitted/science validation and calibration group/geometry consistency.
The final qa_manifest.json identifies a completed report. These are structural
and scientific-observation checks, **not** legacy statistical quality
classification, exposure/rates, efficiency, or reprocessing authority.
No old QA threshold is silently reused. A later scientific contract must
explicitly define and validate statistical reference rules and further
calibration coefficient/provenance tables before any production routing.
