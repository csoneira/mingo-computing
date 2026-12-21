#!/usr/bin/env python3
"""Experimental essential coincidence Task 4: detector and track reconstruction."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

SCRIPTS=next(p for p in Path(__file__).resolve().parents if p.name=="MINGO_ANALYSIS_SCRIPTS")
CHECKOUT=SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import validate_activity_patterns
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import PHYSICS_CONFIG,load_physics,geometry_from_rows
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import external_output,product_population,product_prefix,read_coincidence,write_product,write_science
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_progress import task_progress
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task4_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_event import (
    CORE,accepted_plane_inputs,event_charge,event_and_fit_conditions,final_track_quality,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_batches import (
    run_detached_batch,run_timtrack_batch,combine_task4_fits,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_kernels import calculate_angles
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import capture_event_population,validate_event_population

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import (
    GENERATED,column_roles,RESIDUALS as TIMTRACK_RESIDUALS,DIAGNOSTICS,
)

# Explicit ownership and retention roles for this task's published schema.
GENERATED_COLUMNS=GENERATED[4]
COLUMN_ROLES=column_roles(4)

DEFAULT_CONFIG=SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_4"
RESIDUALS=tuple(f"{k}_{p}" for k in ("res_ystr","res_tsum","res_tdif","ext_res_ystr","ext_res_tsum","ext_res_tdif") for p in range(1,5))
FIT_COLUMNS=(
    *CORE,*(f"{k}_err" for k in CORE),"xp","yp",
    *(f"{method}_{k}" for method in ("det","tim") for k in CORE),
    "det_chi2_pos","det_chi2_tsum","tim_th_chi",
    *RESIDUALS,*(f"{k}_err" for k in RESIDUALS),
    "timtrack_iterations","timtrack_conv_distance","timtrack_converged",
)


def reconstruct_events(data,config,geometry,*,compact=True):
    # INCOMING PROJECTION: accepted planes -> one-bit event PRE.
    plane_pos=data.pos_plane_activity.to_numpy()
    pre=reconstruction_input_activity(plane_pos,4)
    values,active=accepted_plane_inputs(data,plane_pos,pre,track_only=compact)
    q,t,x,y=(values[:,:,i] for i in ((0,1,2,3) if compact else (0,2,4,5)))
    z=np.asarray(geometry["z_mm"],dtype=float)
    charge=event_charge(values,active,pre)
    eligible=active.sum(axis=1)>=2

    # DETACHED: reuse the existing SVD spatial and path-length timing fits.
    # Work on a private result table, not a mutable copy of inherited values.
    fit=pd.DataFrame(index=data.index)
    fit,det_attempted=run_detached_batch(fit,active,x,y,t,z_positions=z,
        tdiff_to_x=geometry["tdiff_to_x"],anc_sx=config["anc_sx"],anc_sy=config["anc_sy"],
        anc_sz=config["anc_sz"],anc_sts=config["anc_sts"],lenx=config["lenx"],ss=config["ss"],
        run_detached_fit=config["fit_method"] in ("detached","both"),
        number_of_det_executions=config["det_executions"],compact=compact)
    fit["det_t0"]=fit.get("det_s_ordinate",np.nan)
    for k in CORE:
        if f"det_{k}" not in fit:
            fit[f"det_{k}"]=np.nan

    # TIMTRACK: use detached warm start only for this event's actual attempt.
    seed=tuple(fit[f"det_{k}"].to_numpy(dtype=float) for k in ("x","y","theta","phi","t0","s"))
    fit,iterations,_=run_timtrack_batch(fit,active,q,x,y,t,z_positions=z,
        anc_sx=config["anc_sx"],anc_sy=config["anc_sy"],anc_sts=config["anc_sts"],
        fixed_speed=config["fixed_speed"],sc=config["sc"],ss=config["ss"],lenx=config["lenx"],
        d0=config["d0"],cocut=config["cocut"],iter_max=config["iter_max"],
        run_timtrack_fit=config["fit_method"] in ("timtrack","both"),
        number_of_tt_executions=config["tim_executions"],crontab_execution=True,
        detached_attempted=det_attempted,seed_columns=seed,seed_slope_abs_max=config["seed_slope_abs_max"],
        res_ana_removing_planes=config["loo"],tt_loo_every_n=config["loo_every_n"],
        tt_loo_iter_max=config["loo_iter_max"],tt_loo_cocut=config["loo_cocut"],tt_loo_mode=config["loo_mode"],
        compact=compact)
    fit["tim_theta"],fit["tim_phi"]=calculate_angles(
        np.asarray(fit.get("tim_xp",np.full(len(data),np.nan))),
        np.asarray(fit.get("tim_yp",np.full(len(data),np.nan))))
    fit["timtrack_iterations"]=iterations
    fit["timtrack_conv_distance"]=fit.get("tim_timtrack_conv_distance",np.nan)
    fit["timtrack_converged"]=fit.get("tim_timtrack_converged",np.nan)
    fit=combine_task4_fits(fit,det_attempted,iterations,combine_residuals=not compact)

    # LOCAL EVENT CONDITIONS: charge acceptance and fit acceptance are distinct.
    states=event_and_fit_conditions(pre,charge,fit,eligible,det_attempted,iterations,config["bounds"])
    columns={"pre_event_activity":pre,**states}
    if compact:
        # Six resulting parameters, no angle/total-charge/method-error aliases.
        # TimTrack residuals are those of TimTrack, not averages of two fits.
        for key,source in (("x0","x"),("y0","y"),("t0","t0"),("s","s"),("xp","xp"),("yp","yp")):
            columns[key]=fit[source].to_numpy()
        det_valid=det_attempted & np.isfinite(fit[[f"det_{k}" for k in CORE]].to_numpy(dtype=float)).all(axis=1)
        parameters=np.column_stack([columns[k] for k in ("x0","y0","t0","s","xp","yp")])
        columns["track_chi2"],columns["track_ndf"]=final_track_quality(
            x,y,t,z,active,parameters,states["track_fit_successful"],det_valid,
            fixed_speed=config["fixed_speed"],sigma_x=config["anc_sx"],
            sigma_y=config["anc_sy"],sigma_t=config["anc_sts"],
            time_offset=0.5*config["lenx"]*config["ss"])
        for key in (*TIMTRACK_RESIDUALS,*DIAGNOSTICS):
            columns[key]=fit[key].to_numpy() if key in fit else np.full(len(data),np.nan)
    else:
        # Historical test fixture interface only; never used by essential CLI.
        columns["event_charge"]=charge
        for key in FIT_COLUMNS:
            columns[key]=fit[key].to_numpy() if key in fit else np.full(len(data),np.nan)
    if set(columns)&set(data.columns):
        raise ValueError("Unexpected Task 4 columns in input")
    return pd.concat([data,pd.DataFrame(columns,index=data.index)],axis=1)


def save_data(data,output,source,*,keep_previous=False,keep_ancillary=False):
    population=product_population(source,3)
    name=source.stem.removeprefix(product_prefix(3,population)+"_")
    science_prefix="selftrigger_fitted_science" if population==2 else "fitted_science"
    write_science(data,output/f"{science_prefix}_{name}.parquet",keep_ancillary=keep_ancillary)
    write_product(data,output/f"{product_prefix(4,population)}_{name}.parquet",4,keep_previous=keep_previous)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    parser.add_argument("--physics-config",type=Path,default=PHYSICS_CONFIG)
    parser.add_argument("--keep-previous",action="store_true")
    parser.add_argument("--keep-ancillary",action="store_true")
    parser.add_argument("--progress-file",type=Path,help="Guide-owned execution metadata CSV")
    args=parser.parse_args()
    progress=task_progress(args.progress_file,args.station,[args.input_file],4)
    source=args.input_file.resolve(strict=True)
    output=external_output(args.output_dir,CHECKOUT)
    data=read_coincidence(source,args.station,3)
    geometry=geometry_from_rows(data,load_physics(args.physics_config))
    config=load_config(args.config_dir,args.station,geometry)
    population=capture_event_population(data,source=str(source))
    progress(0.25)
    result=reconstruct_events(data,config,geometry,compact=True)
    progress(0.75)
    validate_activity_patterns(result,4,include_occupancy=False,start_task=4)
    validate_event_population(result,population,source=str(source))
    output.mkdir(parents=True,exist_ok=False)
    save_data(result,output,source,keep_previous=args.keep_previous,keep_ancillary=args.keep_ancillary)
    progress(0.95)
    print(f"Essential Task 4: {len(result)} events saved to {output}")


if __name__=="__main__":
    main()
