# Digital Twin configuration validation

The shared step loader validates the combined physics and runtime YAML before
the step starts processing. The selected parameter mesh values for flux,
angular exponent, positions, efficiencies, and triggers are checked where
they are resolved. Station geometry supplies positions and triggers to Step 0.

| Setting | Units and constraints |
| --- | --- |
| `flux_cm2_min` | Particles per square centimetre per minute. Finite and strictly positive. |
| `cos_n` | Dimensionless exponent in the angular law. Finite and greater than −1. |
| `efficiencies`, `eff_p1` through `eff_p4` | Dimensionless probabilities in [0, 1]. Step 0 accepts sampling ranges. Step 3 requires four values per vector in plane order. |
| `avalanche_gap_mm` | Millimetres. Finite and strictly positive. |
| `jitter_width_ns`, `tdc_sigma_ns` | Nanoseconds. Finite and nonnegative. Jitter width is the full width of the uniform distribution. |
| `chunk_rows` | Rows per chunk. A positive integer when set. Omitted or null selects unchunked operation where supported. |
| `z_positions`, `z_positions_override_mm`, `z_p1` through `z_p4` | Millimetres. Four finite values in plane order. |
| `readout_geometry_mm` | Millimetres. The shared geometry parser checks all four planes and their strip rectangles. |
| `trigger_combinations`, `trigger_c1` through `trigger_c4` | Unitless plane labels. Each combination contains one or more distinct plane IDs from 1 through 4. |

The shared schema covers these cross-step contracts. Individual steps still
validate their own specialized inputs and data formats.

## Front-end charge response

Step 8 uses `charge_threshold_fc` in femtocoulombs and records the equivalent
`resolved_charge_threshold_ns` used after charge conversion and FEE noise.
Custom configurations can still specify `charge_threshold` in nanoseconds.
Choose exactly one threshold setting. The nonlinear response requires its
calibration CSV. The calibration joins the physical origin to the measured
knots with a monotonic curve and extends past the highest knot using the slope
of the final measured interval. The output metadata records the implementation
version and a SHA-256 digest of the calibration table.

## Simulation identity

New Step Final records carry a version-2 `param_hash` for the upstream physics
configuration, a `simulation_run_id` for the realization, and a distinct
`file_id` for each acquired file. Step 10 assigns the realization ID. For older
Step 10 manifests, Step Final derives a legacy identifier from the available
metadata. Use the acquisition filename or file ID to associate measured
metadata with an individual file. The acquisition header retains its original
layout, so physical event line numbering stays consistent.

## Intermediate artifact completeness

Chunk manifests are the publication boundary. Writers place each attempt's
chunks in a separate directory and atomically publish the manifest after the
input is exhausted and its declared row count is verified. Consumers should
follow the manifest paths. Single-file data and metadata use a recoverable
journal. Readers reject a single-file artifact while its journal is present.

Step Final requires the 64 DAQ channel columns on every input chunk. A zero
measurement is valid. Missing channels and incomplete manifests invalidate the
input, including chunks beyond the selected sample window.
