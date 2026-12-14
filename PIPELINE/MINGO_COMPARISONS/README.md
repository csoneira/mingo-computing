# MINGO comparisons

A research workspace, not a production pipeline. Keep independent studies
and useful experiments; do not make a new framework or schedule them just
to make the tree look systematic.

- [MINGO_DATA_VS_DATA](MINGO_DATA_VS_DATA/README.md): measured-data comparisons,
  stability, environmental/HV response and external references.
- [MINGO_SIMULATION_VS_DATA](MINGO_SIMULATION_VS_DATA/README.md): comparison of
  measured and simulated observables, detector validation and named studies.
- [MINGO_SIMULATION_VS_SIMULATION](MINGO_SIMULATION_VS_SIMULATION/): truth,
  uncertainty, systematic effects, acceptance, candidate LUTs and several
  distinct experimental dictionary/inference methods. Preserve the methods
  separately; none is promoted to production by its presence here.
- [COMMON](COMMON/): shared research tools, including historical Stage 1
  product studies and exact event identity validation.

Most existing investigations predate Essential. Their Task 1–5 numbering,
flat lake, robust-efficiency CSVs, trigger codes, gates, angle-unit heuristics
and calibration conventions are historical, not the current Task 0–4 contract.
Do not infer compatibility from directory names. New studies must state their
actual input schema, units, station/acquisition identity, selected sample and
denominator, estimator and configuration. Use the actual Essential masks
and explicit units for new work; do not reuse historical cuts or infer angle
units from an observed distribution. Match truth by exact acquisition plus
event ID, never by row position or parameter hash alone.

Use explicit external run/output locations; preserve previous results.
The task-by-task and region report runners now require a fresh external
output root and do not rotate/delete previous reports. Other retained
experiments have not all been qualified for safe execution or current input
schemas; inspect their inputs and output behavior before running. No generated
results or local-only study data were moved or regenerated in this pass.

Superseded one-observable FILEvFILE scripts and their dedicated helpers are
archived under `legacy/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/` (preserved
source, not a supported current interface). No older archives were reviewed.
