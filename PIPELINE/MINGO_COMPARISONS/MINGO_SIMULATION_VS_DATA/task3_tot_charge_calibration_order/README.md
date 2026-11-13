# Task 3 ToT calibration and charge sharing: simulation versus data

This study compares plane charge spectra made in two ways from Task 3 ToT
widths:

1. Convert each strip width from ns to fC with the shared ToT calibration, then
   sum the four strip charges for the plane.
2. Sum the four strip widths in ns, then apply the same nonlinear calibration
   once to that sum.

The figure also shows Gamma fits to the plane-summed ToT widths and to each fC
result. Fits use positive finite values with the location fixed at zero; the
histogram display is capped at the 99.5th percentile so the main spectrum stays
legible.

The analysis uses the coincidence Task 3 `listed_*.parquet` stream, not the
separate self-trigger task outputs. It requires the original acquisition TT
(`tt_task0_acq`) and groups results by that TT, so each figure set is labeled
with the plane combination that triggered the event even if later filtering
changes the reconstructed/list TT. Only combinations containing a configured
hardware coincidence pair (12, 13, 23, or 34) are included. The matching Task
5 `fitted_*.parquet` input must be in `COMPLETED_DIRECTORY` and its Task 5
metadata must have `completion_fraction >= 1`. Task 3 products generated
before the new fC columns existed are recalculated from their retained Task 2
ToT columns. The study recalculates derived fC values in memory using the
current shared conversion, so saved plots do not silently retain values made
with an older near-zero conversion rule. Positive ToT below the first LUT
point follows a smooth Hermite transition from (0 ns, 0 fC) to that first
point, with zero slope at the origin and a slope matching the LUT spline at
the first point; the spline is used from there onward.

Run from the repository root:

```bash
python3 PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/task3_tot_charge_calibration_order/analyze_task3_tot_charge_calibration_order.py --station 1
python3 PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/task3_tot_charge_calibration_order/analyze_task3_tot_charge_calibration_order.py --station 0
```

The adjacent `config.yaml` sets `consecutive_files` (default `1`), so the study
uses only the newest consecutive Task-5-completed Task-3 products unless asked
to use more. `--max-files N` overrides that setting; `--output-dir PATH` selects
another output directory. The report includes a Task-2 pre-filter view sourced
from the matching Task-1-cleaned `cleaned_*.parquet`, before Task-2's
charge/topology filter river. It applies the per-file Task-2 charge offsets in
memory and uses the Task-2 active-exposure denominator. Its 4×4 strip spectra
use logarithmic charge bins and show rate density in counts/s/ΔQ (Hz/fC), with
the per-strip x90 crosstalk threshold marked by a dashed red line. Four
additional 4×5 figures condition the event population on x90-defined plane
cluster size 1–4; the first four columns show per-strip spectra for strips above
their own x90 cut, and the fifth shows summed calibrated charge for the whole
plane in that same event population. Sizes 3 and 4 specifically expose
multi-strip sharing candidates. A 4×2 per-plane map compares adjacent-pair charge asymmetry versus
total plane charge before Task-2 filters and after both pair strips pass x90.
The maps are normalized as pair counts/s/(ΔQ·Δasymmetry). A plane-by-size rate
summary is also saved.

For exact x90-defined cluster sizes 2, 3, and 4, 4×6 maps compare charge
asymmetry with timing consistency. The first three columns use the mean of the
two adjacent strips' calibrated `T_dif`; the last three use the signed
`T_dif(left) - T_dif(right)`. `T_dif` is reconstructed from the Task-1-cleaned
endpoint times as `(T_back - T_front)/2` and corrected with that file's Task-2
offset. Zero endpoint times are treated as missing. The maps include only
events in the exact x90 cluster class where both strips in the displayed
adjacent pair pass x90; therefore cluster-size-2 plots show adjacent two-strip
clusters. The x-axis spans the pooled 99.5th percentile of absolute TDIF; each
panel reports visible and out-of-range event counts.

For each cluster size 2–4, the all-event map is accompanied by two split maps. The
cut is read directly from the active Task-2 `t_dif.post_application_filter`
configuration (`tdif_abs_max`, currently 1.5 ns). The `large_tdif` map contains
pairs where either strip has `|T_dif|` above that cut; the `central_tdif` map
requires both strips to be within it. This makes the central map a zoomed view
of the timing-coherent population while retaining the rejected tails in the
separate figure. Large absolute TDIF differences are candidates for
timing-incoherent hits, but these plots alone cannot identify noise or
separate particles.

The study also writes one Tsum diagnostic per original acquisition TT. It uses
the Task-1-cleaned input before Task-2 filtering and applies each file's Task-2
Tsum calibration offset in memory. In the upper row, each plane's mean Tsum over
its charge-active strips is compared with the Tsum of the lowest-numbered plane
with nonzero charge in that event. In the lower row, adjacent strips are shown
as signed Tsum asymmetry versus their Tsum average. These plots are diagnostic:
they apply no Tsum cut. Scatter rendering is deterministically limited per
panel, as configured by `tsum_diagnostic.max_points_per_panel`.

