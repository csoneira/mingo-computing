# TT12 channel participation and mapping audit

This diagnostic compares the raw Task 1 products for MINGO01 data file `mi0126314063710` with four MINGO00 simulation files already selected by the task-by-task comparison. It checks strip participation, P1-to-P2 co-occurrence, trigger-mask occupancy, and whether a data strip's raw charge/timing shapes look more like a different simulation strip on the same plane.

## Result

The data do **not** show an obviously absent P1/P2 strip in TT12. Using `Q_front > 0 or Q_back > 0` as the hit indicator, all eight strip columns are active in a substantial fraction of TT12 events. Data activity ranges from 34.9% to 53.4% per strip; P2 S2 and S3 are lowest at 34.9% and 36.2%, while P2 S1 is 53.4%. All four simulations have higher activity, 68.0% to 75.8%. The trigger topology mask has 16 active bit positions across this TT12 sample for both data and simulations; bits 16–31 are never set. Bits 0–15 correspond in stored order to the P1 and P2 strip endpoints, as confirmed against raw endpoint charge. This confirms the software-field association, not the physical cabling.

The 4×4 P1/P2 co-occurrence response also differs strongly. In data, pair fractions span 10.2% to 33.0% of TT12 events and show a concentrated structure. In simulation they span about 47.0% to 56.3% and are nearly uniform. This is a substantial difference in recorded strip participation/topology, but by itself it does not identify a crossed cable or a swapped software label.

The same-plane raw-shape comparison does not produce one stable channel permutation. Charge and timing independently prefer different assignments, the preferred matches differ by plane, and the Jensen–Shannon distances remain appreciable. For example, P1's best one-to-one charge assignment is `(data S1,S2,S3,S4) → (sim S2,S1,S4,S3)`, while the timing assignment is `(S1,S2,S3,S4) → (S1,S2,S4,S3)`. P2's charge and timing assignments also disagree. Treat these as similarity diagnostics, not inferred wiring.

**Current conclusion:** there is a real data/simulation difference in strip activity and the P1×P2 response matrix, but the checked products do not establish a simple strip swap. A dead/miswired channel is not demonstrated: every strip is represented and active in data. Confirming physical channel wiring needs an authoritative cabling map or a controlled single-strip/known-track response. No standalone detector response-matrix product was present in this comparison directory, so the matrices here are reconstructed from the raw event products.

## Files

- `tt12_channel_activity.csv`: per-strip active event counts and fractions.
- `tt12_strip_coincidence_response.csv`: 4×4 P1 strip by P2 strip active-coincidence matrices, as counts and fractions of all TT12 events. Pair entries overlap when an event has multiple active strips.
- `tt12_trigger_mask_bit_occupancy.csv`: occupancy of each of the 32 stored topology-mask bit positions. Bit order is reported as stored, not interpreted as channel wiring.
- `tt12_cross_strip_js_matrix.csv`: same-plane data-strip versus simulation-strip Jensen–Shannon distances for raw Qsum and Tdif, using shared 60-bin ranges and the median/min/max across the four simulations.
- `analyze_tt12_channel_mapping.py`: regenerates these CSVs from the raw Task 1 parquet products.

The hit indicator intentionally uses positive endpoint charge. It is a raw readout participation check; it does not apply Task 2 crosstalk thresholds or claim every positive signal is a primary particle hit. The four simulations have more TT12 events than the single data file, so the matrices are expressed as within-file event fractions rather than raw counts.

## Channel-level trigger-pattern scan

`scan_tt12_channel_patterns.py` uses the simulation sidecars' generated truth, joined by `event_id` to the simulation raw channel mask and fitted Task 5 event outputs. The sidecars themselves contain generated position and direction, while the event-level channel response is in the corresponding raw Task 1 product. This keeps channel selection tied to the actual simulated response and retains the truth values for every selected simulated event.

The scan tests all 225 nonempty channel-mask pairs: any selected strip channel in P1 **and** any selected strip channel in P2. Its starting pool includes every recorded trigger class containing planes 1 and 2, so classes 12, 123, 124, and 1234 all contribute where their channel masks match. It scores fitted `event_theta`, `event_phi`, `event_x`, and `event_y` against the data with Jensen–Shannon distances on shared 60-bin ranges, then ranks on the median across four simulations and four observables. It also records per-source acceptance and simulation-sidecar truth summaries. Exact class TT12 is retained as the comparison baseline.

