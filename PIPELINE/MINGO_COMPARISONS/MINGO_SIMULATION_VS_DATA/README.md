# MINGO simulation versus data

This directory is organized by analysis purpose. Start here, then use the matching analysis directory; avoid creating another one-variable comparison when an existing workflow covers it.

## Main workflows

| Directory | Purpose | Start here |
|---|---|---|
| [`TASK_BY_TASK_COMPARISON/`](TASK_BY_TASK_COMPARISON/README.md) | Current unified data-versus-simulation comparison across stages, triggers, gates, and multiple simulations | `compare_task_outputs.py`; use `generate_position_region_reports.py` for the focused position-region PDFs |
| [`LEGACY_TASK_COMPARISONS/`](LEGACY_TASK_COMPARISONS/README.md) | Older one-variable FILEvFILE scripts retained for reproducibility | Legacy scripts and their local configs |
| [`ANGULAR_SKY_COVERAGE/`](ANGULAR_SKY_COVERAGE/) | Angular coverage and opposite-sector studies | `analyze_opposite_sector_asymmetry.py` |
| [`CHARGE_SPECTRUM_INEFFICIENCY/`](CHARGE_SPECTRUM_INEFFICIENCY/) | Charge spectra and inefficiency comparisons | `analyze_charge_spectrum_inefficiency.py` |
| [`DETECTOR_LEVEL_VALIDATION/`](DETECTOR_LEVEL_VALIDATION/) | Detector-level observable checks | `compare_detector_observables.py` |
| [`ROBUST_EFF_VS_THREE_TO_FOUR_PLANE_EFF/`](ROBUST_EFF_VS_THREE_TO_FOUR_PLANE_EFF/) | Robust-efficiency method comparison | `compare_task4_robust_vs_three_to_four_efficiency.py` |
| [`TT12_CHANNEL_MAPPING_AUDIT/`](TT12_CHANNEL_MAPPING_AUDIT/) | TT12 channel and strip mapping diagnosis | `README.md` in that directory |
| [`PARTICLE_IDENTIFICATION/`](PARTICLE_IDENTIFICATION/) | Particle identification and pulse-shape discrimination | `PID/` and `PSD/` |

## Named investigations

One-off and trigger-specific studies now live directly at this comparison root under their descriptive names. The TT13 gate-scan workflow remains in [`TT13_STUDIES/TT13_GATE_SCAN/`](TT13_STUDIES/TT13_GATE_SCAN/); completed TT13 studies are listed here alongside other investigations.

- [`task3_tot_charge_calibration_order/`](task3_tot_charge_calibration_order/)
- [`tt13_charge_gate_scan/`](tt13_charge_gate_scan/)
- [`tt13_gate_scan_20261030_refresh/`](tt13_gate_scan_20261030_refresh/)
- [`tt13_real_sim_gate_scan/`](tt13_real_sim_gate_scan/)
- [`tt13_real_sim_gate_scan_20261030/`](tt13_real_sim_gate_scan_20261030/)
- [`tt13_geometry_corrected_20261101/`](tt13_geometry_corrected_20261101/)
- [`tt13_efficiency_gate_dependence_20261101/`](tt13_efficiency_gate_dependence_20261101/)
- [`tt13_stage_rank_topology_20261101/`](tt13_stage_rank_topology_20261101/)
- [`tt13_angle_topology_study_20261101/`](tt13_angle_topology_study_20261101/)
- [`task5_topology_gates_mingo02_20261102/`](task5_topology_gates_mingo02_20261102/)

## Where task-by-task figures go

The unified runner writes to `TASK_BY_TASK_COMPARISON/<station>/TASK_<stage>/`. The station directory is the top-level grouping, followed by task stage. Within Task 4, `ANGLE_POSITION/` contains the position-region figures and PDFs, while `ANGLE_VS_PLANE_QSUM/` contains the separate charge-correlation family. `LAST/` is the previous run's snapshot. This is the only current multi-simulation task-by-task output tree.

The top-level task folders that used to sit beside `TASK_BY_TASK_COMPARISON/` were legacy, independent FILEvFILE analyses. They have been moved under `LEGACY_TASK_COMPARISONS/` so they no longer look like parallel current workflows. Their code/configs are retained; no event data or generated comparison plots were regenerated or removed in this reorganization.
