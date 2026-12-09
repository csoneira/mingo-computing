#!/usr/bin/env python3
"""Experimental essential coincidence Task 4: detector and track reconstruction."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import shutil
import tempfile
from uuid import uuid4

import numpy as np
import pandas as pd

SCRIPTS=next(p for p in Path(__file__).resolve().parents if p.name=="MINGO_ANALYSIS_SCRIPTS")
CHECKOUT=SCRIPTS.parents[2]
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    CONTRACT,reconstruction_input_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import ACTIVITY_SCHEMA,validate_activity_patterns
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task4_boundary import EVENT_SCHEMA,load_data
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task4_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_event import (
    CORE,accepted_plane_inputs,event_charge,event_and_fit_conditions,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_batches import (
    run_detached_batch,run_timtrack_batch,combine_task4_fits,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task4_fit_kernels import calculate_angles
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_artifact_identity import (
    sha256_file, checked_input_sha256,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    publish_scratch_fitted_lake,append_scratch_fitted_lake,require_scratch_lake,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import (
    atomic_write_parquet,
    capture_event_population,
    reconstruction_input_metadata,
    stamp_reconstruction_artifact,
    validate_event_population,
)

DEFAULT_CONFIG=SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_4"
RESIDUALS=tuple(f"{k}_{p}" for k in ("res_ystr","res_tsum","res_tdif","ext_res_ystr","ext_res_tsum","ext_res_tdif") for p in range(1,5))
FIT_COLUMNS=(
    *CORE,*(f"{k}_err" for k in CORE),"xp","yp",
    *(f"{method}_{k}" for method in ("det","tim") for k in CORE),
    "det_chi2_pos","det_chi2_tsum","tim_th_chi",
    *RESIDUALS,*(f"{k}_err" for k in RESIDUALS),
    "timtrack_iterations","timtrack_conv_distance","timtrack_converged",
)


def reconstruct_events(data,config,geometry):
    # INCOMING PROJECTION: accepted planes -> one-bit event PRE.
    plane_pos=data.pos_plane_activity.to_numpy()
    pre=reconstruction_input_activity(plane_pos,4)
    values,active=accepted_plane_inputs(data,plane_pos,pre)
    q,t,x,y=(values[:,:,i] for i in (0,2,4,5))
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
        number_of_det_executions=config["det_executions"])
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
        tt_loo_iter_max=config["loo_iter_max"],tt_loo_cocut=config["loo_cocut"],tt_loo_mode=config["loo_mode"])
    fit["tim_theta"],fit["tim_phi"]=calculate_angles(
        np.asarray(fit.get("tim_xp",np.full(len(data),np.nan))),
        np.asarray(fit.get("tim_yp",np.full(len(data),np.nan))))
    fit["timtrack_iterations"]=iterations
    fit["timtrack_conv_distance"]=fit.get("tim_timtrack_conv_distance",np.nan)
    fit["timtrack_converged"]=fit.get("tim_timtrack_converged",np.nan)
    fit=combine_task4_fits(fit,det_attempted,iterations)

    # LOCAL EVENT CONDITIONS: charge acceptance and fit acceptance are distinct.
    states=event_and_fit_conditions(pre,charge,fit,eligible,det_attempted,iterations,config["bounds"])
    columns={"pre_event_activity":pre,**states,"event_charge":charge}
    for key in FIT_COLUMNS:
        columns[key]=fit[key].to_numpy() if key in fit else np.full(len(data),np.nan)
    if set(columns)&set(data.columns):
        raise ValueError("Unexpected Task 4 columns in input")
    inherited=dict(data.attrs)
    out=pd.concat([data,pd.DataFrame(columns,index=data.index)],axis=1)
    out.attrs.update(inherited)
    return out


def save_data(data,output,source,config,geometry, *, input_sha256):
    inherited=reconstruction_input_metadata(data)
    inherited.update(task4_geometry=geometry,essential_task4_magnitude_schema=EVENT_SCHEMA,
        essential_task4_config=config,slowness_units="ns/mm",
        fit_disagreement_convention="signed_half_difference_not_uncertainty")
    generation=uuid4().hex
    data=stamp_reconstruction_artifact(data,inherited,task=4,source_path=__file__,
        config={**config,"geometry":geometry},generation_id=generation)
    target=output/f"fitted_{source.stem.removeprefix('listed_')}.parquet"
    atomic_write_parquet(data,target,engine="pyarrow",compression="zstd",index=False)
    (output/"complete.json").write_text(json.dumps({
        "contract":CONTRACT,"activity_schema":ACTIVITY_SCHEMA,"task":4,
        "generation_id":generation,"upstream_generation_id":inherited["reconstruction_provenance"]["3"]["generation_id"],
        "input":str(source),"input_sha256":checked_input_sha256(source,input_sha256),"output":target.name,"rows":{"coincidence":len(data)},
        "config":config,"geometry":geometry,"magnitude_schema":EVENT_SCHEMA,
    },indent=2,allow_nan=False)+"\n",encoding="utf-8")


def save_to_scratch_lake(data,root,source,config,geometry,*,input_sha256,append=False):
    """Task 4 owns its ungated publication; retain staging if publication fails."""
    root=Path(root).resolve()
    if append:
        require_scratch_lake(root,config["station"])
    elif root.exists():
        raise FileExistsError(root)
    if not root.parent.is_dir():
        raise FileNotFoundError(root.parent)
    staging=Path(tempfile.mkdtemp(prefix=".task4-staging-",dir=root.parent))
    try:
        save_data(data,staging,source,config,geometry,input_sha256=input_sha256)
        fitted=staging/f"fitted_{source.stem.removeprefix('listed_')}.parquet"
        publisher=append_scratch_fitted_lake if append else publish_scratch_fitted_lake
        target=publisher(fitted,root)
    except Exception:
        print(f"Task 4 publication failed; staging preserved at {staging}",file=sys.stderr)
        raise
    shutil.rmtree(staging)
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,required=True)
    destinations=parser.add_mutually_exclusive_group(required=True)
    destinations.add_argument("--output-dir",type=Path,
        help="Existing per-acquisition experimental output interface")
    destinations.add_argument("--scratch-lake-root",type=Path,
        help="Publish directly into a NEW isolated root/FITTED_LAKE; parent must exist")
    destinations.add_argument("--append-scratch-lake-root",type=Path,
        help="Append one new acquisition to an initialized experimental station lake")
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    args=parser.parse_args()
    source=args.input_file.resolve(strict=True)
    input_sha256 = sha256_file(source)
    output=(args.output_dir or args.scratch_lake_root or args.append_scratch_lake_root).resolve()
    if get_repo_root().resolve()!=CHECKOUT.resolve():
        parser.error("Path configuration must identify this isolated checkout")
    if output==CHECKOUT.resolve() or CHECKOUT.resolve() in output.parents or output in CHECKOUT.resolve().parents:
        parser.error("Experimental output must be separate from repository")
    if args.append_scratch_lake_root is not None:
        require_scratch_lake(output,args.station)
    elif output.exists():
        parser.error("Experimental output must be new")
    if args.scratch_lake_root is not None and not output.parent.is_dir():
        parser.error("Scratch lake root parent must already exist")
    data,geometry=load_data(source,args.station)
    config=load_config(args.config_dir,args.station,geometry)
    population=capture_event_population(data,source=str(source))
    result=reconstruct_events(data,config,geometry)
    validate_activity_patterns(result,4)
    validate_event_population(result,population,source=str(source))
    if args.scratch_lake_root is not None or args.append_scratch_lake_root is not None:
        target=save_to_scratch_lake(result,output,source,config,geometry,
            input_sha256=input_sha256, append=args.append_scratch_lake_root is not None)
        print(f"Essential Task 4: {len(result)} events published to {target}")
    else:
        output.mkdir(parents=True,exist_ok=False)
        save_data(result,output,source,config,geometry, input_sha256=input_sha256)
        print(f"Essential Task 4: {len(result)} events saved to {output}")


if __name__=="__main__":
    main()
