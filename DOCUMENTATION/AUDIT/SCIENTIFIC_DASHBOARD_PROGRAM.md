# Scientific dashboard program

User specification, 2026-12-16. The dashboard unifies the existing scientific GUIs and plotters, not a second reconstruction pipeline. Canonical readers, populations, units and provenance remain authoritative. No new producer execution-status column.

## Required navigation

- Simulation
  - Digital Twin processing times: reproduce simulation_status_timeline_gui.py duration/step/UTC observations; duration distribution, quantiles and activity per selected interval.
  - Parameter space: reproduce plot_param_mesh.py and its config, cos_n, flux, plane efficiencies, selected rows, execution time, marginal distributions and pairwise plots; distinguish completed registry and pending mesh (not proof of active computation).
- Reconstruction
  - Station connectivity: MINGO01–04 network/authentication, last received acquisition, last reconstruction, storage and queue/deferred visibility; distinguish MINGO00 simulation source. Separate reachability, authentication, delivery, processing and freshness. No invented health from missing roots. Use explicit existing authenticated SSH routes with bounded timeouts and strict host-key verification; separate probe authorization from production activation.
  - Execution metadata: exactly five vertical Task 0–4 time-series rows, common UTC window and fixed [0,1] scale, stable station colours blue/orange/green/purple/brown following existing GUI. Preserve intermediate observations, historical -1 markers distinct from zero progress; no lines between unrelated acquisitions. Toggle active retention, select interval/stations, inspect acquisitions. Automatic refresh without losing selections; incomplete does not establish failure.
  - Calibration metadata: station subtabs MINGO00–04, variable subtabs qf_pedestal, qb_pedestal, tdif_offset_ns, qfb_coefficients, qtdif_coefficients, tsum_offset_ns, slewing_model; coefficient selector where applicable. Exactly 4×4 panels, rows planes 1–4, columns strips 1–4 (P1s1..P4s4). Same acquisition-time window; preserve units, missing values, definition/group fingerprints, make vs file mode, pooled/reused fit distinction. Incompatible coefficient definitions must not be joined or interpreted as continuous trends.
  - Histograms: Task 0 raw/selftrigger_raw, Task 1 cleaned, Task 2 calibrated, Task 3 listed, Task 4 fitted/fitted_science. Station and real/simulation comparisons, acquisition selection, linear/log, normalized continuous densities and discrete counts. Preserve PRE/POS/REJECTED vs accepted-track and positive-NDF populations; do not aggregate incompatible bins or confuse measurement retention with event efficiency.

## Delivery sequence

P064 source coverage qualified. P065 implements two-domain hierarchy and five-row execution view, fixes QAR compatibility with fractional four-column input; no installed changes. Connectivity and actual physical data routes are independent work, not cosmetic UI changes. P063 saw only station0 canonical root and old worker/HTML; canonical physical delivery still requires closed-file identity/exclusive ownership; no live queue adoption or job activation without explicit approval. Next: targeted route/connectivity inventory and reviewed delivery design; calibration matrix and task histogram tabs; simulation GUI parity; browser/resource/branch candidate qualification; reviewed test promotion; separately authorized release and deployment. Maintain compact header freshness/warnings across views. Keep metadata refresh independent of costly histogram summary construction where measured necessary. Avoid duplication, broad scans and new dependencies.

## Acceptance

Validate all views on representative real and simulation evidence, missing stations, partial progress (P062 0.6), legacy -1, low retention, stale snapshots, calibration definition changes, and empty populations. Verify current installed worker and served interface after approved rollout. Browser controls and rendering must be exercised; source/Node or snapshot tests alone do not qualify browser behavior. Preserve existing scientific algorithms and metadata history.
