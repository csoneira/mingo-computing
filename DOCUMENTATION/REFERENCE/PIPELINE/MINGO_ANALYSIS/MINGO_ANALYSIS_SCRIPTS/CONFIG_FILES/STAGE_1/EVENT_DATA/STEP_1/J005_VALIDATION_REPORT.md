# J-005 Cartesian residual and compact-schema validation

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.** All prescribed validation stages completed, including an initially misconfigured reuse attempt followed by a correctly configured file-mode run to a separate fresh output. No scientific source, tracked test, or tracked configuration was modified.

## Revisions and environment

- Branch: `rewrite/step1-essential`.
- Starting local revision: `04687c24df7217d46ca002d269848d61d9317231`.
- Fast-forwarded from origin by two commits to source checkpoint `01f1d30ea513ea5190765fa4df53fcc8581c9640`.
- Interpreter: `/home/mingo/mingo-computing/.venv/bin/python`.
- Fresh evidence root: `/home/mingo/j005-cartesian-residuals-20261209/`.
- The final documentation commit revision is recorded in the pushed Git history; the source checkpoint above remained unchanged during validation.

## Compilation and focused tests

Changed-Python compilation exited **0** using the J-005 command:

```bash
git diff --name-only -z 47e90a99f95b4bd4e93d8be9e3e247ca329b85bd b0ca89ae61a5b7d5277280c85752b6e7365af264 -- '*.py' | xargs -0 /home/mingo/mingo-computing/.venv/bin/python -m py_compile
```

The focused command used the 21 tracked paths listed in the active J-005 packet (guide test under `STAGES/STAGE_1`, 18 earlier focused tests, `test_essential_columns.py`, `test_task4_timtrack.py`, and `test_task4_fit_batches.py`), with one BLAS/OMP/MKL thread. Result: **152 passed, 13 warnings in 10.10 s; exit 0**. Warnings were 11 NumPy timedelta deprecations and 2 SciPy covariance warnings. Full command and output: `/home/mingo/j005-cartesian-residuals-20261209/logs/focused_pytest.log`.

## Independent acquisition replay

The isolated Task 0–4 guide ran on A (`mi0126317171353`) with the pinned run dictionary and clean environment. Guide exit **0**, real time **9.47 s**. Log: `/home/mingo/j005-cartesian-residuals-20261209/logs/run_independent_A.log`.

The default ordered widths were exactly **75/81/90/46/83**. Raw partitions contained 12,137 coincidence, 54,347 self-trigger, and 0 auxiliary rows. All retained Task 0–3 values and all retained legacy Task 4 values (mapped mixed-activity masks and `x/y` to `x0/y0`) matched O004 exactly, including order, dtype and NaNs. The fitted table was 12,137 × 83; `validate_row_fitted` and all activity-pattern checks passed. Geometry was float64 `[0, 90, 190, 420]` mm. Detector acceptance was **12,055** and accepted tracks **8,560**, matching O004. The actual calibration payload and geometry matched O004 exactly. No exposure fields, `_or` aliases, `tt_*` columns, or Parquet attributes were present. Archive and fitted-lake files shared an inode; inbox and working directories were empty; metadata contained five two-row status CSVs and one calibration JSON.

Detailed exact-column and population evidence: `/home/mingo/j005-cartesian-residuals-20261209/independent_validation.json` and `/home/mingo/j005-cartesian-residuals-20261209/logs/validate_independent.log`.

## Joined A+B replay

A scratch copy of `config_step_1.yaml` changed only `joined_analysis_files` from 1 to 2; both retention flags remained false. B was delivered before A. The guide selected chronological A then B and exited **0**, real time **24.25 s**. Log: `/home/mingo/j005-cartesian-residuals-20261209/logs/run_joint_AB.log`.

There was one Task 2 configuration load and two per-acquisition Task 2 products, consistent with one pooled fit. Raw and cleaned retained values matched O004 exactly. Task 2, 3 and 4 retained values matched the J-002 joint references exactly after the authorized mask-name mapping and exclusion of newly introduced Z and method-specific Cartesian residuals. The shared calibration payload matched J-002 exactly after removing only its historical `joined_analysis` provenance wrapper; geometry matched exactly. Both new calibration records listed `[A, B]` and shared the same calibration payload.

