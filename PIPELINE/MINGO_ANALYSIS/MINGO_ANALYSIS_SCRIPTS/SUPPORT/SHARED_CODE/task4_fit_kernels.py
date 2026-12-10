"""Independent detached and TimTrack numerical fitting kernels.

No executable-task state is imported. Detector geometry, measurement units,
active planes, propagation constants and uncertainties are supplied by the
caller. Arrays used as output buffers are modified only where documented.
"""

import math
import numpy as np


def _detached_vectorized(
    det_Q, det_Tdif, det_Y, det_Tsum,
    z_positions, tdiff_to_x,
    anc_sx, anc_sy, anc_sz, anc_sts,
    n, nplan,
    fit_res, slow_res,
    ext_res_ystr, ext_res_tsum, ext_res_tdif,
    *, lenx, ss, measured_x=False,
):
    _sx2sy2sz2 = float(anc_sx**2 + anc_sy**2 + anc_sz**2)

    def _batch_line_fit(x_b, y_b, z_sel):
        """Batched SVD line fit. x_b, y_b: (n_g, n_pl); z_sel: (n_pl,)."""
        n_g, n_pl = x_b.shape
        z_br  = np.broadcast_to(z_sel, (n_g, n_pl))
        pts   = np.stack([x_b, y_b, z_br], axis=2)        # (n_g, n_pl, 3)
        c     = pts.mean(axis=1, keepdims=True)             # (n_g,  1,   3)
        pts_c = pts - c
        _, _, vt = np.linalg.svd(pts_c, full_matrices=False)
        d = vt[:, 0, :].copy()                              # (n_g, 3)
        d[d[:, 2] < 0] *= -1
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        c3  = c[:, 0, :]
        t0  = np.where(d[:, 2] != 0.0, -c3[:, 2] / d[:, 2], np.nan)
        xz0 = c3[:, 0] + t0 * d[:, 0]
        yz0 = c3[:, 1] + t0 * d[:, 1]
        pdot = np.einsum('npi,ni->np', pts_c, d)            # (n_g, n_pl)
        proj = pdot[:, :, np.newaxis] * d[:, np.newaxis, :] # (n_g, n_pl, 3)
        res  = pts_c - proj
        res_td = (x_b - (xz0[:, None] + d[:, 0:1] * z_sel / d[:, 2:3])) / tdiff_to_x
        res_y = y_b - (yz0[:, None] + d[:, 1:2] * z_sel / d[:, 2:3])
        chi2   = np.einsum('npi,npi->n', res, res) / _sx2sy2sz2
        return d, xz0, yz0, chi2, res_td, res_y

    def _batch_slowness(xz0, yz0, d, z_sel, Tsum_g):
        """Vectorized polyfit(s_rel, t_rel, 1) for a batch of events."""
        n_g, n_pl = Tsum_g.shape
        x_fit = xz0[:, np.newaxis] + d[:, 0:1] * z_sel / d[:, 2:3]
        y_fit = yz0[:, np.newaxis] + d[:, 1:2] * z_sel / d[:, 2:3]
        pos   = np.stack([x_fit, y_fit, np.broadcast_to(z_sel, (n_g, n_pl))], axis=2)
        rdist = np.einsum('npi,ni->np', pos, d)             # (n_g, n_pl)
        s_rel = rdist - rdist[:, 0:1]
        t_rel = Tsum_g - Tsum_g[:, 0:1]
        s_m   = s_rel.mean(axis=1); t_m = t_rel.mean(axis=1)
        ss2   = np.sum(s_rel ** 2, axis=1)
        st    = np.sum(s_rel * t_rel, axis=1)
        denom = ss2 - n_pl * s_m ** 2
        k     = np.where(np.abs(denom) > 0.0, (st - n_pl * s_m * t_m) / denom, 0.0)
        b     = t_m - k * s_m
        t_fit = k[:, np.newaxis] * s_rel + b[:, np.newaxis]
        res   = t_rel - t_fit
        chi2  = np.sum((res / anc_sts) ** 2, axis=1)
        return k, b, chi2, res, rdist

    q_pos = (
        ((det_Q if measured_x else det_Q > 0)) & np.isfinite(det_Q) & np.isfinite(det_Tdif)
        & np.isfinite(det_Y) & np.isfinite(det_Tsum)
    )
    bitmask = (q_pos * (1 << np.arange(nplan))).sum(axis=1).astype(np.int32)

    attempted = np.zeros(len(bitmask), dtype=bool)

    for bm in np.unique(bitmask):
        if bm == 0:
            continue
        active_idx = np.array([p for p in range(nplan) if bm & (1 << p)], dtype=int)
        n_pl       = len(active_idx)
        if n_pl < 2:
            continue
        plane_ids = active_idx + 1                                    # 1-based
        g_idx     = np.where(bitmask == bm)[0]
        attempted[g_idx] = True
        n_g       = len(g_idx)
        z_sel     = z_positions[active_idx]                           # (n_pl,)
        Tdif_g    = det_Tdif[np.ix_(g_idx, active_idx)]
        Y_g       = det_Y   [np.ix_(g_idx, active_idx)]
        Tsum_g    = det_Tsum[np.ix_(g_idx, active_idx)]
        x_g       = Tdif_g if measured_x else tdiff_to_x * Tdif_g
        y_g       = Y_g

        # --- Primary fit ---
        d, xz0, yz0, chi2, res_td, res_y = _batch_line_fit(x_g, y_g, z_sel)
        theta = np.arccos(np.clip(d[:, 2], -1.0, 1.0))
        phi   = np.arctan2(d[:, 1], d[:, 0])
        fit_res['det_x']    [g_idx] = xz0
        fit_res['det_y']    [g_idx] = yz0
        fit_res['det_theta'][g_idx] = theta
        fit_res['det_phi']  [g_idx] = phi
        fit_res['det_chi2_pos'] [g_idx] = chi2
        for k_pl, pid in enumerate(plane_ids):
            fit_res[f'det_res_tdif_{pid}'][g_idx] = res_td[:, k_pl]
            fit_res[f'det_res_ystr_{pid}'][g_idx] = res_y [:, k_pl]

        # --- Slowness ---
        k_slow, b_slow, chi2_slow, res_slow, _ = _batch_slowness(xz0, yz0, d, z_sel, Tsum_g)
        slow_res['det_s']         [g_idx] = k_slow
        slow_res['det_s_ordinate'][g_idx] = Tsum_g[:, 0] + b_slow - k_slow * z_sel[0] / d[:, 2] - 0.5 * lenx * ss
        slow_res['det_chi2_tsum'] [g_idx] = chi2_slow
        for k_pl, pid in enumerate(plane_ids):
            slow_res[f'det_res_tsum_{pid}'][g_idx] = res_slow[:, k_pl]

        # --- Leave-one-out (requires ≥3 active planes) ---
        if n_pl < 3:
            continue
        for k_exc in range(n_pl):
            lo_k = [j for j in range(n_pl) if j != k_exc]
            if len(lo_k) < 2:
                continue
            pid_exc = int(plane_ids[k_exc])
            out_p   = pid_exc - 1                                     # 0-based output col
            z_lo    = z_sel[lo_k]
            x_lo    = x_g[:, lo_k]
            y_lo    = y_g[:, lo_k]
            ts_lo   = Tsum_g[:, lo_k]

            d_lo, xz0_lo, yz0_lo, _, _, _ = _batch_line_fit(x_lo, y_lo, z_lo)

            z_p    = float(z_sel[k_exc])
            x_pred = xz0_lo + d_lo[:, 0] * z_p / d_lo[:, 2]
            y_pred = yz0_lo + d_lo[:, 1] * z_p / d_lo[:, 2]

            ext_res_tdif[g_idx, out_p] = (x_g[:, k_exc] - x_pred) / tdiff_to_x
            ext_res_ystr[g_idx, out_p] = (y_g[:, k_exc] - y_pred)

            # Tsum external residual
            k_lo, b_lo, _, _, rdist_lo = _batch_slowness(xz0_lo, yz0_lo, d_lo, z_lo, ts_lo)
            pos_p  = np.stack([x_pred, y_pred, np.full(n_g, z_p)], axis=1)
            s_p    = np.einsum('ni,ni->n', pos_p, d_lo) - rdist_lo[:, 0]
            t_p    = Tsum_g[:, k_exc] - ts_lo[:, 0]
            ext_res_tsum[g_idx, out_p] = t_p - (k_lo * s_p + b_lo)

    return attempted


