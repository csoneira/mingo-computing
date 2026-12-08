# O-001 isolated essential Step 1 runner validation

**Status: EXECUTED. Next actor: ChatGPT.** Applicable code checkpoint `28c8a326ab7ef7b62536be9e0d157a8f8dd85210`; validation started and ended at this same code revision. Branch `rewrite/step1-essential` was clean and synchronized before the run. The report/evidence commit is documentation and inventory only. No scientific source, tests, configuration, production data, live cron, or `main` was changed.

## Commands and outcomes

The branch fast-forwarded from `c9d2ec7c82f2804ad00523bac8a4d234d7b1cc02` to `28c8a326ab7ef7b62536be9e0d157a8f8dd85210`. All scratch outputs are isolated under `/home/mingo/o001-essential-guide-20261208/`.

- `py_compile` on `guide_essential.py`, its test, canonical Task 0, `essential_raw_mapping.py`, and `audit_essential_imports.py` — exit 0.
- One-thread `pytest -q .../STAGES/STAGE_1/EVENT_DATA/STEP_1/test_guide_essential.py` — **4 passed**.
- One-thread `pytest -q .../SUPPORT/SHARED_CODE/tests/test_essential_reconstruction.py .../SUPPORT/SHARED_CODE/tests/test_step1_raw_parser.py` — **11 passed**.
- Independent Task 0 mapping comparison — exit 0; new and preserved legacy mapping functions agree exactly over all 64 physical columns. Six filename/station examples (including station `I` alias and case-insensitive extension) matched both implementations.
- Static import inventory command from the packet — exit 0. It reports **48 modules, 14,250 unique module lines, zero exact duplicate function-body groups**. This is only a static candidate inventory; dynamic imports and external/configuration references still require review.
- The prescribed clean-environment full-chain invocation from `/tmp` — exit 0. Task 0 through Task 4 each completed. Status timestamps span 7.42 seconds from Task 0 start to Task 4 completion; this is the recorded task-status interval, not an external wall-clock measurement.
- Exact decoded fitted-table comparison with E009-R — passed. Empty-inbox re-invocation — exit 0; hashes of all 24 archived, lake and metadata files were unchanged.

The first typed guide-test path had an extra `MINGO_ANALYSIS` component; pytest reported the path missing and ran no tests. The corrected exact invocation then passed all four tests. The standalone mapping helper initially lacked the checkout on `sys.path` and exited with `ModuleNotFoundError`; adding the checkout path to the helper fixed it, and the independent comparison passed. The first full-chain verifier assumed the post-archive input path would equal the archived path; this check exposed a real provenance path issue described below. The corrected verifier completed the independent table and metadata checks. The first no-work snapshot comparison exited 1 because it compared Python tuples with JSON-decoded lists; the runner itself exited 0, and a type-normalized hash-list comparison passed. No failed analysis or reconstruction command was retried.

## Pinned inputs and outputs

Pinned artifacts were checked before the run and again after the empty-inbox invocation; all hashes matched:

| Artifact | SHA-256 |
|---|---|
| Original DAT `/home/mingo/e001-task0-replay-20261207/input/mi0126317171353.dat` | `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a` |
| Station 1 run dictionary `/home/mingo/c026-linear-replay-20261207/task2_coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv` | `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23` |
| E009-R fitted baseline `/home/mingo/e009-task4-essential-20261208/output/fitted_mi0126317171353.parquet` | `0cb450f5971aa9ce3c7712b6bfae6dcfe29542710b1708589d41693336043457` |
| E009-R completion manifest `/home/mingo/e009-task4-essential-20261208/output/complete.json` | `fe8237a3ebaf72b7970d47a5a597dec05405eedfebdc3a3cb2347b95c42b164a` |

The packet's suggested baseline manifest filename `fitted_mi0126317171353.complete.json` was absent; the pinned manifest is actually `output/complete.json`, and its hash matches the supplied expected value.

The fresh station root is `/home/mingo/o001-essential-guide-20261208/station1`. The DAT was copied to an inbox temporary name and atomically renamed to `/inbox/mi0126317171353.dat`; the original remained unchanged. The final fitted product is `/home/mingo/o001-essential-guide-20261208/station1/lake/FITTED_LAKE/fitted_mi0126317171353.parquet`, SHA-256 `6f1dc67b507ded8c2fb6faa5396faa1d05961e32796d1a19752f53c1eff65ca1`; its completion manifest SHA-256 is `e73a707a45a33d5885835ad8e15fec0db5482d168599f08894b84dd37591a674`.

