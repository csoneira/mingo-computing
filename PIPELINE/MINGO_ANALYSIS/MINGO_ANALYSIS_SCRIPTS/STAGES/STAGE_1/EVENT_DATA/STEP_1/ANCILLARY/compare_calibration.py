"""Compare already completed independent and pooled calibration products.

Parameter stability is descriptive, not evidence of improved calibration.
No calibration fits, reconstruction, or input writes occur here.
"""
import argparse
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

from .completed import CompletedAcquisition,IDENTITY,align,bit_support,masks,fresh_output,acquisition_identity

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS

STRIPS=tuple(f"P{p}s{s}" for p in range(1,5) for s in range(1,5))
DIRECT_PEDESTAL="three-strip minimum-charge crosstalk sigmoid"
SCALARS=("qf_pedestal","qb_pedestal","tdif_offset_ns","tsum_offset_ns")


def compatible(reference,other):
    # The saved configuration identifies the run regime, not every effective
    # estimator setting. Caller must attest matched effective settings.
    for key in ("station","configuration","geometry","outside_domain_mode"):
        if reference[key]!=other[key]:
            raise ValueError(f"Incompatible calibration {key}")
    for key in ("charge_difference_convention","arithmetic","fit_support_policy","missing_polynomial_policy"):
        if reference["calibration"][key]!=other["calibration"][key]:
            raise ValueError(f"Incompatible calibration convention: {key}")
    if other["mode"]!="make":
        raise ValueError("File-mode reuse is not an independent fitted calibration")


def scalar_values(record):
    c=record["calibration"]
    result={}
    if c["tsum_fit"]["gauge"]!="P1s1=0":
        raise ValueError("Incompatible Tsum gauge")
    for family in SCALARS:
        a=np.asarray(c[family],dtype=float)
        if a.shape!=(4,4) or not np.isfinite(a).all():
            raise ValueError(f"Invalid {family}")
        if family=="tsum_offset_ns" and not np.isclose(a[0,0],0.,atol=1e-12,rtol=0):
            raise ValueError("Invalid Tsum reference strip")
        for i,label in enumerate(STRIPS):
            p,s=divmod(i,4)
            key=f"P{p+1}_s{s+1}"
            fit={}
            if family in ("qf_pedestal","qb_pedestal"):
                key+="_F" if family=="qf_pedestal" else "_B"
                fit=c["pedestal_fit"][key]
                direct=fit["source"]==DIRECT_PEDESTAL
            elif family=="tdif_offset_ns":
                fit=c["tdif_fit"][key]
                # Median fallback here is estimated from this very sample, not a historical prior.
                direct=fit["status"]!="empty" and fit["fit_n"]>0
            else:
                direct=True
            result[family,key]={"value":float(a[p,s]),"direct":direct,
                                "source":fit.get("source",fit.get("status","connected gauge solve")),
                                "fit_n":fit.get("fit_n")}
    return result


def scalar_comparison(single,pooled,history,configured=None):
    """Compare offsets per channel; missing/insufficient history stays NaN."""
    p=scalar_values(pooled)
    hist=[scalar_values(r) for r in history]
    rows=[]
    for record in single:
        for key,a in scalar_values(record).items():
            b=p[key]
            h=np.array([r[key]["value"] for r in hist if r[key]["direct"]],dtype=float)
            median=float(np.median(h)) if len(h) else np.nan
            mad=float(np.median(np.abs(h-median))) if len(h) else np.nan
            # At least three independent historical records for this descriptive
            # distance; zero MAD is not divided by, and fallback is flagged.
            valid=len(h)>=3 and a["direct"] and b["direct"] and key!=("tsum_offset_ns","P1_s1")
            before=abs(a["value"]-median) if valid else np.nan
            after=abs(b["value"]-median) if valid else np.nan
            cfg=float((configured or {}).get(key[1],np.nan)) if key[0] in SCALARS[:2] else np.nan
            # Configured historical fallback values can be useful benchmarks
            # without a new history sample, but exclude circular fallback fits.
            cfg_valid=np.isfinite(cfg) and a["direct"] and b["direct"]
            cfg_change=(abs(b["value"]-cfg)-abs(a["value"]-cfg)) if cfg_valid else np.nan
            rows.append({"acquisition":record["acquisitions"][0],"family":key[0],"channel":key[1],
                         "single":a["value"],"pooled":b["value"],"pooled_minus_single":b["value"]-a["value"],
                         "single_source":a["source"],"pooled_source":b["source"],
                         "single_direct":a["direct"],"pooled_direct":b["direct"],
                         "single_fit_n":a["fit_n"],"pooled_fit_n":b["fit_n"],
                         "history_n":len(h),"history_median":median,"history_mad":mad,
                         "single_abs_distance":before,"pooled_abs_distance":after,
                         "distance_change":after-before,"configured_pedestal_median":cfg,
                         "single_abs_configured_distance":abs(a["value"]-cfg),
                         "pooled_abs_configured_distance":abs(b["value"]-cfg),
                         "configured_distance_change_direct_only":cfg_change})
    return pd.DataFrame(rows)


