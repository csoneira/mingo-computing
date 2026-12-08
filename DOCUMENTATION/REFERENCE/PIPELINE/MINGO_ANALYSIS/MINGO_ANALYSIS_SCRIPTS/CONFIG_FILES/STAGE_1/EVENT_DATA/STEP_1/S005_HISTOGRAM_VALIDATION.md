# S-005-H fitted-lake histogram and P1P2 localization

**Status: EXECUTED. Next actor: ChatGPT.** Applied to code checkpoint `f04bda7b98e099035888496f0b847f61ce92e780` and documentation-only descendants on `rewrite/step1-essential`. Starting/final validation code revision: `74946ba81f83df7061dc97cddfe24e629472ba82`. Handover commit and remote verification are recorded in the continuation after commit. This was fitted-lake analysis only; no Task 0–5, reconstruction, simulation, calibration, source/test/config, production data or `main` changes.

## Commands and outcomes

The branch was clean before synchronization. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` advanced it from `35cd824b17be60d11640d8528f43b85c54f5d2a1` to `74946ba81f83df7061dc97cddfe24e629472ba82`; local and remote were equal at execution. The output plot directory did not exist before running the packet.

- `/home/mingo/mingo-computing/.venv/bin/python -m py_compile DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S005_lake_histograms.py DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_S005_lake_histograms.py` — exit 0.
- `OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -m pytest -q DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_S005_lake_histograms.py` — exit 0; **3 passed in 0.47 s**.
- The single prescribed analysis command — exit 0:

  ```bash
  DATAFLOW_PATHS_CONFIG=/home/mingo/e004-task2-essential-20261207/DATAFLOW_PATHS_CONFIG.yaml PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -u DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S005_lake_histograms.py --output-dir /home/mingo/s005-histogram-validation-20261208/plots
  ```

- Strict JSON parse, PNG decode verification, six post-run source/manifest hash checks, histogram population conservation, exact P12 plus complement count conservation, and comparison to saved S-005 aggregates — exit 0. The comparison used absolute tolerance `1e-12` for floating summaries.

Full command logs are outside Git under `/home/mingo/s005-histogram-validation-20261208/`: `compile.log`, `focused_tests.log`, `analysis.log`, and `verification.log`. The standalone post-run verifier is `verify_histograms.py` in that directory. The script's own before/after hash guards passed; independent post-run SHA-256 values match the six pinned S-005 inputs listed in [S005_LAKE_SLOWNESS_VALIDATION.md](S005_LAKE_SLOWNESS_VALIDATION.md). The histogram source/test SHA-256 values are `b2345eaed61f6300f3ef421af15665660b1202a7f661886d581238caa7a21f5f` and `5dd55b7b0f57fe0b5c902681b0997b91ec9a86544d1cb26f2d3e69987fcc83aa`.

One initial post-run verifier used bit-exact equality for a mean already shown to agree with S-005 within floating-point roundoff; it exited 1 with `AssertionError`. The corrected verifier applies absolute tolerance `1e-12`, consistent with the earlier saved-reference parity check, and confirms all pooled and eleven exact-mask summaries. This did not change the analysis, its data, or any acceptance threshold. A `sha256sum` inspection issued from the main checkout instead of the audit worktree reported two relative source/test paths missing (exit 1); rerunning it from the correct worktree returned the hashes above. Two ad hoc source-inspection shell commands also failed parsing with `syntax error: unexpected end of file`; they ran no analysis and changed no files. A preliminary attempt to redirect an AGENTS snapshot before creating the scratch parent printed `No such file or directory`; it changed no repository or input data, and the current AGENTS instructions were read before proceeding. These were local inspection/verifier issues; the prescribed compile, tests, one analysis run and corrected integrity checks all passed.

## Inputs and outputs

The analysis validated the same six immutable fitted products and completion manifests as S-005. Their absolute paths and SHA-256 values are recorded in the aggregate output and S-005 report; all six hashes were unchanged after this run.

- Strict aggregate histogram evidence (1,123,137 bytes): [S005_HISTOGRAM_EVIDENCE.json](S005_HISTOGRAM_EVIDENCE.json), SHA-256 `210987e297917d941e94d603feb5a1442045b2d18851c78a5af915f99645c78b`.
- Fourteen nonempty aggregate PNGs, total 891,187 bytes, are under [S005_HISTOGRAM_PLOTS](S005_HISTOGRAM_PLOTS). Their individual SHA-256 values are in [S005_HISTOGRAM_PLOTS_SHA256.txt](S005_HISTOGRAM_PLOTS_SHA256.txt). Each PNG was decoded successfully. No event-level rows are published.
- The output has 1,201 edges from −150 to +150 ns/m in 0.25 ns/m steps. Every group's bin counts plus underflow/overflow equal its event count; all underflow and overflow counts are zero. For each of the three samples, P12 plus `all_except_P12` equals `all` exactly in event count, every bin, underflow and overflow. Multiplicity groups and all eleven exact plane-mask groups also conserve the accepted population.

## Scientific result: P12 accounts for the real mean excess

The experimental sample has 8,560 accepted signed tracks and pooled mean `3.517617 ns/m` (`+0.181976 ns/m` relative to `1/c`). The histogram run reproduces the S-005 pooled and exact-mask means, medians, standard deviations and central-68 widths within `1e-12`.

| Sample | Group | n | Mean (ns/m) | Median (ns/m) | 5% each-tail trimmed mean (ns/m) |
|---|---|---:|---:|---:|---:|
| Real | All | 8,560 | 3.517617 | 3.399660 | 3.468968 |
| Real | Exact P12 | 2,013 | 4.139984 | 3.902174 | 4.059220 |
| Real | All except P12 | 6,547 | 3.326258 | 3.335223 | 3.333947 |
| No-slew simulation | All | 24,800 | 3.322581 | 3.313639 | 3.315190 |
| No-slew simulation | Exact P12 | 6,484 | 3.250905 | 3.226467 | 3.229801 |
| No-slew simulation | All except P12 | 18,316 | 3.347955 | 3.327347 | 3.339813 |
| Rounded-slew simulation | All | 24,800 | 3.321866 | 3.322969 | 3.318111 |
| Rounded-slew simulation | Exact P12 | 6,483 | 3.231070 | 3.186495 | 3.211573 |
| Rounded-slew simulation | All except P12 | 18,317 | 3.354001 | 3.349587 | 3.349181 |

P12 is 23.52% of the real accepted population. Its weighted contribution to the full-sample mean bias is `+0.189152 ns/m`, 103.94% of the net `+0.181976 ns/m`; the complement contributes `−0.007177 ns/m`. This is a descriptive partition, not a proposed selection. The real P12 mean remains `4.059220 ns/m` after symmetric 5% rank trimming, so the displacement is not confined to the most extreme 5% tails. Its median is also `+0.566533 ns/m` above `1/c`. The real complement mean/median are near `1/c`. P23 is different: real mean/median `3.167897/3.218498 ns/m`, while no-slew and rounded-slew means are `3.343169` and `3.312526 ns/m`.

For the full real sample, the lower 5%, central 90% and upper 5% contribute `−0.376338`, `+0.119994`, and `+0.438319 ns/m` to the overall mean bias. The two tails therefore contribute a net `+0.061981 ns/m` (34.1% of the pooled bias); the central 90% contributes the remaining 65.9%. Tails matter, but do not explain the majority of the excess. Within P12, the corresponding contributions are `−0.444327`, `+0.651688`, and `+0.596982 ns/m`; its central distribution and upper tail are both elevated. Fixed ±2/5/10/20 ns/m windows and tail population summaries by plane, angle, baseline, charge and method disagreement are retained in the JSON as diagnostics, not cuts.

The central-range histograms visually show the P12 broad distribution and the near-reference real complement:

![All accepted signed slowness](S005_HISTOGRAM_PLOTS/all_central.png)

![P12 signed slowness](S005_HISTOGRAM_PLOTS/P12_central.png)

![All except P12](S005_HISTOGRAM_PLOTS/all_except_P12_central.png)

![P23 signed slowness](S005_HISTOGRAM_PLOTS/P23_central.png)

The 4-plane histogram and all full-range log-y plots are also committed. The four-plane real sample remains consistent with the prior result: n=483, mean `3.305353`, median `3.336589 ns/m`, with narrower spread than the two- and three-plane samples.

## P1-to-P2 chord residuals

The saved diagnostic is `1000 × (Tsum_2 − Tsum_1 − chord_12/c)` in ps. Its means and population standard deviations by exact plane mask are:

| Exact plane mask | Real n; mean / std (ps) | No-slew mean / std (ps) | Rounded-slew mean / std (ps) |
|---|---:|---:|---:|
| P12 | 2,013; +73.984 / 556.470 | −17.837 / 459.395 | −20.134 / 462.409 |
| P123 | 1,351; −38.368 / 505.521 | −18.640 / 467.623 | −16.911 / 470.218 |
| P124 | 211; −52.494 / 481.235 | −7.775 / 443.006 | −0.594 / 445.019 |
| P1234 | 483; −70.081 / 464.086 | −32.199 / 455.266 | −28.322 / 457.928 |

Within real P12, residual mean/std by reconstructed-angle bin are: 0–10° `+296.024/504.688` (n=73); 10–20° `+192.227/490.890` (229); 20–30° `+163.434/636.643` (396); 30–45° `+70.974/527.774` (646); 45–60° `−26.590/512.717` (544); and 60–90° `−102.429/611.537` (125). Rounded-slew P12 shows a smaller angle trend: `+47.776`, `+43.838`, `+10.908`, `−15.465`, `−58.915`, and `−86.021 ps` over the same bins, with standard deviations about 450–482 ps. No-slew angle/topology splits are also in the JSON.

These chord residuals mix timing and position uncertainty, as well as topology-dependent hit, charge and angular populations. Their mean pattern is consistent with the P12 slowness localization and makes a uniform time offset an incomplete explanation, but it does not identify an electronics fault or a calibration correction. The single real acquisition and one shared simulation realization do not support event-independent or acquisition-independent claims. Do not remove P12 events, change thresholds, or recalibrate from this descriptive analysis alone.

## Handover

S-005-H is EXECUTED. No scientific discrepancy was found in the parity or population checks. The only post-run verifier failure was the bit-exact floating mean assertion described above; the tolerance-based independent check passed and no scientific criterion was relaxed. Next actor: **ChatGPT**, to review the P12 and angle-conditional evidence and decide whether the lake-only audit is complete or needs one further bounded diagnostic.
