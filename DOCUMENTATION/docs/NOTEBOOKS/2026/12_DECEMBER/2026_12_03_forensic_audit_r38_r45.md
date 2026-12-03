# Forensic audit R38–R45

This branch is based on abd904a0 and is separate from the remote-PC R17–R37 work.

| Finding | Implementation | Regression / remaining limitation |
|---|---|---|
| R38 | Default to matched-flux forward response curves, invert the local response and evaluate the reference at the same inferred flux. | Nonlinear closure, unequal flux knots, unsupported queries, calibration identity and Step 1–3 integration regressions. Linear normalization is explicit opt-in only. |
| R39 | Fit paired reference rate and actual reference flux, not geometric bin center. | Exact linear calibration closure; plot uses the same coordinate. |
| R40 | Reject rank-deficient or ill-conditioned extrapolation and nonpositive reference rates. | Repeated efficiency-distance linear and quadratic tests. Sparse cells may now require explicit reference-mode selection. |
| R41 | Preserve undefined errors and count invalid relative-error results. | Actual validation-loop regression. |
| R42 | Use all finite errors for predictive quantiles; clipping and IQR counts are diagnostic only. | Tail retention test; rebuild old LUTs. Coverage of interpolated uncertainty still needs independent validation. |
| R43 | Both synthetic and real inference use the same true-relative interval inversion. | Asymmetric interval test; legacy symmetric radius is conservative, unbounded intervals have no finite radius. Positive parameters only. |
| R44 | Invalid execution timestamps cannot win latest selection. Metadata merges enforce unique keys, check same-task execution compatibility when task path and timestamp exist, retain source timestamps. | Invalid timestamp test. Full cross-task lineage verification still requires per-artifact provenance. |
| R45 | Persist overflow seconds and event totals in the rate histogram metadata. | Count/exposure conservation and extraction test. Legacy histograms cannot recover lost overflow. |

Rebuild derived LUT/validation tables from existing metadata when validating. No detector simulations or acquisition reprocessing are required for these tests. The R45 change touches shared code also edited by the remote PC; integrate rather than replacing that file wholesale.

No production data or old generated outputs are rewritten by these changes.

## R38 generalization: flux-dependent response

The default `lut.flux_response_mode: matched_flux` (JSON: `"flux_response_mode": "matched_flux"`) does not divide the rate by flux to estimate the correction. It uses actual paired median flux/rate knots per efficiency bin and piecewise-linear interpolation between them. The reference uses a fixed cohort of closest efficiency cells (or the unit-efficiency bin if supported), evaluated on their common flux interval. Invert the observed rate on the local efficiency-conditioned forward curve, then evaluate the reference response at the inferred flux. The resulting correction factor depends on flux. A reference bin at unity is not proof of unit intrinsic RPC efficiency.

The general mode requires at least two distinct flux knots per efficiency cell, strictly increasing rates and common flux support. Nonmonotone/sparse cells and unsupported queries are recorded explicitly. Efficiency-space interpolation uses the existing nearest/IDW policy with a maximum distance (`response_max_efficiency_distance`, default twice the efficiency bin width). The existing positive-rate input selection and efficiency binning remain in force. There is no flux extrapolation, no forced monotonic fit, and no scale-factor time smoothing in this mode. This may leave gaps in sparse or noisy historical training populations; inspect coverage before drawing conclusions. It does not establish that the real detector response is monotone or that the interpolation is unbiased. The existing scalar poster plot requires explicit linear mode; a flux-dependent poster needs a selected flux slice.

The output files are `step1_response_curves.csv`, `step1_combined_response_lut.csv` and `step1_reference_curve.csv`. Step 2 and Step 3 preserve the response model and calibration identity and check inversion closure. To use the former scalar correction, explicitly set `"flux_response_mode": "linear", "linear_response_validated": true` under `lut` only after independently establishing proportionality. Rebuild derived calibration tables from existing metadata when changing modes.