def polynomial_comparison(single,pooled,history=()):
    """Raw coefficients are basis-dependent; never pool different powers/units."""
    rows=[]
    for record in single:
        a,b=record["calibration"],pooled["calibration"]
        for family,fit_key in (("qfb_coefficients","qfb_fit"),("qtdif_coefficients","qtdif_fit")):
            for label in STRIPS:
                x=np.asarray(a[family].get(label,[]),dtype=float)
                y=np.asarray(b[family].get(label,[]),dtype=float)
                fa,fb=a[fit_key][label.replace("s","_s")],b[fit_key][label.replace("s","_s")]
                if not np.isfinite(x).all() or not np.isfinite(y).all():
                    raise ValueError("Nonfinite charge polynomial")
                h=[np.asarray(r["calibration"][family][label],dtype=float) for r in history
                   if label in r["calibration"][family] and len(r["calibration"][family][label])==len(x)]
                for power in range(max(len(x),len(y),1)):
                    va=x[power] if power<len(x) else np.nan
                    vb=y[power] if power<len(y) else np.nan
                    hv=np.array([v[power] for v in h],dtype=float) if power<len(x) else np.array([])
                    if not np.isfinite(hv).all():
                        raise ValueError("Nonfinite historical charge polynomial")
                    median=float(np.median(hv)) if len(hv) else np.nan
                    change=abs(vb-median)-abs(va-median) if len(hv)>=3 and len(x)==len(y) else np.nan
                    rows.append({"acquisition":record["acquisitions"][0],"family":family,"strip":label,
                                 "power":power,"single":va,"pooled":vb,
                                 "single_status":fa["status"],"pooled_status":fb["status"],
                                 "single_selected_n":fa["fit_n_selected"],"pooled_selected_n":fb["fit_n_selected"],
                                 "comparable_degree":bool(len(x)==len(y) and len(x)),
                                 "history_n":len(hv),"history_coefficient_median":median,
                                 "coefficient_distance_change":change})
    return pd.DataFrame(rows)


def _slewing_curve(model,label,grid):
    coeff=np.asarray(model["coefficients"][label],dtype=float)
    means=model["basis_means"][label]
    return sum(c*(grid**p-float(means[str(p)] if str(p) in means else means[p]))
               for p,c in enumerate(coeff,1))


