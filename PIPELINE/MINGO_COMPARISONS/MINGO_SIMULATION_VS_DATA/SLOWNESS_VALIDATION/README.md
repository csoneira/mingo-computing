# TimTrack slowness validation

Run this diagnostic from the repository with the two Task 4 revisions to compare.
It reads existing products and writes a PDF plus JSON with per-file provenance,
angular bin counts and quantiles, and geometry-matched truth metrics.

```sh
python PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/SLOWNESS_VALIDATION/compare_slowness.py \
  --previous 9623d3f --corrected 09d5ee2 \
  --output /tmp/timtrack_slowness.pdf --details /tmp/timtrack_slowness.json
```

By default it uses MINGO01 for experimental data and MINGO00 for simulation.
The reconstruction cohorts use verified execution metadata pairs of configuration
snapshot and code SHA. A unique pair within 90 seconds of the fitted file mtime
is required because the fitted parquet does not embed execution provenance.
Archive copies with altered mtimes require provenance from the original output.
The convergence flag interpretation applies to revisions before and after the
December 2, 2026 TimTrack change. Simulation requires an exact STEP FINAL
registry and sidecar match. The truth speed uses the archived configuration in
effect at final publication. Per-file generation snapshot IDs are unavailable
in the registry.

See [the 2 December 2026 validation results](RESULTS_2026-12-02.md) for the numerical findings and provenance audit.
