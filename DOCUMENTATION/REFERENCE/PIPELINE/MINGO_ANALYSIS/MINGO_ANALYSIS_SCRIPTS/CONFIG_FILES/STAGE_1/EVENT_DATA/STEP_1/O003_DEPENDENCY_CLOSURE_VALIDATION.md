# O-003 parser/configuration isolation validation

**Status: EXECUTED. Next actor: ChatGPT.** Code checkpoint `a542ceee4e600abf8f090e420a7132e9c76f5aad`; validation ran from synchronized documentation-only descendant `ccad4ea8b347f776b2a54ccf13695756e43d02d5`. Starting branch HEAD was `5c0d9eb39b41bec40b731166863365eb6118dea2`. The only repository changes in this handover are aggregate documentation/evidence and `CONTINUATION.md`.

## Validation and dependency closure

- Exact changed Python compile command from the packet exited 0.
- The prescribed one-thread guide/shared suite exited 0: **60 passed in 8.75 s** (8 guide cases and 5 core-module cases included).
- The single branch-local import inventory exited 0: **47 modules and 9,888 unique module lines**, versus O-002’s 49 modules and 14,040 lines. Neither `step1_shared.py` nor `empty_acquisition.py` appears in the essential static closure. The tested fresh-interpreter regression passed as part of the core suite.
- AST comparison against `git show 5c0d9eb:.../step1_shared.py` found all **18 extracted declarations exactly identical**: 14 parser declarations/constants and 4 configuration-resolution functions. There are no changed or newly introduced declarations in those extracted modules.
- The optional read-only station configuration comparison also passed: the pre-extraction resolver bodies, extracted from the immutable Git object and executed against the current shared configuration loader, produced equal resolved dictionaries for Tasks 2, 3, and 4 for stations 0–4 (15 comparisons). It used the tracked task YAML, parameter, filter, and plot parameter files; it did not run other station acquisitions.

The full inventory and comparison results are in [O003_IMPORT_INVENTORY.json](O003_IMPORT_INVENTORY.json) and [O003_FULL_CHAIN_EVIDENCE.json](O003_FULL_CHAIN_EVIDENCE.json). Static-closure limitations remain those stated by the inventory tool; the result does not authorize removal of unrelated legacy consumers.

## Isolated real-acquisition replay

Pinned source DAT, run dictionary, and O-002 fitted Parquet and manifest all matched their expected SHA-256 values before and after the replay. The DAT was copied atomically to the fresh inbox; its original file was not moved. The single clean-environment invocation from `/tmp` exited 0 in **11.61 s**. Exact command and environment are in `CONTINUATION.md`; stdout/stderr are `/home/mingo/o003-essential-dependencies-20261209/run.log`.

The candidate `/home/mingo/o003-essential-dependencies-20261209/station1/lake/FITTED_LAKE/fitted_mi0126317171353.parquet` is exactly equal to the O-002 reference `/home/mingo/o002-essential-provenance-20261209/station1/lake/FITTED_LAKE/fitted_mi0126317171353.parquet`: 12,137 × 276, same ordered columns, dtypes, index, values, and NaNs; 12,055 nonzero POS events and 8,560 accepted fits. Only `reconstruction_provenance` differs. All five `effective_config_sha256` values and all five native manifest configuration objects match O-002.

The decoded Task 0 coincidence, self-trigger, and auxiliary Parquet partitions also match O-002 in shape, columns, dtypes, index, values, NaNs, and non-provenance attributes. Counts remain 12,137 / 54,347 / 0. Both runs report 66,484 valid parsed lines. Task 2 calibration/configuration/geometry sidecar values match the native Task 2 completion manifest and O-002. All five task CSVs contain one row with a timezone-aware execution timestamp and completion fraction 1.0. The archive lineage verifier and independent checks passed for all five inputs, manifest/input hashes, generation links, fitted hash, and Task 4’s listed input. Inbox and working directories are empty.

The second identical invocation with an empty inbox exited 0 in **0.59 s**. Hash snapshots over the 24 archived, lake, and metadata files were identical. The immutable inputs and O-002 reference artifacts remained at their pinned hashes.

Candidate fitted Parquet SHA-256: `8a4167603812993e71593774ce3e0cb1ae53f1fed01134a643011393e67793a4`. Fitted manifest SHA-256: `6b5b86e3807faaff0ee9770f8be3610dfd583a8d874e5ff62fae9f28f3c273ac`. Acquisition record SHA-256: `e9b03c6e054b0e0e682245d7a6403b22e842203996c144ee5b9a3fb57896673d`.

## Execution notes and limits

Three helper-only issues were recorded and corrected without repository changes: an initialization command initially had a duplicated path and exited 2 before creating the root; the scratch config comparison initially lacked AST source locations, then assumed a filter-path YAML key that is absent; the first replay verifier assumed each native manifest had a `config.source_sha256` map and top-level effective hashes; Task 0/1 have different manifest schemas, while the five effective hashes are in fitted-Parquet `reconstruction_provenance`. The corrected read-only checks compared full native configs and those provenance hashes and passed. No source, test, configuration, numerical criterion, or scientific behavior was modified.

No branch CI runs were listed. This is one station and one acquisition; it does not certify other station inputs, other DAQ configurations, simulation, production, concurrent ingestion, or live cron. O-003 is **EXECUTED**, with no scientific discrepancy or remaining packet blocker. Next actor: **ChatGPT** for review and the next bounded packet. No simulation, production data, live cron, `main`, or Task 5 work was performed.
