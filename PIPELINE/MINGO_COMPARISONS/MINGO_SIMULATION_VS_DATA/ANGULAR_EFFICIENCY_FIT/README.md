# Exploratory angular-efficiency fit

A one-pair research study, not a production pipeline or an acceptance gate.
Test the Digital Twin normal-incidence efficiency law against **reconstructed**
real and simulated coincidence data:

    epsilon(theta) = 1 - (1-epsilon0)^(1/max(abs(cos(theta)), 1e-3))

## Input and selection

Use explicit completed Essential v3 acquisition roots and basenames. Task 3
listed positions (mm) and packed 4-bit POS determine plane activity; no
charge-magnitude inference and no target-inclusive Task 4 track. The reader
requires the complete eight-product publication, no publication guard, and
unchanged input identity. Simulation must be station 0, real station 1–4;
simulation registry must uniquely match exact DAT basename and parameter hash.
The two acquisitions must have identical normalized Z geometry. No automatic
production search, legacy schema fallback, pooling across HV/configuration,
or truth matching by hash alone.

For probe plane p, require all other three Task 3 POS planes and finite x/y,
fit independent straight lines x(z), y(z), and predict target intersection
inside the same rectangular fiducial. Optional reference-only residual limit.
Compute theta = atan(hypot(dx/dz,dy/dz)); angles internally radians, plots
degrees. Target POS is the binary outcome, regardless of its coordinate,
charge or multiplicity. A probe is ineligible if every configured trigger
combination requires it. This is a conservative offline proxy for target-
independent hardware triggering, not proof of unbiased acquisition; real
trigger combinations and operating condition require documented caller
evidence. Require identical declared trigger combinations (order is irrelevant). Choose a real
and MC acquisition with matched geometry, operating conditions where possible,
and broad common angle coverage. No assumed real trigger configuration.

## Fit

For each dataset and plane independently, maximize the unbinned Bernoulli
likelihood of the stated one-parameter law. Use lambda=-log(1-epsilon0) for
stable arithmetic. Interior estimates have nominal 95% profile likelihood
intervals. Empty/sparse groups and trigger-ineligible planes are reported,
not fitted. All-hit/all-miss groups are boundary estimates without artificial
finite intervals. Compare the same-sample constant-efficiency model via
delta_AIC = AIC_constant - AIC_angle; positive favors angular response but is
not a hypothesis-test p-value. Angle bins are only for display and residuals;
model bin expectations average over each event's actual angle. Wilson 95%
intervals are nominal binomial intervals. Limited angular coverage, angle
resolution, geometry/trigger selection, within-file correlations, electronic
response and nonindependent planes can affect inference; report these limits.
The configured simulation efficiency is displayed separately, not enforced
as the reconstructed fit result. No experimental validation is implied by
agreement between these two reconstructed samples.

## Run

Use the permanent qualified development environment, from the repository root.
Create a JSON spec externally with explicit actual paths (illustrative values
below, not claimed available acquisitions). Supply a fresh external output
directory whose parent exists; it must not overlap input roots, production
checkout or source checkout.

```json
{
  "real": {
    "root": "/absolute/verified/real_essential_root",
    "acquisition": "mi0226294103822",
    "trigger_combinations": ["12", "23", "34", "13"],
    "trigger_evidence": "Replace with verified run configuration and trigger logic reference",
    "condition": "Replace with recorded HV and acquisition condition"
  },
  "simulation": {
    "root": "/absolute/verified/simulation_essential_root",
    "acquisition": "mi0025001120000",
    "registry": "/absolute/verified/step_final_simulation_params.csv"
  },
  "fiducial_halfwidth_mm": [100, 125],
  "theta_max_deg": 60,
  "bin_width_deg": 5,
  "min_tracks": 100,
  "max_rows_per_acquisition": 250000
}
```

The fiducial and angular range are exploratory defaults, not established
detector cuts. Use documented matched actual values. The listed real trigger
and basenames are examples only, not verified evidence. Optional
max_reference_residual_mm is absent by default.

```bash
python -m PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.fit_angular_efficiency \
  --spec /absolute/private/study.json --output /absolute/private/new_fit
```

Outputs: fits.csv (normal-incidence fits, likelihoods, sample sizes and angle
coverage), angular_bins.csv (numerators/denominators, intervals, predicted
fractions and residuals), angular_efficiency.png (four real/MC overlays with
constant baselines and MC configured model), study.json (actual input
identities, hashes, source revision, selections and limitations). Preserve
failed/partial outputs; do not overwrite.

Focused software regressions under tests/ use deterministic synthetic inputs;
they are not real/MC measurement evidence. Actual paired data must be
qualified and evaluated locally. No numerical data or plots are committed.

The synthetic integration regression exercises the completed-acquisition reader, exact simulation registry identity, fit outputs and rejection of unmatched trigger sets. The unused sibling products in that fixture establish only the reader's publication-link contract, not scientific reconstruction validity.


## Explicit descriptive mode for incomplete historical provenance

Strict remains the default. For an exploratory shape comparison only, set
top-level "mode": "descriptive". If real trigger combinations and operating
condition are unknown, omit those fields (or use null); do not copy MC
triggers into the real spec. No guessed trigger combinations are accepted.
The real sample then uses the same three-reference-plane geometry and POS
selection but has no verified hardware-trigger eligibility. MC still
requires exact registry identity and rejects a probe necessarily required
by the known MC trigger. Same longitudinal geometry remains mandatory.
Declared trigger matching is not imposed in descriptive mode. The comparison
mode and trigger provenance are present in every fit/bin row, the figure
explicitly warns that trigger/HV comparability is not established, and the
metadata records unknown fields as null. Fit curves are drawn only over the
observed angular support. Conditional hit fraction, fitted shape, nominal
intervals and delta AIC are descriptive of the selected recorded events,
not unbiased efficiency estimates or validation of a detector model.
Unknown trigger dependence can impose an artificial efficiency of one or
distort the angular shape. Never use these results as release acceptance.

## Trace reconstruction losses after a descriptive fit

`python -m PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.trace_probe_losses --prior-output <P029 output directory> --output <fresh private directory>` reads only the existing Tasks 0–3 masks, reuses the exact reference selection, checks prior input identity and all eight n/k pairs, and reports sequential plane occupancy and first loss counts. Task0 PRE is recorded finite nonzero measurement occupancy, not true crossing or avalanche; Task1 PRE requires Q/T pairing, Task2 PRE requires double-ended strips. Local filters are distinguished from these reductions. No cuts are changed, and no new fit or simulation is required. This is diagnostic, not intrinsic efficiency.

### Independent-plane charge candidate

The Task2 filter attribution study now compares an explicit kernel option `interplane_charge_compatibility=False` with the historical default. This option removes all charge compatibility terms only between distinct planes; individual and within-plane charge criteria and all timing criteria remain. The option is not wired into the production configuration or enabled by default. The fixed P029 probe population is retained: counterfactual recovery is conditional on the original reference tracks, not a new efficiency estimate. Separate within-plane and interplane Qsum ablations help determine which additional requirements warrant scientific review. Graph-cover choices may change, so recovery and newly lost counts must both be reported. Do not equate removed charge constraints with validated acceptance without geometry/truth closure.
