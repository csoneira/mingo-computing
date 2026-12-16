# MINGO Live Dashboard — development prototype

Six tabs: Overview, Execution, Calibration, Histograms, Digital Twin, Parameter Space. Independent cache builder and localhost-only HTTP reader. No scientific task, cron, DAQ, simulation or publication changes. No third-party browser requests. Use the existing environment; launch from repository root with explicit sources.

```bash
PY=/home/mingo/mingo-workspace/development/environment/venv/bin/python
MOD=CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD
CACHE=/home/mingo/mingo-workspace/development/scratch/P045/run_001/cache
"$PY" -B -m "$MOD.refresh" --cache "$CACHE" \
  --station-root 0=/absolute/completed/station0 \
  --station-root 1=/absolute/completed/station1 \
  --simulation-times /absolute/simulation_execution_times.csv \
  --registry /absolute/step_final_simulation_params.csv \
  --mesh /absolute/param_mesh.csv
"$PY" -B -m "$MOD.server" --cache "$CACHE" --port 8765
```

All optional simulation input paths are explicit. Omit unavailable ones; no discovery or invented status. Replace example paths with actual verified roots. The cache must be disjoint from repository and input roots. Open http://localhost:8765 on the central computer or use SSH forwarding from a personal computer: ssh -N -L 8765:127.0.0.1:8765 mingo@YOUR_HOST. Only loopback binds. Do not expose publicly.

Refresh is a bounded one-shot builder (default latest five by acquisition plus five by successful execution for each product; up to 70 new summaries per call; 100 calibration acquisitions per station, 5000 execution rows per station, 2000 rows per parameter source, 7 days/10000 simulation timings). Re-running the same command skips unchanged summaries by version, bin count and source stat signature. This is a cache identity, not a physical hash or cryptographic content proof. The browser only reads JSON snapshots. Refresh button reloads the published snapshot, it does not run the builder. Cache files are atomic replacements, old cache entries are not deleted, unpublished or changed sources are excluded on next refresh, and errors/deferred entries are displayed. Manual refresh and finite bounds for prototype; no automatic service/timer setup until benchmark and approval. Cache index is published last; concurrent reader can briefly see old index with newly replaced summary for the same key; subsequent refresh reconciles. No raw-data requests. No credentials or private station configs served.

Histograms: original debug_plots.py quantile edge algorithm, duplicate edges removed, constant sample interval fallback. Store exact counts, edges, finite/active counts, mean, standard deviation, median. Density = count/(n_valid*width). Zero is not excluded by value. PRE/POS/REJECTED are local mask populations (separate independently adaptive edges); Task4 values/residuals only accepted tracks; reduced chi2 requires positive NDF. Discrete multiplicity and NDF use exact categories/counts. Raw and selftrigger raw, cleaned, calibrated, listed, fitted, fitted_science supported; auxiliary and arbitrary unknown columns not interpreted until explicit science catalog. Native charge units are not asserted to be physical pC. Existing CompletedAcquisition checks all published product links and publication barrier. Each summary contains source param_hash values, not recomputed; parameter table can be filtered by copied hash. No claim of native/explicit physical hash equivalence or truth validation.

Parameter Space: latest bounded rows, not full coverage; completed registry vs mesh done=0 (not proof of currently running), existing PDF parameter expansion when applicable. Actual registry rows shown, selectable numeric axes, scatter/histogram, table search. Simulation durations are recorded step execution durations, not queue or reference-reuse proof. Advanced throughput/coverage, exact linked drilldown, browser zoom, automatic incremental scheduling and deployment follow qualification. Legacy PDFs/GUI untouched.

Run focused tests: "$PY" -B -m unittest "$MOD.tests.test_dashboard". No production changes. This prototype must pass archive smoke and resource measurements before deployment.

## Qualified archive preview (P048)

P048 at 29788b10e7bf3aaa93ff2bdc017ec89512fcd00b passed five tests, 14 summaries, 1,726 histograms, exact historical Task 2 supports and source signature checks. Initial refresh 3.164 s, unchanged refresh 0.138 s, total cache 3,352,973 bytes; both CI suites passed. Browser rendering and production workload remain unqualified. The cache contains two acquisitions (one real, one MC), 20 execution records, 384 calibration records, one parameter-source table, and no simulation execution timings. Do not interpret this archive snapshot as live monitoring.

On the central MINGO computer, the user may start a foreground, loopback-only development preview from the existing P048 cache, without regenerating histograms or involving Codex:

