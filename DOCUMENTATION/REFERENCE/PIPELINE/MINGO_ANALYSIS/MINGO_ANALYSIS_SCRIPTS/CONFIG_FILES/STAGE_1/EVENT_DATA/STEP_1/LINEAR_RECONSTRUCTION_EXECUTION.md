# Primary Step 1 architecture: linear reconstruction execution

**User-directed priority, 2026-12-07.** The central problem is the shape and scientific clarity of the actual Task 0–4 entry points, not the number of columns or creation of another framework. Schema reduction follows from the simpler flow. This contract supplements [the hierarchical activity matrix](HIERARCHICAL_ACTIVITY_CONTRACT.md) and supersedes competing implementation priorities. Both coincidence and dedicated self-trigger paths obey it.

## The principal script

The normal processing path must visibly follow the sequence below, with domain-specific function names and explicit inputs/outputs. It is not sufficient to wrap the current thousands of lines in an opaque run_task function.

```python
# Conceptual target, not a new universal API.
events, context = load_input()
pre = infer_activity(events)         # OR projection of prior accepted mask
magnitudes = calculate_magnitudes(events, pre, context)
conditions = build_local_mask(pre, magnitudes, context)
pos = pre & conditions              # the single authoritative local decision
save_product(events, magnitudes, pre, conditions, pos, context)
# exit
```

Task 0 initializes the mask after physical mapping, with identity acceptance (no added measurement filter); acquisition routing is not a detector cut. Tasks 1–4 use the pure shared OR projection. Local reconstruction prerequisites can determine where it is mathematically meaningful to calculate a magnitude; they are represented in the local condition mask, not in the OR projection. Never invent a magnitude for an incomplete input or infer occupancy from a numerical zero. Relational filters may require transient candidate subsets and ordered evaluation; these do not overwrite pre or publish a second authoritative decision. A final condition mask must explain the accepted pattern exactly. Earlier accepted masks are immutable. Rejected rows are retained; output quantities and masks follow existing validity conventions until a separately validated change.

| Task | Input-pattern construction | Magnitudes | Local condition mask | Product |
|---|---|---|---|---|
| 0 | Finite nonzero mapped measurements | Mapped recorded Q/T | Identity | Raw acquisition streams |
| 1 | Q OR T | Channel Q/T, needed relational quantities | Coincidence Q AND T, configured channel conditions; self-trigger policy separate | Cleaned channels |
| 2 | F OR B | Double-ended semisums/differences, charge/time calibrations and slewing | F AND B, calibrated validity/ranges and strip relationships; self-trigger safety separate | Calibrated strips |
| 3 | OR of four strips | Plane X/Y, Q/T, physical charge | Reconstructability, finite values and plane relationships | Listed planes |
| 4 | OR of four planes | Event charge and eligible track fits | Detector event conditions; independent track-fit conditions remain separate | Ungated fitted events |

## Removal and extraction policy

1. Remove dead operations and obsolete options; audit actual dependencies before deleting. Eliminate equivalent computations at their origin, not merely after publication. Do not retain hundreds of columns as convenient mutable scratch variables.
2. Keep the principal computation explicit. Extract only coherent mathematical kernels, calibration estimators, local-condition evaluation and essential I/O with explicit arguments; avoid globals, giant context objects and hidden filtering inside plots. Do not replace a monolithic entry point with a monolithic helper.
3. Move diagnostic plots, distributions, topology migrations, conditional activation matrices, efficiency and independent studies to Step 2 if their exact populations, quantities and provenance are recoverable. Calibration estimation, necessary calibration provenance and irrecoverable calibration support diagnostics remain until there is an equivalent alternative. Operational progress, routing, exposure and safe publication are not optional secondary analyses.
4. Save the minimal scientifically sufficient reconstruction product and exit; normal reconstruction must not launch secondary analysis or recompute the same filters for reporting. Debug modes may be separate explicit invocations. No arbitrary line-count or column-count target.
5. For each task, compare the pre/post execution flow, identify what was eliminated, what is still required, and why. Use exact scientific replay on an isolated acquisition with saved baselines, plus unit tests for partial patterns, legitimate zeros, local masks and exceptional paths. No production modification or main merge.

## First bounded implementation (validation pending)

The first change was prepared independently of active C-025 and the earlier lean fitted alias staging branch. After C-025 completed successfully, the exact source changes were integrated into the active development branch. The alias projection branch remains deferred. It normalizes the OR entry point in coincidence/self-trigger Task 1, infers Task 2 and Task 3 activity before calculating their magnitudes, and infers Task 4 event activity before fits. It reuses Task 2 paired strip support instead of recalculating it per endpoint, and replaces duplicated Task 1/3 offender/validity mask loops with one pure, index-aligned condition-mask builder. It deliberately publishes early-inferred masks at their old column positions to preserve existing schemas during the flow refactor. The Task 4 final filter still contains its local condition and publication operations together; separating those is a subsequent bounded step. No claim that the principal scripts already meet the target. Existing active scientific and monitoring operations remain for the next elimination audit.

Measured source at staging base: Task 0 799, Task 1 5,651, Task 2 13,819, Task 3 7,077, Task 4 5,171 split lines. Task 2 input projection previously occurred near line 11,931 after calibration; Task 3 near 5,795 after plane reconstruction; Task 4 near 3,304 after fits. Task 1 already inferred its pre-mask before local checks near 4,159. These line counts are descriptive, not optimization metrics.

C-025 evidence has been independently reviewed: both real Task 2 replay tables differ only in the two intended activity/condition masks, with exact accepted observables. The next packet prioritizes the normal-flow audit of Task 2 and Task 3 before fitted-file alias work, compiles changed entry points and runs existing activity/strip/plane/fit and new local-condition tests. Compare exact ordered schemas, accepted masks, numeric outputs and diagnostic metadata on matching saved task-specific inputs; use a C-025-consistent reference for Task 2. If Task 2 has not validated, resolve that first. The next major simplification is removal/migration of unnecessary operations between inference and save, not more storage adapters. Preserve the latest continuation and prepare a bounded validation packet before Codex runs.
