# Out-of-pipeline studies and utilities

Standalone scientific studies and calculation tools. They are not stages of
MINGO_ANALYSIS or MINGO_DIGITAL_TWIN and are not scheduled production jobs.

## [PHYSICAL_TESTS/](PHYSICAL_TESTS/)

- `ENERGY_FROM_TIMING/`: historical energy estimation from timing.
- `MIPS_IN_SCINTILLATORS/`: exploratory muon/electron energy-loss simulation.
- `MOLIERE_SCATTERING/`: scattering calculations and alternative historical implementations.
- `MUON_TOF_ENERGY_RECONSTRUCTION/`: muon time-of-flight energy reconstruction study.
- `SCINTILLATOR_POSITION_RECONSTRUCTION/`: independent scintillator position-reconstruction studies.

## [LOOKUP_TABLES/](LOOKUP_TABLES/)

- [GEOMAGNETIC_CUTOFF](LOOKUP_TABLES/GEOMAGNETIC_CUTOFF/cutoff_rigidity_calculator.py):
  standalone linear interpolation of a tabulated latitude/longitude rigidity
  cutoff grid, with Madrid and Coimbra examples. It does not simulate detector
  response or perform a physical test. The original table and interpolation
  are unchanged; verify the table's provenance and applicability before
  using its values in a scientific analysis.

These directories contain independent tools and research prototypes, not a
claim that every script has been qualified for production use.