```bash
cd /home/mingo/mingo-workspace/development/repository || exit 1
PY=/home/mingo/mingo-workspace/development/environment/venv/bin/python
MOD=CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD
CACHE=/home/mingo/mingo-workspace/development/scratch/P048/run_001/histogram-cache
"$PY" -B -m "$MOD.server" --cache "$CACHE" --port 8765
```

Use the qualified development checkout, not the production checkout. If the port is occupied, do not stop an unrelated process; choose another port and forward that same port. From a separate terminal on the browser computer, if remote, run `ssh -N -L 8765:127.0.0.1:8765 mingo@YOUR_HOST`, then open http://localhost:8765. If browsing directly on the MINGO computer, no SSH tunnel is necessary. Ctrl+C stops the foreground server; there is no daemon, scheduler or production deployment. Report interface defects and missing data before live-source selection. Task2 investigation remains paused.

## User-authorized automatic archive-preview server (P049)

The central MINGO user's cron runs the watchdog every minute. It starts the loopback-only server if absent, never stops an existing process, and uses an inherited exclusive lock to prevent duplicate managed instances. A running foreground preview is left alone; after Ctrl+C the watchdog can take over. The installed application and copy of the qualified P048 cache are under `/home/mingo/.local/share/mingo-dashboard`; existing scratch evidence is preserved. No production data or live refresh is configured. The interactive SSH login notice is appended once to .bashrc, and the crontab is preserved with one additional tagged line. Installer refuses conflicting existing managed configuration, backs up originals privately, and verifies the result. Run as mingo with the permanent development interpreter from the independent checkout, only when authorized:

```bash
cd /home/mingo/mingo-workspace/development/repository
/home/mingo/mingo-workspace/development/environment/venv/bin/python -B -m CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.install_watchdog
```

On Manzanita, keep `LocalForward 8765 127.0.0.1:8765` in the existing Host mingo configuration. Open `ssh mingo` and browse http://localhost:8765. The SSH session must remain connected. If the foreground preview is still running, stop it normally with Ctrl+C; run the installed watchdog with --verbose or allow the next cron tick. Logs are server.log and watchdog.log in the private install directory. No automatic log rotation yet; inspect size periodically. To disable automatic restarts, remove only the tagged mingo-dashboard-watchdog line via `crontab -e`; to remove the notice, remove the marked login block from .bashrc. Stop a confirmed managed process separately if desired; do not kill unrelated listeners. A listening but unresponsive managed process is not automatically killed. No sudo, firewall change, public listener or unrelated cron edits. Live-data refresh is a separate, not-yet-configured feature.

## Incremental live-source worker (P050 development)

`refresh --backfill` checks fully published acquisition groups and progressively builds all seven supported product summaries, not only those currently visible in the recent index. Recent acquisition and execution selections have priority; per-station quotas prevent one station consuming the entire build budget. Unchanged summaries use immutable names derived from source stat signatures, bin count and format version; no Parquet or summary JSON read is required to reuse them. The recent index remains bounded. A changed source produces a new key, leaving old snapshots intact. The browser continues to read the same API. The worker does not delete old summaries. Deferred work is counted, not a scientific failure. Each pass still scans candidate groups and reads bounded metadata; actual live inventory/runtime must be measured before enabling cron. Five GiB free-space reserve by default, one worker lock per cache. The existing auxiliary product remains excluded pending an explicit scientific column catalog. Full acquisition publication is required, so earlier task outputs become eligible when the group completes, not while a writer is active.

Use a separate pilot cache; never overwrite the installed archive preview until real sources and health have been checked. Explicit station roots with the v3 marker, live timing CSV, registry and mesh only; absent sources must be reported, not substituted with archive or legacy paths. Proposed live cadence one minute, nice 15 and idle I/O priority, at most 35 new summaries per cycle, one thread per numerical library. No scheduler activation in P050. Existing preview remains available.

## Per-file live refresh (P051)

