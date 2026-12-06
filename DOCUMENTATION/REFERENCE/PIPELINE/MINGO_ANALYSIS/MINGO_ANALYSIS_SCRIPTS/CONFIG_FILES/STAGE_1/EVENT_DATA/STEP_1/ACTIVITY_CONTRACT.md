# Stage 1 reconstruction activity contract

The production masks use compact unsigned integers. Bit 0 is the least significant bit. A cleared bit stays cleared within the task. Rejected measurements or fit results may remain available in the input and diagnostic columns.

| Task | Representation | Execution order |
|---|---|---|
| 0 | uint64 `pre_column_activity`, `pos_column_activity` | Apply the physical channel mapping, then record finite nonzero measurements. No additional measurement cut. The acquisition topology remains a separate charge-based diagnostic. |
| 1 | uint32 `pre_channel_activity`, `pos_channel_activity` | An endpoint has initial activity if either measurement is present. Coincidence requires both charge and time before evaluating relationships. The self-trigger diagnostic branch carries initial activity forward. |
| 2 | uint16 `pre_strip_activity`, `pos_strip_activity` | Require both accepted endpoints, construct strip semisums and back-minus-front semidifferences, apply calibration, then require finite components, positive calibrated Qsum and the calibrated range gate. Run the existing combination filter on the survivors. The self-trigger branch uses its own safety limits and calibration, with accepted double-ended strip quantities exposed separately from its diagnostics. |
| 3 | uint8 `pre_plane_activity`, `pos_plane_activity` | Any accepted strip establishes initial plane activity. Reconstruct plane time, charge and measured X/Y from those strips, then apply numerical and plane-consistency checks. Convert accepted strip charge to fC late and sum converted charges within accepted planes. |
| 4 | uint8 `pre_event_activity`, `pos_event_activity` | Measure event charge from accepted planes. Use measured X/Y/T for both fits when at least two valid planes are available. Apply event charge bounds and record fit attempts, successes and accepted fits separately. Preserve the measured topology for events with a single plane. |
| 5 | `gate_mask` and `tt_task5_gated` | Apply the existing overlapping gates from effective strip multiplicity and adjacency. Track and event acceptance remain separately available. A rejected event has gated topology 0. |

Plane is the outer ordering at every level. For each plane, the eight channel bits are F1–F4 then B1–B4, matching the existing Task 1 filter bit order. Each channel has two measurement bits in Q then T order. Strip bits run S1–S4 for P1, then P2, P3 and P4. Plane bits run P1–P4. The 64-bit measurement pattern is distinct from the 16-bit diagnostic column topology.

The production topology sequence is `tt_task0_raw`, `tt_task1_clean`, `tt_task2_cal`, `tt_task3_list`, `tt_task4_fit`, `tt_task5_gated`. The latter is exported with the legacy `tt_task5_post` alias while comparison and inference readers migrate. The Task 5 script is `script_5_fit_to_gated.py`. The existing `postprocessed_*.parquet` basename stays in use for new and historical artifacts, so one acquisition keeps one identity in offload and accumulation. Stage 2 accepts either topology column and prefers the canonical name. Its rate, exposure and inference policies are unchanged.

`pos_strip_activity` is the accepted Task 2 population. `pos_strip_activity_in_accepted_planes` is the subset on accepted Task 3 planes. Task 3 strip charge in fC describes the former, and plane charge in fC sums the latter. An unavailable active strip charge propagates as a missing plane charge.

## Calibration and fitting

The Task 2 independent calibration and crosstalk selections retain their own windows, topology restrictions and intermediate masks. Their derived constants are transferred into production. Production strip selection uses positive Qsum above the calibrated pedestal. Crosstalk widths remain diagnostic.

See the per-endpoint source periods, acquisition counts and values in the [historical pedestal medians](../../../../../../../../../PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/PEDESTAL_FALLBACK_MEDIANS.md). Task 4 measurement uncertainty is transformed using `sigma_X = abs(strip_speed) * sigma_Tdif`. The timing model retains its strip propagation offset. Historical Tdif residual columns retain ns units. The [event-filter baseline](../../../../../../../../../PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_4/EVENT_FILTER_BASELINE.md) records the empirical ranges and observed rejection fractions. Task 4 efficiency remains a comparative diagnostic.

## Acceptance at downstream interfaces

