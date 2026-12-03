"""Compare retained detector fits and efficiencies in data and simulation."""
import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from angular_slowness import location, PLANE_TIMES
from compare_slowness import REPO, SIM, STATIONS, PdfPages, plt, check_identity, metadata, text_page

PLANES = range(1, 5)
STRIPS = range(1, 5)
GEOMETRY = (90, 100, 230)
C = 299.792458
BLOCK = ["zenith_bin", "orientation", "charge_bin"]
RNG = np.random.default_rng(358)


def efficiency_table(stage):
    cells = [f"P{i}_eff_robust_n_{term}" for i in PLANES for term in ("num", "denom")]
    columns = ["filename_base", "execution_timestamp", "robust_efficiency_trigger_source", *cells]
    path = stage / "TASK_4/METADATA/task_4_metadata_robust_efficiency.csv"
    return pd.read_csv(path, usecols=columns).drop_duplicates()


def leave_one_out(values, z):
    residuals = np.empty_like(values)
    for plane in range(4):
        others = np.arange(4) != plane
        predictors = np.column_stack((np.ones(3), z[others]))
        weights = np.array([1, z[plane]]) @ np.linalg.pinv(predictors)
        residuals[:, plane] = values[:, plane] - values[:, others] @ weights
    return residuals


def read_file(detail, executions, efficiencies, params, kind):
    path, _ = location(detail, executions)
    charge_cols = [f"p{i}_qsum_fc" for i in PLANES]
    strip_cols = [f"p{i}_s{s}_qsum_fc" for i in PLANES for s in STRIPS]
    xcols, ycols = ([f"p{i}_{component}pos_task3" for i in PLANES] for component in ("x", "y"))
    cols = ["event_id", "tt_task0_acq", "tt_task4_fit", "event_tim_tt_task3_list",
            "event_det_tt_task3_list", "event_tim_timtrack_converged", "event_tim_theta",
            "event_tim_phi", "event_tim_s", *PLANE_TIMES, *charge_cols, *strip_cols, *xcols, *ycols]
    mtime = path.stat().st_mtime_ns
    data = pd.read_parquet(path, columns=cols)
    if path.stat().st_mtime_ns != mtime or len(data) != detail["rows"]:
        raise ValueError(f"{detail['file']}: artifact changed or row count differs")
    check_identity(data, detail["file"])
    tt = data.tt_task4_fit.astype(str)
    valid = (data.tt_task0_acq.eq(1234) & data.event_tim_tt_task3_list.eq(1234)
             & data.event_det_tt_task3_list.eq(1234) & data.event_tim_timtrack_converged.eq(1)
             & data.event_tim_theta.between(0, np.pi/2) & np.isfinite(data[cols[6:]]).all(axis=1)
             & data[charge_cols].gt(0).all(axis=1))
    summary = dict(file=detail["file"], kind=kind, geometry=detail["geometry_gaps_mm"],
                   snapshot=detail["snapshot"], sha=detail["sha"], rows=len(data),
                   raw_four=int(data.tt_task0_acq.eq(1234).sum()),
                   fit_four=int(tt.eq("1234").sum()), timing_rows=int(valid.sum()),
                   fitted_topologies={str(key): int(value) for key, value in tt.value_counts().items()})
    matched = efficiencies.loc[
        efficiencies.filename_base.eq(detail["file"])
        & efficiencies.execution_timestamp.eq(detail["task4_execution"])
        & efficiencies.robust_efficiency_trigger_source.eq("tt_task4_fit")]
    n = np.full(4, np.nan)
    k = n.copy()
    if len(matched) == 1:
        k = matched[[f"P{i}_eff_robust_n_num" for i in PLANES]].iloc[0].to_numpy(dtype=float)
        n = matched[[f"P{i}_eff_robust_n_denom" for i in PLANES]].iloc[0].to_numpy(dtype=float)
    for i, num, den in zip(PLANES, k, n):
        summary[f"p{i}_num"], summary[f"p{i}_den"] = num, den
    summary["observed_eff"] = float(np.mean(k/n)) if np.all((n >= 10) & (k >= 0) & (k <= n)) else np.nan
    summary["intrinsic_eff"] = np.nan
    summary["flux"] = np.nan
    summary["cos_n"] = np.nan
    if kind == "Simulation":
        entry = params.loc[params.file_name.eq(f"{detail['file']}.dat")]
        if len(entry) == 1:
            intrinsic = np.array(json.loads(entry.iloc[0].efficiencies), dtype=float)
            if intrinsic.shape == (4,):
                summary["intrinsic_eff"] = float(intrinsic.mean())
            summary["flux"] = float(entry.iloc[0].flux_cm2_min)
            summary["cos_n"] = float(entry.iloc[0].cos_n)
    selected = data.loc[valid].copy()
    if selected.empty:
        raise ValueError(f"{detail['file']}: no common four-plane timing events")
    z = np.r_[0, np.cumsum(detail["geometry_gaps_mm"])]
    dz = z-z.mean()
    times = selected[PLANE_TIMES].to_numpy(dtype=float)
    tc = times-times.mean(axis=1, keepdims=True)
    b = (tc @ dz) / (dz @ dz)
    cosine = np.cos(selected.event_tim_theta.to_numpy())
    spatial = np.rad2deg(selected.event_tim_theta.to_numpy())
    phi = np.abs((np.rad2deg(selected.event_tim_phi.to_numpy())+180) % 360-180)
    orientation = np.where(spatial < 5, "Vertical", np.where(np.minimum(phi, 180-phi) < 45,
                                                            "Along", "Across"))
    metrics = pd.DataFrame(dict(file=detail["file"], kind=kind, zenith=spatial,
                                orientation=orientation,
                                charge=selected[charge_cols].mean(axis=1).to_numpy(),
                                slow=selected.event_tim_s.to_numpy()*1e3))
    metrics["plane_var"] = np.sum((tc-b[:, None]*dz)**2, axis=1)/2
    metrics["slow_offset"] = metrics.slow/(1000/C)-1
    metrics["slow_offset_sq"] = metrics.slow_offset**2
    metrics["gradient_offset"] = b*C*cosine-1
    xr, yr = (leave_one_out(selected[c].to_numpy(dtype=float), z) for c in (xcols, ycols))
    tr = leave_one_out(times, z)
    metrics["x_var"], metrics["y_var"] = (np.mean(a**2, axis=1) for a in (xr, yr))
    strip_charge = selected[strip_cols].to_numpy(dtype=float).reshape(-1, 4, 4)
    active = strip_charge > 0
    strips = []
    for i in range(4):
        for j in range(4):
            keep = (active[:, i].sum(axis=1) == 1) & active[:, i, j]
            if keep.any():
                strips.append(pd.DataFrame(dict(kind=kind, file=detail["file"], plane=i+1,
                    strip=j+1, timing=tr[keep,i], x=xr[keep,i], y=yr[keep,i],
                    charge=strip_charge[keep,i,j], zenith=spatial[keep], orientation=orientation[keep])))
    summary.update({key: float(metrics[key].mean()) for key in
                    ("plane_var", "slow_offset", "slow_offset_sq", "gradient_offset", "charge", "zenith")})
    return metrics, summary, pd.concat(strips, ignore_index=True) if strips else pd.DataFrame()