The diagnostic reader no longer uses CompletedAcquisition or a group-level publication guard. Each supported lake file is independently eligible when it is a regular hard link to its immutable archived counterpart; the producer fsyncs archived bytes before linking. Read only lake products, never working files. The fitted-science sidecar is the sole dependency exception: it waits for fitted so accepted-track masks and event IDs can be joined. This does not change the guide's own publication transaction (currently the guide links products after all Tasks 0–4 finish). The worker can process files as soon as the producer actually links them, not before. No reconstruction changes. Directory inventory and stat checks remain O(number of files), but unchanged products are not reopened; parsed metadata is memoized by stat signatures and relevant settings. Metadata may be reparsed when its source changes; simulation time-window filtering still occurs. Recent index remains bounded. A separate cron refresh every minute uses a revision-pinned private worker copy, nice 15, idle disk priority, single-thread numerical libraries and one lock; maximum 35 new summaries per run, 5 GiB reserve. No deletion. Live metadata unavailable sources are indicated in the snapshot; old archive preview is preserved in backup, and the initial index publication refuses errors. If the original foreground preview is still running from scratch, stop it normally so the existing server watchdog takes over the installed cache. The existing browser Refresh snapshot button retrieves new data; automatic browser polling is not included in this change.

## Execution health (P061; superseded by P062)

Overview uses latest station/acquisition/task observations including failures without lake products. Status -1 is failure, 0 start without terminal record, 1 success. Later append order wins at equal timestamps. Raw history is preserved. Missing, empty and stale metadata sources are visible; cached fallback is not fresh evidence. The 0.5 initial adjustable retention floor is exploratory, not a scientific gate. Legacy snapshots explicitly lack health information. No installed service changes or automatic browser polling in this packet.

## Checkpoint progress (P062; physical replay and snapshot qualified)

The existing four CSV columns are unchanged. The guide durably appends 0 before launch and 1 only after validating required products and reading local retention. Each canonical child script optionally receives the guide-owned progress CSV and durably appends increasing intermediate fractions. Task 2 reports group preparation (20%), pedestal (30%), time difference (40%), charge front/back (50%), charge/time-difference (60%), time sum (70%), slewing (80%), local acceptance (85%), product construction (90%) and output writing (95%). Saved-calibration mode skips unused milestones. The other tasks report completed loading, reconstruction/filtering and writing checkpoints. These are milestones, not runtime estimates; joined Task 2 progress represents the shared batch. Failed/interrupted new attempts leave the last checkpoint unchanged, without requiring a final write. Historical -1 remains readable. A later attempt starts with a new 0. Task completion is not acquisition publication; lake eligibility remains separate. Overview displays recent progress bars and incomplete/age warnings, polls the cached snapshot every 30 s when visible, and warns about stale snapshots. Other tabs retain manual refresh to avoid resetting interactive controls. Five-minute incomplete and three-minute cache age warnings are exploratory, not proof of failure. No installed service changes.

## Station coverage (P064; qualification pending)

The installed live worker explicitly expects station IDs 0–4; manual refresh defaults to only its explicitly supplied roots. The Overview lists missing roots even when no product or execution row exists, distinguishes incomplete/stale metadata from observed metadata, and shows the latest observed execution and successful Task 4 timestamps with their ages. These are bounded observations, not proof of detector connectivity, a healthy schedule, or final lake publication. Snapshot age is independent. If all live roots disappear, the worker retains the previous snapshot and the UI cache-age warning applies; it does not fabricate current data. No changes to acquisition metadata or installed services.

## Scientific navigation and execution time series (P065; qualification pending)

See DOCUMENTATION/AUDIT/SCIENTIFIC_DASHBOARD_PROGRAM.md for the requested full program. Two top-level domains with nested views preserve existing simulation/calibration/histogram content. Execution displays five task rows sharing a UTC interval and [0,1] range, stable station colours and unconnected recorded observations. Historical -1 is a hollow marker at zero, not a new zero value. Retention and lookback selections persist during Overview/Execution polling; other views remain manual. Station connectivity view currently reports source coverage, not an actual network/SSH probe. Calibration grid, task histogram subtabs and broader simulation parity remain planned. No deployment.

## Dashboard-only qualified upgrades

P067 is the explicitly authorized first short feedback-cycle upgrade, pinned to 29c711da0832efc458a75e4deb9b8c4e0884322e. Use the linked P067 packet and exact audited old pin; do not run the original first-install utilities over an existing installation. The upgrade verifies installed server/watchdog, old worker blobs and HTML, preserves both worker trees and private backups of exact old/new crontab, old/new HTML, index and manifest; changes only the dashboard refresh cron entry and atomically replaces HTML after a successful initial live refresh. The displayed source revision and installation UTC are embedded at deployment; snapshot age is separate. Server/watchdog are not restarted. On failure it restores only unchanged upgrade-owned HTML/cron bytes and retains cache/evidence; manual review is required for external conflicts. No reconstruction changes or scheduled station probes. Browser reload and visual feedback remain necessary. No deletion or package installation.