Tasks 3 and 4 validate each acquisition's upstream trigger label against its authoritative activity mask before concatenating input files. A missing `tt_task2_cal` or `tt_task3_list` can be recovered losslessly from its corresponding accepted strip or plane mask. A present but contradictory label is rejected rather than being silently normalized from numerical charge or extension columns.

Task 5 validates that upstream masks have their specified unsigned dtypes and valid bits, that the effective strip mask equals the accepted strips restricted to accepted planes, that every accepted plane has a strip, and that accepted events have a plane. The measured `tt_task4_fit` must match the accepted plane mask. The default Task 5 `all_events` gate remains an inclusive row-level diagnostic. Strip topology gates require an accepted event (`pos_event_activity == 1`) and a nonempty effective strip mask. Rejected rows are retained but are not members of the accepted topology gates; the Task 2 and Task 3 masks remain unchanged for diagnostics. This prevents a rejected event or an empty topology from appearing in the one-strip or contiguous-strip populations.

Stage 2 masks its adapted angular and position columns when an explicit `track_fit_accepted` flag is false. The underlying Task 5 values, event topology, charge and exposure remain intact. Historical products without this flag retain their previous interpretation. Rejected or unavailable fits follow the existing invalid-angular-region policy rather than being assigned a physical direction. This is an interface correction, not a change to the rate denominator or acquisition-population policy.

### Accepted numerical values and compact output

Task 4 materializes accepted Task 3 plane observables and Task 2 strip quantities per acquisition, even when diagnostic raw aliases were dropped by compact upstream outputs. Missing accepted columns fail explicitly instead of falling back to unfiltered data. Inactive plane/strip values are zeroed using their respective authoritative masks, and zero-valued accepted coordinates remain legitimate observations.

Task 4 computes native-unit event charge once from the accepted planes and preserves it through the output projection; Task 5 validates that charge against the same plane mask. Missing charge labels can be derived only from accepted planes, never from a fitter-dependent or diagnostic strip sum. Compact Task 4 output retains acquisition routing keys during joined processing, acquisition type when available, the Task 2 accepted strip charge, and available per-strip and per-plane fC quantities. Compact output also preserves available Task 1–3 topology labels, including the separate Task 3 charge classification. This does not switch existing native-unit filters to fC.

### Task 1 activity versus coincidence diagnostics

`filter_task1_tt_task1_clean_pass` now means nonempty accepted channel activity, including single-plane observations. The separate `filter_task1_coincidence_pass` retains the historical multi-plane criterion. The historical `tt_task1_clean_lt_10_rows_removed_pct` is zero because no rows are removed by this topology check; the flagged coincidence and inactive fractions have distinct metadata fields. The post-filter diagnostic re-evaluates the accepted channel population, not the original rejected channels.

### Non-destructive event publication

Every Task 1–5 production artifact must contain exactly the acquisition-local event IDs supplied by its input, in the same order. Existing activity masks are immutable across task boundaries. Joined processing validates every acquisition partition before publishing any of them; the same invariant applies to the two dedicated self-trigger tasks. Newly produced pre/post masks are validated for monotonicity and derivation from accepted upstream activity. A failing invariant aborts publication rather than publishing an incomplete acquisition.

Task 0 retains all syntactically valid parsed records, including dates outside the former secondary date range, and records the range check as a diagnostic. Coincidence and self-trigger routing remain separate; other valid trigger codes are archived in `TASK_0/ANCILLARY/AUXILIARY_TRIGGER_FILES` rather than silently omitted from the parsed record products. Malformed input lines remain in the existing raw rejection log, not fabricated as detector events. The recorded exposure is based on all valid parsed timestamps.

Sparse channels are not grounds for rejecting an acquisition in Task 1. Task 4 does not construct a separate rejected-event dataframe in production, and its late all-zero numerical diagnostic no longer changes any pass state. Fit failures remain represented by the fit flags and reject reason in the original event table. Calibration and diagnostic subsets are temporary populations, not production event selection.

### Local filter masks and self-trigger processing

For Tasks 1–4, `passes_task_N` is mandatory at publication and `pos_activity == pre_activity & passes_task_N` must hold. Reserved bits in the Task 3 and Task 4 filter masks are invalid. Task 0 has no additional measurement filter, so its pre/post measurement activity must be identical. The Task 3 finite-observable check contributes to that task's local mask rather than acting as an unrecorded separate selection. Task 4's `passes_task_4` represents the detector-event filter, while `filter_task4_final_pass` and `track_fit_accepted` retain the fit-specific criteria.