The all-eight-channel OR is the best-scoring pattern (median distance 0.0575), compared with 0.0881 for exact class TT12. This is the full inclusive pool, not a special channel combination. The data have 21,783 events in classes containing both planes, versus 8,647 in exact TT12; the four simulations have 27,338–31,084 inclusive events, versus 13,624–14,400 exact TT12. Thus the improved score is associated with including events labeled as higher-plane trigger classes, not with identifying one swapped channel.

Some narrow masks score better than exact TT12 too, but their data and simulation acceptance fractions disagree. For example, `P1[S1+S4] & P2[S2]` scores 0.0681, while it accepts 24.3% of the data pool and 66.5–67.7% of each simulation pool. The best strict single-strip pair scores 0.1006, worse than exact TT12. No single-channel pair gives a compelling channel-level explanation, and the best shape-only subsets are not supported by matching acceptance.

`tt12_endpoint_bit_mapping.csv` records the direct check that topology mask bits 0–15 correspond in order to P1 S1–S4 then P2 S1–S4, with front/back bits for each strip. Positive raw endpoint charge agrees with its assigned bit at ≥99.96% in data and exactly in the four simulations. The scan outputs are `tt12_channel_pattern_scan.csv`, `tt12_channel_pattern_scan_detail.csv`, and `tt12_channel_pattern_truth_summary.csv`.

## Endpoint-channel binary-code scan

`scan_tt12_endpoint_channel_codes.py` repeats the mask scan using the **16 individual endpoint-channel bits**, without combining front/back into a strip. In each plane the eight code positions are ordered as S1 front/back, S2 front/back, S3 front/back, S4 front/back. The CSV binary strings use that order from left to right. Each candidate means “any selected endpoint fires in P1 AND any selected endpoint fires in P2”; all 255 × 255 nonempty mask pairs were evaluated. Simulation sidecar truth is joined by event ID and summarized for the 100 best-scoring patterns.

The best endpoint mask is nearly flat with many close alternatives. The all-front code `10101010` in both planes ranks fourth, with median distance 0.05761; it retains 98.47% of the data pool and 99.53–99.81% of the simulation pools. The all-endpoint code `11111111` in both planes scores 0.05805. The top 100 scores span only 0.05758–0.05771, so their ordering does not identify a meaningful channel preference. The best single-endpoint-per-plane pair scores 0.09935, worse than the exact TT12 baseline of 0.08907, and it retains 9.8% of data versus 29.3–30.8% of simulation events.

As in the strip-mask scan, the lower scores mostly appear when the event pool includes all classes containing planes 1 and 2, rather than exact class TT12 alone. Endpoint selection changes the acceptance only slightly for the best masks. This does not identify a crossed or missing individual channel; it says the exact-versus-inclusive trigger-class choice changes the comparison more than the endpoint mask does.

Outputs: `tt12_endpoint_channel_code_scan.csv` (all 65,025 masks), `tt12_single_endpoint_pair_scan.csv` (the 64 single-endpoint pairs), and `tt12_endpoint_channel_code_top100_truth.csv` (generated-truth summaries for the top 100). The code and CSVs are all within this audit directory.

## Cross-plane endpoint reassignment scan

`scan_tt12_cross_plane_permutations.py` tests the additional possibility that endpoint inputs were assigned to the wrong coincidence groups across P1 and P2. It enumerates all 6,435 unique balanced partitions of the 16 P1/P2 endpoint bits into two groups of eight. A candidate passes when at least one endpoint fires in each group. The analysis uses exact recorded TT12 events from the same MINGO01 data file and four simulations; each simulation is joined to its generated position/direction sidecar by `event_id`.

Two comparisons are retained. First, the data exact-TT12 sample is held fixed and each candidate grouping is applied to simulation events. The nominal P1/P2 grouping gives median Jensen–Shannon distance 0.09028 over `event_theta`, `event_phi`, `event_x`, and `event_y` across four simulations. The best reassignment gives 0.08967 (a 0.00060 absolute reduction) while retaining 99.37–99.54% of each simulation sample; retrospectively, it passes 93.07% of the already-recorded data sample. This is a very small shape change, and the data/simulation acceptance difference does not support this as a demonstrated trigger mapping.

