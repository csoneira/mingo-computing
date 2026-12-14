# MINGO station input examples

Five small, committed synthetic acquisition files in [STATION_INPUTS](STATION_INPUTS).
They use the real 71-column station DAT format and canonical filename convention,
but are deterministic interface fixtures, not measured station data or
validated Monte Carlo realizations.

| Station | Input | Explicit configuration |
|---|---|---|
| MINGO00 | mi0025001120000.dat | simulation_registry.csv |
| MINGO01 | mi0125001120000.dat | run_config.csv |
| MINGO02 | mi0225001120000.dat | run_config.csv (historical wiring regime conf=1) |
| MINGO03 | mi0325001120000.dat | run_config.csv |
| MINGO04 | mi0425001120000.dat | run_config.csv |

Each file has 128 records: 120 coincidence, four self-trigger, four auxiliary.
The first seven fields encode date/time and acquisition type; the other 64
follow the authoritative essential_raw_mapping.py. Values are synthetic,
with channel activity, inactive channels and varied timing/charge values.
All stations use illustrative plane positions [0,90,190,420] mm, not actual
station survey geometry. MINGO00 uses the explicit fixture identity
`fixture-mingo00-v1` in its DAT header and matching registry. This deliberately
is NOT a production physical parameter hash or real master simulation history.

## Run

From the repository root, with the normal pinned Python dependencies:

```bash
python EXAMPLES/run_station_example.py --station all
python EXAMPLES/run_station_example.py --station 2
```

The runner makes a fresh system temporary directory, copies the committed
input, initializes a private station root, invokes the actual sealed ingress,
then Tasks 0 and 1. It prints the output path. The original fixture remains
unchanged. No installed schedules, live data paths or station files are used.
Outputs are retained for inspection; no automatic removal is performed.
The fixture test verifies 120 coincidence events and four events in each
other population, matching simulation header/registry, preserved event IDs,
and the Station 2 wiring swap.

To exercise the full canonical guide experimentally:

```bash
python EXAMPLES/run_station_example.py --station 0 --full-step1
```

This attempts Tasks 0–4 in scratch storage with the existing scientific
configuration. Small fixtures are not sufficient to establish calibration
quality, numerical detector validity or real station performance. Full
Tasks 0–4 qualification is outstanding; the initial CI test covers ingress
and Tasks 0–1 for all five. Do not copy examples into production queues.

## Tests

```bash
python -m pytest -q EXAMPLES/tests/test_station_inputs.py
```

The repository's existing Simulation Checks workflow discovers this test.
Future independently validated physics references should be a separate,
clearly identified set with source/configuration/environment and tolerances;
do not silently relabel these software-interface examples as model references.