Self-trigger Task 2 defines calibrated strip quantities before evaluating its endpoint safety limits. The limits remove bits from the local strip acceptance mask without overwriting raw endpoint values. The previous numerical-zeroing counters remain zero, with new flagged-measurement counters reporting the affected active endpoints. Cross-plane timing diagnostics use accepted strip time quantities and their masks, including legitimate zero times. This preserves existing safety bounds and calibrated quantities for accepted strips; pre-filter diagnostic spectra intentionally include unfiltered measurements.

### Numerical precision and retention metadata

Task 4 publishes floating-point observables at their computed precision. It does not independently round all columns to four significant digits after filtering; in particular this preserves the event-charge sum of accepted planes across serialization. Tasks 1–5 report row retention separately from the fractions and counts of events with nonzero accepted activity. Legacy row-removal fields in the current production filter metadata report zero actual removed rows, with new flagged-row fields for relevant historical diagnostic names. The legacy data-purity percentage remains the row-retention percentage; it is not an efficiency measurement.

### Atomic local acceptance sequence

Tasks 1–3 publish their local pass mask, post-activity mask and topology labels in a single shared `finalize_component_activity` operation, immediately after the local filter decisions. Accepted observable copies are materialized in the same section. Publication validates the topology and pattern labels against the authoritative mask. Task 2 defines its strip candidate pattern after calibration, explicitly passes the surviving candidate mask to the unified pairwise filter, and uses the final accepted population for the dry-run comparison. Zero-valued differences are not occupancy tests in the production comparison path. Task 3 similarly restricts the post-filter comparison to accepted planes. Task 4 copies the validated measured topology once, before fitting, and never reconstructs it from charge or fitted projections later. Task 5 derives the accepted topology before evaluating its overlapping gates.

### Plotting separation

Task 4 time-series, residual and uncertainty histogram rendering is in `SUPPORT/SHARED_CODE/task4_diagnostic_plots.py`. The entry point retains only thin adapters for runtime plot numbering and publication. Self-trigger one-plane charge spectra are in `selftrigger_diagnostic_plots.py`. Plotting functions receive data and explicit rendering/publication dependencies rather than importing a running reconstruction script. Task 3 before/after plane-observable histograms, detector-pair cut-limit distributions and activation-matrix rendering are in `task3_diagnostic_plots.py`. The histogram populations use finite values selected by the pre/post plane masks, including valid zero coordinates; candidate spectra remain visible even if no value survives. The Task 3 script keeps the runtime publication adapters and filenames. This is an incremental extraction, not a wholesale rewrite of the remaining plotting and calibration diagnostics.

### Raw and self-trigger topology

The charge-only Task 0 topology and the raw charge/QT diagnostic patterns are projections of the measurement mask; they are not additional numerical acceptance filters. The dedicated self-trigger Tasks 1 and 2 use the same local finalization and topology validation as the coincidence path. Legacy helper callers without persisted masks retain historical numerical fallbacks, but when masks exist they take priority, including when a legacy crosstalk argument is provided.

### Filter decisions before accepted observable copies

The coincidence Task 2 calibrated bounds produce local flags only. The unified strip comparison reads calibrated quantities with the surviving candidate mask, so a failed strip cannot participate despite its retained numerical value. Only after the final local mask has been constructed are the accepted `*_task2` columns materialized. Before/after strip and plane comparison plots use explicit candidate and post-activity populations, rather than numerical-zero tests.

### Local acceptance before monitoring

The final Task 2 candidate checks, unified comparison, mask publication and accepted copies form one consecutive reconstruction block. Task 3 similarly completes its finite-plane and pairwise decisions before monitoring. Task 4 completes event and trajectory acceptance immediately after its combined fit quantities are defined. Diagnostic computations can still inspect pre-filter populations using the retained values and explicit candidate masks. Task 5 evaluates its overlapping conditions, publishes `gate_mask`, then derives the readable gate label exclusively from the resulting bits.

### Task 3 topology and activation diagnostics

The Task 2 `topology_task2_strip` label is the 16-bit least-significant-bit-first projection of `pos_strip_activity`. Task 3 validates it per input acquisition (or recovers it if absent) and preserves it throughout publication. It is not a streamer code. The separate nullable `topology_task3_charge` contains four digits in plane order: 0 = inactive, 1 = accepted non-streamer, 2 = accepted above the streamer charge threshold. The threshold may be configured or estimated from the accepted charge population. If neither source yields a valid threshold, the classification is missing and metadata reports unclassified rows instead of false zero-streamer statistics. The historical `plane_charge_topology_code` alias maps to this new charge-specific field.