Second, the same candidate grouping is applied to both data and simulation. The unrestricted best score is 0.06721, but it keeps only 66.99% of the data while keeping 98.62–98.97% of the simulation. That improvement is driven by unequal data selection and is not persuasive evidence for a permutation. Restricting to patterns whose retained fractions differ by no more than two percentage points, the best score is 0.08880 versus the nominal 0.09028; this small improvement comes from a highly nontrivial mixed-plane grouping and does not identify a physically credible strip swap.

The scan therefore finds no balanced cross-plane endpoint reassignment that robustly explains the TT12 discrepancy. The pattern search is diagnostic, not a counterfactual hardware replay: all samples were already recorded under the installed trigger, so events rejected by the current trigger are unavailable. The result also cannot establish physical cable routing. The generated-truth summaries for the leading partitions are in `tt12_cross_plane_permutation_top_truth.csv`.

Outputs: `tt12_cross_plane_permutation_scan.csv` (fixed-data scores for all partitions), `tt12_cross_plane_permutation_paired_scan.csv` (same candidate applied to data and simulation), `tt12_cross_plane_permutation_acceptance_matched.csv` (paired candidates with no more than 2 percentage points maximum acceptance gap), `tt12_cross_plane_nominal_grouping.csv`, and the two top-100 summaries. All outputs and the scan utility remain inside this audit directory.

## Leave-one-channel-out check

`scan_tt12_omitted_trigger_channels.py` directly tests the hypothesis that an individual endpoint is absent from a plane OR. It evaluates each of the 16 endpoint omissions, each of the eight whole-strip omissions (front and back together), and all 64 combinations that omit one endpoint in each plane. The checks are made on both exact recorded TT12 (`tt_task0_acq == 12`) and the inclusive recorded pool whose trigger class contains planes 1 and 2. Simulation sidecar truth is joined for every selected event.

For the example P2S4 front endpoint, omitting it rejects just 7 of 8,647 exact-TT12 data events (0.081%) and 1–2 events per simulation (0.007–0.014%). On the inclusive pool it rejects 9 of 21,783 data events (0.041%) and 3–8 events per simulation (0.010–0.026%). The exact-TT12 paired shape score is unchanged at 0.09028; the inclusive score changes from 0.05805 to 0.05807. Thus that single endpoint cannot account for the broad distribution discrepancy in these samples.

Omitting both P2S4 endpoints is a different test: it rejects 17.8% of exact-TT12 data but only 1.3–1.4% of each simulation. Its exact-TT12 paired score improves only slightly (0.09028 to 0.08923), while its inclusive-pool score becomes worse (0.05805 to 0.07391). This is not a stable explanation; the unequal acceptance itself shows that P2S4 occupancy differs between data and simulation.

The live CTS plane-2 input mask readback was `0x0003fc00`, with all eight configured input bits set. Together with the small leave-one-P2S4F-out event loss, there is no evidence that this input is omitted in the programmed trigger or that its omission explains TT12. Register state does not prove cable continuity, so the electrical input-to-strip mapping remains a separate question.

Outputs: `tt12_omitted_channel_scan.csv` (all endpoint/strip omissions, exact and inclusive scopes) and `tt12_omitted_channel_truth.csv` (generated-truth summaries after each simulation selection).

## MINGO02 cross-check

`analyze_mingo02_tt12_mapping.py` repeats the occupancy, response-matrix, endpoint mapping, raw Qsum/Tdif strip-shape, and leave-one-input-out checks for MINGO02 data file `mi0226309011801`. It uses the four simulations selected by the MINGO02 geometry-matched comparison profile: `mi0007233000000`, `mi0007253000000`, `mi0007208000000`, and `mi0007239000000` (z = [0, 145, 290, 435] mm). Their robust-efficiency distances from the MINGO02 data are 0.69–0.83, so the available simulations are poor efficiency matches; interpret detailed shape comparisons with that limitation.

The same broad response mismatch is present and stronger than in MINGO01. In exact TT12, MINGO02 data strip activity ranges from 17.1% to 36.6%, while the four simulations range from 67.0% to 74.7%. The MINGO02 data P1×P2 strip-pair fractions range from 2.7% to 15.2%; the simulation cells range from 46.1% to 54.1%. The joint endpoint mask also reproduces the recorded trigger-class condition “contains planes 1 and 2” exactly for all 29,325 data events and all 50,000 events in each simulation. The P2S4 front endpoint bit agrees with positive endpoint charge in 99.9855% of data events and 100% of simulation events.

