# MINGO00 smile-based Y reconstruction study

Run from the repository root:

```bash
python3 PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/CHARGE_SHARING_Y_CALIBRATION/analyze_smile_asymmetry_vs_truth_y.py --basename mi0007265000000
```

The analysis uses Task-2 cleaned MINGO00 data and joins the simulation sidecar by `event_id`. It selects the same exact adjacent two-strip populations used by the smile study (`1100`, `0110`, `0011`, defined using the per-strip Task-2 x90 crosstalk thresholds). Sidecar `Y_gen`, `Theta_gen`, and `Phi_gen` are projected to each plane using that file's Task-3 plane positions and the digital-twin generation-plane Z.

The estimator comparison uses the same held-out events within each plane/topology panel:

- Task-3 linear charge weighting of the active strip centers.
- Task-3 maximum-charge strip center, plus a repeatable uniform sample inside that strip. Its exact expected RMSE from the uniform sampling is reported separately.
- A one-parameter exponential charge weighting. For each of the two strips, the weight is `exp(beta * q_i / (q_1 + q_2))`; the estimated Y is the weighted mean of the two strip centers. One nonnegative `beta` is optimized by minimizing squared Y error on 70% of each plane/topology panel, then scored on the held-out 30%. The split is deterministic, and the fitted beta is reported per panel. This is an explicit parametric calibration, not machine learning.

Outputs are written to `PLOTS/`: the smile figures, a truth-versus-estimate figure, an RMSE comparison, per-panel correlation and estimator CSV summaries, and a four-page PDF containing the figures. This is a single-file MINGO00 simulation benchmark. The exponential parameter is calibrated using simulated truth, so a result from this file alone is not evidence of transferability to other simulation settings or real detector data.
