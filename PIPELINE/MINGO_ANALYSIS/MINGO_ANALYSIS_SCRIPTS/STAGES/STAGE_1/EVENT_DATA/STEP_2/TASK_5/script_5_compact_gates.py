#!/usr/bin/env python3
"""Independent compact Task 5 default gate product; no legacy queue or plots."""
import argparse
from pathlib import Path
import sys

CHECKOUT=next(p.parent for p in Path(__file__).resolve().parents if p.name=="PIPELINE")
sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1.ANCILLARY.completed import CompletedAcquisition,fresh_output
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import IDENTITY,ACTIVITY_OWNED,Z
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task5_gates import gate_product
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import atomic_write_parquet


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--acquisition",required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    view=CompletedAcquisition(args.root,args.acquisition)
    output=fresh_output(args.output_dir,view.root)
    frames=[view.read(product,(*IDENTITY,*Z,*ACTIVITY_OWNED[task]))
            for task,product in ((2,"calibrated"),(3,"listed"),(4,"fitted"))]
    result=gate_product(*frames)
    view.verify_unchanged()
    output.mkdir(exist_ok=False)
    target=output/f"gated_{view.name}.parquet"
    atomic_write_parquet(result,target,engine="pyarrow",compression="zstd",index=False)
    print(f"{target}: {len(result)} events",flush=True)


if __name__=="__main__":
    main()