def combine_fit_estimates(detached, timtrack, detached_valid, timtrack_valid, *, circular=False):
    """Average valid estimates; return signed half-difference, not fit uncertainty."""
    use_detached = detached_valid & np.isfinite(detached)
    use_timtrack = timtrack_valid & np.isfinite(timtrack)
    both = use_detached & use_timtrack
    combined = np.where(use_detached, detached, np.where(use_timtrack, timtrack, np.nan))
    error = np.full(combined.shape, np.nan)
    difference = detached[both] - timtrack[both]
    if circular:
        difference = np.angle(np.exp(1j * difference))
    error[both] = difference / 2.0
    combined[both] = timtrack[both] + error[both]
    if circular:
        combined[both] = np.angle(np.exp(1j * combined[both]))
    return combined, error


def timtrack_solution_converged(parameters, distance, iterations, cut):
    return (
        iterations > 0 and np.isfinite(distance) and distance <= cut
        and np.isfinite(parameters).all()
    )


def fmahd(npar, vin1, vin2, merr):
    """Diagonal variance-normalized iteration distance (not full Mahalanobis)."""
    merr_diag = np.diag(merr) if merr.ndim > 1 else merr
    acc = 0.0
    for i in range(npar):
        d = vin1[i] - vin2[i]
        m = merr_diag[i]
        if not np.isfinite(d) or not np.isfinite(m):
            return float("inf")
        if m > 0.0:
            acc += d * d / m
        else:
            return float("inf")
    if not np.isfinite(acc):
        return float("inf")
    if acc < 0.0:
        if acc > -1e-12:
            acc = 0.0
        else:
            return float("inf")
    return math.sqrt(acc)