Omitting only P2S4 front retains 99.23% of exact-TT12 data (53 events rejected) and 99.977–99.985% of simulation (2–3 events rejected). The paired median shape score remains 0.08362, equal to baseline at the reported precision. Omitting both P2S4 endpoints rejects 20.25% of data but only 1.19–1.45% of simulation, and worsens the paired score from 0.08362 to 0.09083. Thus the example single-input omission is too small to explain the discrepancy; removing the whole strip creates a large data/simulation acceptance mismatch and does not improve the comparison.

The raw same-plane strip-shape matrices do not show a consistent remapping: Qsum and Tdif favor different simulated strips, and their minimum Jensen–Shannon distances remain substantial. This agrees with the MINGO01 conclusion that no stable strip permutation has been identified. MINGO02 therefore reproduces the broad channel-response discrepancy without supporting a simple missing endpoint or strip swap. Its much lower data activity and the poor efficiency match of the available simulations leave detector response/efficiency as major confounders. This remains a study of recorded events and does not establish physical cable continuity.

Outputs are prefixed `mingo02_tt12_`: `channel_activity.csv`, `strip_coincidence_response.csv`, `endpoint_bit_mapping.csv`, `trigger_mask_validation.csv`, `cross_strip_js_matrix.csv`, `omitted_channel_scan.csv`, and `omitted_channel_truth.csv`.

## TT-class composition across the full recorded samples

`compare_tt_class_proportions.py` counts every `tt_task0_acq` class in the complete raw Task 1 sample, not just the exact TT12 subset. It reports each class as a fraction of all rows and also groups events by the number of active planes. The MINGO01 data sample contains 31,393 rows, MINGO02 has 29,325, and each selected simulation file contains 50,000 generated/readout events. These are within-sample composition fractions; the different sample sizes and data-taking exposures mean they are not absolute event rates.

The exact `TT12` class fraction is close to the MINGO01 simulation mean: 27.54% in data versus 28.08% (simulation range 27.25–28.80%). For MINGO02 it is lower: 23.47% versus 26.00% (25.48–26.55%). A larger shift appears when combining all recorded classes whose code contains both planes 1 and 2: 69.39% of MINGO01 data versus 58.25% of simulation (54.68–62.17%), and 44.58% of MINGO02 data versus 38.65% (37.88–39.92%). Within that inclusive pool, exact TT12 accounts for 39.70% of MINGO01 data versus 48.39% of simulation, and 52.66% of MINGO02 data versus 67.30% of simulation.

The main individual-class shifts are consistent with a higher plane multiplicity in the recorded data. `TT1234` is 17.40% of MINGO01 data versus 8.23% of its simulation mean (+9.17 percentage points), and 9.12% of MINGO02 data versus 3.12% (+6.00 pp). `TT23` is lower in data: 11.44% versus 20.29% for MINGO01, and 15.22% versus 21.36% for MINGO02. Combining classes by plane count, MINGO01 has 50.67% two-plane, 31.93% three-plane, and 17.40% four-plane events, versus simulation means of 62.38%, 29.39%, and 8.23%. MINGO02 has 66.11%, 24.77%, and 9.12%, versus 77.93%, 18.95%, and 3.12%. Mean active-plane multiplicity is 2.667 in MINGO01 data versus 2.458 simulation, and 2.430 versus 2.252 in MINGO02.

![Recorded TT class proportions in MINGO01 and MINGO02 data and selected simulations](tt_class_proportions_comparison.png)

Across every full raw sample, the four 8-bit endpoint-mask groups reproduce the corresponding plane digits in `tt_task0_acq` with 100% agreement. Thus these class proportions correspond exactly to the stored per-plane endpoint-mask multiplicity; there is no disagreement between the class code and the stored mask in these products. This does not verify the physical cable-to-strip mapping. The class-composition Jensen–Shannon distances are 0.101–0.186 for MINGO01 and 0.106–0.145 for MINGO02. The larger recorded-data share of 3-/4-plane classes, especially TT1234, is a distinct and stronger lead than omission of P2S4 front, and should be investigated by comparing the conditional plane-response and event-angle distributions for each class. The poor MINGO02 simulation efficiency match remains a confounder.

The plot `tt_class_proportions_comparison.png` shows every class fraction and the four-simulation range. Tables are `tt_class_proportions_by_source.csv`, `tt_class_proportions_summary.csv`, `tt_plane_multiplicity_summary.csv`, `tt_class_proportions_js.csv`, and `tt_class_plane_mask_validation.csv`.