Initial activation statistics use `pre_plane_activity` and the candidate plane observables; filtered statistics use `pos_plane_activity` and accepted `*_task3` values. Charge thresholds define diagnostic subcategories only, never occupancy. The `cal_strip_pattern` summary projects `pos_strip_activity`, while `list_strip_pattern` projects `pos_strip_activity_in_accepted_planes`. A plane rejection changes the second summary but does not mutate the first. The per-plane `active_strips_P*` labels used to construct plane observables describe the incoming accepted strips, not the post-plane-filter subset.

Previously published Task 3 artifacts may contain the legacy four-digit charge code in the overloaded `topology_task2_strip` field; this is not a valid 16-bit strip pattern. Reconstruct the affected Task 3 products from validated Task 2 input for the corrected schema. Numerical cut thresholds and row retention are unchanged.

### Numerical and diagnostic modularization

The Task 2 entry point delegates numerical estimators to `SUPPORT/SHARED_CODE/task2_calibration_estimators.py`: derivative/histogram pedestal estimates, truncated shifted-gamma and sample-weighted logistic CDF fits, and the unbinned top-hat/softplus timing fits. Configured histogram thresholds and the gamma fit limit are explicit parameters. The derivative estimator returns missing offset and a diagnostic status if no derivative crossing is found; the histogram estimator preserves original bin indices and does not join runs across excluded maximum-count bins. These corrections affect the retained legacy pedestal estimator when its edge cases occur, not the production crosstalk median fallback policy. The fitting models, normal numerical parameters and configured cuts are otherwise preserved.

Task 2 activation statistics are in `task2_activation_diagnostics.py` and the five new strip/input-output, pair-limit, calibration-sample and activation/streamer renderers are in `task2_diagnostic_plots.py`. The initial production activation snapshot is now calculated after calibration, using `pre_strip_activity` and `*_cal`; the filtered snapshot uses `pos_strip_activity` and `*_task2`. Both snapshots use the calibrated native-charge convention; their automatic streamer thresholds are independently estimated from the selected populations. Earlier raw-charge initial snapshots are not directly comparable. Occupancy is independent of the value of an observable, and the temporary calibration-subsample selections retain their own criteria. Plotting functions return figures; the entry point owns saving, closing and runtime configuration. The calibration-sample renderer receives already-selected temporary samples rather than applying selection itself.

Task 4 detached and TimTrack numerical kernels are in `task4_fit_kernels.py`. The detached kernel receives strip length and propagation slowness explicitly. Existing normal-equation accumulators, solver scaling, covariance, leave-one-out calculations, convergence criteria and combined fit estimates are independently importable. Empty or non-vector solver right-hand sides are rejected as invalid. The synthetic fit-closure tests now import the production kernels directly rather than compiling copies of their source from the executable script. No detector geometry, fit weighting, numerical selection threshold, event identity or acceptance policy has been changed by the extraction.

This is an incremental refactoring. The current Task 2/4 entry scripts are still large; remaining inline calibration/fit orchestration, plot generation, and publication logic require separate review. Scientific regression checks are not a substitute for a representative full-pipeline acquisition replay.

## Historical compatibility

Task 1 can recover measurement activity from complete historical Task 0 measurements. Task 2 can recover a historical coincidence endpoint population from the original measurements plus the Task 1 pass bitmask. Task 3 requires the authoritative Task 2 strip mask and accepted numerical columns because older Task 2 outputs can have discarded single-plane information. Task 4 requires the Task 3 plane mask and measured X. Task 5 requires the activity propagated through Task 4. Rebuild only the affected acquisitions from the first missing boundary. Existing production data remain available to historical readers.

## Isolated acquisition replay

The same station 1 acquisition, `mi0126317171353`, was read from copied data at the PR baseline `6fee2b6` and on the development branch. Both coincidence replays retained the same 12,137 event IDs through all six tasks and the same recorded acquisition interval, 2026-11-13 17:13:52–17:29:48 UTC. The refactored self-trigger chain retained all 54,347 rows, recorded stage provenance 0–5, and preserved 49,443 single-plane observations. Only 774 were fit-eligible. The baseline self-trigger product reached Task 2 and its shared handoff was rejected by the old station-name parser.