def _solve_scaled_normal_system(matrix, rhs, *, covariance):
    """Solve a symmetric positive-definite normal system in scaled units.

    The condition limit applies after diagonal equilibration, not to the
    dimensional normal matrix. Reject non-identifiable or numerically unstable
    fits instead of returning apparently finite but unreliable parameters.
    """
    matrix = np.asarray(matrix, dtype=float)
    rhs = np.asarray(rhs, dtype=float)
    missing = np.full_like(rhs, np.nan, dtype=float)
    failed = (missing, missing.copy()) if covariance else missing
    if (rhs.ndim != 1 or rhs.size == 0 or matrix.shape != (rhs.size, rhs.size)
            or not np.isfinite(matrix).all() or not np.isfinite(rhs).all()):
        return failed
    diagonal = np.diag(matrix)
    if np.any(diagonal <= 0):
        return failed
    scale = np.sqrt(diagonal)
    scaled = (matrix / scale[:, None]) / scale[None, :]
    if not np.allclose(scaled, scaled.T, rtol=1e-10, atol=1e-12):
        return failed
    try:
        eigenvalues = np.linalg.eigvalsh(scaled)
        if eigenvalues[0] <= 0 or eigenvalues[-1] / eigenvalues[0] > 1e12:
            return failed
        scaled_rhs = rhs / scale
        if not covariance:
            solution = np.linalg.solve(scaled, scaled_rhs) / scale
            return solution if np.isfinite(solution).all() else failed
        # Solve for the estimate and covariance columns together; do not
        # compute the estimate by multiplying an explicit matrix inverse.
        solutions = np.linalg.solve(scaled, np.column_stack((scaled_rhs, np.eye(rhs.size))))
        solution = solutions[:, 0] / scale
        variance = np.diag(solutions[:, 1:]) / diagonal
        if not np.isfinite(solution).all() or not np.isfinite(variance).all() or np.any(variance <= 0):
            return failed
        return solution, variance
    except np.linalg.LinAlgError:
        return failed


