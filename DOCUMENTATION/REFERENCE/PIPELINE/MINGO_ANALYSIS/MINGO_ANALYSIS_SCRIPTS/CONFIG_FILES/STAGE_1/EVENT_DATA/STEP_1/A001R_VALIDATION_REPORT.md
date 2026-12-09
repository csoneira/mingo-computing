# A-001R real-data ancillary validation

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.** The corrected ancillary code at `a3b58abd01d17d2b4647700db5c822801f69795b` passed its already-recorded 16-test suite. This packet then ran the authorized Station 1 diagnostic plots and matched independent-versus-pooled calibration comparison. No reconstruction code or calibration algorithm was modified in A-001R.

## Revisions and scope

- Repository: `csoneira/mingo-computing`; branch `rewrite/step1-essential`; worktree `/home/mingo/mingo-step1-essential`.
- Started at synchronized ChatGPT dispatch `a66b1a369d42291c5be7cd6eb447b2932b80f0a8`, which accepts code correction `a3b58abd01d17d2b4647700db5c822801f69795b` and authorizes A-001R.
- The source diff from J-006 contains ancillary modules/tests and documentation only; no Task 0–4 reconstruction scripts, guide or numerical kernels changed. The 16-pass ancillary suite is reused; this packet compiled the tracked ancillary modules (exit 0) without repeating pytest.
- No Task 5, other stations, simulation, held-out acquisition, production data, cron, main or PR #5 changes. PR #5 remains open at head `c44b8cee314b2a20190a1332365e27cda946ad21`; remote main remains `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`.

## Input integrity and plot execution

Pinned before plotting: all completed DATs, Parquets and metadata in J-006 independent/station1, joint/station1 and retained/station1; the original B DAT; the run dictionary; and the 37 relevant tracked configuration files from J-006's pin list. **94/94 pre-existing pinned files retained their exact size and SHA256** after plotting, the independent B replay and calibration comparison. The separate independent-B root contains 15 completed/metadata paths, whose hashes are recorded in the machine evidence. The source B DAT SHA256 remained `3cb1ea7c236bb2c33f70221f2011c936cea878d9d6d9f357a26c32face55e3b0`; the run dictionary SHA256 remained `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`.

All **17** prescribed plot CLI invocations exited 0 under `strace`: 15 task plots for independent A and pooled A/B, plus the independent-A self-trigger and empty auxiliary Task 0 populations. They generated **66 readable PNGs** and 17 activity CSVs. Every activity CSV exactly matched PRE/POS per-bit counts recomputed from its task-local Parquet. All three Task 4 residual CSVs (24 residual families each) matched independently recomputed finite accepted-track counts, medians, MADs and RMS. The empty auxiliary population produced zero counts and NaN conditional retention without error. Task 4 accepted zero-NDF tracks were retained in the chi-square plot; reduced chi-square is limited to positive NDF (zero-NDF accepted counts: A 5,688; pooled A 5,688; B 18,118).

Every trace showed content reads only from the command's own task product; Task 4 also read its science sidecar. No DAT, calibration/status metadata or other task Parquet content was read, and no J-006 input root was opened for writing. The eight archive/lake hard-link pairs were verified by filesystem metadata for each plotted acquisition. Full traces, logs, output paths, counts and inventories remain locally under `/home/mingo/a001-real-data-20261209/`.

## Representative measured figures

The separate evidence-only branch `review/diagnostic-pngs-20261209` was created at dispatch `a66b1a36`, contains only an index and the nine authorized PNGs, and was pushed without merging. Final evidence commit: `026ca0acf9c08d7217e25c1f883991955aa8fa32`. The five independent-A figures and four pooled-versus-independent calibration figures are original PNG bytes, each under 1 MiB; hashes and dimensions are in the [evidence index](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/index.json).