| Coincidence observable | Baseline | Refactored |
|---|---:|---:|
| Successful direct endpoint pedestal fits | 31 | 26 |
| Median of those direct fit centers in native charge units | 91.1209 | 91.0939 |
| Single-plane rows after Task 2 | 0 | 3490 |
| Single-plane rows after Task 3 | 10 | 3494 |
| Single-plane rows after Task 5 | 4 | 3494 |
| Converged TimTrack rows | 8546 | 8561 |
| Median finite combined slowness in ns/mm | 0.003573 | 0.003575 |
| Median event charge in native charge units | 33.47 | 35.71 |
| At most one effective strip per plane gate | 12137 | 11113 |
| Any nonadjacent effective strip configuration gate | 0 | 99 |
| Final parquet bytes | 12270402 | 12810723 |
| Sum of Task 0–5 wall times in seconds | 31.61 | 29.67 |
| Largest single-task peak RSS in KiB | 712896 | 705860 |

In the refactored coincidence replay, pre-to-pos activity counts were 212539→212539 measurements, 101252→89730 channels, 40451→25062 strips, 23980→23975 planes and 12055→12055 events. Calibration fits retain their specialized selection logic. The changed Task 1 accepted channel population can change which input measurements reach those selections. The baseline classified every row in the one-strip gate because its downstream strip representation did not reflect the accepted strip population. The refactored result uses the propagated mask, excluding strips from planes rejected by the plane filter.

The replay covers one acquisition and demonstrates the interfaces and event conservation. It does not characterize all stations or certify detector performance. Runtime and memory are single-run observations.


## Empty trigger populations and recorded coverage

Task 0 records an acquisition envelope separately for each trigger population. It includes the source acquisition basename, population, number of recorded rows, coverage basis and intervals. An acquisition with parsed records in one population supplies recorded coverage for its empty sibling. A raw file without parsed observations cannot establish coverage by itself.

Tasks 1–5 validate the empty population's envelope, acquisition coverage and upstream generations before emitting typed empty reconstruction artifacts. Both the coincidence and self-trigger paths advance stage provenance and report zero input and output rows. Calibration and fitting estimators require observations and do not run on this path. Nonempty inputs with no accepted measurements follow ordinary reconstruction and retain their event rows and identities. Older empty artifacts without an envelope need a replay from Task 0 using the original acquisition.

Stage 2 reads recorded coverage independently of accepted counts. An exposed bin with no accepted events has zero rate. When inputs share acquisition intervals, their coverage contributes through the existing interval union. This coverage is derived from recorded timestamps with acquisition timestamp resolution and measures neither physical DAQ live time nor detector dead time.

## Recorded events without accepted channels

A nonempty acquisition with authoritative Task 1 `pos_channel_activity == 0` on every row is not an empty recorded population. There are recorded events and recorded exposure, but no accepted endpoint observations from which strip, plane or track observables can be estimated. The normal Task 2 coincidence calibration selection previously failed on this population. The narrow observation-free path in `SUPPORT/SHARED_CODE/empty_acquisition.py` now applies only to a validated nonempty acquisition with zero accepted channel activity, and propagates an explicit `acquisition_state = valid_no_accepted_channels` marker through Tasks 2–5. It requires the acquisition envelope, recorded interval coverage, upstream generations, typed masks and consistent upstream activity transitions. Historical inputs without authoritative activity take the ordinary path; inputs with authoritative zero activity but no valid envelope require reconstruction from the acquisition.

The Task 2 coincidence and dedicated self-trigger scripts publish every recorded event with unchanged event IDs, order, timestamps, trigger code and upstream masks. They bypass calibration application/estimation and emit typed zero inactive strip values and masks. The zero numerical placeholders are not calibrated observations or inferred constants; `task2_calibration_status = not_attempted_no_accepted_channels` distinguishes the bypass from fitted calibration. No calibration-fit products or observation-dependent diagnostic figures are manufactured. Task 3 similarly publishes zero accepted plane activity and inactive numerical placeholders, preserves the strip topology and leaves the unavailable charge classification missing rather than deriving a streamer threshold from no observations. Task 4 materializes the accepted plane/strip interface, records zero detector event activity and event charge (empty sum), false fit lifecycle flags and missing fit coordinates/uncertainties; `task4_fit_status = not_attempted_no_accepted_channels` records the bypass. The local pass masks for bypassed stages are zero because no local component was tested/accepted. All transitions remain consistent with the accepted upstream masks.

