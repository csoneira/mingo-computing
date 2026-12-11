# Codex exchange: P006 host assessment

- Agent: Codex
- Recorded: 2026-12-11T22:04:57+02:00 (Europe/Bucharest)
- Branch: `main`
- Starting revision: `9f382422c4fb600eb5ae862a44764ec9af41309b`
- Packet: P006

## User request

The user said “continue.” The latest synchronized handover authorized P006, a bounded, read-only host assessment of production producers, Parquet lakes, tracker/status artifacts, recent logs and stable Parquet footer samples.

## Execution and result

The independent clone `/home/mingo/mingo-workspace/development/repository` fast-forwarded to `9f382422c4fb600eb5ae862a44764ec9af41309b`; preflight workspace guard passed and final Git status including ignored files was clean. The production checkout was read-only inspected at `/home/mingo/mingo-computing`, `main`, `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, with tracked status clean. No production files, data, processes, schedules or configuration were changed.

The legacy `guide_raw_to_corrected.sh` is scheduled for Stations 0–4. A process snapshot showed long-lived station 0, 1 and 3 guides, the 0/1 self-trigger runner and a Station 3 Task 3 Python process; no long-lived producer process for Stations 2/4. No essential-v3 guide/ingress schedule or process was found. Resolved legacy lake roots are `/home/data/mingo/PARQUET_LAKES/MINGO00`, `.../MINGO01`, `.../MINGO02`, plus Station 3/4 under `/home/data/mingo/MINGO_ANALYSIS_STATIONS`. One-level inventory: 519/90/0/1/0 correctly named Parquets for Stations 00–04. Newest products: Station 00 at 19:58:33 UTC, Station 01 at 19:52:52, Station 03 at 2026-12-10 07:30:57; 02/04 have none. Processed-list CSVs last successfully refreshed at 19:47 UTC contain 519/90/0/1/0 rows and exactly match current lake basename sets after alias normalization (zero missing, extra or duplicate names). This checks name-population agreement, not event contents or scientific correctness.

Production HEAD versus remote-main blob comparison covered 30 installed legacy guide, Task 0–5 and tracker paths: 28 identical, two different (the tracker and realtime tracker scripts), none missing. External storage config, shared path resolver, cleaner and existing consistency checker matched. The active reconstruction source is still the separate legacy contract; no conclusion that Essential Step 1 v3 is installed or activated.

Five stable published Parquets were sampled with the configured production Python and PyArrow footer reader: two each for Stations 00/01 and one for Station 03. All footers were readable; schema width was 667 columns, with 50,000 rows per sampled Station 00 file, 35,914/32,951 for Station 01 and 22,440 for Station 03. No full event payload was decoded. Last 500 lines of the four sampled current guide logs had zero traceback, exception, standalone ERROR, ENOSPC, EIO, missing-file or nonzero-exit signatures; warnings were 8/12/8/0 for station 00/01/03/self-trigger respectively. This is bounded evidence only.

`/home/data` had 343 GB free (61% used, 1% inodes); root `/` had 34 GB free (85% used). Realtime report files under `/home/mingo/mingo-computing/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/FILE_FLOW_TRACKER` were last observed at 19:50; their reused deep snapshot reached 60,180 seconds old. The full tracker last exited 0 at 03:11; processed-list refresh exited 0 at 19:47 and realtime job status exited 0 at 20:00. Stale flow states include large stranded-intermediate and metadata-only populations (e.g. Stations 00: 2,412/1,589; 01: 541/1,542; 03: 2,627/4,619). These are not treated as fresh queue counts or new failures. Station 03 is a follow-up concern: processing was active but no final lake file was newer than about 36 hours. Station 02/04 empty lakes may reflect acquisition availability; that remains unknown. The existing consistency report was not invoked or used as a completeness oracle under the packet's warning about its semantics.

## Commands, tests and limitations

- Fetch of exact remote `main` initially failed with a GitHub connection error (exit 128); retry succeeded and fetched `9f38242` (exit 0).
- Fast-forward-only synchronization and preflight workspace guard: exit 0.
- Read-only production Git status, active process/cron inspection, bounded filesystem/lake and metadata inventory, CSV comparisons, log tails, source blob comparisons and Parquet footer sampling: completed without production writes; commands returned successfully except the optional cross-repository `git diff` below.
- Optional `git diff` by production commit SHA failed (exit 128) because that commit object was absent from the development clone. Independent `git rev-parse` blob comparisons from each repository supplied the source identity comparison instead.
- First-pass set comparison used a faulty `mi` alias normalization and was not interpreted. Corrected normalization was rerun; the processed-list/lake set comparison results above are from the corrected run.
- No tests were run or authorized. No private run output was created. Raw acquisition basenames, event data and configuration values were omitted from the repository record.
- Approximate overall session duration: 7 minutes, exceeding the packet's 5-minute target. Work stopped at the authorized bounded scope.

Full sanitized aggregate results, absolute source/report/log paths and limitations are in `DOCUMENTATION/AUDIT/CONTINUATION.md`. Next actor: ChatGPT for independent scientific and operational review. P006 is executed; no new packet is authorized until review.
