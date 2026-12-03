# Forensic audit R38–R45

This branch is based on abd904a0 and is separate from the remote-PC R17–R37 work.

| Finding | Implementation | Regression / remaining limitation |
|---|---|---|
| R38 | Compute median rate/flux per efficiency cell and normalize reference rates to a common representative generated flux. | Noiseless equal-response closure. Assumes rate is proportional to flux for fixed detector physics; check applicability to any nonlinearity. |
| R39 | Fit paired reference rate and actual reference flux, not geometric bin center. | Exact linear calibration closure; plot uses the same coordinate. |
| R40 | Reject rank-deficient or ill-conditioned extrapolation and nonpositive reference rates. | Repeated efficiency-distance linear and quadratic tests. Sparse cells may now require explicit reference-mode selection. |
| R41 | Preserve undefined errors and count invalid relative-error results. | Actual validation-loop regression. |
| R42 | Use all finite errors for predictive quantiles; clipping and IQR counts are diagnostic only. | Tail retention test; rebuild old LUTs. Coverage of interpolated uncertainty still needs independent validation. |
| R43 | Both synthetic and real inference use the same true-relative interval inversion. | Asymmetric interval test; legacy symmetric radius is conservative, unbounded intervals have no finite radius. Positive parameters only. |
| R44 | Invalid execution timestamps cannot win latest selection. Metadata merges enforce unique keys, check same-task execution compatibility when task path and timestamp exist, retain source timestamps. | Invalid timestamp test. Full cross-task lineage verification still requires per-artifact provenance. |
| R45 | Persist overflow seconds and event totals in the rate histogram metadata. | Count/exposure conservation and extraction test. Legacy histograms cannot recover lost overflow. |

Rebuild derived LUT/validation tables from existing metadata when validating. No detector simulations or acquisition reprocessing are required for these tests. The R45 change touches shared code also edited by the remote PC; integrate rather than replacing that file wholesale.

No production data or old generated outputs are rewritten by these changes.
