# Detector-level data and simulation validation

This study checks whether detector-level observables agree before interpreting fitted angular-distribution differences. It uses the shared MINGO00 sidecar/fitted join from the angular-coverage analysis, the latest single MINGO01 file from that study, and the same per-file Task-2 crosstalk thresholds for cluster selection.

The compared plane quantities are Y position, X position derived from T-difference, T-sum, T-difference, Q-sum, and Q-difference. Plane T/Q quantities are the Task-3 aggregates from calibrated strip-level values. The channel-level plots separately compare calibrated strip T-sum, T-difference, Q-sum, and Q-difference, using only strips active above that file's crosstalk threshold. This is particularly important for T-sum: Task 3 references each event's plane T-sums to its first positive-charge plane, so the plane aggregate is not an absolute channel timing measurement. The channel plots inspect the calibrated channel values directly. The comparison focuses on observed trigger types 12, 23, and 234 and only plots planes named by each trigger. Each simulation file is a separate normalized curve, colored by mean configured plane efficiency; MINGO01 is one dashed reference curve, never a sum over files.

Four event selections are applied identically to MINGO01 and every MINGO00 sample:

- `no_extra_gate`: trigger-type selection only.
- `task5_at_most_2_adjacent`: at most two above-crosstalk strips per plane, contiguous within each plane.
- `at_most_1_active_strip_per_plane`: at most one above-crosstalk strip per plane.
- `trigger_topology_only`: one or two contiguous above-crosstalk strips in each triggered plane and zero in the other planes.

The strip gate threshold comes from each file's Task-2 calibration metadata, while the logical gate rule is the same for data and simulation. This makes the gate comparison sensitive to whether stricter hit topology removes mismatched events. Distributions use shared fixed ranges; CSV metrics include the underflow and overflow fractions so tails outside the display ranges are visible. Jensen-Shannon distance compares normalized shapes (lower is closer), and the binned Wasserstein distance is reported in each variable's units.

MINGO01 and MINGO00 plane z positions are both [0, 90, 190, 420] mm. The simulation active-area configuration is x=[−116, 116] mm and y=[−143.5, 143.5] mm. MINGO01 fitted products do not carry fixed transverse bounds, so the plots explicitly flag that x/y geometry identity is not independently verified. The position distributions themselves are part of this validation.

## First-run findings

The matched gates do not remove the main detector-level differences. On plane aggregates, median Jensen-Shannon distances change from 0.137 to 0.120 for TT=12, 0.106 to 0.105 for TT=23, and 0.161 to 0.154 for TT=234 between no extra gate and the Task-5 gate. The topology-only gate gives small further changes; it is not a general correction. At calibrated strip level, the median shape distance often increases under the cluster gates.

The gates retain different fractions of data and simulation: the Task-5 gate passes 86.3%, 88.9%, and 78.0% of the MINGO01 TT=12, 23, and 234 events, compared with 97.1%, 97.1%, and 95.8% in simulation. The stricter trigger-topology gate passes 83.3%, 84.0%, and 69.5% in data versus 92.0%, 92.0%, and 86.7% in simulation. Thus these gates change the two samples unequally; improvements in an individual shape metric do not establish that the underlying populations match.

Several measurements point to calibration or detector-response differences that need investigation before interpreting the angular shapes:

- Y-position distributions have the closest agreement overall and show support to about ±143.5 mm in both samples.
- Calibrated strip T-sum is consistently shifted: for active channels in these trigger classes, MINGO01 medians are roughly −115 to −119 ns, versus about −129 to −130 ns in MINGO00. Their median Jensen-Shannon distances remain 0.95–1.00 under every gate. This quantity is the direct calibrated channel T-sum, before Task-3's event-level reference applied to plane T-sums.
- Calibrated strip T-difference and derived X position show the clearest trigger-dependent shifts in planes 2 and 3. For example, TT=23 plane 2 has a strip T-difference median near −0.16 ns in data versus approximately 0 ns in simulation; TT=234 plane 2 is near −0.10 ns versus approximately 0 ns. These offsets can map into sizable X shifts through the configured T-difference-to-X scale.
- Calibrated Q-sum is also systematically larger in this MINGO01 file. Under the Task-5 gate, plane Q-sum medians are about 20–23 units in some triggered planes versus about 8–11 in simulation. A single efficiency setting does not improve every variable; the best efficiency varies across trigger and observable, while the strip T-sum mismatch remains across the scan.