def standardize(data, fields):
    """Use equal cell weights on common support and resample whole acquisitions."""
    grouped = data.groupby(["kind", "file", *BLOCK], observed=True)[fields].agg(["sum", "count"])
    curves = {}
    groups = {}
    for kind in ("Experimental", "Simulation"):
        x = grouped.xs(kind)
        groups[kind] = x.groupby(level=BLOCK, observed=True).sum()
    shared = groups["Experimental"].index.intersection(groups["Simulation"].index)
    shared = [key for key in shared if all(groups[k].loc[key, (fields[0], "count")] >= 30
                                         for k in groups)]
    if not shared:
        raise ValueError("No common charge, zenith and orientation support")
    for kind in groups:
        table = grouped.xs(kind)
        bins = pd.MultiIndex.from_tuples(shared, names=BLOCK)
        files = table.index.get_level_values("file").unique()
        arrays = {}
        for field in fields:
            matrix = [table[field, col].unstack(BLOCK).reindex(index=files, columns=bins,
                                                              fill_value=0).fillna(0).to_numpy()
                      for col in ("sum", "count")]
            total, counts = (m.sum(axis=0) for m in matrix)
            w = RNG.multinomial(len(files), np.full(len(files), 1/len(files)), size=500)
            bt, bn = (w @ m for m in matrix)
            bootstrap = bt / np.where(bn > 0, bn, np.nan)
            bootstrap = bootstrap[np.isfinite(bootstrap).all(axis=1)].mean(axis=1)
            mean = np.mean(total/counts)
            if field.endswith("_var") or field.endswith("_sq"):
                mean, bootstrap = np.sqrt(mean), np.sqrt(bootstrap)
            arrays[field] = dict(value=float(mean), n=int(counts.sum()), files=len(files),
                                 valid_bootstrap_draws=len(bootstrap),
                                 ci95=np.quantile(bootstrap,[.025,.975]).tolist()
                                 if len(bootstrap) else None)
        curves[kind] = arrays
    return curves, [list(map(str,k)) for k in shared]


