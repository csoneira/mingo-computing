# Opposite-sector angular asymmetry: MINGO01 data vs simulation

This analysis compares the fitted direction distribution in MINGO01 real data with fitted directions from complete MINGO00 simulation products. It selects the simulation samples with planes at z = [0, 90, 190, 420] mm, cos_n = 2, and trigger combinations [12, 23, 34, 13]. The 100 most recent files with robust-efficiency metadata and fitted products are considered; files are retained when their fitted z-plane metadata matches the same geometry. This bounded recent sample keeps reruns practical while providing statistics for the broad angular sectors.

Before binning, both real and simulated events pass a Task-5-style strip-cluster gate. Per strip, activity means calibrated Q-sum exceeds that file's Task-2 crosstalk threshold: half the mean front/back 10–90% width of the three-strip crosstalk sigmoid. The gate then requires at most two active strips in every plane, with active strips contiguous within each plane. This is the Task-5 `at_most_2_adjacent_strips_per_plane` rule applied to above-crosstalk charge; a non-triggering plane may have zero active strips. The analysis stops with an explicit error if any selected file lacks a usable threshold for one of its 16 strips, rather than treating missing thresholds as zero.

Each gated fitted event with valid theta and phi is separated by its observed trigger type (`tt_task0_acq`, normalized to patterns such as 12, 123, or 1234), then assigned to one of three broad zenith bands (0–30, 30–60, 60–90 degrees) and one of eight 45-degree azimuth sectors. For each trigger type and opposite pair, the asymmetry is

`2(a1 - a2) / (a1 + a2)`.

The study also compares the fitted θ and φ distributions before calculating any sector asymmetry. These distributions use the same gate and valid fitted directions and are split by observed trigger type. The primary `gated_theta/phi_distributions_data_vs_simulation_by_trigger.png` figures now divide each angular-bin count by the total number of fitted rows in that file, before applying the gate. Thus, each curve's area shows that trigger's gated, valid-angle event fraction of the complete file, so trigger-population changes are visible. Gate-rejected rows, rows with invalid fitted angles, and rows without that TT remain in the denominator. Each MINGO00 simulation file is shown as its own solid curve, colored by its mean configured four-plane efficiency. To avoid combining potentially overlapping MINGO01 files, the dashed data reference uses only the latest selected file, identified in the plot legend. Panel titles report the data fraction and the simulation median/range across files. Companion figures with `_within_trigger_shape.png` retain the earlier normalization to unit area within each TT, for comparing conditional angular shapes. θ uses 2° bins over 0–90°; φ uses 5° bins over −180–180°. The angular-efficiency analysis retains its wider 10° θ and 22.5° φ bins.

For the angular-shape comparison, the selected MINGO01 file and all contributing MINGO00 files have matching plane z positions [0, 90, 190, 420] mm; the analysis checks this and stops if it detects a mismatch. The simulation uses the configured active-area bounds x=[−116, 116] mm and y=[−143.5, 143.5] mm. The fitted MINGO01 product does not store independent fixed x/y active-area bounds, so transverse geometry identity cannot be verified from that product alone. This limitation is called out on the plots and in `angular_shape_geometry_match.csv`; the comparison is verified as z-matched, not fully x/y-verified.

Simulation-only angular trigger efficiency is evaluated against the sidecar's ideal crossing pattern. For a given ideal TT (for example, 1234 or 123), the denominator is all generated events with that ideal pattern in a true-angle bin. The numerator is the events whose observed TT exactly matches the ideal pattern. Curves are provided before the cluster gate and after it; the latter additionally requires the Task-5 gate. These are exact-pattern recovery efficiencies, not per-plane efficiencies. Real data have no ideal-pattern truth label, so their θ/φ distributions are compared with simulation but a truth-based efficiency cannot be computed for data.

The plot has two rows to expose the azimuth-origin choice:

- **Existing phi binning:** the sector edges are -180, -135, ..., 180 degrees, preserving the earlier analysis.
- **Compass-centered:** assuming phi = 0 points North, the eight sectors are centered on N, NE, E, SE, S, SW, and NW. This is the existing binning shifted by half a sector (22.5 degrees).

Simulation and real data both use reconstructed/fitted theta and phi. The simulation x-axis uses configured plane efficiencies. The data x-axis uses the per-file `P1..P4_eff_robust_xyphi` values in MINGO01 Task 4 robust-efficiency metadata; each real-data point pools event counts from files in an equal-file-count efficiency quantile. Error bars are approximate 95% counting intervals for both simulation and data, using a Jeffreys-binomial variance so zero-count sectors retain nonzero uncertainty; they do not include systematic uncertainty in the efficiency estimates or temporal correlations between files.