def slewing_comparison(single,pooled,history=()):
    """Compare fitted response on intersecting recorded support, no extrapolation."""
    rows=[]
    for record in single:
        a,b=record["calibration"],pooled["calibration"]
        x,y=a["slewing_model"],b["slewing_model"]
        for label in STRIPS:
            row={"acquisition":record["acquisitions"][0],"strip":label,
                 "single_status":a["slewing_fit"]["status"],"pooled_status":b["slewing_fit"]["status"],
                 "single_fit_n":a["slewing_fit"].get("fit_n"),"pooled_fit_n":b["slewing_fit"].get("fit_n"),
                 "comparison":"unavailable"}
            if x and y and x["charge_coordinate"]==y["charge_coordinate"] and label in x["coefficients"] and label in y["coefficients"]:
                lo=max(x["domains"][label]["min"],y["domains"][label]["min"])
                hi=min(x["domains"][label]["max"],y["domains"][label]["max"])
                if hi>lo:
                    grid=np.linspace(lo,hi,101)
                    diff=_slewing_curve(y,label,grid)-_slewing_curve(x,label,grid)
                    if not np.isfinite(diff).all():
                        raise ValueError("Nonfinite slewing response")
                    row.update(comparison="common_domain",coordinate=x["charge_coordinate"],domain_min=lo,domain_max=hi,
                               rms_difference_ns=float(np.sqrt(np.mean(diff**2))),
                               max_abs_difference_ns=float(np.max(np.abs(diff))))
                    # Compare physical responses, not raw centered coefficients.
                    hist=[r["calibration"]["slewing_model"] for r in history]
                    hist=[m for m in hist if m and m["charge_coordinate"]==x["charge_coordinate"] and label in m["coefficients"]]
                    hlo=max([lo,*[m["domains"][label]["min"] for m in hist]])
                    hhi=min([hi,*[m["domains"][label]["max"] for m in hist]])
                    row.update(history_n=len(hist),history_domain_min=hlo,history_domain_max=hhi)
                    if len(hist)>=3 and hhi>hlo:
                        hgrid=np.linspace(hlo,hhi,101)
                        median=np.median([_slewing_curve(m,label,hgrid) for m in hist],axis=0)
                        d1=_slewing_curve(x,label,hgrid)-median
                        d2=_slewing_curve(y,label,hgrid)-median
                        if not np.isfinite([d1,d2]).all():
                            raise ValueError("Nonfinite historical slewing response")
                        row.update(single_rms_to_history_ns=float(np.sqrt(np.mean(d1**2))),
                                   pooled_rms_to_history_ns=float(np.sqrt(np.mean(d2**2))))
            rows.append(row)
    return pd.DataFrame(rows)


def timing_support(single,pooled):
    rows=[]
    for record in single:
        a,b=(r["calibration"]["tsum_fit"]["pairs"] for r in (record,pooled))
        for pair in sorted(set(a)|set(b)):
            x,y=a.get(pair,{}),b.get(pair,{})
            rows.append({"acquisition":record["acquisitions"][0],"pair":pair,
                         **{f"single_{k}":x.get(k) for k in ("fit_n","offset_ns","weight_scale_ns","charge_cut")},
                         **{f"pooled_{k}":y.get(k) for k in ("fit_n","offset_ns","weight_scale_ns","charge_cut")}})
    return pd.DataFrame(rows)


def _distribution(values):
    values=np.asarray(values,dtype=float)
    if not len(values):
        return np.nan,np.nan,np.nan
    median=float(np.median(values))
    return median,float(np.median(np.abs(values-median))),float(np.sqrt(np.mean(values**2)))


