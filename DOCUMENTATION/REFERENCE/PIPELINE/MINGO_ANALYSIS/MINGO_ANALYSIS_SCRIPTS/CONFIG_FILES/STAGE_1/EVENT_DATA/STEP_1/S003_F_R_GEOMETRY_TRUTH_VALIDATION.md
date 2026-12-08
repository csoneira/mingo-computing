# S-003-F and S-003-R validation

**Status: EXECUTED. Next actor: ChatGPT.** S-003-F completed the missing rounded-slew STEP_FINAL publication from the preserved S-003-G-R2 simulation. S-003-R reconstructed both saved simulated acquisitions and compared the historical Task 2 Y-center counterfactual to the corrected physical centers. No generation stages were repeated. Work began on clean `rewrite/step1-essential` at `1caf3c24486442835b2605fa1c35a688b6919883`; no scientific source, test, or configuration changes were made by local Codex.

## Commands and validation status

Compilation passed for the two controlled-generation drivers and their focused test module; the focused suite passed **10 tests**. The completion driver exited 0 and ran only the missing rounded-slew FINAL CLI. Its checks preserve the previous `generation_progress.json` SHA-256 `cb57e9134ef20800d07f9a663cc5e5594591b0be5da146313b7608124dca129e`, confirm both final products have 49,700 rows and distinct parameter hashes, and match all **49,700 serialized `sim_event_id` values**. It wrote `/home/mingo/s003-two-arm-20261208/generation_completed.json` (SHA-256 `1774e1b5d204881a35d11e0004e8a0911c3c542f14e026109c4a9478d8f5dd33`). The original no-slew DAT, sidecar, and parameter index hashes are unchanged; rounded-slew FINAL DAT, sidecar and index are now present.

The geometry/truth script and its focused tests compiled successfully; the prescribed tests passed **8 tests**. One invocation of `S003_geometry_truth.py` exited 0. Its exact command, test commands, all child Task 0–4 commands/statuses, hashes, detailed method/angle/topology metrics, and artifact paths are captured in [S-003-F/R machine evidence](S003_F_R_GEOMETRY_TRUTH_EVIDENCE.json). Logs are in `/home/mingo/s003-final-reconstruction-validation-20261208/`.

## Population and calibration checks

Each arm used the same saved 49,700-row simulated event population. The truth sidecars have unique event and simulator IDs and matching parameter lineage; the comparison verified the complete IDs and recorded parameter hashes. The signed truth is `+1/c = +3.3356409519815204 ns/m`: STEP 2 propagates using `dz/(c*cos(theta))`, while the fit uses increasing-z path length. Corrected Task 3/4 geometry and configuration are fixed in both historical/corrected counterfactuals. Only the Task 2 Y centers change:

- Historical P1/P3: `[-129.5, -31.5, 66.5, 147] mm`; P2/P4 reversed.
- Corrected P1/P3: `[-113.5, -49.5, 14.5, 96] mm`; P2/P4 reversed, with the physical 1 mm gaps.

In both the no-slew and rounded-slew acquisitions, old and corrected geometry each accept **24,800** tracks, with zero lost or added track acceptances and zero changed plane masks, strip masks, or method support. Thus the geometry-only results below are paired on the same event/strip support. The positive-charge-both diagnostic contains 22,205 tracks per arm; it is not an alternate acceptance definition.

## Geometry-only slowness results

Errors below are reconstructed slowness minus signed truth. Widths and RMSE are in ns/m. Results are conditional on this simulation's accepted population, which has not been held out from calibration. Detector-fit, TimTrack and combined estimators show the same pattern; the combined estimator is shown first, and all three are in machine evidence.

| Slew arm | Matched n | Bias old → corrected | Std old → corrected | Central-68 half-width old → corrected | RMSE old → corrected | Paired corrected-minus-old mean ± SD |
|---|---:|---:|---:|---:|---:|---:|
| No slew | 24,800 | +0.2091 → −0.0131 | 2.9213 → 2.9156 | 2.4404 → 2.4337 | 2.9288 → 2.9157 | −0.2221 ± 0.1565 |
| Rounded slew | 24,800 | +0.2052 → −0.0138 | 2.9405 → 2.9370 | 2.4501 → 2.4539 | 2.9476 → 2.9370 | −0.2190 ± 0.1510 |

The corrected geometry substantially reduces the positive slowness bias in both arms. Changes in spread are small: no-slew spread metrics improve slightly; rounded-slew standard deviation and RMSE improve slightly, while its central-68 half-width worsens by about `0.0037 ns/m`. This is a geometric bias correction in generated data. It is not evidence of an experimental intrinsic timing-resolution gain.

