# Legacy task-by-task FILEvFILE studies

These are the older standalone comparisons organized one observable at a time. They are preserved for their configurations, figures/code history, and reproducibility; new work should use [`../TASK_BY_TASK_COMPARISON/`](../TASK_BY_TASK_COMPARISON/README.md), which compares multiple observables, triggers, gates, and simulation files in one configured workflow.

The legacy folders are grouped by source task:

- `TASK_2/FILEvFILE/`: raw strip charge and timing comparisons.
- `TASK_3/FILEvFILE/`: calibrated strip and listed plane comparisons.
- `TASK_4/FILEvFILE/`: fitted or reconstructed event observables and correlations.
- `TASK_5/METADATA_COMPARISON/`: trigger-rate metadata comparison.

Each study keeps its script and config together. Run an individual script from the repository root if you need to reproduce that historical comparison. These scripts are not used by the unified runner.
