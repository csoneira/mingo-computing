# Read-only completed lake diagnostics and calibration comparison

> M-001 extension: [correlation matrices](ESSENTIAL_CORRELATION_DIAGNOSTICS.md) and [multistation dispatcher](ESSENTIAL_MULTISTATION_DIAGNOSTICS.md) supersede earlier fixed plot inventories, Task4 topology prohibition in explicit topology mode, and no-dispatcher statements. A001R passed; root CONTINUATION governs M001. No live scheduling.

User-directed independent scientific consumer. Integrated after J006 scientific acceptance at 69b39a107c4137facd98e71bff59bf890e6e3c06. Ancillary execution validation remains pending A-001. No change to Task0–4 scripts, guide, numerical kernels, reconstruction configuration, main or production. No local execution claimed. This package is not imported or invoked by reconstruction; its only scientific code dependency on reconstruction is the existing pure mixed projection and measurement ordering. Independent invocation avoids synchronous latency or failure coupling, but shared CPU/disk/memory contention is possible; schedule outside heavy reconstruction or impose separate resource limits before operational use.

## Source and plot scope

Reviewed all five byte-preserved legacy task scripts: Task0 plot_debug_histograms; Task1 channel combination filter and debug histograms; Task2 plot_task2_strip_activation_before_after, _plot_task2_qt_sum_dif_histograms and relative timing/charge diagnostic families; Task3 plot_task3_plane_activation_before_after and plane combination filters; Task4 residual and core-variable histogram families. The first implementation re-expresses their recoverable scientific intent rather than copying monolithic plotting/runtime state. It is not a pixel-equivalent reproduction. Private intermediate samples, legacy fitter disagreement, streamer classification and individual sequential cut details are not reconstructed or fabricated.

Exactly five independent entry points, one per task. No omnibus plot command or execution dependency between plotters. Each writes to its own fresh external output directory:
- plot_task_0.py: raw_<acq>.parquet only by default; optional --population selftrigger_raw or auxiliary selects that population instead. Local activity, raw_endpoint_charge.png and raw_endpoint_time.png (front/back common bins).
- plot_task_1.py: cleaned_<acq>.parquet only. Local channel activity and channel_q.png/channel_t.png on authoritative channel PRE/POS support.
- plot_task_2.py: calibrated_<acq>.parquet only. Local strip activity, plane_combinations.png (computed projection), strip_qsum/qdif/tsum/tdif.png (common PRE/POS bins).
- plot_task_3.py: listed_<acq>.parquet only. Local plane activity, plane combinations, plane_charge_and_hit_maps.png.
- plot_task_4.py: fitted_<acq>.parquet and fitted_science_<acq>.parquet only. Local detector activity, track_distributions.png, track_quality.png grouped by nominal NDF, reduced only for NDF>0; timtrack_res.png and timtrack_ext_res.png and residual_summary.csv (n, median, MAD, RMS). Exact event_id alignment between Task4 primary and science. No plane-mask inference, no reading Task3 to stratify tracks or validate residual plane support; the explicit cross-task audit is separate. Not a calibrated goodness-of-fit probability or intrinsic-resolution claim.

Every task also produces its own activity_before_after.png and activity_counts.csv (conditional retention, not intrinsic efficiency). Common plotting helpers are stateless and import no execution entry point. All eight archive/lake links are checked by stat only for the existing acquisition-completion barrier; actual Parquet reads are restricted by the reader's task scope. Calibration JSON access is disabled for task-scoped views. No plots on incomplete inputs, no refitting, no data change.

CompletedAcquisition requires station v3 marker, full eight lake/archival file pairs with same inode, regular non-symlink paths, no working/.publishing guard before/after selection or reads. Uses explicit acquisition name, column-projected Parquet reads and event_id alignment with exact population and available identity agreement; validates local packed masks, without reading the predecessor or successor. Adjacent projection validation remains a separate cross-task audit. Never reads DAT or working Parquet, never takes the writer lock. It checks path signatures throughout analysis; this is not a cryptographic integrity guarantee or protection against arbitrary noncooperating external writers. No multi-file transaction assumed; on concurrent publishing guard, abort and retry independently. Output must be a new disjoint directory outside checkout and all station/input roots. On failure a partial figure directory may remain, never modify or repair the inputs. No automatic discovery/daemon/scheduling or production writes in this candidate.

## Calibration comparison

