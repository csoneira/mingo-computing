# Live dashboard readiness objective

User priority, 2026-12-16: reliable operational/scientific monitoring before deeper data interpretation. Preserve canonical processing and develop/test/main release policy. P060 is accepted as bounded deferral evidence; default disabled.

1. Qualify execution metadata independently of lake success (P062, supersedes unstarted P061), including durable partial progress after interruption, historical failures, low active retention, missing/stale sources and preserved evidence. Do not equate active-mask retention with event-count efficiency.
2. Verify actual installed dashboard worker/cache/server revisions, automatic refresh, expected station/source coverage, freshness, Error Finder summaries and branch-specific storage/processing isolation. Use targeted read-only checks before changes. Distinguish archive preview from live data, and missing stations from healthy ones. MINGO03 SSH and station-local storage remain open.
3. Make operational warnings and browser refresh reliable without destroying user selections. Add queue/deferred visibility, data/event counts and justified task/station retention criteria where contracts support them. Preserve histogram and calibration provenance.
4. Exercise successful, deferred, unexpected failed, anomalously low-retention and stale/unavailable cases end-to-end including browser; test resource bounds and isolation. Promote reviewed coherent candidate to test; no main release or activation without explicit authorization. Verify production dashboard against actual live sources after authorized deployment.
5. Only then prioritize deeper data interpretation. Do not change scientific thresholds or historical data to make dashboard tests pass.