def association(summary, kind, x, y, *, geometry_adjusted=False):
    data = summary.loc[summary.kind.eq(kind)].dropna(subset=[x, y]).copy()
    if geometry_adjusted:
        group = data.geometry_key
        varies = data.groupby(group)[x].transform("nunique").gt(1)
        data = data.loc[varies]
        for col in (x, y):
            data[col] -= data.groupby("geometry_key")[col].transform("mean")
    if len(data) < 8 or data[x].nunique() < 3:
        return dict(n=len(data))
    a, b = data[x].to_numpy(), data[y].to_numpy()
    r = spearmanr(a, b).statistic
    boot = []
    for _ in range(400):
        idx = RNG.integers(len(a), size=len(a))
        if np.ptp(a[idx]) and np.ptp(b[idx]):
            boot.append(spearmanr(a[idx],b[idx]).statistic)
    return dict(n=len(a), rho=float(r), ci95=np.quantile(boot,[.025,.975]).tolist())


def adjusted_association(files, kind, exposure, outcome):
    """Estimate a file-level slope while controlling measured charge and acquisition mix."""
    fields = [exposure, outcome, "charge", "zenith"]
    if kind == "Simulation":
        fields.extend(("flux", "cos_n"))
    data = files.loc[files.kind.eq(kind)].dropna(subset=fields).copy()
    if len(data) < 15 or data[exposure].diff().abs().max() == 0:
        return dict(n=len(data))
    controls = data[fields[2:]].loc[:, lambda d: d.nunique().gt(1)]
    controls = (controls - controls.mean()) / controls.std()
    geometry = pd.get_dummies(data.geometry_key, drop_first=True, dtype=float)
    design = np.column_stack((np.ones(len(data)), data[exposure] / .10, controls, geometry))
    y = data[outcome].to_numpy()
    if np.linalg.matrix_rank(design) < design.shape[1]:
        return dict(n=len(data))
    coefficient = np.linalg.lstsq(design, y, rcond=None)[0][1]
    blocks = [np.flatnonzero(data.geometry_key.to_numpy() == label)
              for label in data.geometry_key.unique()]
    draws = []
    for _ in range(500):
        idx = np.concatenate([RNG.choice(group, size=len(group)) for group in blocks])
        sampled = design[idx]
        if np.linalg.matrix_rank(sampled) == design.shape[1]:
            draws.append(np.linalg.lstsq(sampled, y[idx], rcond=None)[0][1])
    if len(draws) < 100:
        return dict(n=len(data))
    return dict(n=len(data), per_10_point_change=float(coefficient),
                ci95=np.quantile(draws,[.025,.975]).tolist(), valid_bootstrap_draws=len(draws),
                controls=controls.columns.tolist()+["plane gaps"])



