#!/usr/bin/env python3
"""Experimental essential coincidence Task 3. Explicit input and scratch output."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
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
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    ACTIVITY_SCHEMA,activity_patterns,validate_activity_patterns,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_plane import (
    PLANE_COMPONENTS,accepted_strip_inputs,aggregate_planes,plane_positions,reference_times,plane_filter_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_boundary import (
    PLANE_SCHEMA,load_data,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task3_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_artifact_identity import (
    sha256_file, checked_input_sha256,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import (
    atomic_write_parquet,
    capture_event_population,
    reconstruction_input_metadata,
    stamp_reconstruction_artifact,
    validate_event_population,
)

DEFAULT_CONFIG=SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_3"


def save_data(data,output,source,config,geometry, *, input_sha256):
    inherited=reconstruction_input_metadata(data)
    inherited["task3_geometry"]=geometry
    inherited["essential_task3_magnitude_schema"]=PLANE_SCHEMA
    inherited["essential_task3_config"]=config
    generation=uuid4().hex
    data=stamp_reconstruction_artifact(data,inherited,task=3,source_path=__file__,
        config={**config,"geometry":geometry},generation_id=generation)
    target=output/f"listed_{source.stem.removeprefix('calibrated_')}.parquet"
    atomic_write_parquet(data,target,engine="pyarrow",compression="zstd",index=False)
    (output/"complete.json").write_text(json.dumps({
        "contract":CONTRACT,"activity_schema":ACTIVITY_SCHEMA,"task":3,
        "generation_id":generation,"upstream_generation_id":inherited["reconstruction_provenance"]["2"]["generation_id"],
        "input":str(source),"input_sha256":checked_input_sha256(source,input_sha256),"output":target.name,"rows":{"coincidence":len(data)},
        "config":config,"geometry":geometry,"magnitude_schema":PLANE_SCHEMA,
    },indent=2,allow_nan=False)+"\n",encoding="utf-8")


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
    inherited=dict(data.attrs)
    result=pd.concat([data,pd.DataFrame(columns,index=data.index)],axis=1)
    result.attrs.update(inherited)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station",choices=("0","1","2","3","4"))
    parser.add_argument("--input-file",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--config-dir",type=Path,default=DEFAULT_CONFIG)
    args=parser.parse_args()
    source=args.input_file.resolve(strict=True)
    input_sha256 = sha256_file(source)
    output=args.output_dir.resolve()
    if get_repo_root().resolve()!=CHECKOUT.resolve():
        parser.error("Path configuration must identify this isolated checkout")
    if output==CHECKOUT.resolve() or CHECKOUT.resolve() in output.parents:
        parser.error("Experimental output must be outside repository")
    config=load_config(args.config_dir,args.station)

    # LOAD AND VALIDATE
    data,geometry=load_data(source,args.station)
    population=capture_event_population(data,source=str(source))
    acquisition=source.stem.removeprefix("calibrated_")
    result=reconstruct_planes(data,config,geometry,acquisition)

    # SAVE AND EXIT: all inherited values and one PRE-supported plane block.
    validate_activity_patterns(result,3)
    validate_event_population(result,population,source=str(source))
    output.mkdir(parents=True,exist_ok=False)
    save_data(result,output,source,config,geometry, input_sha256=input_sha256)
    print(f"Essential Task 3: {len(result)} events saved to {output}")


if __name__=="__main__":
    main()
