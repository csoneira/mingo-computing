"""TimTrack event fitting, residuals and leave-one-out reconstruction.

The numerical kernels operate in measured X/Y (mm), Tsum (ns) and z (mm).
One fitter owns its reusable scratch buffers; use a separate instance per
concurrent worker. No DataFrame or task-runtime state is imported.
"""

from dataclasses import dataclass
import math

import numpy as np

from .task4_fit_kernels import (
    _accumulate_mk_va, _accumulate_mk_va_dynamic_g1, _build_mk_va_base,
    _build_loo_single_step_system, fmahd, solve_and_covdiag, solve_only,
    timtrack_solution_converged,
)


@dataclass(frozen=True)
class TimTrackSolution:
    parameters: np.ndarray
    iterations: int
    distance: float
    converged: bool | None

    @property
    def usable(self):
        """Single-step LOO has no convergence assessment, only finite validity."""
        if self.converged is None:
            return self.iterations > 0 and bool(np.isfinite(self.parameters).all())
        return self.converged


def initial_timtrack_parameters(fixed_speed, sc, seed=None, *, slope_abs_max=5.0):
    """Cold start or detached warm start with the existing finite/slope guards."""
    vs = np.zeros(5 if fixed_speed else 6, dtype=float)
    if not fixed_speed:
        vs[5] = sc
    if seed is not None:
        sx, sy, stheta, sphi, st0, ss_seed = seed
        if np.isfinite(sx) and np.isfinite(sy) and np.isfinite(stheta) and np.isfinite(sphi) and np.isfinite(st0):
            tan_theta = math.tan(stheta)
            xp_seed = tan_theta * math.cos(sphi)
            yp_seed = tan_theta * math.sin(sphi)
            if (
                np.isfinite(xp_seed) and np.isfinite(yp_seed)
                and abs(xp_seed) <= slope_abs_max and abs(yp_seed) <= slope_abs_max
            ):
                vs[0] = sx
                vs[1] = xp_seed
                vs[2] = sy
                vs[3] = yp_seed
                vs[4] = st0
                if not fixed_speed and np.isfinite(ss_seed) and ss_seed > 0:
                    vs[5] = ss_seed
    return vs