def solve_only(matrix, rhs):
    return _solve_scaled_normal_system(matrix, rhs, covariance=False)


def solve_and_covdiag(matrix, rhs):
    return _solve_scaled_normal_system(matrix, rhs, covariance=True)


def _accumulate_mk_va(npar, vs, ydat, tsdat, tddat, zi, w_arr, ss, lenx, sc_val, fixed_speed_flag, mk, va, x_observation=False):
    """In-place TimTrack accumulator: adds one plane contribution into mk and va.

    Avoids per-plane temporary (npar x npar) and (npar,) allocations from
    return-based helpers in the main fitting hot loop.
    """
    XP = vs[1]
    YP = vs[3]
    S0 = sc_val if fixed_speed_flag else vs[5]
    kz = math.sqrt(1.0 + XP * XP + YP * YP)
    kzi = 1.0 / kz

    w0 = w_arr[0]
    w1 = w_arr[1]
    w2 = w_arr[2]

    sszi = ss * zi
    th = 0.5 * lenx * ss

    # Non-zero entries of the 3 Jacobian rows (g0, g1, g2)
    g0_2 = 1.0
    g0_3 = zi

    g1_1 = kzi * S0 * XP * zi
    g1_3 = kzi * S0 * YP * zi
    g1_4 = 1.0

    g2_0 = 1.0 if x_observation else ss
    g2_1 = zi if x_observation else sszi

    # Timing uses m - f(p) + J p for a direct parameter update.
    vd0 = ydat
    vd1 = tsdat - th
    if fixed_speed_flag:
        vd1 -= S0 * zi * kzi
    else:
        vd1 += S0 * zi * (XP * XP + YP * YP) * kzi
    vd2 = tddat

    # g0 contribution (weight w0)
    mk[2, 2] += w0 * g0_2 * g0_2
    mk[2, 3] += w0 * g0_2 * g0_3
    mk[3, 2] += w0 * g0_3 * g0_2
    mk[3, 3] += w0 * g0_3 * g0_3
    va[2] += w0 * g0_2 * vd0
    va[3] += w0 * g0_3 * vd0

    # g2 contribution (weight w2)
    mk[0, 0] += w2 * g2_0 * g2_0
    mk[0, 1] += w2 * g2_0 * g2_1
    mk[1, 0] += w2 * g2_1 * g2_0
    mk[1, 1] += w2 * g2_1 * g2_1
    va[0] += w2 * g2_0 * vd2
    va[1] += w2 * g2_1 * vd2

    # g1 contribution (weight w1)
    mk[1, 1] += w1 * g1_1 * g1_1
    mk[1, 3] += w1 * g1_1 * g1_3
    mk[3, 1] += w1 * g1_3 * g1_1
    mk[1, 4] += w1 * g1_1 * g1_4
    mk[4, 1] += w1 * g1_4 * g1_1
    mk[3, 3] += w1 * g1_3 * g1_3
    mk[3, 4] += w1 * g1_3 * g1_4
    mk[4, 3] += w1 * g1_4 * g1_3
    mk[4, 4] += w1 * g1_4 * g1_4
    va[1] += w1 * g1_1 * vd1
    va[3] += w1 * g1_3 * vd1
    va[4] += w1 * g1_4 * vd1

    if not fixed_speed_flag:
        g1_5 = kz * zi
        mk[1, 5] += w1 * g1_1 * g1_5
        mk[5, 1] += w1 * g1_5 * g1_1
        mk[3, 5] += w1 * g1_3 * g1_5
        mk[5, 3] += w1 * g1_5 * g1_3
        mk[4, 5] += w1 * g1_4 * g1_5
        mk[5, 4] += w1 * g1_5 * g1_4
        mk[5, 5] += w1 * g1_5 * g1_5
        va[5] += w1 * g1_5 * vd1