Task 5 evaluates the actual configured overlapping gate expressions on this population. With the checked-in gate configuration, all recorded rows belong to the inclusive `all_events` diagnostic (bit 0) but none belong to accepted detector topology gates; `tt_task5_gated` and its legacy alias are zero. Do not equate gate membership with detector acceptance. Stage 2 accepted-rate contributions use the configured accepted output groups and recorded interval union, independently of the inclusive row-level gate. No DAQ live-time estimate is created.

The exceptional path retains the typed scientific handoff and original columns instead of attempting the normal compact/full diagnostic projection when estimators were not run. Execution metadata records equal input/output and retained counts, zero active and all inactive counts, and the explicit bypass state. A later rerun with accepted channels must follow ordinary reconstruction; this path does not authorize applying unavailable calibration constants to active measurements. The case where nonzero accepted channels exist but the calibration sample is insufficient remains separately unresolved. Consumers of historical calibration CSVs must not mistake old estimates from another reconstruction generation for new estimates; bypassed acquisitions do not publish fitted calibration rows.

Synthetic tests exercise both trigger populations, including rejected nonzero raw measurements, typed Parquet round trips, row conservation, invalid envelope/mask rejection, and exposure/count separation at the accumulation-kernel boundary. Actual local Tasks 0–5 and Stage 2 replays are required before declaring the new path production-validated.

## Task 2 calibration metadata identity

A calibration CSV is a history of estimator outputs, not the current calibrated artifact. Acquisition basename and even execution timestamp are not a sufficiently strong identity for a reconstruction generation. Normal coincidence Task 2 now reserves one generation ID before writing linked metadata and reuses it in the published Parquet's Task 2 provenance. New execution and calibration CSV rows carry `task2_generation_id` and `task2_calibration_metadata_policy`. The latter is `write_if_enabled` when the existing write condition requests calibration metadata, otherwise `no_new_measurements`. This policy is a declaration of write intent, not proof that metadata output is enabled, that publication succeeded, or that each estimator converged. The exact numerical field set, write condition, calibration constants and cuts are unchanged. Generation identifiers are run-specific provenance, excluded from numerical comparisons.

Empty and wholly inactive Task 2 publications bind their execution metadata to the actual published Parquet generation and set policies `not_attempted_empty_population` and `not_attempted_no_accepted_channels` respectively. They emit no fabricated calibration CSV row. The dedicated self-trigger Task 2 records `configured_selftrigger_calibration` when applying its configured matrices; it does not thereby create a new coincidence calibration measurement. The Task 2 policy is carried in the artifact attributes, including downstream provenance. Historical rows are retained and may lack generation identifiers.

For analyses that require calibration metadata belonging to a particular artifact, use the generation-bound selector in `SUPPORT/SHARED_CODE/task2_calibration_metadata.py`. Only one row matching acquisition basename and the artifact's explicit generation ID and policy can be used. An absent row, a historical row without the generation ID, or a no-measurement policy cannot satisfy that contract. A duplicate exact match or inconsistent policy fails explicitly. Do not select the newest row by basename for an artifact-dependent calculation. For historical analyses of estimator measurements, old rows remain legitimate historical observations; their association with a currently published artifact is unknown. A CSV row written before a failed artifact publication is not proof of a current generation: the published artifact is authoritative. There is no transactional cross-file guarantee.

Existing comparison and monitoring consumers that select the latest historical calibration row are not all migrated by this change. In particular, artifact-dependent crosstalk-threshold comparisons require separate migration; historical timeline tools must label their historical semantics. See [calibration metadata provenance audit](CALIBRATION_METADATA_PROVENANCE.md). The insufficient-statistics case with accepted channels remains unresolved.

## Joined analysis contract

The single-acquisition guard remains active. A future joined mode should partition events using the stable acquisition identity and trigger population before selecting per-acquisition geometry or calibration. Any explicitly pooled estimation would need to record its input membership and effective constants alongside per-acquisition metadata. Each partition must retain its event order, source timestamps, recorded intervals and stage provenance. Exposure can be combined by interval union at the consumer, while event counts and per-acquisition scientific statistics must be published once per partition. Shared diagnostics belong under a separate group identifier. Before the guard is lifted, a replay should compare individual and joined partitions, including an empty branch, an overlapping recorded interval and different effective calibrations.
