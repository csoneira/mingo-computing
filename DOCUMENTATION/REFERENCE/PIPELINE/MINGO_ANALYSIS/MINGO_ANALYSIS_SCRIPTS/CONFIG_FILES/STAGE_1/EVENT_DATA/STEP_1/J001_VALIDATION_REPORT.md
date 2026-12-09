# J-001 centralized join policy validation

**Status: EXECUTED; next responsible agent: ChatGPT for scientific review.**

## Scope and revisions

Validation began at `92979dc79b31ce7c069e8974ba938c7204440b84`. The substantive code checkpoint remains `f30254279927937d0adea3d98be2d5f560af8ecf`; this packet made no source, test, or configuration changes. The active branch is `rewrite/step1-essential`. The tracked defaults resolve to `joined_analysis_files=1` and `joined_analysis_time_tolerance_hours=2.0`.

## Execution

- Changed-Python compilation: exit 0 using the J-001 prescribed `git diff ... | xargs ... py_compile` command.
- Prescribed one-thread focused suite: exit 0, **85 passed in 8.93 s**. This includes `test_tracked_join_policy_default` and `test_unsupported_joint_mode_fails_before_claim`; the latter verified an unsupported join count fails before claiming the input and leaves inbox and metadata unchanged.
- Fresh isolated Station 1 root initialized at `/home/mingo/j001-central-join-policy-20261209/station1` (exit 0). The pinned DAT was atomically copied to its inbox; source and copy SHA-256 are both `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a`.
- The run dictionary's path recorded in O-004 was absent. Its required SHA-256, `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`, was located and verified at `/home/mingo/mingo-c003-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv`; that exact-content file was used. The pinned dataflow config remained `/home/mingo/e004-task2-essential-20261207/DATAFLOW_PATHS_CONFIG.yaml`.
- The bounded guide replay ran once from `/tmp` with `--max-files 2`; it consumed one acquisition and exited 0 in **11.64 s**. Full command and log are recorded in [J001_VALIDATION_EVIDENCE.json](J001_VALIDATION_EVIDENCE.json) and `/home/mingo/j001-central-join-policy-20261209/logs/independent_replay.log`.

## Results against O-004

The candidate is `/home/mingo/j001-central-join-policy-20261209/station1`; the reference is `/home/mingo/o004-essential-batch-20261209/station1` for `mi0126317171353`.

- All decoded Task 0 partitions (coincidence `12137x82`, self-trigger `54347x82`, auxiliary `0x82`) and the fitted table (`12137x276`) compare exactly, including values, dtypes, columns, and index. No scientific DataFrame attrs differ; attrs differ only in per-stage provenance `code_commit_id` and `generation_id`.
- Fitted POS event activity is **12055** and accepted fits are **8560**, matching O-004.
- All five effective configuration SHA-256 values match O-004 exactly: Tasks 0–4 are `8d9bf121…`, `a48dc375…`, `6fe81c1b…`, `52b9ee6f…`, and `f5230158…` (full values in the JSON). Each stage's resolved config and geometry also compare exactly.
- Task 2 calibration payload, resolved config, and geometry compare exactly. The calibration JSON file hash differs because its generation ID is new (`72963aa9…` in O-004; `afdf94c0…` in J-001); this is provenance variation, not a calibration-value difference.
- All five per-task metadata files contain one row for this acquisition with completion fraction `1.0`. Archive verification passed and verified all five consumed input files. Inbox and working directories are empty.
- No numerical or scientific discrepancy was observed. This confirms the centralized policy preserves the independent single-acquisition path; it does not validate actual multi-acquisition joining.

The full output tree is under `/home/mingo/j001-central-join-policy-20261209/station1`; hashes of the fitted output, fitted manifest, and source DAT are in the evidence JSON. A preliminary compound hash-check/initialization command exited 1 without diagnostics and created no root; each hash was then independently checked, and initialization succeeded separately. No data was modified by that failed attempt.

## Remaining limits and handover

GitHub CI was not run by Codex for this packet; validation is the prescribed local compile, focused suite, and single real-data replay.

Only the one bounded Station 1 acquisition was replayed. Joined reconstruction remains unimplemented; count greater than one is expected to reject before any input claim. No source code, tests, production data, Task 5+, or `main` branch were modified. ChatGPT owns the next step: review these results and decide whether to prepare a separately bounded implementation/validation packet for genuine joined analysis.