Use existing Task2 metadata/calibration_<acq>.json from **completed** acquisitions only; does not introduce metadata dependencies in reconstruction. Pooled records are identical copies of one fit, not independent samples. Require identical member set, one independent make fit per acquisition, same recorded station/run regime/geometry/conventions/application policy, explicit operator verification of identical effective settings other than grouping (record does not contain every effective estimator setting). File reuse excluded as independent fit. Historical sample supplied explicitly from earlier distinct nonoverlapping same-regime independent make records; no automatic pooling across eras. Three records minimum for descriptive historical distance; larger history desirable. Do not equate historical agreement with physical accuracy. No history means unavailable, never substitute zero. Configured fallback pedestal medians (config_calibration_subsample_task_2_essential.yaml, calibration_flow.charge_pedestal.fallback_medians_by_station) are separate from empirical historical medians. Report configured distance, and separately count closer/farther among matched direct estimates even when no new empirical history exists. Exclude fallback-selected pedestal values from both distance-improvement counts; historical fallback is circular. Record direct/fallback status and fit counts.

- scalar_parameters.csv and four offset figures: QF/QB pedestal, Tdif, Tsum by channel, individual/pooled, empirical median/MAD, configured pedestal reference, abs distance change and fit support. Tsum gauge must be P1s1=0, anchor excluded from closer/farther counts.
- charge_polynomial_coefficients.csv: QFB and Q-Tdif coefficients in ascending powers, matched degrees and historical medians per coefficient, status and selected sample counts. Coefficient-wise changes are not response accuracy; actual final fit domains are not saved, so no extrapolated response comparison. Selected count is not final fit sample size.
- tsum_pair_support.csv: timing pair sample counts, offsets, weight scales and selected common-charge cuts.
- slewing_common_domain.csv: centered response differences on shared recorded coordinate domains, with pointwise historical median if >=3 eligible models and common nonempty domain. Raw coefficients alone do not describe the correction because centering differs. RMS across grid is descriptive, not event-weighted.
- paired_observables.csv: require identical decoded cleaned input including identity, measurements and local masks, then exact aligned acquisition comparison, strip/detector acceptance and accepted tracks, common support counts, TT ordinary/LOO residual median/MAD/RMS on same accepted tracks with finite residuals in both. This is in-sample, not a held-out validation. Later compare fixed held-out acquisitions using the existing explicit file-mode application with no fitting; no automatic choice of calibration or production parameter change.
- summary.json: separate empirical-history and configured-reference nearer/farther counts per scalar family and acquisition, median absolute parameter changes, fallback counts, detector/track acceptance and limitations. No mixing different units into one score.

## Invocation after J006 is reviewed and this candidate integrated/validated

Run from the isolated repository root, pinned venv. Set M=PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1.ANCILLARY. Examples use absolute paths chosen by operator; create output parent first, not the output itself.

```bash
PY=/home/mingo/mingo-computing/.venv/bin/python
M=PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1.ANCILLARY
# Run any task independently; separate output for each task.
"$PY" -m "$M.plot_task_2" --root "$COMPLETED_STATION_ROOT" \
  --acquisition mi0126317171353 --output "$FRESH_TASK2_FIGURE_DIRECTORY"
"$PY" -m "$M.compare_calibration" --pooled-root "$JOINT_ROOT" \
  --member mi0126317171353 "$INDEPENDENT_A_ROOT" \
  --member mi0126317172949 "$INDEPENDENT_B_ROOT" \
  --configured-medians-yaml "$PINNED_TASK2_RIVER_YAML" \
  --same-effective-settings --output "$FRESH_COMPARISON_DIRECTORY"
```

Add --history <acq> <station-root> for each eligible earlier completed independent fit. Do not invent historical values. J005 tracked evidence shows pooled A acceptance delta -3 detector/-36 tracks and B +2/-1 versus O004 independent; J005 calibration payload equality to reference only, no individual-vs-pooled numerical coefficient table. Actual local parameter JSONs and Parquet data are not accessible via GitHub integration, so no improvement claim.

## Validation packet A-001

**READY on the active rewrite branch, after J006 acceptance.** The root CONTINUATION.md is authoritative for exact bounded commands, pinned paths and evidence requirements. Validate the five independent plot commands, compare individual and pooled calibrations, and report real numerical values. Only one missing independent B replay is permitted, if no compatible already-completed v3 B exists. No extra history generation, held-out replay, production writes, reconstruction edits, or new features. No automatic calibration recommendation. Separate future packet for held-out application and pooling-size optimization.
