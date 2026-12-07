# Stage 1 Step 2 plotting migration preparation

**Preparation only.** Based on audit HEAD `65ff48553ac728036c9c736739a2962e50483f74`. C-015 is still running according to the user. Do not change its inputs, baseline, switches or validation. This isolated preparation branch is not the active audit branch; no new local Codex packet is authorized.

## Scientific ownership

Stage 1 Step 1 reconstructs. Stage 1 Step 2 owns acquisition-local scientific characterization and lake-recoverable plots, via the existing single `lake_to_derived.py` entry point. New compact `stage1_step2_plots.py` renders numerical Step 2 results, without recalculating activity, selecting a different population or calling task executables. No standalone Step 2 plotting CLI is needed. QA consumes available metadata flexibly.

Current repository observations:
- Task 1 has raw/clean channel activation/contagion, channel histograms, T-Q scatter, TT and combination-filter plot blocks.
- Task 2 has extensive calibration-sample, pedestal/crosstalk, strip activation, charge calibration, timing and filter diagnostics. It already imports task2_diagnostic_plots. Not all transient samples are reconstructible from the final lake.
- Task 3 has plane activation, strip patterns, multistrip and Tdiff spatial diagnostics, charge-pair and filter plots.
- Task 4 has filter diagnostics, residuals, fit distributions, projections, efficiency curves and other plots, including task4_diagnostic_plots.
- Task 5 has gate/filter diagnostics and TT plots.
- Six coincidence final_plotters and two self-trigger final_plotters already delegate to final_plotting.py. This is separate from task execution but is not a suitable authoritative estimator as-is: generic matrix rendering uses correlations on numerical nonzero values; generic efficiency rendering can use pass fractions or TT length; generic alias fallbacks can label a different quantity as the requested plot. Fix these semantics instead of wholesale reusing that dispatcher.

## Prepared first migration

The new renderer handles authoritative plane topology counts, migration matrices (including empty combination), strip mask distributions, raw and clean channel conditional activation (optional by TT), track-based x/y/theta/phi curves with existing Wilson bounds and missing bins, robust/overall efficiencies, and fit population counts. It only uses Step 2 result fields. Missing denominator rows remain masked, not zero. No generic plot fallback. Four focused regression tests inspect numerical plotted data and PNG publication. No existing task, driver, cron or config changed here. The renderer is not yet invoked automatically.

## Integration after C-015

1. Read actual C-015 evidence and current active branch. Resolve demonstrated discrepancies, especially retention of historical masks and calibrated hit values in the actual final lake. Review/cherry-pick this isolated preparation commit as appropriate. Do not cherry-pick blindly if scientific schema has changed.
2. Connect plotting to the one Step 2 entry point. Numerical summaries remain independent of plot settings. Use a single Step 2 plot config (families, enable/disable, optional by-TT, output selection). Put per-acquisition PNGs under station STAGE_1/EVENT_DATA/STEP_2/PLOTS/<source_stem>. Separate plotting freshness from numerical freshness (source/analysis revision + renderer/config revision); a plot failure must not invalidate or regenerate valid statistics, and changes in plot settings must not require reconstruction. Keep bounded work per invocation; do not automatically render an entire historical lake backlog. No second cron entry point. Confirm scheduling/retention with existing conventions.
3. Start with Task 1 activation and Task 4 efficiency plots; retire duplicate runtime plotting and numerical production after C-015 equivalence and renderer validation. Keep one saved acquisition, exact decoded table comparison, and plotted arrays versus numerical metadata, not pixel-exact screenshot comparison. Migrate QA and ancillary readers as needed, without preserving arbitrary legacy schema.
4. Next move lake-recoverable rate/TT, strip/plane activation, gate populations, residual/fit quality, charge/time distributions. Read explicitly named event columns, use authoritative activity masks and correct stage-local selection. Calculate histogram counts/edges once where appropriate and reuse them. Do not compute duplicate estimator just for plotting.
5. Calibration diagnostic figures dependent on intermediate fitting samples, rejected raw values, optimizer state or original transient arrays require separate treatment. Keep minimal explicitly enabled developer/debug plots near calibration only when needed, or retain documented sufficient inputs and render later. Never plot final accepted populations as substitutes for unavailable calibration samples. Preserve the existing self-trigger branch's distinct acquisition data; do not assume it reaches coincidence lake.
6. Gradually simplify the main scripts; remove dead plotting imports, duplicated catalog controls, legacy output blocks and standalone final wrappers only after verifying their callers. Historical optional debug tools may remain outside routine reconstruction. Stage 2 time accumulation remains separate.

Validation: active branch CI 47829199520 completed successfully before this preparation; prep branch tests not yet executed at publication. No production or main modifications. Next actor after C-015: ChatGPT, not Codex. The active handover remains untouched to avoid a concurrent write conflict.

## Integration checkpoint

The renderer is integrated in the sole Step 2 CLI; its configuration is `SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/config_plots.yaml`. Numerical results and plotting have independent freshness and attempt limits; `--no-plots` disables plotting for numerical validation. Station outputs are `STEP_2/PLOTS/<source_stem>`, explicit scratch `--output-dir` uses its `PLOTS` child. The plot manifest binds files to the numerical JSON digest and renderer/settings revision. No separate cron or reconstruction invocation.

## Producer cutover

C-015 exact fitted-table numerical comparison succeeded. Task 1 duplicate activation and plot blocks and Task 4 duplicate efficiency publishers were removed in `e409720`. QA steps 5/8 and primary efficiency heatmaps consume native Step 2 rows (`7b5f57d`); CI passed. Required diagnostic TT124/134 selection preserved by `75244f2`, separate from primary metadata groups. Actual lake validation C-016 pending. Historical optional task-specific plotters not all retired; their caller and scientific sample semantics must be checked before subsequent removal.