def paired_observables(single,pooled):
    """Same measured input, acquisition, IDs and common support; still in-sample."""
    cols=(*IDENTITY,*MEASUREMENT_COLUMNS,*(f"activity_32bit_{k}" for k in ("pre","filter","pos")))
    clean_a=single.read("cleaned",cols)
    clean_b=align(clean_a,pooled.read("cleaned",cols))
    masks(clean_a,1)
    masks(clean_b,1)
    # A matched experiment must start with identical calibrated-input data,
    # not merely identical bit masks or acquisition filenames.
    pd.testing.assert_frame_equal(clean_a.reset_index(drop=True),clean_b,check_exact=True)
    del clean_a,clean_b
    rows=[]
    for task,product,width in ((2,"calibrated",16),(4,"fitted",1)):
        mask_names=tuple(f"activity_{width}bit_{k}" for k in ("pre","filter","pos"))
        cols=(*IDENTITY,*mask_names,*(("track_fit_accepted",) if task==4 else ()))
        a=single.read(product,cols)
        b=align(a,pooled.read(product,cols))
        pa,pb=masks(a,task),masks(b,task)
        if not np.array_equal(pa[0],pb[0]) and task==2:
            raise ValueError("Different Task2 input PRE; calibration comparison confounded")
        sa,sb=bit_support(pa[2],width),bit_support(pb[2],width)
        for bit in range(width):
            rows.append({"acquisition":single.name,"observable":f"Task{task}_POS_bit{bit}",
                         "single_n":int(sa[:,bit].sum()),"pooled_n":int(sb[:,bit].sum()),
                         "common_n":int((sa[:,bit]&sb[:,bit]).sum())})
        if task==4:
            aa,bb=a.track_fit_accepted.to_numpy(),b.track_fit_accepted.to_numpy()
            if aa.dtype!=bool or bb.dtype!=bool:
                raise ValueError("Invalid track acceptance")
            rows.append({"acquisition":single.name,"observable":"track_fit_accepted","single_n":int(aa.sum()),
                         "pooled_n":int(bb.sum()),"common_n":int((aa&bb).sum())})
            residuals=tuple(f"tim_{kind}_{axis}_{p}" for kind in ("res","ext_res") for axis in ("x","y","t") for p in range(1,5))
            x=align(a,single.read("fitted_science",residuals))
            y=align(a,pooled.read("fitted_science",residuals))
            for key in residuals:
                v,w=x[key].to_numpy(dtype=float),y[key].to_numpy(dtype=float)
                if np.isinf(v).any() or np.isinf(w).any():
                    raise ValueError(f"Infinite residual: {key}")
                m=aa&bb&np.isfinite(v)&np.isfinite(w)
                sm,sd,sr=_distribution(v[m])
                pm,pd_,pr=_distribution(w[m])
                rows.append({"acquisition":single.name,"observable":key,
                             "single_n":int((aa&np.isfinite(v)).sum()),"pooled_n":int((bb&np.isfinite(w)).sum()),
                             "common_n":int(m.sum()),"single_median":sm,"pooled_median":pm,
                             "single_mad":sd,"pooled_mad":pd_,"single_rms":sr,"pooled_rms":pr})
    return pd.DataFrame(rows)


def distance_summary(values):
    """Count only eligible finite descriptive comparisons."""
    d=values.dropna()
    return {"comparable":int(len(d)),"closer":int((d<0).sum()),
            "farther":int((d>0).sum()),"unchanged":int((d==0).sum()),
            "median_distance_change":float(d.median()) if len(d) else None}


def plot_offsets(table,output):
    for family in SCALARS:
        subset=table[table.family==family]
        fig,axes=plt.subplots(len(subset.acquisition.unique()),1,figsize=(13,3.8*len(subset.acquisition.unique())),squeeze=False)
        for ax,(name,g) in zip(axes.flat,subset.groupby("acquisition",sort=False)):
            x=np.arange(len(g))
            ax.plot(x,g.single,"o-",label="Independent")
            ax.plot(x,g.pooled,"s-",label="Pooled")
            if g.history_median.notna().any():
                ax.plot(x,g.history_median,"k.",label="Independent historical median")
            if g.configured_pedestal_median.notna().any():
                ax.plot(x,g.configured_pedestal_median,"x",label="Configured pedestal fallback")
            for column,flag,label,color in (("single","single_direct","Independent fallback","C0"),
                                             ("pooled","pooled_direct","Pooled fallback","C1")):
                missing=~g[flag].to_numpy(dtype=bool)
                if missing.any():
                    ax.scatter(x[missing],g.loc[missing,column],marker="o",facecolors="none",
                               edgecolors=color,s=100,label=label)
            ax.set_xticks(x,g.channel,rotation=60,fontsize=8)
            ax.set(title=name,ylabel=family)
            ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(output/f"{family}.png",dpi=130)
        plt.close(fig)