def _build_mk_va_base(
    plane_idx_arr,
    y_row,
    td_row,
    z_pos_arr,
    w_arr,
    ss,
    mk_base,
    va_base,
):
    """Build per-event constant TimTrack terms (independent of current vs)."""
    mk_base.fill(0.0)
    va_base.fill(0.0)

    w0 = w_arr[0]
    w2 = w_arr[2]
    ss2 = ss * ss
    w2_ss = w2 * ss
    w2_ss2 = w2 * ss2

    for plane_idx in plane_idx_arr:
        zi = z_pos_arr[plane_idx]
        ydat = y_row[plane_idx]
        tddat = td_row[plane_idx]
        sszi = ss * zi
        zi2 = zi * zi

        # g0 contribution (weight w0)
        mk_base[2, 2] += w0
        mk_base[2, 3] += w0 * zi
        mk_base[3, 2] += w0 * zi
        mk_base[3, 3] += w0 * zi2
        va_base[2] += w0 * ydat
        va_base[3] += w0 * zi * ydat

        # g2 contribution (weight w2)
        mk_base[0, 0] += w2_ss2
        mk_base[0, 1] += w2_ss2 * zi
        mk_base[1, 0] += w2_ss2 * zi
        mk_base[1, 1] += w2 * sszi * sszi
        va_base[0] += w2_ss * tddat
        va_base[1] += w2 * sszi * tddat

def _accumulate_mk_va_dynamic_g1(
    vs,
    plane_idx_arr,
    ts_row,
    z_pos_arr,
    w1,
    half_lenx_ss,
    sc_val,
    fixed_speed_flag,
    mk,
    va,
):
    """Add per-iteration dynamic g1 terms (depend on current vs)."""
    XP = vs[1]
    YP = vs[3]
    S0 = sc_val if fixed_speed_flag else vs[5]
    kz = math.sqrt(1.0 + XP * XP + YP * YP)
    kzi = 1.0 / kz

    for plane_idx in plane_idx_arr:
        zi = z_pos_arr[plane_idx]
        vd1 = ts_row[plane_idx] - half_lenx_ss
        if fixed_speed_flag:
            vd1 -= S0 * zi * kzi
        else:
            vd1 += S0 * zi * (XP * XP + YP * YP) * kzi

        g1_1 = kzi * S0 * XP * zi
        g1_3 = kzi * S0 * YP * zi

        mk[1, 1] += w1 * g1_1 * g1_1
        mk[1, 3] += w1 * g1_1 * g1_3
        mk[3, 1] += w1 * g1_3 * g1_1
        mk[1, 4] += w1 * g1_1
        mk[4, 1] += w1 * g1_1
        mk[3, 3] += w1 * g1_3 * g1_3
        mk[3, 4] += w1 * g1_3
        mk[4, 3] += w1 * g1_3
        mk[4, 4] += w1
        va[1] += w1 * g1_1 * vd1
        va[3] += w1 * g1_3 * vd1
        va[4] += w1 * vd1

        if not fixed_speed_flag:
            g1_5 = kz * zi
            mk[1, 5] += w1 * g1_1 * g1_5
            mk[5, 1] += w1 * g1_5 * g1_1
            mk[3, 5] += w1 * g1_3 * g1_5
            mk[5, 3] += w1 * g1_5 * g1_3
            mk[4, 5] += w1 * g1_5
            mk[5, 4] += w1 * g1_5
            mk[5, 5] += w1 * g1_5 * g1_5
            va[5] += w1 * g1_5 * vd1

