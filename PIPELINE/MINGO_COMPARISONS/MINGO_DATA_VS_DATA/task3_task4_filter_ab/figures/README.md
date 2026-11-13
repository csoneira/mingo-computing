# Task 3 flagged-plane fit-input distributions

Input: `listed_mi0126314104108.parquet` (MINGO01, 28,244 rows). The A/B fit comparison uses this same file.

Each 4x4 page compares active per-strip measurements from planes that Task 3 retained (blue) with measurements from planes Task 3 flagged and that the B fit zeroed (red). An event enters a plane's distribution when it was a Task 4 fit candidate (at least two fit-eligible planes in the original file), and the strip passed Task 3's x90 crosstalk activity threshold reconstructed from the matching Task 2 calibration metadata. Zero/under-threshold strips are excluded.

Plotted observables: calibrated TDIF, calibrated/offset Qsum, ToT-calibrated Qsum in fC, calibrated Tsum, and calibrated Qdif. Counts are raw and Y uses log scale. Each figure shares X and Y axes across all 16 strips. Axes show the pooled 0.5th–99.5th percentile range; excluded tail counts are recorded in `*_histogram_counts_and_display_ranges.csv`. The dashed red line on the Qsum-calibrated page is the strip's x90 topology threshold.

This is one file and a diagnostic of the existing Task 3 plane filter. It does not implement the proposed new Task 2 crosstalk-cleaned charge path.
