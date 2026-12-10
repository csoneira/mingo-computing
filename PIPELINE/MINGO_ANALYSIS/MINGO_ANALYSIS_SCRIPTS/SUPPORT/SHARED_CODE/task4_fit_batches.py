"""Task 4 fitting batches and method combination; no filtering or publication.

Inputs are the accepted Task 3 observations and explicit fit settings.
Return fit columns and current-run attempt state, preserving event order.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from tqdm import tqdm

from .task4_fit_kernels import _detached_vectorized, combine_fit_estimates
from .task4_timtrack import TimTrackFitter, initial_timtrack_parameters
from .task4_fit_state import valid_fit_methods
from .reconstruction_numerics import slopes_from_angles


def run_detached_batch(
    working_df, measured_planes, x, y, tsum, *,
    z_positions, tdiff_to_x, anc_sx, anc_sy, anc_sz, anc_sts,
    lenx, ss, run_detached_fit, number_of_det_executions, compact=False,
):
    """Run the detached method and return its columns and attempt mask."""
    n, nplan = measured_planes.shape
    _det_Q, _det_X, _det_Y, _det_Tsum = measured_planes, x, y, tsum
    # Angular definitions
    fit_cols = (
        ['det_x', 'det_y', 'det_theta', 'det_phi', 'det_chi2_pos'] +
        [f'det_res_tdif_{p}' for p in range(1, 5)] +
        [f'det_res_ystr_{p}' for p in range(1, 5)]
    )

    # Slowness definitions
    slow_cols = ['det_s', 'det_s_ordinate' , 'det_chi2_tsum'] + [f'det_res_tsum_{p}' for p in range(1, 5)]
    detached_attempted = np.zeros(n, dtype=bool)
    # Alternative analysis starts -----------------------------------------------
    if run_detached_fit:
        repeat = number_of_det_executions - 1
        for det_iteration in range(repeat + 1):
            fitted = 0
            if number_of_det_executions > 1:
                print(f"Alternative iteration {det_iteration+1} out of {number_of_det_executions}.")

            fit_res = {c: np.full(n, np.nan, dtype=float) for c in fit_cols}
            slow_res  = {c: np.full(n, np.nan, dtype=float) for c in slow_cols}
            det_ext_res_ystr_arr = np.full((n, 4), np.nan, dtype=float)
            det_ext_res_tsum_arr = np.full((n, 4), np.nan, dtype=float)
            det_ext_res_tdif_arr = np.full((n, 4), np.nan, dtype=float)
            if not compact:
                det_tt_task3_list_arr = working_df.get("tt_task3_list", pd.Series([0]*n)).astype(int).to_numpy()

            detached_attempted |= _detached_vectorized(
                _det_Q, _det_X, _det_Y, _det_Tsum,
                z_positions, tdiff_to_x,
                anc_sx, anc_sy, anc_sz, anc_sts,
                n, nplan,
                fit_res, slow_res,
                det_ext_res_ystr_arr, det_ext_res_tsum_arr, det_ext_res_tdif_arr,
                lenx=lenx, ss=ss, measured_x=True,
            )

            # 4.  Assemble all results and join once
            if compact:
                all_res = {k: fit_res[k] for k in ("det_x","det_y","det_theta","det_phi")}
                all_res.update({k: slow_res[k] for k in ("det_s","det_s_ordinate")})
            else:
                all_res = {**fit_res, **slow_res}
                all_res['det_ext_res_ystr_1'] = det_ext_res_ystr_arr[:, 0]
                all_res['det_ext_res_ystr_2'] = det_ext_res_ystr_arr[:, 1]
                all_res['det_ext_res_ystr_3'] = det_ext_res_ystr_arr[:, 2]
                all_res['det_ext_res_ystr_4'] = det_ext_res_ystr_arr[:, 3]
                all_res['det_ext_res_tsum_1'] = det_ext_res_tsum_arr[:, 0]
                all_res['det_ext_res_tsum_2'] = det_ext_res_tsum_arr[:, 1]
                all_res['det_ext_res_tsum_3'] = det_ext_res_tsum_arr[:, 2]
                all_res['det_ext_res_tsum_4'] = det_ext_res_tsum_arr[:, 3]
                all_res['det_ext_res_tdif_1'] = det_ext_res_tdif_arr[:, 0]
                all_res['det_ext_res_tdif_2'] = det_ext_res_tdif_arr[:, 1]
                all_res['det_ext_res_tdif_3'] = det_ext_res_tdif_arr[:, 2]
                all_res['det_ext_res_tdif_4'] = det_ext_res_tdif_arr[:, 3]
                all_res['det_th_chi'] = all_res['det_chi2_pos'] + all_res['det_chi2_tsum']
                all_res['det_tt_task3_list'] = det_tt_task3_list_arr

            new_cols = pd.DataFrame(all_res, index=working_df.index)
            dupes = new_cols.columns.intersection(working_df.columns)
            working_df = working_df.drop(columns=dupes, errors='ignore')
            working_df = working_df.join(new_cols)
            working_df = working_df.copy()
    else:
        print("Skipping detached fitting (fit_method excludes detached).")
    return working_df, detached_attempted


def run_timtrack_batch(
    working_df, measured_planes, q, x, y, tsum, *,
    z_positions, anc_sx, anc_sy, anc_sts, fixed_speed, sc, ss, lenx,
    d0, cocut, iter_max, run_timtrack_fit, number_of_tt_executions,
    crontab_execution, detached_attempted, seed_columns, seed_slope_abs_max,
    res_ana_removing_planes, tt_loo_every_n, tt_loo_iter_max, tt_loo_cocut,
    tt_loo_mode, compact=False,
):
    """Run TimTrack/LOO and return columns, current iterations and diagnostics."""
    nplan = measured_planes.shape[1]
    nvar, npar = 3, 5 if fixed_speed else 6
    _tt_Q, _tt_X, _tt_Y, _tt_Tsum = q, x, y, tsum
    _w_arr = np.array([1.0 / anc_sy**2, 1.0 / anc_sts**2, 1.0 / anc_sx**2], dtype=float)
    _z_pos_arr = np.asarray(z_positions, dtype=float)
    _sc_val = sc
    _tt_seed_enabled = seed_columns is not None
    _tt_seed_slope_abs_max = seed_slope_abs_max
    if _tt_seed_enabled:
        _seed_x, _seed_y, _seed_theta, _seed_phi, _seed_t0, _seed_s = seed_columns
    # TimTrack thin profiling breakdown (accumulated across all TT timtrack_iterations)
    _tt_intro_s = 0.0
    _tt_main_fit_s = 0.0
    _tt_residual_s = 0.0
    _tt_residual_loo_s = 0.0
    _tt_writeback_s = 0.0

    # TimTrack thin profiling counters (for deeper bottleneck diagnosis)
    _tt_events_total = 0
    _tt_events_with_2plus_planes = 0
    _tt_events_loo_eligible = 0
    _tt_events_loo_processed = 0
    _tt_mainfit_timtrack_iterations_total = 0
    _tt_loo_refits_total = 0
    _tt_loo_timtrack_iterations_total = 0

    # TimTrack starts ------------------------------------------------------
    if not run_timtrack_fit:
        print("Skipping TimTrack fitting (fit_method excludes timtrack).")
    current_timtrack_iterations = np.zeros(len(working_df), dtype=np.int32)
    repeat = number_of_tt_executions - 1 if run_timtrack_fit else -1
    for iteration in range(repeat + 1):
        fitted = 0
        if number_of_tt_executions > 1:
            print(f"TimTrack iteration {iteration+1} out of {number_of_tt_executions}")

        n_rows = len(working_df)
        if not compact:
            charge_arr = np.zeros((n_rows, 4), dtype=float)
        res_y_arr = np.full((n_rows, 4), np.nan, dtype=float)
        res_t_arr = np.full((n_rows, 4), np.nan, dtype=float)
        res_x_arr = np.full((n_rows, 4), np.nan, dtype=float)
        ext_res_y_arr = np.full((n_rows, 4), np.nan, dtype=float)
        ext_res_t_arr = np.full((n_rows, 4), np.nan, dtype=float)
        ext_res_x_arr = np.full((n_rows, 4), np.nan, dtype=float)

        if not compact:
            event_charge_arr = np.zeros(n_rows, dtype=float)
        timtrack_iterations_arr = np.zeros(n_rows, dtype=np.int32)
        timtrack_conv_distance_arr = np.full(n_rows, np.nan, dtype=float)
        timtrack_converged_arr = np.full(n_rows, np.nan, dtype=float)
        if not compact:
            if "tt_task3_list" in working_df.columns:
                tt_task3_list_arr = pd.to_numeric(
                    working_df["tt_task3_list"],
                    errors="coerce",
                ).fillna(0).to_numpy(dtype=np.int32)
            else:
                tt_task3_list_arr = np.zeros(n_rows, dtype=np.int32)

        if not compact:
            th_chi_arr = np.full(n_rows, np.nan, dtype=float)
        x_arr = np.full(n_rows, np.nan, dtype=float)
        xp_arr = np.full(n_rows, np.nan, dtype=float)
        y_arr = np.full(n_rows, np.nan, dtype=float)
        yp_arr = np.full(n_rows, np.nan, dtype=float)
        t0_arr = np.full(n_rows, np.nan, dtype=float)
        s_arr = np.full(n_rows, np.nan, dtype=float)

        if not compact:
            th_chi_ndf_arrays = {}

        iterator = range(n_rows)
        if not crontab_execution:
            iterator = tqdm(iterator, total=n_rows, desc="Processing events")

        fitter = TimTrackFitter(
            _z_pos_arr, _w_arr, fixed_speed=fixed_speed, sc=_sc_val, ss=ss, lenx=lenx,
        )

        for pos in iterator:
            _tt_events_total += 1
            _tt_t = time.perf_counter()

            # INTRODUCTION ------------------------------------------------------------------
            _q_row  = _tt_Q[pos]
            _ts_row = _tt_Tsum[pos]
            _x_row  = _tt_X[pos]
            _y_row  = _tt_Y[pos]
            _valid_plane_mask = (
                measured_planes[pos]
                & np.isfinite(_ts_row)
                & np.isfinite(_x_row)
                & np.isfinite(_y_row)
            )
            plane_idx_arr = np.flatnonzero(_valid_plane_mask)
            if not compact:
                if plane_idx_arr.size > 0:
                    event_charge = float(np.sum(_q_row[plane_idx_arr], dtype=float))
                    plane_idx_4 = plane_idx_arr[plane_idx_arr < 4]
                    if plane_idx_4.size > 0:
                        charge_arr[pos, plane_idx_4] = _q_row[plane_idx_4]
                else:
                    event_charge = 0.0
            _tt_intro_s += time.perf_counter() - _tt_t
            if not compact:
                event_charge_arr[pos] = event_charge

            # FITTING -----------------------------------------------------------------------
            if plane_idx_arr.size <= 1:
                x_arr[pos] = np.nan
                xp_arr[pos] = np.nan
                y_arr[pos] = np.nan
                yp_arr[pos] = np.nan
                t0_arr[pos] = np.nan
                s_arr[pos] = np.nan
                timtrack_conv_distance_arr[pos] = np.nan
                if not compact:
                    th_chi_arr[pos] = np.nan
                continue
            _tt_events_with_2plus_planes += 1
            _tt_t = time.perf_counter()

            seed = (
                (_seed_x[pos], _seed_y[pos], _seed_theta[pos], _seed_phi[pos],
                 _seed_t0[pos], _seed_s[pos])
                if _tt_seed_enabled and detached_attempted[pos] else None
            )
            initial = initial_timtrack_parameters(
                fixed_speed, sc, seed, slope_abs_max=_tt_seed_slope_abs_max,
            )
            solution = fitter.fit(
                plane_idx_arr, _x_row, _y_row, _ts_row, initial,
                d0=d0, cut=float(cocut), iter_max=float(iter_max),
            )
            vs, istp, dist = solution.parameters, solution.iterations, solution.distance
            _tt_mainfit_timtrack_iterations_total += int(istp)
            _tt_main_fit_s += time.perf_counter() - _tt_t

            timtrack_iterations_arr[pos] = istp
            timtrack_conv_distance_arr[pos] = dist
            converged = solution.converged
            timtrack_converged_arr[pos] = float(converged)
            if not converged:
                continue

            vsf = vs
            fitted += 1

            # RESIDUAL ANALYSIS -------------------------------------------------------------
            _tt_t = time.perf_counter()
            res_x_arr[pos], res_y_arr[pos], res_t_arr[pos], chi2, ndf = fitter.cartesian_residuals(
                plane_idx_arr, _x_row, _y_row, _ts_row, vsf,
                sigma_x=anc_sx, sigma_y=anc_sy, sigma_t=anc_sts,
            )
            if not compact:
                th_chi_arr[pos] = chi2
                if ndf not in th_chi_ndf_arrays:
                    th_chi_ndf_arrays[ndf] = np.full(n_rows, np.nan, dtype=float)
                th_chi_ndf_arrays[ndf][pos] = chi2

            x_arr[pos] = vsf[0]
            xp_arr[pos] = vsf[1]
            y_arr[pos] = vsf[2]
            yp_arr[pos] = vsf[3]
            t0_arr[pos] = vsf[4]
            if fixed_speed:
                s_arr[pos] = sc
            else:
                s_arr[pos] = vsf[5]
            _tt_residual_s += time.perf_counter() - _tt_t

            # ---------------------------------------------------------------------------------------------
            # Residual analysis with 4-plane tracks (hide a plane and fit the 3 remaining planes)
            # ---------------------------------------------------------------------------------------------
            if plane_idx_arr.size >= 3 and res_ana_removing_planes:
                _tt_events_loo_eligible += 1
                if (pos % tt_loo_every_n) == 0:
                    _tt_events_loo_processed += 1
                    _tt_t = time.perf_counter()
                    for plane_idx_ref in plane_idx_arr:
                        loo = fitter.leave_one_out(
                            plane_idx_arr, plane_idx_ref, _x_row, _y_row, _ts_row, vsf,
                            mode=tt_loo_mode, d0=d0, cut=float(tt_loo_cocut),
                            iter_max=float(tt_loo_iter_max),
                        )
                        _tt_loo_refits_total += 1
                        _tt_loo_timtrack_iterations_total += int(loo.iterations)
                        if loo.usable and plane_idx_ref < 4:
                            (
                                ext_res_x_arr[pos, plane_idx_ref],
                                ext_res_y_arr[pos, plane_idx_ref],
                                ext_res_t_arr[pos, plane_idx_ref],
                            ) = fitter.cartesian_hidden_residuals(
                                plane_idx_ref, _x_row, _y_row, _ts_row, loo.parameters,
                            )
                    _tt_residual_loo_s += time.perf_counter() - _tt_t

        # Push the accumulated results back to the DataFrame in a single shot ------
        _tt_t = time.perf_counter()
        for plane_idx in range(4):
            col_suffix = plane_idx + 1
            if not compact:
                working_df[f'tim_charge_{col_suffix}'] = charge_arr[:, plane_idx]
            if compact:
                working_df[f'tim_res_x_{col_suffix}'] = res_x_arr[:, plane_idx]
                working_df[f'tim_res_y_{col_suffix}'] = res_y_arr[:, plane_idx]
                working_df[f'tim_res_t_{col_suffix}'] = res_t_arr[:, plane_idx]
                working_df[f'tim_ext_res_x_{col_suffix}'] = ext_res_x_arr[:, plane_idx]
                working_df[f'tim_ext_res_y_{col_suffix}'] = ext_res_y_arr[:, plane_idx]
                working_df[f'tim_ext_res_t_{col_suffix}'] = ext_res_t_arr[:, plane_idx]
            else:
                # Historical consumers still expect the strip-time representation.
                working_df[f'tim_res_ystr_{col_suffix}'] = res_y_arr[:, plane_idx]
                working_df[f'tim_res_tsum_{col_suffix}'] = res_t_arr[:, plane_idx]
                working_df[f'tim_res_tdif_{col_suffix}'] = res_x_arr[:, plane_idx] * ss
                working_df[f'tim_ext_res_ystr_{col_suffix}'] = ext_res_y_arr[:, plane_idx]
                working_df[f'tim_ext_res_tsum_{col_suffix}'] = ext_res_t_arr[:, plane_idx]
                working_df[f'tim_ext_res_tdif_{col_suffix}'] = ext_res_x_arr[:, plane_idx] * ss

        if not compact:
            working_df['tim_event_charge'] = event_charge_arr
        current_timtrack_iterations = timtrack_iterations_arr
        working_df['tim_timtrack_iterations'] = timtrack_iterations_arr
        working_df['tim_timtrack_conv_distance'] = timtrack_conv_distance_arr
        working_df['tim_timtrack_converged'] = timtrack_converged_arr
        if not compact:
            working_df['tim_tt_task3_list'] = tt_task3_list_arr
            working_df['tim_th_chi'] = th_chi_arr
        working_df['tim_x'] = x_arr
        working_df['tim_xp'] = xp_arr
        working_df['tim_y'] = y_arr
        working_df['tim_yp'] = yp_arr
        working_df['tim_t0'] = t0_arr
        working_df['tim_s'] = s_arr
        if not compact:
            working_df[['tim_res_y', 'tim_res_ts', 'tim_res_td']] = np.nan

            possible_ndf = {nvar * planes - npar for planes in range(2, nplan + 1)}
            possible_ndf = {ndf for ndf in possible_ndf if ndf >= 0}
            for ndf in possible_ndf:
                working_df[f'th_chi_{ndf}'] = th_chi_ndf_arrays.get(ndf, np.full(n_rows, np.nan, dtype=float))
        _tt_writeback_s += time.perf_counter() - _tt_t
    _prof = {}
    _prof["s_tt_intro_s"] = round(_tt_intro_s, 2)
    _prof["s_tt_main_fit_s"] = round(_tt_main_fit_s, 2)
    _prof["s_tt_residual_s"] = round(_tt_residual_s, 2)
    _prof["s_tt_residual_loo_s"] = round(_tt_residual_loo_s, 2)
    _prof["s_tt_writeback_s"] = round(_tt_writeback_s, 2)
    _prof["tt_events_total_n"] = int(_tt_events_total)
    _prof["tt_events_with_2plus_planes_n"] = int(_tt_events_with_2plus_planes)
    _prof["tt_events_loo_eligible_n"] = int(_tt_events_loo_eligible)
    _prof["tt_events_loo_processed_n"] = int(_tt_events_loo_processed)
    _prof["tt_mainfit_timtrack_iterations_total_n"] = int(_tt_mainfit_timtrack_iterations_total)
    _prof["tt_loo_refits_total_n"] = int(_tt_loo_refits_total)
    _prof["tt_loo_timtrack_iterations_total_n"] = int(_tt_loo_timtrack_iterations_total)
    _prof["tt_mainfit_iter_per_event"] = (
        float(_tt_mainfit_timtrack_iterations_total) / float(_tt_events_with_2plus_planes)
        if _tt_events_with_2plus_planes > 0
        else np.nan
    )
    _prof["tt_loo_iter_per_refit"] = (
        float(_tt_loo_timtrack_iterations_total) / float(_tt_loo_refits_total)
        if _tt_loo_refits_total > 0
        else np.nan
    )
    _prof["tt_loo_every_n"] = int(tt_loo_every_n)
    _prof["tt_loo_iter_max"] = int(tt_loo_iter_max)
    _prof["tt_loo_cocut"] = float(tt_loo_cocut)
    _prof["tt_loo_mode"] = str(tt_loo_mode)
    return working_df, current_timtrack_iterations, _prof


def combine_task4_fits(working_df, detached_attempted, current_timtrack_iterations, *, combine_residuals=True):
    """Combine valid current-run fits, including circular azimuth and residuals."""
    # Combine estimates only when the corresponding method returned a valid fit.
    combined_core_vars = ("x", "y", "theta", "phi", "s", "t0")
    fit_values = {
        prefix: {
            name: pd.to_numeric(working_df[f"{prefix}_{name}"], errors="coerce").to_numpy(dtype=float)
            if f"{prefix}_{name}" in working_df else np.full(len(working_df), np.nan)
            for name in combined_core_vars
        }
        for prefix in ("det", "tim")
    }
    det_fit_valid, tim_fit_valid = valid_fit_methods(
        np.column_stack(list(fit_values["det"].values())),
        np.column_stack(list(fit_values["tim"].values())),
        detached_attempted, current_timtrack_iterations,
        working_df["timtrack_converged"].to_numpy(dtype=float),
    )
    combined_columns = {}
    for name in combined_core_vars:
        avg, error = combine_fit_estimates(
            fit_values["det"][name], fit_values["tim"][name],
            det_fit_valid, tim_fit_valid, circular=name == "phi",
        )
        combined_columns[name] = avg
        if combine_residuals:
            combined_columns[f"{name}_err"] = error

    residual_sets = [
        ("res_ystr", "det_res_ystr_", "tim_res_ystr_"),
        ("res_tsum", "det_res_tsum_", "tim_res_tsum_"),
        ("res_tdif", "det_res_tdif_", "tim_res_tdif_"),
        ("ext_res_ystr", "det_ext_res_ystr_", "tim_ext_res_ystr_"),
        ("ext_res_tsum", "det_ext_res_tsum_", "tim_ext_res_tsum_"),
        ("ext_res_tdif", "det_ext_res_tdif_", "tim_ext_res_tdif_"),]
    for base, det_prefix, tim_prefix in (residual_sets if combine_residuals else ()):
        for p in range(1, 5):
            det_col = f"{det_prefix}{p}"
            tim_col = f"{tim_prefix}{p}"
            det_vals = (
                pd.to_numeric(working_df[det_col], errors="coerce").to_numpy(dtype=float, copy=False)
                if det_col in working_df
                else np.full(len(working_df), np.nan, dtype=float)
            )
            tim_vals = (
                pd.to_numeric(working_df[tim_col], errors="coerce").to_numpy(dtype=float, copy=False)
                if tim_col in working_df
                else np.full(len(working_df), np.nan, dtype=float)
            )
            combined_vals, combined_errs = combine_fit_estimates(
                det_vals, tim_vals, det_fit_valid, tim_fit_valid,
            )
            combined_columns[f"{base}_{p}"] = combined_vals
            combined_columns[f"{base}_{p}_err"] = combined_errs

    if combined_columns:
        combined_df = pd.DataFrame(combined_columns, index=working_df.index)
        overlap_cols = [col for col in combined_df.columns if col in working_df.columns]
        if overlap_cols:
            working_df.loc[:, overlap_cols] = combined_df[overlap_cols].to_numpy()
        new_cols = [col for col in combined_df.columns if col not in working_df.columns]
        if new_cols:
            working_df = pd.concat([working_df, combined_df[new_cols]], axis=1)

    working_df["xp"], working_df["yp"] = slopes_from_angles(working_df["theta"], working_df["phi"])

    # Defrag after all combined-column writes are complete
    working_df = working_df.copy()

    if not combine_residuals:
        return working_df

    # Preserve the legacy signed fitter-disagreement convention, consistently
    # using the same half-difference computed for all other combined components.
    if "s_err" in working_df.columns:
        working_df["event_s_err"] = working_df["s_err"]
    if "event_s_err" not in working_df.columns:
        det_s_vals = pd.to_numeric(working_df.get("det_s"), errors="coerce") if "det_s" in working_df.columns else None
        tim_s_vals = pd.to_numeric(working_df.get("tim_s"), errors="coerce") if "tim_s" in working_df.columns else None
        combo_s_vals = pd.to_numeric(working_df.get("s"), errors="coerce") if "s" in working_df.columns else None
        if det_s_vals is not None and tim_s_vals is not None:
            working_df["event_s_err"] = det_s_vals - tim_s_vals
        elif det_s_vals is not None and combo_s_vals is not None:
            working_df["event_s_err"] = det_s_vals - combo_s_vals
    return working_df