| Acquisition | Rows × columns | Detector accepted | Track accepted | O004 independent acceptance delta (detector / tracks) |
|---|---:|---:|---:|---:|
| A | 12,137 × 83 | 12,052 | 8,524 | −3 / −36 |
| B | 38,299 × 83 | 37,987 | 26,986 | +2 / −1 |

These are observed event/track acceptance changes under the pooled calibration; they are not timing-resolution improvements. Per-member exact schema, mask, geometry, archive and calibration evidence: `/home/mingo/j005-cartesian-residuals-20261209/joint_validation.json`.

An empty repeat exited 0 and left every file hash under the joint station root unchanged. A duplicate A redelivery was rejected before claim with `FileExistsError: Acquisition already published or interrupted`. The test copy was removed and the station-root snapshot returned exactly to its pre-check hashes. The Python guide rejection was expected; the surrounding shell also exited 1 after the checks because its final status-print referenced an unset variable. Evidence: `/home/mingo/j005-cartesian-residuals-20261209/logs/empty_repeat.log`, `joint_before_empty.sha256`, `joint_after_empty.sha256`, `duplicate_redelivery.log`, `joint_before_duplicate.sha256`, and `joint_after_duplicate.sha256`.

## Cartesian TimTrack residual audit

One current noncompact reference fit was run per listed reference: O004 independent A, J-002 joint A, and J-002 joint B. The current compact outputs were compared against the captured private TimTrack fields before fit combination. Log: `/home/mingo/j005-cartesian-residuals-20261209/logs/validate_cartesian_residuals.log`; machine evidence: `cartesian_residual_validation.json`.

- All 24 ordinary and external residual values matched the historical private fields exactly: new X residual × `ss` equals historical `tdif`; Y equals historical `ystr`; T equals historical `tsum`, including NaN support. New X residuals are in mm and new Y/T are in mm/ns.
- Independent measured-minus-TimTrack-prediction checks passed exactly for Cartesian X/Y/T. No finite residual occurred outside accepted plane support; ordinary residual support was exactly accepted planes for converged TimTrack fits.
- Six combined track parameters and four fit-state fields matched exactly.
- Cartesian weighted chi-squared matched captured `tim_th_chi` within `1e-12`; maximum absolute differences were `1.42e-14` for independent A and joint A, and `5.68e-14` for joint B. The calculation used `anc_sx=14.98962290749481 mm`, `anc_sy=25 mm`, and `anc_sts=0.35 ns`, with no strip-speed conversion.
- TimTrack attempted/converged/absent event counts: independent A **8,560 / 8,560 / 3,577**; joint A **8,524 / 8,524 / 3,613**; joint B **26,987 / 26,987 / 11,312**. There were no attempted nonconverged fits in these populations. External residual finite counts per axis were 1,742 / 1,733 / 5,685, respectively.

This verifies residual representation and fit consistency only. It establishes no experimental timing-resolution improvement.

## Optional retention and storage measurements

Full retention exited **0**, real time **9.57 s**; log `/home/mingo/j005-cartesian-residuals-20261209/logs/run_retained_A.log`. Ordered widths were exactly **75/81/154/174/214**. Every default-schema projection exactly reproduced the independent default table. Inherited raw measurements, calibrated strips, and all three Task 4 diagnostics matched their upstream/O004 references exactly. Exposure fields, plane Qdif/Tdif, OR aliases, and topology aliases remained absent.

Actual compressed file sizes (Parquet output as written by the run):

| Task | Default bytes | Full bytes | Full minus default |
|---|---:|---:|---:|
| 0 | 1,214,606 | 1,214,606 | 0 |
| 1 | 1,319,531 | 1,319,531 | 0 |
| 2 | 1,655,271 | 2,692,641 | 1,037,370 |
| 3 | 1,099,968 | 3,449,968 | 2,350,000 |
| 4 | 1,961,256 | 4,399,127 | 2,437,871 |

Identical PyArrow/Zstandard scratch writes with cleared attrs and `index=False` measured the four Z columns at **2,184 bytes** marginal on the fitted table. Details: `/home/mingo/j005-cartesian-residuals-20261209/retention_validation.json`.

## Calibration file-mode reuse

