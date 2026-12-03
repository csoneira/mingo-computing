# Forensic audit resolution R46–R53

Based on 295e637. No production data reprocessed.

| Finding | Implementation | Remaining limitations |
| --- | --- | --- |
| R46 | Shared strip aggregation excludes nonfinite timing from both numerator and denominator; Task 3 requires finite Tsum and Tdif in its activity mask. | Historical inputs already encoding missing measurements as numeric zero cannot be recovered. |
| R47 | Original recorded-day coverage travels with each accumulation, including header-only excluded days. Newer authoritative coverage supersedes older contributions, empty days are published, partial legacy overlap fails closed. | Legacy products without explicit recorded intervals require original inputs; independently review archival/redistribution of old files. |
| R48 | Matched-flux mode preserves paired generated-flux coordinates, pooling repeated flux values only. | Piecewise-linear interpolation and efficiency quantization remain approximations; noisy nonmonotone response curves may be rejected. |
| R49 | Keep finite nonnegative rates throughout definitive-method selection, retaining zero-rate queries outside supported flux as unresolved. | Requires valid exposure and usable efficiency coordinates; no Poisson likelihood inversion implemented. |
| R50 | Requested quantile cannot fall back to standard deviation. | Missing quantile remains unavailable. |
| R51 | Missing query coordinates remain missing; v2 uncertainty LUT persists bin support, interpolation requires a populated cell and bounded normalized distance (default 1). | Interpolation coverage requires independent verification; not a confidence guarantee. |
| R52 | Strict validation eligibility is explicit and never replaced with the full table. Uncertainty calibration defaults to the strict output and requires eligibility. | Rebuild validation/uncertainty products from existing metadata; strict eligibility follows configured validation exclusion switches, not an independent training split guarantee. |
| R53 | Weighted graph with approximate centroid standard errors and minimum pair support. | Gaussian median approximation and 1 ps numerical floor are explicit choices; correlations between edges and independent component gauges remain limitations. |

Regression cases in the existing targeted test modules. Validate on clean checkout and the local environment before deployment.