For every acquisition TT, an additional pre-filter pair diagnostic plots
adjacent-strip `ΔTsum` against `ΔTDIF`, with points colored by the calibrated
total pair charge. Red outlines mark pairs inside the configured Tsum warning
region; the remaining points are outside it. The plot includes pairs with
nonzero charge before x90 and TDIF cuts, so those cuts do not hide candidate
populations. Axes show the central 99.5% for readability and report the number
of off-range pairs. A second central-zoom version is also saved per TT; its
display percentile is set by `tsum_tdif_diagnostic.central_zoom_percentile`
(90% by default). Its ΔTsum axis is fixed to −5 to +5 ns by
`tsum_tdif_diagnostic.central_zoom_delta_tsum_xlim_ns`; the ΔTDIF axis uses the
central percentile, capped at ±1 ns. These display limits are configurable
under `tsum_tdif_diagnostic`. A companion CSV summarizes pair charge, charge ratio, and
signed/absolute TDIF differences inside and outside the Tsum region.

The `task2_prefilter_cluster2_tsum_filter_stages_4x3` figure gives a one-view
filter audit for adjacent two-strip candidates, with one row per plane and one
column per adjacent strip pair. It colors the first reason a candidate does not
remain an exact two-strip cluster: per-strip x90, TDIF, other base topology,
the Tsum veto, or the adjacent charge-ratio cut; surviving pairs are shown
separately. The Tsum-veto region is shaded in ΔTsum versus Tsum asymmetry,
including the configured mean-Tsum boundary. The zoom bounds are configurable
under `cluster2_tsum_filter_diagnostic`.

Two additional charge-spectrum figures classify strip multiplicity with
the same per-file charge calibration and Task-2 TDIF offset. A strip is
accepted when its charge is above its per-strip x90 crosstalk threshold and
`|T_dif|` is within the active Task-2 limit. For adjacent accepted strips, the
Task-2 calibrated Tsum is also checked. When the pair average is below −115 ns
and the absolute Tsum asymmetry `|2(T_left-T_right)/(T_left+T_right)|` is below
0.05, the pair is reported as a Tsum-similar cross-talk candidate and the
lower-charge strip's topology bit is cleared. These limits are configurable
under `quality_cluster_charge.tsum_cross_talk_warning`. The charge-smile ratio
`min(Q_left,Q_right)/max(Q_left,Q_right)` must also be at least 0.1; when it is
smaller, the weaker strip's topology bit is cleared. Only
contiguous surviving strip patterns are assigned sizes 1–4; size 0 and
non-contiguous patterns are omitted. The plane charge is the sum of the
surviving strips. This explicitly uses the earlier x90, TDIF, and charge-smile
criteria, without adding a new plane-charge threshold. These criteria define
study populations only and do not alter production pipeline filtering. The
ratio, contiguity, and Tsum-candidate options are in `config.yaml`.

The first figure groups the Task-1-cleaned pre-Task-2 population by its original
`tt_task0_acq`. The second uses the post-filter per-strip charges/TDIF from the
matching Task-4 fitted parquet and groups by `tt_task4_fit`. Both have one row
per plane and one column per TT; each panel overlays the four cluster-size
spectra. Curves are shown as rate density in Hz/fC on logarithmic axes. Thus,
the first view shows the original acquisition combinations after the
explicit study quality checks, while the second shows the corresponding
quality-selected spectra after the Task-2 filter river and later Task-4
selection. In addition, a focused copy of each figure contains only TT 12, 23,
34, 123, 234, and 1234.

Run separately with `--station 0` for the MINGO00 simulation and `--station 1`
for MINGO01 data. The same x90 definitions, plots, and per-file exposure
normalization are used for both, allowing the simulated charge-sharing
population to serve as a reference for the measured one. The report also adds
two 4×3 “smiles” maps for exact x90-defined cluster sizes 3 and 4: rows are
planes and columns compare adjacent pairs (1–2, 2–3, 3–4). Each map includes
only events in that exact cluster class and only pairs whose two strips pass
x90, while the horizontal variable is total x90-selected plane charge.

The Task-3 output figures remain available: calibrated fC charge spectra,
four cluster-size figures, and, for each acquisition TT, a ToT/fC comparison,
a per-event calibration-order scatter, and a plane-charge spectrum split by
cluster size. TT figures are placed in `TT_<code>/` subdirectories. The
calibration LUT curve is saved once at the top level of `PLOTS/`. The new
Task-2 pre-filter and x90-conditioned histograms use logarithmic X and Y axes;
all generated PNGs are written to the ignored `PLOTS/` directory.