The generated zenith bins show a bias reduction and lower combined RMSE in each bin for both arms. For example, no-slew bias changes from `+0.108` to `−0.092 ns/m` for 0–10° (`n=1,874`) and `+0.267` to `+0.043 ns/m` for 45–60° (`n=3,419`); corresponding RMSE changes are `2.510→2.507` and `2.956→2.933 ns/m`. The 60–90° bin has only 310 tracks. Full per-bin values are retained in the machine evidence. Detector-only and TimTrack-only estimators independently show comparable paired shifts.

## Calibration recovery and separate slew-arm comparison

For geometry-only calibration, the corrected Y centers reduce the all-channel raw offset error RMS/max in both samples: `0.0441/0.0798 → 0.0187/0.0436 ns` for no-slew, and `0.0621/0.1470 → 0.0486/0.0859 ns` for rounded-slew. At common charge, channel offset error RMS/max changes `0.0458/0.0814 → 0.0198/0.0426 ns` and `0.0502/0.1003 → 0.0400/0.0996 ns`, respectively. Common-charge Tsum error RMS/max changes `0.0443/0.0736 → 0.0159/0.0296 ns` for no-slew and `0.0488/0.0947 → 0.0382/0.0741 ns` for rounded-slew. Tdif error remains effectively unchanged at about `0.0118/0.0255 ns` RMS/max in both geometry variants.

All four fits (two geometry counterfactuals in each arm) succeeded with rank 16/16, support of 129,994–129,998 fits, and no missing strip models. The fitted slope-error RMS across 16 strips is `0.00834 → 0.00793` for no-slew and `0.11985 → 0.12007` for rounded-slew. At the five documented common-ToT coordinates (2, 5, 12, 20 and 50 ns), no-slew applied-response RMS errors range from zero at the reference 12 ns to `0.0116–0.0122 ns` at the extremes; rounded-slew fit response errors are materially larger and are detailed by coordinate in the evidence. Both model checks use the injected response and explicitly report fitted support.

The injected timing-offset reference matrices are identical between geometry variants. Relative front offsets (ns) are `[[0.5,2.5,4.5,6.5],[1.5,3.5,5.5,7.5],[2.5,4.5,6.5,8.5],[3.5,5.5,7.5,9.5]]`; relative back offsets are `[[-0.5,1.5,3.5,3.5],[2.5,2.5,3.5,4.5],[1.5,3.5,4.5,5.5],[4.5,4.5,5.5,6.5]]`. Injected regauged Tsum offsets are `[[0,-2,-4,-5],[-2,-3,-4.5,-6],[-2,-4,-5.5,-7],[-4,-5,-6.5,-8]] ns`; injected Tdif offsets are `[[-0.5,-0.5,-0.5,-1.5],[0.5,-0.5,-1,-1.5],[-0.5,-0.5,-1,-1.5],[0.5,-0.5,-1,-1.5]] ns`. The full unregauged Tsum reference matrix and old/new estimates are preserved in evidence. Estimated charge-pedestal errors reach `1.971 ns` front and `2.167 ns` back. Consequently, equal numerical ToT does not guarantee equal true-charge coordinates; this limits absolute interpretation of charge-dependent coefficient differences.

Under corrected geometry, comparing rounded-slew against no-slew is a separate effect that includes the injected slew and its calibration response. It has 24,800 accepted tracks per arm, one changed plane/strip-mask event, no net accepted-count change, and 24,799 matched tracks. Combined mean slowness error changes only `−0.01327 → −0.01389 ns/m`, while standard deviation changes `2.9155 → 2.9370`, central-68 half-width `2.4337 → 2.4536`, and RMSE `2.9155 → 2.9370 ns/m`. In this generated sample those spread metrics deteriorate slightly with rounded slew. This does not imply a detector timing-resolution change in experimental data.

## Artifacts and limitations

Generated acquisitions and products remain isolated under `/home/mingo/s003-two-arm-20261208/`; reconstructed files and corrected-only scratch fitted lakes are under `/home/mingo/s003-geometry-truth-20261208/`. No historical counterfactual was published as a lake, and no production import or Task 5 was run. This is one generated realization, with calibration and evaluation on the same events, no independent holdout, and no intrinsic experimental resolution claim. The generated slowness results must be reviewed scientifically before another validation packet is issued.
