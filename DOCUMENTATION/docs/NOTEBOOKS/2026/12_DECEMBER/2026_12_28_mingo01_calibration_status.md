---
description: Recent MINGO01 Task 2 calibration stability observed in the live dashboard.
---

# MINGO01 calibration status — 2026-12-28

The current MINGO01 timing calibrations are remarkably stable. In the ten most recent **make-mode** acquisitions visible in the dashboard cache, from 2026-12-25 22:04:59 UTC through 2026-12-28 00:51:19 UTC, all 16 strips have values under one parameter definition. The median across strips of the within-strip population standard deviation is **0.051 ns for Tsum offsets** (largest 0.096 ns) and **0.016 ns for Tdif offsets** (largest 0.028 ns). This is excellent repeatability for the fitted timing offsets over this observed window.

These are variations of fitted coefficients across acquisitions, not event residuals, fit uncertainties, or proof of absolute timing accuracy. The sparse coincidence acquisition `mi0126361011701` used a nearby original calibration reference through the bounded fallback, so it is excluded from the make-mode comparison. Continue to judge scientific performance with independent residual and held-out event checks, while preserving the calibration mode and source identity for each file.