class TimTrackFitter:
    """Fit one event at a time with fixed geometry, weights and propagation model."""

    def __init__(self, z, weights, *, fixed_speed, sc, ss, lenx):
        self.z = np.asarray(z, dtype=float)
        self.weights = np.asarray(weights, dtype=float)
        self.fixed_speed = fixed_speed
        self.sc = sc
        self.ss = ss
        self.lenx = lenx
        self.half_lenx_ss = 0.5 * lenx * ss
        self.npar = 5 if fixed_speed else 6
        self.mk = np.zeros((self.npar, self.npar))
        self.va = np.zeros(self.npar)
        self.mk_base = np.zeros_like(self.mk)
        self.va_base = np.zeros_like(self.va)

    def _iterate(self, vs, build_system, *, d0, cut, iter_max):
        istp = 0
        dist = d0
        while dist > cut and istp < iter_max:
            build_system(vs)
            istp += 1
            vs0 = vs
            vs, merr_diag = solve_and_covdiag(self.mk, self.va)
            dist = fmahd(self.npar, vs, vs0, merr_diag)
            if not np.isfinite(dist):
                break
        return TimTrackSolution(vs, istp, dist, timtrack_solution_converged(vs, dist, istp, cut))

    def fit(self, plane_indices, x, y, tsum, initial, *, d0, cut, iter_max):
        """Iterate the full-track normal equations, with X observations in mm."""
        _build_mk_va_base(
            plane_indices, y, x, self.z, self.weights, 1.0,
            self.mk_base, self.va_base,
        )

        def build_system(vs):
            self.mk[:, :] = self.mk_base
            self.va[:] = self.va_base
            _accumulate_mk_va_dynamic_g1(
                vs, plane_indices, tsum, self.z, float(self.weights[1]),
                self.half_lenx_ss, self.sc, self.fixed_speed, self.mk, self.va,
            )

        return self._iterate(initial, build_system, d0=d0, cut=cut, iter_max=iter_max)

    def leave_one_out(self, plane_indices, hidden, x, y, tsum, full_parameters,
                      *, mode, d0, cut, iter_max):
        """Refit in coordinates centered at the hidden plane.

        Single-step retains the existing one-linearization diagnostic;
        iterative mode requires actual convergence. Returns the solution in
        the shifted coordinate system; a failed solution is not a prediction.
        """
        if mode == "single_step":
            _build_loo_single_step_system(
                full_parameters, plane_indices, hidden, y, tsum, x, self.z,
                self.weights, 1.0, self.half_lenx_ss, self.sc,
                self.fixed_speed, self.mk, self.va,
            )
            vs = solve_only(self.mk, self.va)
            return TimTrackSolution(vs, 1, np.nan, None)
        if mode != "iterative":
            raise ValueError(f"Unknown TimTrack LOO mode: {mode}")

        z_ref = self.z[hidden]
        vs = full_parameters.copy()
        xp, yp = vs[1], vs[3]
        s0 = self.sc if self.fixed_speed else vs[5]
        kz = math.sqrt(1.0 + xp * xp + yp * yp)
        vs[0] += xp * z_ref
        vs[2] += yp * z_ref
        vs[4] += s0 * kz * z_ref

        def build_system(parameters):
            self.mk.fill(0.0)
            self.va.fill(0.0)
            for plane_idx in plane_indices:
                if plane_idx == hidden:
                    continue
                _accumulate_mk_va(
                    self.npar, parameters, y[plane_idx], tsum[plane_idx],
                    x[plane_idx], self.z[plane_idx] - z_ref, self.weights,
                    self.ss, self.lenx, self.sc, self.fixed_speed,
                    self.mk, self.va, True,
                )

        return self._iterate(vs, build_system, d0=d0, cut=cut, iter_max=iter_max)

    def cartesian_residuals(self, plane_indices, x, y, tsum, parameters, *, sigma_x, sigma_y, sigma_t):
        """Return X/Y residuals (mm), T residuals (ns), chi2 and NDF."""
        x0, xp, y0, yp, t0 = parameters[:5]
        s0 = self.sc if self.fixed_speed else parameters[5]
        kz = math.sqrt(1.0 + xp * xp + yp * yp)
        ts_base = t0 + self.half_lenx_ss
        res_x = np.full(4, np.nan)
        res_y = np.full(4, np.nan)
        res_t = np.full(4, np.nan)
        chi2_y = chi2_t = chi2_x = 0.0
        for plane_idx in plane_indices:
            zi = self.z[plane_idx]
            xfit = x0 + xp * zi
            yr = y[plane_idx] - (y0 + yp * zi)
            tsr = tsum[plane_idx] - (ts_base + s0 * kz * zi)
            x_residual = x[plane_idx] - xfit
            chi2_y += (yr / sigma_y) ** 2
            chi2_t += (tsr / sigma_t) ** 2
            chi2_x += (x_residual / sigma_x) ** 2
            if plane_idx < 4:
                res_x[plane_idx] = x_residual
                res_y[plane_idx] = yr
                res_t[plane_idx] = tsr
        # Preserve the established summation order for numerical parity.
        return res_x, res_y, res_t, chi2_y + chi2_t + chi2_x, 3 * len(plane_indices) - self.npar

    def cartesian_hidden_residuals(self, hidden, x, y, tsum, parameters):
        """X/Y (mm) and T (ns) residuals at the shifted hidden-plane origin."""
        return (
            x[hidden] - parameters[0],
            y[hidden] - parameters[2],
            tsum[hidden] - (parameters[4] + self.half_lenx_ss),
        )

    def residuals(self, plane_indices, x, y, tsum, parameters, *, sigma_x, sigma_y, sigma_t):
        """Historical Y/Tsum/Tdif residual interface (mm/ns/ns)."""
        rx, ry, rt, chi2, ndf = self.cartesian_residuals(
            plane_indices, x, y, tsum, parameters,
            sigma_x=sigma_x, sigma_y=sigma_y, sigma_t=sigma_t,
        )
        return ry, rt, rx * self.ss, chi2, ndf

    def hidden_residuals(self, hidden, x, y, tsum, parameters):
        """Historical residual interface at the shifted hidden-plane origin."""
        rx, ry, rt = self.cartesian_hidden_residuals(hidden, x, y, tsum, parameters)
        return ry, rt, rx * self.ss
