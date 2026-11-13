# Raw Tdif softplus top-hat pre-test

Standalone exploratory fit of the raw per-strip Tdif values already present in one MINGO00 Stage-1 products Parquet lake file. By default the lexically newest `postprocessed_mi00*.parquet` is selected; the file, within-file `param_hash`, simulation parameter-set ID, and four configured plane efficiencies are recorded in the output manifest when available. All 16 strip fits are independent for each of the three event selections. This test does not combine simulation files, invoke Task 2, or modify any Parquet or production output.

The input raw strip observable is `pN_sN_tdif`, whose existing Task-2 definition is `(t_B - t_F) / 2` in ns. Each strip is fitted separately; values are included only when that same strip has positive raw `pN_sN_qsum`. No Tdif range cut is applied. Rows are ordered P1 S1–S4, P2 S1–S4, P3 S1–S4, P4 S1–S4, with the three event selections in columns.

Event classes are read from `tt_task0_raw` as exact numeric classes, so e.g. `1234` is one unique event class and is never counted as separate `1`, `2`, `3`, or `4` classes. The first two samples are the requested exact class sets; the third includes all valid events with a hit in that strip.

The model is

```text
F(x) = (softplus(k(x-a)) - softplus(k(x-b))) / (k(b-a))
f(x) = (sigmoid(k(x-a)) - sigmoid(k(x-b))) / (b-a)
```

with `a < b`, `k > 0`, `a,b` in ns, and `k` in ns^-1. `numpy.logaddexp` and `scipy.special.expit` provide stable evaluations. Fits minimize unweighted empirical-CDF residuals at evenly spaced empirical ranks (up to 12,000 ranks for runtime); event counts and goodness-of-fit diagnostics are calculated on the complete sample. The approximate Jacobian diagnostics are exploratory and are not confidence intervals.

The 16×3 offset-corrected position plot uses the exploratory offset `(a+b)/2` independently for each strip and selection, then converts `(Tdif - offset)` to mm with the repository convention of 200 mm/ns. This is a diagnostic based on the fitted top-hat center, not a production Task-2 calibration.

Run from the repository root (one input Parquet only):

```bash
.venv/bin/python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/RAW_TDIF_SOFTPLUS_PRETEST/fit_raw_tdif_softplus.py
```

Optional `--input-file`, `--lake-dir`, and `--output-dir` arguments can select one specific Parquet, another lake, or another output root. Results are written to a subdirectory named for the selected Parquet under this study's `OUTPUT_SINGLE_FILE/` directory.