- [Task 0 raw endpoint charge](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/task0_raw_endpoint_charge.png)
- [Task 1 channel charge](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/task1_channel_q.png)
- [Task 2 strip Qsum](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/task2_strip_qsum.png)
- [Task 3 plane charge and hit maps](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/task3_plane_charge_and_hit_maps.png)
- [Task 4 leave-one-out TimTrack residuals](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/task4_timtrack_ext_res.png)
- [QF pedestal comparison](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/calibration_qf_pedestal.png), [QB pedestal comparison](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/calibration_qb_pedestal.png), [Tdif offset comparison](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/calibration_tdif_offset_ns.png), and [Tsum offset comparison](https://github.com/csoneira/mingo-computing/blob/026ca0acf9c08d7217e25c1f883991955aa8fa32/DIAGNOSTIC_EVIDENCE/20261209/A001R/calibration_tsum_offset_ns.png).

## Independent B reconstruction

The sole authorized isolated B reconstruction exited 0 in **16.458 s** from `/tmp` with the J-006 clean environment, default one-acquisition group size, both retention flags false and make calibration modes. The current default `config_step_1.yaml` differs from the J-006 joined config only in `joined_analysis_files` (1 versus 2). The B input and dictionary hashes match their pinned values. Independent B and pooled J-006 B have identical decoded cleaned input tables and match on station, run configuration 17, geometry, outside-domain mode and calibration conventions. The independent record is a single-member make fit; the J-006 record is the shared A+B make fit.

| B stage/product | Rows | Columns |
|---|---:|---:|
| Task 0 raw coincidence | 38,299 | 71 |
| Task 0 self-trigger | 19,343 | 71 |
| Task 0 auxiliary | 0 | 71 |
| Task 1 cleaned | 38,299 | 71 |
| Task 2 calibrated | 38,299 | 75 |
| Task 3 listed | 38,299 | 27 |
| Task 4 fitted | 38,299 | 36 |
| Task 4 science sidecar | 38,299 | 25 |

Detector acceptance was **37,985** and track acceptance **26,987** for independent B; pooled J-006 B has **37,987** detector-accepted and **26,986** track-accepted events. All eight archive/lake pairs are hard links. The original B DAT is archived byte-for-byte, all five task status files have start and completion rows, and the 15 generated completed/metadata files are pinned. The one-track difference is retained as a scientific comparison result; no acceptance threshold was adjusted.

## Calibration comparison results

The comparison exited 0 in **2.388 s**. It required exact cleaned-input equality and one byte-equivalent shared pooled calibration record across A and B. The configured pedestal reference was read from the pinned Station 1 values in `config_calibration_subsample_task_2_essential.yaml` (SHA256 `35efee137b8ac7a9a4873e1c042d0181a403cee389fd8a461da20fbed5143b86`). No compatible earlier independent v3 history sample was explicitly available, so empirical historical-distance comparisons are unavailable. Configured fallback proximity is reported separately and counts only direct estimates; it does not establish accuracy.

| Acquisition | Family | Median absolute pooled-minus-single change | Largest absolute change | Single direct / fallback | Pooled direct / fallback | Direct-only configured reference: closer / farther; median distance-change |
|---|---|---:|---:|---:|---:|---:|
| A | QF pedestal (ADC) | 0.04692 | 2.45226 | 13 / 3 | 16 / 0 | 6 / 7; +0.00635 ADC |
| A | QB pedestal (ADC) | 0.07911 | 0.51554 | 13 / 3 | 16 / 0 | 9 / 4; −0.05527 ADC |
| A | Tdif offset (ns) | 0.01540 | 0.08650 | 16 / 0 | 16 / 0 | not configured |
| A | Tsum offset (ns) | 0.00434 | 0.03289 | 16 / 0 | 16 / 0 | not configured |
| B | QF pedestal (ADC) | 0.00894 | 0.13877 | 16 / 0 | 16 / 0 | 8 / 8; −0.00062 ADC |
| B | QB pedestal (ADC) | 0.02079 | 0.07808 | 16 / 0 | 16 / 0 | 7 / 9; +0.00730 ADC |
| B | Tdif offset (ns) | 0.00862 | 0.05189 | 16 / 0 | 16 / 0 | not configured |
| B | Tsum offset (ns) | 0.00470 | 0.01554 | 16 / 0 | 16 / 0 | not configured |

The Tsum gauge remained `P1_s1=0 ns` for both fits and both acquisitions. For A, 73/84 strip-pair offsets were fitted independently versus 84/84 pooled; summed pair fit support rose from 21,541 to 92,849, with median per-pair `fit_n` 212 to 710. For B it rose from 70,535 to 92,849, median 539.5 to 710. Support increased on every pair with an independent fit. Median absolute pair-offset changes were 0.02613 ns (A) and 0.00873 ns (B). These are changes in calibration estimates/support, not measured resolution gains.

Both Q_FB and Q_Tdif coefficient fits succeeded on all 16 strips for each acquisition, with all 16 retaining the same polynomial degree between fits. Median selected rows rose from 635.5 to 2,608 (A) and 1,972 to 2,608 (B). Slewing fits succeeded on all 16 strips with common measured domains. The median RMS difference between independent and pooled response curves was 0.03002 ns (A) and 0.00892 ns (B); maxima were 0.10615 ns and 0.02899 ns. These describe changed response estimates over common in-sample domains.

### Acceptance and matched residuals

Task 1 POS channel counts were unchanged between single and pooled runs. Task 2 POS active strip-bit totals changed from **25,057 to 24,958 (−99)** for A and **78,752 to 78,780 (+28)** for B. Task 3 POS active plane-bit totals changed from **23,970 to 23,889 (−81)** for A and **75,349 to 75,364 (+15)** for B. Task 4 detector acceptance changed **12,055→12,052 (−3)** for A and **37,985→37,987 (+2)** for B. Track acceptance changed **8,560→8,524 (−36)** for A and **26,987→26,986 (−1)** for B. Matched accepted-track counts were 8,489 (A) and 26,967 (B). These are actual sample/acceptance changes caused by applying the different fitted calibration results under the same reconstruction settings.

Leave-one-out (LOO) timing residual RMS, using common finite accepted tracks per plane:

| Acquisition | Plane | Paired n | Independent RMS (ns) | Pooled RMS (ns) | Pooled − independent (ns) |
|---|---:|---:|---:|---:|---:|
| A | 1 | 425 | 0.702033 | 0.702997 | +0.000964 |
| A | 2 | 499 | 0.468297 | 0.469855 | +0.001558 |
| A | 3 | 510 | 0.675945 | 0.678295 | +0.002351 |
| A | 4 | 290 | 1.257026 | 1.260048 | +0.003022 |
| B | 1 | 1,449 | 0.726353 | 0.726578 | +0.000225 |
| B | 2 | 1,620 | 0.497120 | 0.497127 | +0.000007 |
| B | 3 | 1,643 | 0.718851 | 0.719062 | +0.000211 |
| B | 4 | 965 | 1.338607 | 1.338416 | −0.000190 |

The ordinary fitted-track timing residual RMS changes were also small and mixed: across A's four planes they decreased by 0.00008–0.00248 ns; across B's planes they ranged from a 0.00017 ns decrease to a 0.00013 ns increase. Per-plane medians, MADs, RMS and pair counts for all X, Y and T ordinary/LOO residuals are in the machine evidence and `paired_observables.csv` locally.

These are in-sample comparisons on overlapping selected events. They do not establish detector timing-resolution improvement or out-of-sample calibration quality. No geometry correction was made: both runs used the same detector geometry and reconstruction source. Consequently these differences describe calibration values and resulting event/track populations under shared geometry, not an improvement from geometrical correction. A fixed nonoverlapping compatible acquisition is still required for a held-out test.

## Storage reconciliation and limitations

Actual compressed file sizes for the five primary task Parquets plus Task 4 science sidecar were: independent A **6,276,360 bytes**; pooled A **6,282,588**; pooled B **18,752,557**; retained A **12,101,497**. These sums count each product once, excluding Task 0 self-trigger/auxiliary partitions, metadata and DAT; they are descriptive sizes, not a performance benchmark. This resolves the nested J-006 evidence error where `joint_AB.acquisitions.A.storage_bytes` duplicates B: the actual pooled-A product sizes agree with the correct top-level value, 6,282,588 bytes.

No plotter or calibration-comparison failure occurred. Two scratch evidence-collector errors (a duplicated `logs/logs` destination and a string/Path summary-key mismatch) were corrected without rerunning any scientific command; details are in the JSON evidence. No CI run was performed or claimed. No timing-resolution, historical-closeness or calibration-accuracy conclusion is made.

## Handover

A-001R is **EXECUTED**. ChatGPT should review the measured figures, full per-channel calibration CSVs, paired residual summaries, acceptance changes and the one-event B track difference. Full local evidence and logs are under `/home/mingo/a001-real-data-20261209/`; the machine-readable summary is [A001R_VALIDATION_EVIDENCE.json](A001R_VALIDATION_EVIDENCE.json). The pushed evidence-only PNG branch remains separate and unmerged.
