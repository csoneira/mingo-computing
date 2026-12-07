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

## Retired Task 3 tests (C-024 correction)

The three historical AST-based unit tests below exercised only the removed helper definitions, not the current reconstruction. Archived unchanged from [98c3e94](https://github.com/csoneira/mingo-computing/blob/98c3e94589cc91f2ec77e0194939b41dae67d63c/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_reconstruction_audit.py). They are not active tests and must not be used to justify reintroducing dead code. The minimum-charge statistic is not a current reconstruction requirement; if a future Step 2 study needs it, preserve its original complete/finite required-plane policy. The old crosstalk reader is no longer used by Task 3; if a future consumer needs widths, preserve artifact/generation identity and never silently use newer metadata. The existing active generation and reconstruction tests remain mandatory. No assertion in a retained test is weakened.

```python
def test_source_tt_min_charge_requires_every_trigger_plane():
    compute = load_function(3, "compute_source_tt_min_charge", tt_value_to_planes=lambda _: [1, 2, 3])
    incomplete = pd.DataFrame({"p1_qsum": [10.0], "p2_qsum": [20.0]})
    assert compute(incomplete, 123).isna().all()
    complete = incomplete.assign(p3_qsum=5.0)
    assert compute(complete, 123).tolist() == [5.0]
    assert compute(complete.assign(p3_qsum=np.nan), 123).isna().all()


def test_task3_crosstalk_uses_artifact_not_newer_metadata(tmp_path):
    load = load_function(3, "load_task3_crosstalk_thresholds", Path=Path)
    path = tmp_path / "calibration.csv"
    field = "P1_s1_Q_width_crosstalk_sigmoid_3strip_10_90_front"
    pd.DataFrame([
        {"filename_base": "run", "execution_timestamp": "a", field: 4.},
        {"filename_base": "run", "execution_timestamp": "b", field: 20.},
    ]).to_csv(path, index=False)
    widths, missing = load(path, "run", artifact_widths={field: 6.})
    assert widths[(1, 1)] == 3.
    assert (1, 1) not in missing and len(missing) == 15
    widths, missing = load(path, "run", artifact_widths={})
    assert widths[(1, 1)] == 0. and len(missing) == 16
    widths, missing = load(path, "run", execution_timestamp="a")
    assert widths[(1, 1)] == 2.
    widths, missing = load(path, "run", execution_timestamp="absent")
    assert len(missing) == 16


def test_source_tt_min_charge_requires_finite_measurements():
    compute = load_function(3, "compute_source_tt_min_charge", tt_value_to_planes=lambda _: [1, 2, 3])
    frame = pd.DataFrame({"p1_qsum": [10., 10., 10., 10.],
                          "p2_qsum": [20., 20., 20., 20.],
                          "p3_qsum": [np.inf, -np.inf, np.nan, 0.]}, index=[8, 3, 10, 4])
    result = compute(frame, 123)
    assert result.index.equals(frame.index)
    np.testing.assert_allclose(result.to_numpy(), [np.nan, np.nan, np.nan, 0.], equal_nan=True)
```
