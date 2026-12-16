# Explicit runtime route alignment

User observation 2026-12-16: branch/directory selection may be the reason the dashboard sees only one MINGO00 acquisition. This document distinguishes proposed architecture from verified host configuration.

## Existing mechanisms

- `CONTEXTUAL/CONFIG/config_paths.yaml`: `path_config.load_repo_paths` discovers source checkout; optional `DATAFLOW_PATHS_CONFIG` and `repo_root` override also redirect stations/config/runtime paths. Do not globally point a main process at develop.
- `CONTEXTUAL/CONFIG/CONTENTS/environment/dataflow.sh`: shell independently derives DATAFLOW_ROOT from its own file and selects that checkout's .venv. Cron template substitutes @REPO_ROOT@; `run-job.sh` uses that root's production-enabled marker.
- Canonical Step1 external profile: explicit station root, registry/run config, step1 config, resource limits, global/station activation. It is not the Git path override.
- Installed dashboard: private version-pinned worker; live-config.json selects simulation timings/registry/mesh; station base is fixed /home/data/mingo/ESSENTIAL_STEP1_V3.
- Digital Twin runtime YAML uses checkout-relative outputs; final runtime currently has registry_enabled: false (source setting, effective installed override not established). Canonical ingestion explicitly requires STEP_FINAL geometry registry and exclusive owner.

## Desired contract

One explicit selected execution role (develop preview, frozen test candidate, stable main) resolves exact code revision, interpreter, configuration and disjoint runtime roots. A dashboard instance is read-only and declares its selected data environment; UI/worker revisions are independent from data producer provenance. Display archive/history separately from live canonical observations. Do not point production at the mutable development checkout, share acquisition writer roots, change branch meaning or silently adopt legacy queues. No need for a new clone. Existing independent development checkout and interpreter remain development-only; stable principal checkout remains separate. Choose an authorized pinned runtime candidate for any actual production change.

P070 inventories effective host routes, path overrides, configured gates and installed schedules (including bounded system-level visibility), actual dashboard simulation paths and existing roots. Then decide which exact config values must change. Do not install a speculative global override, invent a profile location, create data roots or activate jobs during inventory. After route selection, prepare an inert explicit role profile with validated disjoint paths and provenance, qualify a bounded canary, and seek explicit authorization for processing activation. The existing dashboard-only authorization does not activate scientific jobs or release main.

## P070 partial observations

Principal main resolves its own checkout; historical reconstruction metadata resolves to external /home/data/mingo/MINGO_ANALYSIS_STATIONS. Principal simulation registry and FILES exist; production gate exists; canonical owner absent. Independent develop resolves its own checkout with no simulation registry/FILES, historical metadata, production gate or local .venv. Neither path config has a repo_root override. P070 diagnostic stopped before remaining route checks; missing sys import identified in source. P071 completes only missing evidence. A global branch-directory substitution cannot create missing scientific data or guarantee safe ownership. No configuration change or activation yet.

## P071 observations and P072 implementation

Current user cron has literal principal paths, no matching generation/ingress/reconstruction entries; bounded system cron and system/user timer checks also found none. Current shell MASTER_STAGE_ROOT omits PIPELINE, unlike cron. No explicit operational profile found. Dashboard registry and timings in principal checkout, mesh external, station base external with only station0 initialized. P072 introduces [runtime_environments.yaml](../../CONTEXTUAL/CONFIG/runtime_environments.yaml) with selected_environment: develop and separate explicit observational source provenance; writer activation false, writer roots unselected, test unprovisioned and main without a canonical dashboard profile. Do not equate selected development code context with historical data provenance. Worker reads the central configuration instead of hardcoded station base for new profiles; legacy JSON remains supported. Scope identity prevents fallback across configuration changes. UI exposes environment and provenance. This is the first read-only consumer integration, not yet a unified producer launcher. P072 qualifies configuration and existing dashboard tests before a separately guarded dashboard deployment. No scientific processing activation.

## Superseded by user decision 2026-12-16

P072 passed (17 tests, UI model, guards, CI), but its branch-specific environment selection was not installed. User selected single permanent main. [Single-main migration](SINGLE_MAIN_MIGRATION.md) replaces the proposed per-branch runtime architecture. P073 qualifies the single central config_paths.yaml and proposed external mingo-computing-products root, retaining existing read-only paths until a separately qualified storage cutover. No writer route change.

## Definitive products root and single-main authority

User corrected products_root to /home/data/mingo-computing-products. P073 qualified single root resolver and UI, prior nested path only; verify the new parent locally. No branch-dependent dashboard layout. [Migration](SINGLE_MAIN_MIGRATION.md) is authoritative.
