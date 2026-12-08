# Transverse geometry impact on Task 2 timing calibration — 2026-12-08

ChatGPT independent numerical study, performed while Codex runs the preceding validation packets. No acquisition replay, production writes, or changes to the active rewrite. Geometry-correction code checkpoint 8d9162e2a5c9484bbe80cd408628e3c296189069. This study is analytical and synthetic, not a measured resolution or release claim.

## Actual dependency and station geometry

E004_ESSENTIAL_TASK2_VALIDATION.md and its machine evidence identify Station 1 configuration 17: z=[0,90,190,420] mm. Old odd-plane centers [-129.5,-31.5,66.5,147], even [-147,-66.5,31.5,129.5]. User-confirmed reference layout (digital-twin explicit 1 mm gaps): odd [-113.5,-49.5,14.5,96], even [-96,-14.5,49.5,113.5], widths [63,63,63,98] and reverse. The center approximation remains an approximation even after correcting layout.

Verified operational audit commit 6aae60c071fdeeef80882ca8a766b11fa6f398f4: script_2_clean_to_cal.py lines 6797–6804 define three-wide geometry; y_lookup and call at 10739, pre-Tsum-fit call at 11586 and post-Tsum slewing-fit call at 11717 consume it. task2_tsum.py::_compute_slew_pair lines 252–255 subtracts the Euclidean path/c. Thus the active operational audit implementation has this defect, not merely the essential rewrite. Earlier versions and calibration files have not been exhaustively audited. The essential timing_pairs uses the same formula and is called twice. Imported calibration coefficients may inherit bias; their provenance must be assessed rather than assuming every acquisition used the same algorithm.

Define b = R_old - R_new = (L_new - L_old)/c. c=299.792458 mm/ns. At fixed strip pair and fixed dx, b is independent of observed timing. Across the 96 interplane combinations, at dx=0:

| planes | dz mm | min b ps | max b ps | RMS b ps |
|---|---:|---:|---:|---:|
| 1–2 | 90 | -318.287 | 79.841 | 158.374 |
| 1–3 | 190 | -175.664 | 1.308 | 87.540 |
| 1–4 | 420 | -169.685 | 22.720 | 66.834 |
| 2–3 | 100 | -313.752 | 75.137 | 153.276 |
| 2–4 | 330 | -132.230 | 0.795 | 62.465 |
| 3–4 | 230 | -245.740 | 39.792 | 103.672 |

All combinations equally weighted; not physical population frequencies. Overall RMS at dx=0,50,100,200,300 mm: 112.068,108.711,100.944,83.383,68.825 ps. The peak 318.287 ps is P1s4/P2s1, excluded from essential Tsum's directed 15-pair allowlist; within that allowlist the peak is 313.752 ps (P2s1/P3s4). Same-numbered interplane strip pairs all have identical absolute dy in both layouts and hence zero b for any dx. Other pairs may also have zero bias.

For physically vertical x constant, y=0, strip sequence 3,2,3,2, the first two adjacent flight-time errors (estimated minus actual) are old 235.461/221.487 ps, new 15.200/13.743 ps. b12=-220.261 ps, b23=-207.744 ps, b13=0. Closure b12+b23-b13=-428.005 ps. A strip offset model c_left-c_right has zero closure identically. Thus this geometry change cannot be represented exactly by additive strip corrections even for this feasible single trajectory. Correct strip centers also do not exactly represent impact coordinates.

## Straight-track synthetic sensitivity study (executed in Python)

NumPy default_rng(20261208), 300,000 tracks; draw x0,x3 from uniform(-150,150,(2,N)), then y0,y3 from uniform(-145,145,(2,N)). Interpolate each coordinate linearly at z/420. Keep only tracks with y in a conductor interval [center-width/2,center+width/2) in all four planes (285,895 retained). Exact x and true y; no timing noise, charge response, thresholds or detector inefficiencies. Every retained trajectory contributes six pairs, 1,715,370 total. This is uniform endpoint sampling, not a measured cosmic spectrum or detector response. For each pair evaluate true flight time, old-center flight time, and new-center flight time. Residual errors e_old=t_true-t_old and e_new=t_true-t_new, b=e_old-e_new.

Fit additive corrections separately to old/new and b using least squares on per-pair mean, weights sqrt(n), gauge P1s1=0, omitting directed strip pair (4,1) from fit to match essential Tsum's allowlist. 76 supported edges, no minimum count or charge cuts in this illustrative projection; actual production uses uncertainty weighting, minimum support and charge selection. Evaluate on all six pairs of all retained tracks, including pairs not used in fit. The fit is in-sample, not independent validation.

| quantity | mean ps | RMS ps | 95th percentile absolute ps | maximum absolute ps |
|---|---:|---:|---:|---:|
| b before projection | -48.035 | 86.184 | 198.682 | 297.473 |
| b after projection | -14.671 | 72.730 | 167.995 | 293.618 |
| old vs true before projection | -52.528 | 97.796 | 214.514 | 455.798 |
| new vs true before projection | -4.493 | 26.442 | 53.640 | 169.670 |
| old vs true after projection | -17.203 | 84.499 | 184.262 | 443.292 |
| new vs true after projection | -2.532 | 25.675 | 53.332 | 175.871 |

The relative gauge-fixed offset difference from the synthetic b projection, ps:
[[0,-12.832,-48.105,-41.900],[-10.704,-5.032,7.464,-18.919],[17.916,32.086,17.652,-9.358],[56.316,43.289,9.285,6.248]].
This is the fitted old-minus-new correction, not an actual calibration coefficient prediction. Population-weighted RMS b by true zenith bins [0,10),[10,20),[20,30),[30,45) degrees: before 69.440,79.688,92.280,102.254 ps; after 66.540,70.038,74.605,81.249 ps. Mean b after projection -0.446,-8.828,-20.498,-31.413 ps. Angular dependence is demonstrable in this synthetic population.

Do not equate any pooled RMS above with CRT or intrinsic RPC time resolution. Within one strip pair, b at fixed dx is constant; it changes the centroid, not the width. Width effects arise from dx variation, mixtures, calibration/application populations, and any charge correlations; slewing contamination is possible but not demonstrated by this charge-free study.

## Real data follow-up (deferred until E-005 finishes)

Add to E-006-G's single corrected Task 2 replay: using exact same pre-Tsum support and effective configuration, compare per-pair geometry-only b on the same row/strip identities; if inputs can be recovered without rerunning estimation, report mean/RMS/p95/max b, pair counts, changes in fit edge weights, offsets and graph closure, and residual distributions by pair before/after offsets and slewing. Compute pair-wise widths and centroids separately (do not interpret pooled RMS as CRT). Compare common-support Tsum and accepted masks. Preserve earlier calibration stages exactly; separate population changes in later fits from fixed-support b. Do not invent missing PRE support or fit residuals; report inaccessible quantities explicitly. Do not start a second replay or change the active packet mid-execution. ChatGPT must integrate and mark E-006-G READY after E-005 evidence. Historical operational correction and recalibration impact are a separate future decision; do not merge or modify production. 