def _build_loo_single_step_system(
    vs,
    plane_idx_arr,
    plane_idx_ref,
    y_row,
    ts_row,
    td_row,
    z_pos_arr,
    w_arr,
    ss,
    half_lenx_ss,
    sc_val,
    fixed_speed_flag,
    mk,
    va,
):
    """Build LOO normal equations for one hidden plane in single-step mode.

    This is equivalent to repeated _accumulate_mk_va calls with shifted z, but
    avoids per-plane helper call overhead in the hottest residual-LOO path.
    """
    mk.fill(0.0)
    va.fill(0.0)

    XP = vs[1]
    YP = vs[3]
    S0 = sc_val if fixed_speed_flag else vs[5]
    kz = math.sqrt(1.0 + XP * XP + YP * YP)
    kzi = 1.0 / kz

    a1 = kzi * S0 * XP
    a3 = kzi * S0 * YP

    w0 = w_arr[0]
    w1 = w_arr[1]
    w2 = w_arr[2]
    w2_ss = w2 * ss
    w2_ss2 = w2_ss * ss

    z_ref = z_pos_arr[plane_idx_ref]

    for plane_idx in plane_idx_arr:
        if plane_idx == plane_idx_ref:
            continue

        zi = z_pos_arr[plane_idx] - z_ref
        zi2 = zi * zi
        sszi = ss * zi

        ydat = y_row[plane_idx]
        tsdat = ts_row[plane_idx]
        tddat = td_row[plane_idx]
        vd1 = tsdat - half_lenx_ss
        if fixed_speed_flag:
            vd1 -= S0 * zi * kzi
        else:
            vd1 += S0 * zi * (XP * XP + YP * YP) * kzi

        # g0 contribution (weight w0)
        mk[2, 2] += w0
        mk[2, 3] += w0 * zi
        mk[3, 2] += w0 * zi
        mk[3, 3] += w0 * zi2
        va[2] += w0 * ydat
        va[3] += w0 * zi * ydat

        # g2 contribution (weight w2)
        mk[0, 0] += w2_ss2
        mk[0, 1] += w2_ss2 * zi
        mk[1, 0] += w2_ss2 * zi
        mk[1, 1] += w2 * sszi * sszi
        va[0] += w2_ss * tddat
        va[1] += w2 * sszi * tddat

        # g1 contribution (weight w1)
        g1_1 = a1 * zi
        g1_3 = a3 * zi
        mk[1, 1] += w1 * g1_1 * g1_1
        mk[1, 3] += w1 * g1_1 * g1_3
        mk[3, 1] += w1 * g1_3 * g1_1
        mk[1, 4] += w1 * g1_1
        mk[4, 1] += w1 * g1_1
        mk[3, 3] += w1 * g1_3 * g1_3
        mk[3, 4] += w1 * g1_3
        mk[4, 3] += w1 * g1_3
        mk[4, 4] += w1
        va[1] += w1 * g1_1 * vd1
        va[3] += w1 * g1_3 * vd1
        va[4] += w1 * vd1

        if not fixed_speed_flag:
            g1_5 = kz * zi
            mk[1, 5] += w1 * g1_1 * g1_5
            mk[5, 1] += w1 * g1_5 * g1_1
            mk[3, 5] += w1 * g1_3 * g1_5
            mk[5, 3] += w1 * g1_5 * g1_3
            mk[4, 5] += w1 * g1_5
            mk[5, 4] += w1 * g1_5
            mk[5, 5] += w1 * g1_5 * g1_5
            va[5] += w1 * g1_5 * vd1


# Calculate angles -------------------------------------------------------------------
def calculate_angles(xproj, yproj):
    phi = np.arctan2(yproj, xproj)
    theta = np.arccos(1 / np.sqrt(xproj**2 + yproj**2 + 1))
    return theta, phi