The script writes one 2×3 figure per trigger type with at least 2,500 valid fitted data events and at least 1,000 simulation events. Both data and simulation use fitted directions. Real-data efficiency bins are pooled more broadly for rare trigger/theta/pair combinations, with the number of bins adapting to the number of files. The trigger-separated figures are the comparison for identifying which trigger class drives a discrepancy. Use `trigger_type_event_counts.csv` to see which classes passed the plotting threshold and their sample sizes.

The sampled 100 files cover only mean measured plane efficiencies from 0.81 to 0.90, the high-efficiency end of the simulation scan. Error bars show approximate 95% counting intervals and omit efficiency systematics and temporal correlations, so differences between trigger classes should be treated as descriptive until those effects are assessed.

The gate retains 86.8% of selected real-data events and 96.7% of simulated events. The latest MINGO01 file has gated trigger fractions of 23.4% (TT=12), 9.9% (TT=23), 5.5% (TT=234), 19.6% (TT=123), and 14.5% (TT=1234), each relative to all 18,485 fitted rows in that file. The 12-file MINGO00 medians are 28.3%, 22.2%, 5.1%, 15.4%, and 4.5%, respectively. This shows a substantial difference in trigger composition, especially fewer TT=23 and more TT=1234 in this data file. It is consistent with trigger migration being worth investigating, but by itself does not establish which ideal trigger pattern migrated: the data have no sidecar truth labels, and these are observed-trigger fractions after the common gate.

Among high-θ compass-sector asymmetries with useful simulation counts, TT=12 still shows a directional difference: across eight real-data efficiency bins, N–S averages about +0.19 in data versus -0.05 at nearby simulation efficiencies, and SE–NW averages -0.33 versus +0.09; E–W agrees (-0.31 vs -0.31). These are descriptive averages, not a significance test. TT=123 has only 42 gated simulation events at high θ, and TT=1234 has none, so their sector asymmetries are not yet a strong comparison; see the band-level counts before interpreting those panels.

Run from the repository root:

```bash
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/ANGULAR_SKY_COVERAGE/analyze_opposite_sector_asymmetry.py
```

Outputs are in `PLOTS/`:

- `BY_TRIGGER/opposite_sector_asymmetry_tt_<trigger>_data_vs_simulation.png`
- `opposite_sector_asymmetry_by_file.csv` (simulation and real file-level values)
- `real_data_opposite_sector_asymmetry_efficiency_bins.csv` (pooled real-data values plotted)
- `real_data_files_and_efficiencies.csv` (selected MINGO01 files and their efficiencies)
- `trigger_type_event_counts.csv` (counts and file coverage by trigger class)
- `trigger_type_theta_event_counts.csv` (counts and file coverage by trigger class and θ band)
- `task5_cluster_gate_selection_by_trigger.csv` (before/after counts, pass fractions, and crosstalk-threshold ranges by file and trigger)
- `gated_theta_distributions_data_vs_simulation_by_trigger.png` and `gated_phi_distributions_data_vs_simulation_by_trigger.png` (angular-bin counts divided by the total fitted rows in each file; trigger fractions are visible)
- `gated_theta_distributions_data_vs_simulation_by_trigger_within_trigger_shape.png` and `gated_phi_distributions_data_vs_simulation_by_trigger_within_trigger_shape.png` (conditional angular shapes normalized within each TT)
- `gated_trigger_fractions_by_file.csv` (per-file observed-TT counts and fractions of all fitted rows, before and after the gate)
- `simulation_trigger_efficiency_vs_theta_by_ideal_tt.png` and `simulation_trigger_efficiency_vs_phi_by_ideal_tt.png` (sidecar-truth exact-TT recovery, before and after the gate)
- `gated_angular_distributions_by_bin.csv` (source, trigger, angular-bin counts, and per-file total/gated event denominators)
- `simulation_angular_efficiency_by_ideal_trigger_and_bin.csv` (per-file ideal-pattern denominators, exact-TT numerators, and binned efficiencies)
- `angular_shape_geometry_match.csv` (geometry metadata for the contributing simulation files and the single data reference)

The asymmetry spans -2 to +2 under the formula above; plots use this full range so rare trigger sectors are not clipped.
