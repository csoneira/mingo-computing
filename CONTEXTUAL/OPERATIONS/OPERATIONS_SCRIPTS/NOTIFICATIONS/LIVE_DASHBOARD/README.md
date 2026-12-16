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
