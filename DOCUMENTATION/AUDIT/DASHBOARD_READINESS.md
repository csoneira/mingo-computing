# Live dashboard readiness objective

User priority, 2026-12-16: reliable operational/scientific monitoring before deeper data interpretation. Preserve canonical processing and develop/test/main release policy. P060 is accepted as bounded deferral evidence; default disabled.

1. Qualify execution metadata independently of lake success (P062, supersedes unstarted P061), including durable partial progress after interruption, historical failures, low active retention, missing/stale sources and preserved evidence. Do not equate active-mask retention with event-count efficiency.
2. Verify actual installed dashboard worker/cache/server revisions, automatic refresh, expected station/source coverage, freshness, Error Finder summaries and branch-specific storage/processing isolation. Use targeted read-only checks before changes. Distinguish archive preview from live data, and missing stations from healthy ones. MINGO03 SSH and station-local storage remain open.
3. Make operational warnings and browser refresh reliable without destroying user selections. Add queue/deferred visibility, data/event counts and justified task/station retention criteria where contracts support them. Preserve histogram and calibration provenance.
4. Exercise successful, deferred, unexpected failed, anomalously low-retention and stale/unavailable cases end-to-end including browser; test resource bounds and isolation. Promote reviewed coherent candidate to test; no main release or activation without explicit authorization. Verify production dashboard against actual live sources after authorized deployment.
5. Only then prioritize deeper data interpretation. Do not change scientific thresholds or historical data to make dashboard tests pass.

## Evidence accepted after P062

P062 passed the two physical replays and dashboard snapshot regression. The smaller acquisition retained Task 2 progress 0.6; the larger completed all five tasks. No additional CSV columns. CI passed the tested source. Installed worker/server revisions, live coverage and browser behavior remain unverified. P063 is a bounded read-only inventory before deciding the next integrated candidate or operational change.

## P063 operational findings and branch reconciliation

P063 observed a fresh cache from an older installed worker and HTML, with only station0 sources, whose execution metadata was ~47 h old. Physical canonical roots absent; no matching reconstruction line in the inspected user's crontab. The installed production checkout is behind remote main. Separate checkouts confirmed, but actual runtime routes and storage isolation not established. Remote main-only operational file blobs already match develop; test-only freeze commit adds no unique tree content. The develop-only reconciliation records both exact heads as ancestors without changing main/test. P064 qualifies explicit station coverage and source-age reporting using P062 evidence; then review coherent test promotion and a separate authorized deployment plan. MINGO03 connectivity and actual station-local routing remain open.

## P064 acceptance and scientific dashboard program

P064 ten dashboard tests passed, first refresh 1.311 s and unchanged refresh 0.013 s, retained 0.6 and four unavailable roots; both CI workflows passed. Browser and installation unqualified. User requested the full hierarchical scientific interface; [scientific dashboard program](SCIENTIFIC_DASHBOARD_PROGRAM.md) defines required views, existing scientific references and delivery sequence. P065 starts with hierarchy, five-row execution view and QA reader compatibility; actual physical route closure remains a separate priority.

## P065 acceptance and network-control parity

P065 26 tests and JS model passed; both CI workflows passed, no browser or deployment qualification. User clarified that GUI_NETWORK_CONTROL is the authoritative reference for station status and the dashboard should replace required desktop GUIs. Scientific program records exact pinned source, status colors, DAQ freshness threshold, parity and separate authorization for controls. P066 qualifies a minimal read-only probe and observes actual central-host station SSH routes once; no schedule or DAQ change. Physical delivery and reconstruction remain separate.

## P066 acceptance and immediate dashboard update

P066 nine station probe tests passed; both CI workflows passed. Central observation MINGO01 SSH connected, dabc_exe running, recent DAQ file age 1283 s; MINGO02–04 SSH unsuccessful, actual measurement state unknown. No production writes or DAQ commands. User authorized immediate dashboard-only deployment after qualification. P067 pins the already-qualified UI/reader source, retains prior version and backups, updates only the existing refresh cron and HTML, and verifies loopback responses plus freshness. No station probe schedule or reconstruction activation. Physical station canonical roots still absent; new UI cannot fabricate physical metadata. User browser feedback required before further visual work.

## P067 installed dashboard update accepted

P067 verified served source 29c711da0832efc458a75e4deb9b8c4e0884322e and fresh snapshot at 2026-12-16T11:41:33.747808+00:00; seven products, ten execution rows, station0 observed and physical roots unavailable. Rollback preserved. Server/watchdog unchanged; only dashboard refresh entry replaced. Both CI workflows passed. Operator browser feedback is now the next action before additional interface development. Actual periodic station probe UI and physical delivery remain pending.

## P068 browser feedback: data availability before additional visual features

User sees sparse MINGO00 plots and one calibration point. The installed default 24h execution window can exclude the earlier observed station0 records; calibration needs actual acquisition/group inventory. P068 diagnoses served and source counts, legacy versus canonical simulation ownership and existing route evidence; source display defaults to all cached history and labels sparse records. No invented observations, no historical merge, no deployment yet. Prioritize remedying the actual data path over additional decorative views.

## P068 root cause and immediate correction

P068 confirmed one canonical MINGO00 acquisition and calibration group, ten old execution rows, no retention values, empty producer FILES and canonical inbox/working, missing canonical owner marker, no matching ingress/reconstruction schedule in inspected user cron. Historical thousands of task records are distinct legacy contracts, not interchangeable with canonical observations. P069 updates only the history UI. Operational priority is explicitly authorized simulation generator/ingress/reconstruction cutover with ownership and storage gates, a bounded fresh acquisition canary, verified dashboard observations and separate approval for recurring activation. Do not conflate an old simulation acquisition epoch with execution date. Keep history and all existing products intact.

## P069 deployed / P070 route alignment

P069 deployed the history UI, worker unchanged; snapshot still one canonical MINGO00 acquisition. User suspects branch/directory configuration. Source has separate Python, shell, cron, canonical profile and dashboard path mechanisms. [Runtime route alignment](RUNTIME_ROUTE_ALIGNMENT.md) records the intended explicit role contract. P070 identifies actual installed effective paths and gates before changing exact configuration. Do not set global main repo_root to develop or activate processing without authorization.

## P071 accepted / P072 explicit environment selection

No matching scientific schedules observed in inspected user/system cron or timers; no explicit profile. Shell path differs from cron path. P072 implements a central read-only environment selection file and dashboard source resolver, preserving existing observed data roots/provenance and compatibility. No newly created scientific data, writer activation or production redirect. Test and then deploy the dashboard configuration; explicit writer ownership/canary approval remains separate.