The strict table-level result and all stage generation/path records are in [O001_FULL_CHAIN_EVIDENCE.json](O001_FULL_CHAIN_EVIDENCE.json), SHA-256 `72cfe7a6c904bde754367a4344d3232b100fc15db7356437dd52e0b5da0d97b2`. The static inventory is [O001_IMPORT_INVENTORY.json](O001_IMPORT_INVENTORY.json), SHA-256 `6bde78d46792d57252de7e8cdc60462e77db893ec5671981477e0ff4a1260513`.

## Reconstruction comparison and operational contract

The new product is **12,137 × 276** and exactly equals E009-R in ordered columns, dtypes, index and every decoded cell value/NaN. There are no table mismatches. It retains **12,055 nonzero `pos_event_activity` events** and **8,560 accepted tracks**. Every Task 0–4 effective configuration hash matches the baseline. The `reconstruction_provenance` attribute differs only in expected per-run code commit/generation stamps; Task 0 and Task 4 source hashes differ at this checkpoint, while Task 1–3 source hashes match.

Task 0 preserved all recorded raw partitions: 12,137 coincidence, 54,347 self-trigger, and 0 auxiliary rows (66,484 total); the auxiliary Parquet and its manifest remain present. The original DAT, each Task 0–3 Parquet and completion manifest, Task 2 calibration metadata, and the final fitted product are in the completed/scratch root. The acquisition completion record binds the source hash, five generation IDs and fitted-product hash. Inbox and working directories are empty after success. All five `metadata/task_N.csv` files contain exactly one row for this acquisition, a timezone-aware UTC execution timestamp, and completion fraction `1.0`:

| Task | UTC execution timestamp |
|---|---|
| 0 | 2026-12-08T17:35:34.728542+00:00 |
| 1 | 2026-12-08T17:35:37.527802+00:00 |
| 2 | 2026-12-08T17:35:38.355691+00:00 |
| 3 | 2026-12-08T17:35:41.019237+00:00 |
| 4 | 2026-12-08T17:35:42.146837+00:00 |

`metadata/calibration_mi0126317171353.json` (SHA-256 `b9397224ec1c25864db6842d6e9025c748e7ff3f5b8d9862643ae7e40663a432`) is byte-level JSON-equivalent in content to the Task 2 completion manifest's actual calibration, configuration and geometry, augmented with acquisition, source hash and Task 2 generation binding. The archived Task 2 completion manifest hash is `1dfe6e0ded68817705397ee72c0ddb29b5e18ff20e90bbcffcf3f59119411ffc`; acquisition-level completion record hash is `503ea47f359a9ae5b7317954120002e8c7a3db313ef5288e839eaaa848070b92`. No calibration values were invented or edited.

An identical runner command with the inbox empty exited 0 and did not change any hash under completed/, lake/ or metadata/ (24 files checked). It did not repeat reconstruction or alter status.

## Provenance path discrepancy for ChatGPT review

The runner archives the whole working acquisition directory by renaming `working/mi0126317171353` to `completed/mi0126317171353` after fitted publication. Every Task 0–3 completion manifest and the Task 4 fitted completion manifest retains an absolute `input` path under the former `working/` location. After the rename, those five recorded inputs no longer exist at their recorded paths. The corresponding archived source/product files do exist under `completed/`, and generation lineage is consistent; the Task 4 manifest points to upstream generation `9764e08e8e904d42aa201b68dd010baa`, which matches archived Task 3. However, the fitted manifest does not supply an input content hash for the Task 3 listed file. The acquisition-level completion record does preserve both the former working path and final archive path plus the original source hash and all generations. This is a concrete provenance usability limitation, not a reconstruction-value mismatch. No path rewrite or source modification was attempted. ChatGPT should decide whether the runner should publish relocatable paths/identities or an explicit path mapping before the candidate workflow is handed to the old guide/cron interface.

## Handover

O-001 is **EXECUTED**, with the stale post-archive input paths recorded as an architectural finding for review. No reproduction, calibration or acceptance discrepancy was found. The execution used one real MINGO01 acquisition, one pinned run dictionary, and one saved E009-R baseline; it does not certify other stations, future inbox producers, crashes during a task, concurrent acquisitions, production lake policy or live cron. Current branch CI query returned no runs for `rewrite/step1-essential`; PR #5 remains OPEN on the separate `fix/task2-calibration-contract` branch at `c44b8cee314b2a20190a1332365e27cda946ad21`. Next actor: **ChatGPT** for scientific/architectural review. No live cron, production operation, or `main` merge was performed.
