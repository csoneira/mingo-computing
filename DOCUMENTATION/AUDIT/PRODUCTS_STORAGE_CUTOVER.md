# Products storage cutover plan

Authority: main only. Candidate version 1.0.0-rc.1 (unreleased). User-selected products_root /home/data/mingo-computing-products, central config CONTEXTUAL/CONFIG/config_paths.yaml. Source checkout and permanent products must be separate. Existing paths remain authoritative until a qualified cutover.

## Migration units (actual P074 locations)

| Existing source | Target relative to products_root | Method |
|---|---|---|
| /home/data/mingo/ESSENTIAL_STEP1_V3 | ESSENTIAL_STEP1_V3 | Same-device whole-root rename only after station writer and ingress quiescence, hardlink integrity, ownership/absolute-path review and rollback. Do not copy station hardlinks individually. |
| /home/data/mingo/MINGO_ANALYSIS_STATIONS | MINGO_ANALYSIS_STATIONS | Same-device rename after legacy writer/consumer and symlink route review; preserve acquisition history and separate legacy contract. |
| /home/data/mingo/SIMULATION_INTERSTEPS | SIMULATION_INTERSTEPS | Same-device rename after producer/processing quiescence and existing alias verification. |
| principal PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA | SIMULATED_DATA | Cross-device staged copy preserving links, attributes, exact content and registry/history, verified before switch; preserve source for rollback. |
| principal PIPELINE/MINGO_DIGITAL_TWIN/PLOTTERS/EXECUTION/SIMULATION_TIME/simulation_execution_times.csv | SIMULATION_TIME/simulation_execution_times.csv | Copy only mutable timing CSV; leave tracked plotter and YAML in repository. |
| principal CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME | selected log/monitoring products only, later | Do not move active locks, activation gate, process state or secrets as scientific products. Keep operational state with the one installation until explicitly qualified. |

The first three sources and destination parent are on device 2049; other paths are on 66306 (P074). Never assume free capacity from prior observations. Current registry, timings and mesh are read sources, not evidence that generator is running. Canonical and legacy products remain distinct; no merging tables, silent queue adoption, duplication of writer locks or manufactured provenance. No symlink inside a canonical station root. A compatibility link at an old location is a possible transition mechanism, not permission to bypass canonical explicit root requirements; verify every writer and lock identity before switching.

## Minimal execution sequence

1. P076 gathers only missing actionable facts: existing aliases for station and intersteps paths, bounded cross-filesystem size, target capacity/inodes, current selected scheduler entries, exact lock/state and station marker/owner observations. No data move. If inventory times out, preserve partial findings; no unlimited scan.
2. Review exact facts. Prepare a journaled staged copy/rename plan, qualify it on disposable same-device and simulated cross-device fixtures including interruption/rollback and hardlink preservation. Source code must remain compatible with existing path resolution until cutover. Use config-derived target paths for newly installed producer/ingress/dashboard, not branch names. For old installed path consumers, preserve required aliases only when verified. Source and installed revision differ; do not merge over ignored scientific files blindly.
3. Before any real cutover, explicit user authorization of operations and safe boundary, exact writer/scheduler quiescence, reserve and collision checks, no unverified owner or working entry. Preserve sources or reversible rename journal; verify content, metadata, hardlinks, and current paths. Never rename a directory containing a live lock or open writer merely to simplify paths. Do not delete rollback evidence automatically.
4. Configure one bounded fresh MINGO00 generation/ingress/reconstruction canary (actual producer closure and registry enabled, explicit canonical owner/profile and source directory). Validate progress, retention, calibration, eight products and dashboard sources. Existing physical station acquisition routes remain unchanged until separate closure evidence. Resume continuous jobs only after explicit activation decision. Stable 1.0.0 after qualified operational acceptance.

## Scope of current packet

Read-only preflight; no automatic execution of any subsequent phase. P075 branch retirement complete. No new release or version bump for this coordination/preflight change.

## P076 accepted: actionable storage facts

Destination /home/data/mingo-computing-products absent; parent writable device 2049, free 210887798784 B, 60910779 free inodes. Legacy checkout alias resolves to /home/data/mingo/MINGO_ANALYSIS_STATIONS; intersteps alias to /home/data/mingo/SIMULATION_INTERSTEPS. Cross-device simulated_data 8250380288 allocated B, 8244039310 apparent B, timing CSV 14237719 B. Canonical inbox/working empty, completed one, owner marker absent. Production gate and simulation lock files present, no proof of lock state. Literal user cron physical ingress 2 and dashboard 1; generator/ingress/reconstruction zero. Do not equate this with writer quiescence. Preserve current aliases and producer/registry bytes. Capacity adequate at inspection for staged copy plus reserve, subject to recheck. Next implement reversible migration with fixture tests and explicit writer boundary; no production moves yet.

## Direct staging after P077

P077 verified main only, branch consolidation finished. P078 performs additive cross-device staging in the requested products root (private .staging-P078) before the live cutover. No existing source paths are changed. This replaces further repeated inventory; final quiescent checksum reconciliation and safe alias/canonical-root switch remain separate. Do not treat staged data as authoritative or configure producers to use it yet.

## P078 staged; P079 relocation qualification

P078 succeeded, 8258277029 apparent B copied and checksum/metadata comparison empty; timing SHA256 db1a210dd1bd804c9aceae23eb52bf76c33e48bd6b82da600be6d953c328ac19, 247.939s. Originals authoritative. P079 qualifies journaled no-clobber migration primitives, no live execution. Before writer activation resolve two concrete compatibility constraints: canonical ingress and canonical_delivery require resolved producer FILES to equal literal checkout-relative path, while run_step.sh may replace timing CSV symlink during header upgrade. Integrate explicit products-derived writer routes and test them. No copying active locks as proof of quiescence. Live cutover requires user-authorized pause of relevant physical ingress and other writers, lock ownership, exact source revalidation, journal/rollback and dashboard verification. Never infer absence of active writers from cron counts.

## P079 accepted; P080 configured writer compatibility

P079 six fixture tests PASS, guards PASS, 0.538s total. P080 centralizes expected canonical STEP_FINAL FILES and timing CSV paths. Existing layout stays unchanged; products mode uses explicit physical external paths, rejects symlinks. Generator output resolves physically; verify its alias, configured registry and backpressure before activating. Header migration now writes the selected physical timing file, not its compatibility alias. No live relocation, activation or operational update. Explicit authorization to pause relevant jobs and establish quiescence remains required.

## P080 accepted; authorized live cutover P081

35 focused tests passed, shell syntax and guards PASS, CI green. User authorized controlled operational restoration. P081 executes actual relocation with verified exclusive local boundary, private schedule backup, exact old/staged comparison, no-clobber journal, original backups and aliases. Installed cron includes paths that may bypass production gate; pause actual relevant central entries, not remote DAQ. Old software remains installed and new generator/reconstruction jobs are not activated in this packet. Next deployment and live dashboard/canary after migration review. No new tag.
