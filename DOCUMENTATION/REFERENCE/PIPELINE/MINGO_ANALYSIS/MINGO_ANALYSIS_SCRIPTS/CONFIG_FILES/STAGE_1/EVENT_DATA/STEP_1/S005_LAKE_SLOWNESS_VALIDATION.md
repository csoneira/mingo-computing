# S-005 fitted-lake signed slowness investigation

**Status: EXECUTED. Next actor: ChatGPT.** Validation code checkpoint: `abdca99248a67e3ea953d64a07289bb3362e3814` on `rewrite/step1-essential`. Starting and final validation code revisions are the same; only evidence documentation was added. No reconstruction, calibration, simulation, source, test, configuration, production-data, or `main` changes were made.

## Commands and outcomes

The synchronized worktree was clean at the checkpoint and matched `origin/rewrite/step1-essential`. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` completed successfully (`Already up to date`).

- `/home/mingo/mingo-computing/.venv/bin/python -m py_compile DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S005_lake_slowness.py DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_S005_lake_slowness.py` — exit 0.
- `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_S005_lake_slowness.py` — exit 0; **3 passed in 0.46 s**.
- The packet's one prescribed S-005 analysis invocation — exit 0:

  ```bash
  DATAFLOW_PATHS_CONFIG=/home/mingo/e004-task2-essential-20261207/DATAFLOW_PATHS_CONFIG.yaml PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -u DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S005_lake_slowness.py --output /home/mingo/s005-lake-slowness-20261208/slowness.json
  ```

  It read only the validated fitted lake files; no Task 0–5 processing or simulation was run.
- `/home/mingo/mingo-computing/.venv/bin/python /home/mingo/s005-lake-slowness-20261208/check_saved_reference_parity.py` — exit 0. Result: `PASS: E009-R all/angle statistics match; S003 pooled, exact-plane-combination, and multiplicity n/mean/std match within 1e-12.`
- Strict JSON parsing of both evidence files and `git diff --check` — exit 0.

Logs and helper remain outside Git at `/home/mingo/s005-lake-slowness-20261208/`. The empty compile and analysis stdout logs have SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; focused test log hash `d67af6276960c86f8235293a7fd7c89828928cae760895086fdc5286a51dbb55`; parity log hash `647365334da45cc2996d63f39e1b81d3f7cb68ff4ac1553137b8789798d06233`.

## Inputs and provenance

The driver validated six pinned inputs and confirmed their hashes were unchanged after the analysis:

| Input | SHA-256 |
|---|---|
| `/home/mingo/l003-append-lake-validation-20261208/real_station1/FITTED_LAKE/fitted_mi0126317171353.parquet` | `65e66ebc004ab12e810dd616270879d280ded9e227a47f67b9720b835fa1bae9` |
| `/home/mingo/l003-append-lake-validation-20261208/real_station1/FITTED_LAKE/fitted_mi0126317171353.complete.json` | `f6acd6839d9b4666600a87d9049221c7c6dff1d1fc2fdc01593d2159fac967fa` |
| `/home/mingo/s003-geometry-truth-20261208/no_slew/lake/FITTED_LAKE/fitted_mi0000001000000.parquet` | `2463f15ba117f080c25fc755ed1cbde24b2f4d0a7abbe42088b3e2d0a573ca8b` |
| `/home/mingo/s003-geometry-truth-20261208/no_slew/lake/FITTED_LAKE/fitted_mi0000001000000.complete.json` | `23052f3d1aa61607bda49af0f29f9046c0f7a21481a162a9ea6dfaa244d5e3af` |
| `/home/mingo/s003-geometry-truth-20261208/rounded_slew/lake/FITTED_LAKE/fitted_mi0000001000000.parquet` | `de258d9691c64b4a53592581282aaed58382fa51d6a480dc69252e64090b9235` |
| `/home/mingo/s003-geometry-truth-20261208/rounded_slew/lake/FITTED_LAKE/fitted_mi0000001000000.complete.json` | `fe734d6e486d3a69bbd5dae1199702f525534481870af2fe395339fd681d3819` |

S-005 source SHA-256: `3f364b574191ad2e8ee4ae953882986a7e129f39bc8e0cb316a0c2726864ae23`. Focused test SHA-256: `f7a41752d99a9c20b84824e8568377327127db868fabcba08ee2082f84685bb3`. The strict aggregate evidence is [S005_LAKE_SLOWNESS_EVIDENCE.json](S005_LAKE_SLOWNESS_EVIDENCE.json), SHA-256 `80b4dac858319e2d6ed2692bc6c128be062039e193e02f4285738c1a0d5e441b`; the parity evidence is [S005_REFERENCE_PARITY_EVIDENCE.json](S005_REFERENCE_PARITY_EVIDENCE.json), SHA-256 `9345cf287c9a9e7cb21504b5d07fc15ec5ea84a6db1e612e7383e768c56d0bf1`. Both contain aggregates only, with no event rows.

## Results

The reference is `1/c = 3.3356409519815204 ns/m`. All estimates retain signed accepted fits, including negative values. There is one real acquisition and one shared simulated realization; nominal standard errors below assume independent events and do not quantify systematic or acquisition-to-acquisition uncertainty.

| Sample / method | n | Mean (ns/m) | Mean − 1/c | Median (ns/m) | Std (ns/m) | Central 68% half-width | Negative fraction |
|---|---:|---:|---:|---:|---:|---:|---:|
| Real, combined `s` | 8,560 | 3.517617 | +0.181976 | 3.399660 | 3.543459 | 2.501837 | 10.02% |
| Real, detached `det_s` | 8,560 | 3.515699 | +0.180058 | 3.393554 | 3.542979 | 2.501462 | 10.02% |
| Real, TimTrack `tim_s` | 8,560 | 3.519534 | +0.183893 | 3.401643 | 3.543977 | 2.501152 | 10.02% |
| Simulated no-slew, combined `s` | 24,800 | 3.322581 | −0.013060 | 3.313639 | 2.915639 | 2.433729 | 10.46% |
| Simulated rounded-slew, combined `s` | 24,800 | 3.321866 | −0.013775 | 3.322969 | 2.936998 | 2.453867 | 10.71% |

The three real fitted methods agree in pooled mean within `0.00384 ns/m`; the mean excess is therefore not specific to one fitter. Relative to no-slew simulation, rounded-slew simulation changes the pooled mean by `−0.000715 ns/m`, while its standard deviation increases `0.02136 ns/m` and central-68 half-width increases `0.02014 ns/m`. This one-realization comparison shows no pooled experimental timing-resolution improvement from the rounded-slew arm; it is not an independent resolution measurement.

### Plane multiplicity and exact plane masks

Real accepted multiplicities are 5,688 two-plane, 2,389 three-plane and 483 four-plane tracks. The combined real mean biases are `+0.22305`, `+0.12710` and `−0.03029 ns/m`, respectively; corresponding standard deviations are `4.14335`, `1.97567`, and `0.98544 ns/m`. Real four-plane events are consistent with `1/c` at the mean/median scale, while the two-plane population carries the largest positive mean and broadest distribution. The real exact masks also vary strongly: P1P2 (`12`) has mean `4.13998 ns/m` (n=2,013), whereas P2P3 (`23`) has `3.16790 ns/m` (n=1,696); the four-plane mask (`1234`) has `3.30535 ns/m` (n=483). Thus a single global time-scale or constant offset does not describe the observed conditional pattern.

Both simulated arms have multiplicity counts 19,880 / 4,487 / 433. Their means by two/three/four planes are `3.31517 / 3.35563 / 3.32046 ns/m` (no-slew) and `3.31242 / 3.36147 / 3.34524 ns/m` (rounded-slew). Full n, mean, median, spread, central interval, tail, negative-fraction, method and all eleven exact-mask statistics for all three samples are in the aggregate JSON. The reference parity comparator reproduced E009-R experimental pooled-method and combined-angle summaries exactly; it reproduced S003 pooled-method, all eleven exact plane-mask summaries, and multiplicity n/mean/std within absolute `1e-12` (maximum observed floating-point difference `2.22e-16`).

### Reconstructed-angle dependence and population standardization

For real combined slowness, reconstructed-angle bins `0–10`, `10–20`, `20–30`, `30–45`, `45–60`, and `60–90` degrees have n `703 / 1,757 / 2,023 / 2,509 / 1,315 / 253` and means `3.66014 / 3.76784 / 3.80628 / 3.40294 / 3.02386 / 2.77941 ns/m`. This pronounced variation includes a sign change in mean bias relative to `1/c`. It is descriptive in reconstructed angle, not a directional correction or proof of a timing-calibration defect. The E009-R angle parity check is only for combined `s`; E009-R detached and TimTrack angles use per-method angle coordinates, whereas S-005 uses one common accepted reconstructed angle for method comparisons.

Reweighting the real and simulated combined means to common exact-plane-mask × reconstructed-angle cells (47 cells, minimum 20 entries per sample per cell) retains 8,518/8,560 real tracks (99.509%) and 24,688/24,800 simulated tracks (99.548%). Real reweighted mean is `3.518693 ns/m`; no-slew and rounded-slew reweighted means are `3.326317` and `3.326232 ns/m`, leaving real-minus-simulation differences of `+0.192376` and `+0.192461 ns/m`. This descriptive standardization does not remove the gap, but it does not control unmeasured detector conditions or establish causality.

### Interplane chord timing residuals

The table gives mean and standard deviation in ps for `Tsum_i − Tsum_j − (recorded spatial chord_ij)/c`. It is diagnostic only: reconstructed chord length contains spatial uncertainty, so these are not unbiased electronic timing offsets or intrinsic resolution estimates.

| Pair | Real mean / std | No-slew mean / std | Rounded-slew mean / std |
|---|---:|---:|---:|
| 12 | +12.856 / 529.275 | −18.107 / 460.253 | −18.673 / 463.110 |
| 13 | +10.738 / 520.389 | +0.107 / 457.551 | −1.040 / 460.593 |
| 14 | −3.560 / 526.758 | +9.106 / 453.601 | +20.378 / 456.998 |
| 23 | −22.387 / 532.887 | −9.818 / 453.707 | −13.387 / 457.418 |
| 24 | −15.102 / 517.096 | +1.054 / 450.850 | +12.741 / 453.003 |
| 34 | +6.611 / 498.318 | −6.250 / 451.121 | +7.810 / 454.103 |

The experimental widths are larger for each listed pair than either simulated arm in this statistic; however, pair populations and spatial reconstruction uncertainty differ, and these widths cannot be interpreted as electronics timing resolution. By pair, the rounded-slew width is slightly larger than no-slew for all six pairs. Exact-mask and angle splits are retained in the machine evidence.

## Scientific limits and nonfinal helper attempts

The real-versus-simulation difference survives the reported plane/angle composition adjustment. The real mean also changes with multiplicity, exact mask and reconstructed angle. This evidence narrows the next diagnostic but does not identify a cause: eventwise truth direction/speed, experimental timing conditions, and matching simulation-to-data conditions are unavailable here. Do not shift the real slowness or retune calibration to force `1/c`. The simulation is a single shared realization. The trimmed means, signed-tail contributions and chord residuals are descriptive summaries, not causal estimators.

During development of the saved-reference comparison helper, an initial angle comparison raised `AssertionError: n count mismatch 703 != 701`; this came from comparing E009-R per-method angle bins with S-005's common-angle coordinate. The comparator was narrowed to combined `s` angle bins. Subsequent helper-only schema lookups raised `KeyError: 'n'` (the value was nested under `new_ns_per_m`) and an attempted raw-row count comparison used S003 source-row count instead of geometry-accepted count; the helper was corrected to read the saved summary fields. These were comparator implementation errors, not S-005 analysis failures. The final comparator passed as recorded above; its threshold was not relaxed.

No new reconstruction, simulation, or calibration run is authorized or needed by S-005. Next actor: **ChatGPT**, for scientific review of the conditional patterns and selection of any next fitted-lake-only diagnostic.