def write_plots(pdf, matched, files, strips, pooled):
    fig, axes = plt.subplots(2, 2, layout="constrained", figsize=(11.7, 8))
    for kind, color in (("Experimental", "#326a99"), ("Simulation", "#ad503b")):
        d=matched.loc[matched.kind.eq(kind)]
        f=files.loc[files.kind.eq(kind)&files.geometry_key.eq("90/100/230")]
        for ax, col, bins in ((axes[0,0],"charge",np.arange(0,801,20)),
                              (axes[0,1],"slow",np.arange(-10,16,.25))):
            a=np.histogram(d[col],bins)[0]
            ax.stairs(a/max(1,len(d))/np.diff(bins),bins,color=color,label=f"{kind} ({len(d):,})")
            ax.legend()
        axes[1,0].scatter(f.observed_eff,np.sqrt(f.plane_var),color=color,label=kind)
        axes[1,1].scatter(f.observed_eff,f.fit_four/f.rows,color=color,label=kind)
    for ax,x,y in zip(axes.flat,("Mean plane charge [fC]","TimTrack slowness [ns/m]",
                                "Mean per-plane robust efficiency","Mean per-plane robust efficiency"),
                      ("Probability density","Probability density","Plane scatter [ns]","Four-plane fit / all rows")):
        ax.set(xlabel=x,ylabel=y)
    axes[0,1].axvline(1000/C,ls=":",color="black")
    fig.suptitle("Shared 90/100/230 mm geometry · same four-plane timing selection")
    pdf.savefig(fig);plt.close(fig)

    sim=files.loc[files.kind.eq("Simulation")]
    fig, axes=plt.subplots(2,2,layout="constrained",figsize=(11.7, 8))
    for geometry,g in sim.groupby("geometry_key"):
        for ax,x,y in zip(axes.flat,("intrinsic_eff","intrinsic_eff","intrinsic_eff","observed_eff"),
                          ("observed_eff","plane_sigma","four_fraction","slow_bias")):
            ax.scatter(g[x],g[y],s=22,label=geometry)
            ax.set(xlabel=x.replace("_"," "),ylabel=y.replace("_"," "))
    axes[0,0].legend(title="Plane gaps [mm]",fontsize=7)
    fig.suptitle("Simulation efficiency · acquisition is the unit of comparison")
    pdf.savefig(fig);plt.close(fig)

    fig,axes=plt.subplots(2,2,layout="constrained",figsize=(11.7,8))
    for kind,color in (("Experimental","#326a99"),("Simulation","#ad503b")):
        sub=strips.loc[strips.kind.eq(kind)]
        for (plane,strip),g in sub.groupby(["plane","strip"]):
            if len(g)<30:
                continue
            x=(plane-1)*4+strip+(-.12 if kind=="Experimental" else .12)
            for ax,key,spread in zip(axes.flat,("timing","timing","x","y"),(False,True,True,True)):
                val=g[key].std() if spread else g[key].mean()
                ax.plot(x,val,"o",color=color,ms=4)
        eff=pooled[kind]
        print(kind, "pooled efficiency", [round(x["eff"],3) for x in eff])
    for ax,label in zip(axes.flat,("Signed timing residual [ns]","Timing residual SD [ns]",
                                  "Along-strip X residual SD [mm]","Across-strip Y residual SD [mm]")):
        ax.set(xticks=range(1,17),xticklabels=[f"P{i}s{j}" for i in PLANES for j in STRIPS],ylabel=label)
        ax.tick_params(axis="x", labelrotation=55)
    fig.suptitle("Leave-one-plane-out closure by strip · experimental blue, simulation red")
    pdf.savefig(fig);plt.close(fig)