The first reuse attempt set each station-indexed mode to the one-element list `[file]`. For station 1, index 1 was absent, so the configured default was `make`. The sidecar confirms that attempt ran in make mode; its exact comparison failed, including 401 differing `activity_16bit_filter` rows and calibrated magnitudes. This was an invalid reuse setup, not evidence against file-mode application. It was preserved at `/home/mingo/j005-cartesian-residuals-20261209/reuse/A/task2/` with log `logs/run_calibration_reuse.log` and discrepancy summary `calibration_reuse_discrepancy.json`.

The scratch modes were then set to scalar `file` for all five calibration families and the effective configuration was checked before execution. To preserve the failed attempt and avoid overwriting, the authorized Task 2 run wrote to a separate fresh path `/home/mingo/j005-cartesian-residuals-20261209/reuse_file/A/task2/`. Exit **0**, real time **1.95 s**. Its sidecar reports mode `file`; all five effective mode keys were `file`. The complete decoded **12,137 × 90** calibrated table matched the J-005 joint-A Task 2 table exactly, including dtype, values, row order and masks. Calibration payload and geometry matched exactly; the source calibration JSON SHA256 `03c859842a5be4c83751be51fe6c4bc45460fed9646553bb548ae9861c89444d` was unchanged. Evidence: `calibration_reuse_file_validation.json`, `logs/run_calibration_reuse_file.log`, and `logs/validate_reuse_file_corrected.log`.

The external scratch config copy emitted 14 parameter-reference warnings for historical Task 1 references outside that copied directory, while explicitly copied Task 2 parameter and filter CSVs loaded. The effective file mode was verified and the resulting complete Task 2 table was exact. These warnings and the initial wrong mode selection are included for review; no tracked config was changed.

Other transient command/verifier issues were non-scientific and corrected without changing data: the first guide initialization lacked its intermediate `independent/` parent (guide traceback was `FileNotFoundError`; the parent was created and initialization then exited 0); a deliberate scratch-YAML `diff -u` returned its normal status 1 and `set -e` stopped that shell before initialization (the subsequent run used the already verified one-key diff); and an initial corrected-reuse verifier had a shape-assertion typo (`a.shape == b`) before any table comparison (the corrected verifier then passed). The duplicate-redelivery guide rejection itself was expected and verified; its shell wrapper ultimately returned 1 because the final echo referenced an unset variable after cleanup and hash-restoration checks had passed.

## Integrity, logs, limitations and handover

The pinned O004 DAT files, 61 additional O004/J-002 reference/config artifacts, the run dictionary, and all tracked Task 0–4 configuration files were hash-snapshotted before and after the validation series. **All 65 pinned file hashes were unchanged.** A SHA256 `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a`; B `3cb1ea7c236bb2c33f70221f2011c936cea878d9d6d9f357a26c32face55e3b0`; run dictionary `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`. Snapshots: `/home/mingo/j005-cartesian-residuals-20261209/pinned_pre.json`, `pinned_post.json`, and `pinned_immutability.json`.

Because `strace` was installed, one fresh isolated independent-A replay was run under `strace` (real time **11.23 s**) to capture the requested file-open trace. Its five stage Parquets, three Task 0 partitions, calibration payload and geometry were exactly equal to the primary untraced independent-A replay. The trace shows the original DAT and expected stage Parquet chain opened; five status CSVs were opened only for append/write, the calibration JSON only for create/write, and no completion JSON, manifest, report, or status/calibration JSON read occurred. Trace: `/home/mingo/j005-cartesian-residuals-20261209/logs/independent_A_file_open.strace`; parsed summary: `/home/mingo/j005-cartesian-residuals-20261209/file_open_trace_summary.json`; exact replay comparison: `/home/mingo/j005-cartesian-residuals-20261209/traced_replay_comparison.json`; traced output root: `/home/mingo/j005-cartesian-residuals-20261209/trace-independent/station1`.

Validation was limited to station 1 and acquisitions A/B; no other station or simulation was run. Legacy Task 5 still requires consumer migration and explicitly rejects the compact schema. No production data, live cron, `main`, or other branch was modified. No timing-resolution improvement is claimed.

The J-005 execution is complete; ChatGPT is next to review the recorded acceptance changes, Cartesian residual contract, scratch configuration warnings, and trace evidence. Production/deployment remains unapproved.
