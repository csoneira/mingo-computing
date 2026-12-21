#!/usr/bin/env python3
"""Experimental essential coincidence Task 3. Explicit input and scratch output."""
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
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    activity_patterns,validate_activity_patterns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_plane import (
    PLANE_COMPONENTS,accepted_strip_inputs,aggregate_planes,plane_positions,reference_times,plane_filter_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import PHYSICS_CONFIG,load_physics,geometry_from_rows
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import external_output,product_population,product_prefix,read_coincidence,write_product
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_progress import task_progress
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import capture_event_population,validate_event_population

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import GENERATED, column_roles

# Explicit ownership and retention roles for this task's published schema.
GENERATED_COLUMNS=GENERATED[3]
COLUMN_ROLES=column_roles(3)

DEFAULT_CONFIG=SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_3"


def save_data(data,output,source,*,keep_previous=False):
    population=product_population(source,2)
    name=source.stem.removeprefix(product_prefix(2,population)+"_")
    write_product(data,output/f"{product_prefix(3,population)}_{name}.parquet",3,keep_previous=keep_previous)


def reconstruct_planes(data,config,geometry,acquisition):
    """Receiving boundary, physical magnitudes, one local filter, one AND."""
    # INCOMING PROJECTION: Task 2 accepted strips -> Task 3 plane PRE.
    strip_pos=data["pos_strip_activity"].to_numpy()
    pre=reconstruction_input_activity(strip_pos,3)
    projections=activity_patterns(pre,3)
    strips,members=accepted_strip_inputs(data,strip_pos)

    # MAGNITUDES: only accepted constituent strips enter the estimators.
    agg=aggregate_planes(strips,members,pre,weighted=config["weighted"])
    positions=plane_positions(agg,strips,members,pre,centers_mm=geometry["y_mm"],
        widths_mm=geometry["widths_mm"],tdiff_to_x=geometry["tdiff_to_x"],
        acquisition=acquisition,event_ids=data["event_id"].to_numpy(),
        charge_weighted=config["charge_weighted_y"])
    magnitudes=reference_times(np.concatenate((agg,positions),axis=2),pre)

    # LOCAL FILTER: one condition mask, no next-task authoritative activity.
    conditions=plane_filter_mask(magnitudes,pre,**config["filter"])
    pos=pre&conditions
    columns={**projections,"pre_plane_activity":pre,"passes_task_3":conditions,"pos_plane_activity":pos}
    for p in range(4):
        for i,name in enumerate(PLANE_COMPONENTS):
            columns[f"p{p+1}_{name}"]=magnitudes[:,p,i]
    if set(columns)&set(data.columns):
        raise ValueError("Unexpected Task 3 columns in input")
    return pd.concat([data,pd.DataFrame(columns,index=data.index)],axis=1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    parser.add_argument("--physics-config",type=Path,default=PHYSICS_CONFIG)
    parser.add_argument("--keep-previous",action="store_true")
    parser.add_argument("--progress-file",type=Path,help="Guide-owned execution metadata CSV")
    args=parser.parse_args()
    progress=task_progress(args.progress_file,args.station,[args.input_file],3)
    source=args.input_file.resolve(strict=True)
    output=external_output(args.output_dir,CHECKOUT)
    config=load_config(args.config_dir,args.station)

    # LOAD AND VALIDATE
    data=read_coincidence(source,args.station,2)
    geometry=geometry_from_rows(data,load_physics(args.physics_config))
    population=capture_event_population(data,source=str(source))
    progress(0.25)
    acquisition=source.stem.removeprefix(product_prefix(2,product_population(source,2))+"_")
    result=reconstruct_planes(data,config,geometry,acquisition)
    progress(0.75)

    # SAVE AND EXIT: all inherited values and one PRE-supported plane block.
    validate_activity_patterns(result,3,include_occupancy=False,start_task=3)
    validate_event_population(result,population,source=str(source))
    output.mkdir(parents=True,exist_ok=False)
    save_data(result,output,source,keep_previous=args.keep_previous)
    progress(0.95)
    print(f"Essential Task 3: {len(result)} events saved to {output}")


if __name__=="__main__":
    main()