def run(single_views,pooled_views,history_views,output,configured=None):
    single=[v.calibration() for v in single_views]
    group=[v.calibration() for v in pooled_views]
    pooled=group[0]
    if len(group)<2 or any(r!=pooled for r in group[1:]):
        raise ValueError("Expected one shared pooled calibration record")
    names=[v.name for v in single_views]
    if len(names)!=len(set(names)) or set(names)!=set(pooled["acquisitions"]) or set(names)!={v.name for v in pooled_views}:
        raise ValueError("Independent and pooled members differ")
    compatible(pooled,pooled)
    for r,name in zip(single,names):
        compatible(pooled,r)
        if r["acquisitions"]!=[name]:
            raise ValueError("Independent record does not represent exactly one acquisition")
    history=[]
    seen={acquisition_identity(name) for name in names}
    if len(seen)!=len(names):
        raise ValueError("Ambiguous acquisition timestamps")
    first=min(stamp for _,stamp in seen)
    for view in history_views:
        r=view.calibration()
        compatible(pooled,r)
        identity=acquisition_identity(view.name)
        if r["acquisitions"]!=[view.name] or identity in seen or identity[1]>=first:
            raise ValueError("Historical records must be distinct earlier independent fits")
        seen.add(identity)
        history.append(r)
    table=scalar_comparison(single,pooled,history,configured)
    table.to_csv(output/"scalar_parameters.csv",index=False)
    polynomial_comparison(single,pooled,history).to_csv(output/"charge_polynomial_coefficients.csv",index=False)
    slewing_comparison(single,pooled,history).to_csv(output/"slewing_common_domain.csv",index=False)
    timing_support(single,pooled).to_csv(output/"tsum_pair_support.csv",index=False)
    matches={v.name:v for v in pooled_views}
    observables=pd.concat([paired_observables(v,matches[v.name]) for v in single_views],ignore_index=True)
    observables.to_csv(output/"paired_observables.csv",index=False)
    plot_offsets(table,output)
    summary=[]
    for (name,family),g in table.groupby(["acquisition","family"]):
        summary.append({"acquisition":name,"family":family,**distance_summary(g.distance_change),
                        "configured_reference_direct_only":distance_summary(g.configured_distance_change_direct_only),
                        "single_fallback_channels":int((~g.single_direct).sum()),
                        "pooled_fallback_channels":int((~g.pooled_direct).sum()),
                        "median_absolute_parameter_change":float(g.pooled_minus_single.abs().median())})
    for view in (*single_views,*pooled_views,*history_views):
        view.verify_unchanged()
    (output/"summary.json").write_text(json.dumps({"history_acquisitions":[v.name for v in history_views],
        "comparison_is_in_sample":True,"settings_compatibility_requires_operator_verification":True,
        "interpretation":"Closer historical parameters are not proof of improved calibration. Fallback comparisons are circular; held-out data needed.",
        "families":summary,
        "acceptance":observables.loc[observables.observable.isin(("Task4_POS_bit0","track_fit_accepted")),
              ["acquisition","observable","single_n","pooled_n","common_n"]].to_dict(orient="records")},indent=2,allow_nan=False)+"\n",encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pooled-root",type=Path,required=True)
    parser.add_argument("--member",nargs=2,action="append",metavar=("ACQUISITION","SINGLE_ROOT"),required=True)
    parser.add_argument("--history",nargs=2,action="append",metavar=("ACQUISITION","ROOT"),default=[])
    parser.add_argument("--configured-medians-yaml",type=Path)
    parser.add_argument("--same-effective-settings",action="store_true",required=True,
                        help="Attest identical estimator and application settings except group size")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    singles=[CompletedAcquisition(root,name) for name,root in args.member]
    pooled=[CompletedAcquisition(args.pooled_root,name) for name,_ in args.member]
    history=[CompletedAcquisition(root,name) for name,root in args.history]
    inputs=[v.root for v in (*singles,*pooled,*history)]
    configured=None
    if args.configured_medians_yaml:
        inputs.append(args.configured_medians_yaml)
        cfg=yaml.safe_load(args.configured_medians_yaml.read_text(encoding="utf-8"))
        configured=cfg["calibration_flow"]["charge_pedestal"]["fallback_medians_by_station"][pooled[0].station]
    output=fresh_output(args.output,*inputs)
    output.mkdir()
    run(singles,pooled,history,output,configured)


if __name__=="__main__":
    main()