def plot_matched_planes(pdf, pooled, shared_files):
    fig, axes = plt.subplots(1,2,layout="constrained",figsize=(11.7,4.2))
    for kind, color, index in (("Experimental","#326a99",0),("Simulation","#ad503b",1)):
        rows = pooled[kind]
        x = np.arange(1,5)+(-.12 if index == 0 else .12)
        y = np.array([r["eff"] for r in rows])
        interval = np.array([r["ci95"] for r in rows]).T
        axes[0].errorbar(x,y,yerr=np.maximum(0,np.array([y-interval[0],interval[1]-y])),
                         fmt="o",capsize=3,color=color,label=kind)
        files = shared_files.loc[shared_files.kind.eq(kind)]
        topology = pd.DataFrame(files.fitted_topologies.tolist()).fillna(0)
        topology_size = np.array([sum(str(i) in str(x) for i in PLANES)
                                  if str(x).isdigit() else 0 for x in topology.columns])
        fractions = [topology.loc[:,topology_size == n].sum().sum()/files.rows.sum()
                     for n in range(5)]
        axes[1].bar(np.arange(5)+(-.18 if index == 0 else .18),fractions,
                    width=.36,color=color,label=kind)
    axes[0].set(xticks=range(1,5),xlabel="Detector plane",ylabel="Fiducial robust efficiency")
    axes[1].set(xticks=range(5),xlabel="Number of planes in stored fit topology",ylabel="Fraction of stored rows")
    for ax in axes:
        ax.legend()
    fig.suptitle("Plane efficiency and accepted topology at matched geometry")
    pdf.savefig(fig)
    plt.close(fig)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--details", type=Path, required=True)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    params = pd.read_csv(REPO / SIM / "step_final_simulation_params.csv")
    summaries, events, strips, excluded = [], [], [], []
    for kind, station in (("Experimental", "01"), ("Simulation", "00")):
        stage = REPO / STATIONS / f"MINGO{station}/STAGE_1/EVENT_DATA/STEP_1"
        executions, efficiencies = metadata(stage, 4), efficiency_table(stage)
        for detail in inventory["products"][kind]:
            if detail["version"] != "Corrected":
                continue
            try:
                frame, brief, strip = read_file(detail, executions, efficiencies, params, kind)
            except (OSError, KeyError, ValueError) as exc:
                excluded.append(dict(file=detail["file"], reason=str(exc)))
                continue
            summaries.append(brief)
            if tuple(brief["geometry"]) == GEOMETRY:
                events.append(frame)
                strips.append(strip)
    files = pd.DataFrame(summaries)
    files["geometry_key"] = files.geometry.map(lambda z: "/".join(f"{x:g}" for x in z))
    files["plane_sigma"] = np.sqrt(files.plane_var)
    files["four_fraction"] = files.fit_four/files.rows
    files["slow_bias"] = files.slow_offset
    files["slow_rms"] = np.sqrt(files.slow_offset_sq)
    shared_files = files.loc[files.geometry_key.eq("90/100/230")]
    matched, strip_rows = pd.concat(events, ignore_index=True), pd.concat(strips, ignore_index=True)
    matched["zenith_bin"] = pd.cut(matched.zenith, [0,5,15,25,40,60,90], include_lowest=True)
    bounds = [0,250,325,400,475,600,1000,3000]
    matched["charge_bin"] = pd.cut(matched.charge, bounds, include_lowest=True)
    fields = ["plane_var", "slow_offset", "slow_offset_sq", "gradient_offset", "x_var", "y_var"]
    standardized, shared = standardize(matched, fields)
    pooled = {}
    for kind, frame in shared_files.groupby("kind"):
        rows = []
        for i in PLANES:
            n, k = frame[f"p{i}_den"].sum(), frame[f"p{i}_num"].sum()
            estimate = k/n
            # Resample acquisition rows to account for varying conditions.
            sample = frame[[f"p{i}_num", f"p{i}_den"]].dropna().to_numpy()
            draw = sample[RNG.integers(len(sample), size=(600,len(sample)))].sum(axis=1)
            rows.append(dict(plane=i, numerator=int(k), denominator=int(n), eff=float(estimate),
                             ci95=np.quantile(draw[:,0]/draw[:,1],[.025,.975]).tolist()))
        pooled[kind]=rows
    associations = {}
    for kind in ("Experimental","Simulation"):
        x_columns = ("observed_eff",) if kind=="Experimental" else ("observed_eff","intrinsic_eff")
        for x in x_columns:
            for y in ("plane_sigma","four_fraction","slow_bias","slow_rms","charge","observed_eff"):
                if x != y and (y != "observed_eff" or x == "intrinsic_eff"):
                    associations[f"{kind}/{x}/{y}"] = association(
                        files, kind, x, y, geometry_adjusted=kind=="Simulation")
    adjusted = {
        f"{kind}/{eff}/{outcome}": adjusted_association(files, kind, eff, outcome)
        for kind in ("Experimental","Simulation")
        for eff in (("observed_eff",) if kind=="Experimental" else ("observed_eff","intrinsic_eff"))
        for outcome in ("plane_sigma","slow_rms","four_fraction")
    }
    strip_summary = []
    for (kind,plane,strip), rows in strip_rows.groupby(["kind","plane","strip"]):
        strip_summary.append(dict(kind=kind,plane=int(plane),strip=int(strip),n=len(rows),
                                 metrics={k:dict(mean=float(rows[k].mean()),sd=float(rows[k].std()))
                                          for k in ("timing","x","y")}))
    overview = [
        "Corrected MINGO01 data and MINGO00 simulation share 90/100/230 mm plane gaps. "
        "Timing comparisons require a four-plane acquisition trigger and four-plane converged fits. "
        "The comparison is conditional on accepted events and the acquisition mix.",
        *[f"{kind}: {len(f)} retained acquisitions, {int(f.timing_rows.sum()):,} common four-plane events "
          f"at the shared geometry. Median mean plane charge {f.charge.median():.1f} fC. "
          f"Four-plane fits comprise {f.fit_four.sum()/f.rows.sum():.1%} of stored events."
          for kind,f in shared_files.groupby("kind")],
        f"Timing, spatial and slowness metrics use {len(shared)} common cells with at least 30 "
        "events per domain, equalized by reconstructed zenith, azimuth relative to the strip axes, "
        "and calibrated charge. Intervals resample whole acquisitions within each domain.",
        "Plane timing scatter is the RMS after a time-versus-z fit with two residual degrees of freedom. "
        "Spatial scatter uses leave-one-plane-out X/Y residuals. X lies along the strip; Y is across it. "
        "Slowness is relative to 1/c in both cohorts for a like-for-like comparison.",
    ]
    names = dict(plane_var="Plane timing scatter [ns]", slow_offset="Mean slowness offset / (1/c)",
                 slow_offset_sq="Slowness RMS fractional error", gradient_offset="Mean projected gradient offset",
                 x_var="Along-strip position closure [mm]", y_var="Across-strip position closure [mm]")
    for field in fields:
        values=[]
        for kind in ("Experimental","Simulation"):
            out=standardized[kind][field]
            interval=out["ci95"]
            suffix=f" (95% interval {interval[0]:.3f} to {interval[1]:.3f})" if interval else ""
            values.append(f"{kind} {out['value']:.3f}{suffix}")
        overview.append(f"{names[field]} · " + " · ".join(values))
    efficiency = [
        "The same fiducial three-to-four-plane robust efficiency estimator from Task 4 is used in "
        "data and simulation. The table pools its numerators and denominators across acquisitions "
        "at the shared geometry. Intervals resample acquisitions. File-level mean efficiencies "
        "require at least 10 denominator events on each of the four planes.",
        *[kind + " · " + " · ".join(f"P{x['plane']} {x['eff']:.1%} "
           f"[{x['ci95'][0]:.1%}, {x['ci95'][1]:.1%}] (n={x['denominator']})" for x in rows)
          for kind,rows in pooled.items()],
        f"The efficiency scan uses all {len(files.loc[files.kind.eq('Simulation')])} retained simulation "
        "files across plane spacings. The intrinsic efficiency is the mean of the four configured "
        "normal-incidence RPC inputs. The measured robust efficiency includes the electronics, "
        "trigger, reconstruction and fiducial selection.",
        "Associations below are file-level Spearman correlations. Simulation variables are centered "
        "within each geometry before ranking. Associations are descriptive because flux, "
        "charge, detector conditions and the simulation parameter mesh can vary together.",
    ]
    for key, out in associations.items():
        kind,x,y=key.split("/")
        if "rho" in out:
            efficiency.append(f"{kind} {x} vs {y} · ρ={out['rho']:+.2f}, "
                              f"95% interval [{out['ci95'][0]:+.2f}, {out['ci95'][1]:+.2f}], "
                              f"{out['n']} files.")
        else:
            efficiency.append(f"{kind} {x} vs {y} · insufficient independent efficiency coverage (n={out['n']}).")
    adjusted_text = [
        "Each slope is the change associated with a 10 percentage-point increase in efficiency. "
        "Models include file mean charge and zenith. Simulation also includes plane spacing, "
        "flux and angular exponent where these vary. The bootstrap resamples whole acquisitions "
        "within each geometry. Charge can be part of the same detector response, so these are "
        "conditional associations and cannot establish causation.",
        "The four-plane-fit fraction measures the topology mix of stored rows. It is not a "
        "standalone detector efficiency. The fiducial three-to-four estimator is shown on page 2.",
    ]
    for key, result in adjusted.items():
        if "per_10_point_change" in result:
            adjusted_text.append(f"{key.replace('/', ' · ')}: {result['per_10_point_change']:+.3f}, "
                                 f"95% interval [{result['ci95'][0]:+.3f}, {result['ci95'][1]:+.3f}], "
                                 f"{result['n']} acquisitions.")
        else:
            adjusted_text.append(f"{key.replace('/', ' · ')}: insufficient independent coverage "
                                 f"after adjustment ({result['n']} acquisitions).")
    args.details.parent.mkdir(parents=True,exist_ok=True)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent,prefix=".detector-") as work:
        path=Path(work)/"report.pdf"
        with PdfPages(path) as pdf:
            text_page(pdf,"Detector systematics in data and simulation",overview)
            text_page(pdf,"Measured and intrinsic efficiency",efficiency)
            text_page(pdf,"Efficiency dependence after adjustment",adjusted_text)
            plot_matched_planes(pdf,pooled,shared_files)
            write_plots(pdf,matched,files,strip_rows,pooled)
        args.details.write_text(json.dumps(dict(files=json.loads(files.to_json(orient="records")),
            excluded=excluded,matched=standardized,cells=shared,efficiency=pooled,
            associations=associations,adjusted_associations=adjusted,strips=strip_summary),indent=2,allow_nan=False)+"\n")
        path.chmod(0o644)
        os.replace(path,args.output)
    print("\n".join(overview+efficiency+adjusted_text))


if __name__ == "__main__":
    main()
