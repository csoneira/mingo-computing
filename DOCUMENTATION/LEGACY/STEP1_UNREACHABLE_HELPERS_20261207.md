# Retired unreachable reconstruction helpers (Tasks 2–4)

User-directed simplification, 2026-12-07. The deleted function bodies are preserved at [75af9a4](https://github.com/csoneira/mingo-computing/tree/75af9a4204d362a9f42ac35e920a1bc3c81c5892), before cleanup. These are legacy definitions only; no importable duplicate is retained. The deletion criterion was absence of references within the corresponding entry point (including recursive orphan checks). Full repository reference scan and real-data validation are C-024.

## Task 2 (22 functions)

```
get_tt_color
build_task2_task1_pass_eligibility_mask_from_raw
_task2_filter_tt_series
_task2_tt_column_name
_task2_tt_series
_task2_plane_pair_mask
subtract_task2_strip_combination_payload
_task2_original_numpy
_task2_touched_mask
_task2_strip_valid_mask
_task2_limit_range
_task2_compute_variable_range
append_removed_rows_from_mask
calibrate_strip_T_diff
hist_1d
_task2_charge_gate_payload_from_raw
pass_bit_series
_task2_strip_column_name
_task2_series_to_numpy
_task2_original_series
append_removed_rows
_restore_original_values
```

Unused configuration: old_timing_method. No change to active calibration methods or diagnostic numerical estimators.

## Task 3 (9 functions)

```
compute_qsum_threshold_tt
compute_qsum_threshold_full_strip_patterns
compute_qsum_threshold_tsum_window
classify_full_strip_topology
compute_source_tt_min_charge
load_task3_crosstalk_thresholds
compute_tt
_task3_filter_tt_series
_task3_tt_charge_columns
```

## Task 4 (14 functions)

```
_resolve_task4_total_event_charge_series
plot_reject_diagnostics
refresh_task4_trigger_columns
_build_offender_tt_labels
_make_offender_hist_bins
_resolve_total_offender_counts
_build_offender_zigzag_payload
round_array_to_significant_digits
plot_histograms_grid
plot_scatter_simple
compute_tt
compute_tt_task4_fit_from_charge
_resolve_offender_focus_tts
_task4_tt_charge_columns
```

Reconstruction entry points remain authoritative; do not reintroduce charge-inferred activity in place of masks. Generic same-named helpers in unrelated modules are not necessarily retired.