These are distributional diagnostics from one MINGO01 file and 12 MINGO00 samples, not a detector calibration verdict. The clear T-sum offset, T-difference shifts, and Q-sum scale difference make the simulation/data detector response or calibration chain the next thing to check; the tested gates alone do not explain the angular discrepancy.

## Max-charge, uniform-in-strip Y assignment

`compare_max_charge_uniform_y.py` separately recomputes Y from calibrated strip Q-sum: for each plane it selects the positive-charge maximum strip, then draws the hit uniformly within that strip's width. It applies the same 63/98 mm alternating widths and Task-3 strip-center convention to both samples. The existing shared Task-3 configuration has `y_new_method: false`, whose current branch already uses this max-charge/uniform assignment; this post-hoc comparison checks that behavior on both products without running or changing Task scripts. It also fits a straight line through the assigned Y values at the triggered plane z positions and compares the resulting Y-slope angle.

This is an exploratory re-assignment: each run uses a deterministic random seed per file, and the MINGO01 reference remains one file. Under this assignment, median plane-Y shape distances to simulation are 0.083, 0.110, and 0.161 for TT=12, 23, and 234 without an extra event gate; the Task-5 gate changes these to 0.086, 0.116, and 0.173. The simple straight-line Y-slope fits have median distances 0.088, 0.093, and 0.094 without an extra gate, versus 0.097, 0.102, and 0.107 with Task-5. So this Y prescription does not by itself improve the shape match, and Task-5 slightly worsens it for this reference file. This is a Y-only line fit, not a replacement for the full Task-4/5 direction fit. The plot also exposes a sharp zero-position spike in stored MINGO01 `pN_ypos` that is absent after reassignment, suggesting that some triggered plane rows lack a positive calibrated strip charge or have a stored zero sentinel. See the assignment coverage and fit metrics before interpreting the new angle shapes.

Outputs from the Y re-assignment are in the same `PLOTS/` directory:

- `max_charge_uniform_y_positions_<gate>.png` (per-plane Y distributions; simulation efficiency envelope, reassigned data, and stored Task-3 data)
- `max_charge_uniform_y_straight_line_fits.png` (per-trigger straight-line Y-slope fits, with stored Task-3 fit as a reference)
- `max_charge_uniform_y_distributions.csv` and `max_charge_uniform_y_track_fits.csv` (binned distributions and counts)
- `max_charge_uniform_y_shape_metrics.csv` and `max_charge_uniform_y_fit_metrics.csv` (data/simulation and stored/reassigned shape distances)

Run from the repository root:

```bash
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/DETECTOR_LEVEL_VALIDATION/compare_detector_observables.py
```

Outputs are written to `PLOTS/`:

- `detector_observables_tt_<TT>_<gate>.png`: 6 observables × active planes, with per-file simulation curves and the single-file data reference.
- `calibrated_strip_channels_tt_<TT>_<gate>.png`: calibrated T/Q channel distributions for active strips, by plane and strip.
- `gate_effect_on_detector_shape_agreement.png`: Jensen-Shannon distance by gate, trigger, and observable.
- `gate_effect_on_strip_calibration_shape_agreement.png`: Jensen-Shannon distance for calibrated strip-channel distributions.
- `gate_shape_distance_summary.csv`: median and interquartile range of shape distance by gate, trigger, plane, and observable.
- `detector_distribution_gate_comparison.csv`: per simulation file, gate, trigger, plane, and observable medians, tail fractions, and shape distances.
- `gate_retention_by_file_trigger.csv`: event counts and retained fractions for each gate.
- `detector_comparison_geometry.csv`: geometry provenance and explicit transverse-bound verification status.
