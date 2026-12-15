# MINGO simulation versus data

Research comparisons, not scheduled or qualified production stages.

- [TASK_BY_TASK_COMPARISON](TASK_BY_TASK_COMPARISON/README.md): historical
  multi-observable, multi-simulation runner, with a focused region-report
  companion. Requires former product and metadata schemas, not Essential.
- [ANGULAR_SKY_COVERAGE](ANGULAR_SKY_COVERAGE/), [CHARGE_SPECTRUM_INEFFICIENCY](CHARGE_SPECTRUM_INEFFICIENCY/),
  [DETECTOR_LEVEL_VALIDATION](DETECTOR_LEVEL_VALIDATION/), [SLOWNESS_VALIDATION](SLOWNESS_VALIDATION/):
  independent detector and reconstruction studies.
- [ROBUST_EFF_VS_THREE_TO_FOUR_PLANE_EFF](ROBUST_EFF_VS_THREE_TO_FOUR_PLANE_EFF/),
  [TT12_CHANNEL_MAPPING_AUDIT](TT12_CHANNEL_MAPPING_AUDIT/), [TT13_STUDIES](TT13_STUDIES/),
  [PARTICLE_IDENTIFICATION](PARTICLE_IDENTIFICATION/): specialized studies.
- [ANGULAR_EFFICIENCY_FIT](ANGULAR_EFFICIENCY_FIT/README.md): exploratory normal-incidence efficiency fits using matched Essential real/simulated acquisitions, reference-only angle reconstruction and explicit trigger evidence.
- Other named subdirectories retain investigation scripts and run-config
  snapshots for reproducibility; the Task 5 studies refer to the old schema.

The explicitly superseded `LEGACY_TASK_COMPARISONS/` and their dedicated
`common/` helpers are now archived together under
`legacy/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/`. Do not reuse the former
parameter-hash pairing as an exact file identity. The historical unified
runner is preserved, not certified against Essential. See the [workspace
README](../README.md) for expectations for new work.
