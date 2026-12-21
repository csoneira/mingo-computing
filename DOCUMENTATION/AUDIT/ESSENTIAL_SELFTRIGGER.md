# Essential selftrigger reconstruction

Task 0 splits acquisition type 1 into `raw_<acquisition>.parquet` and type 2 into
`selftrigger_raw_<acquisition>.parquet`. Each nonempty stream now runs the same
Tasks 1–4. The type 2 products use `selftrigger_cleaned_`,
`selftrigger_calibrated_`, `selftrigger_listed_`, `selftrigger_fitted_`, and
`selftrigger_fitted_science_` names. Both streams use the existing task schemas,
filters, activity transitions, geometry, and fit logic. Products are hard linked
to their respective Task 0–4 Parquet lake directories. Historical completed
groups keep their original eight-product contract; new groups may contain a
coincidence stream, a selftrigger stream, or both.

Selftrigger Task 2 applies a compatible, previously fitted coincidence
calibration. When the same acquisition has a nonempty coincidence stream, its
Task 2 record is used. When it does not, the operational profile may provide
`selftrigger_calibration_file` for that station (or the explicit guide command
may use `--selftrigger-calibration-file`). Task 2 checks station, run
configuration, geometry, calibration conventions, and application policy before
using the file. The selftrigger calibration record includes the source file
name and SHA256. A missing or incompatible reference stops the group before
publication; no calibration or fit is fabricated.

An operational profile may instead set `reference_max_age_hours` (at most 168).
Task 2 then looks only in that station's calibration metadata directory for
the nearest original `make` fit within the stated time window. Station, run
configuration, geometry, and application policy must match, and Task 2
validates the full saved calibration before use. This applies to selftrigger
files without a same-acquisition fit. A sparse coincidence population may use
the same bounded reference only after one of three recognized fit-support
failures: empty main support, disconnected timing, or insufficient charge
pedestal support. Other numerical errors still stop processing. The output
record names and hashes the selected source and records the selection reason.
If no eligible fit exists, the group is left for review without lake links.

Read-only isolated probes at source revision based on `80cc861`:

| Source acquisition | Streams | Task 4 selftrigger rows | Accepted fits | Lake products |
| --- | --- | ---: | ---: | ---: |
| `mi0126355001702` (station 1) | coincidence and selftrigger | 21,150 | 8 | 13 |
| `mi0226306011704` (station 2) | selftrigger only | 35,265 | 4 | 8 |

The station 2 selftrigger sample has no events in the configured Task 2 fit
support after the topology cut, so its successful probe applied the compatible
record `calibration_mi0226304081755.json`. The original DAT and live products
were read only. Both isolated guides passed their completed-lake validation,
and the database delivery verifier accepted both product layouts.

Station 4's preserved `mi0425063060048` group was later recovered using a
compatible original fit from the next day; 70,632 selftrigger rows reached Task
4 and two tracks were accepted. Existing historical products are never
rewritten to imply selftrigger processing.
