"""One-shot archived dashboard qualification; no production paths or persistent services."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import time
from types import SimpleNamespace
import unittest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import CompletedAcquisition
from .refresh import PRODUCTS, refresh, signature, read_json
from .tests import test_dashboard

BASE=Path("/home/mingo/mingo-workspace/archive/historical-results/legacy-audit-archive")
FIXTURES=(
    (0,BASE/"m001-multistation-20261209/station0","mi0000001000000",162740,83264),
    (1,BASE/"j006-task-local-lake-20261209/independent/station1","mi0126317171353",40451,25057),
)
REG=BASE/"s003-two-arm-20261208/no_slew/FINAL/step_final_simulation_params.csv"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir",required=True,type=Path)
    a=parser.parse_args()
    root=a.run_dir.resolve(strict=True)
    if a.run_dir.is_symlink() or not root.is_dir():
        raise ValueError("Invalid run directory")
    cache = root/"histogram-cache"
    if cache.exists() or cache.is_symlink():
        raise ValueError(f"Qualification requires absent histogram cache: {cache}")
    if shutil.disk_usage(root).free<1073741824:
        raise RuntimeError("Insufficient reserve")
    start=time.perf_counter()
    suite=unittest.defaultTestLoader.loadTestsFromModule(test_dashboard)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    tests_seconds=time.perf_counter()-start
    print(json.dumps(dict(tests=result.testsRun,success=result.wasSuccessful(),seconds=tests_seconds)),flush=True)
    if not result.wasSuccessful():
        raise SystemExit(1)
    views=[CompletedAcquisition(path,name) for _,path,name,_,_ in FIXTURES]
    source_paths=[REG]
    for _,path,name,_,_ in FIXTURES:
        source_paths.extend(path/"metadata"/f"task_{i}.csv" for i in range(5))
        source_paths.append(path/"metadata"/f"calibration_{name}.json")
    source_signatures={p:signature(p) for p in source_paths if p.is_file()}
    args=SimpleNamespace(station_root=[f"{s}={p}" for s,p,_,_,_ in FIXTURES],cache=cache,
        acquisition=[n for _,_,n,_,_ in FIXTURES],bins=100,limit=1,max_new=70,
        calibration_limit=100,parameter_limit=2000,sim_days=7,
        simulation_times=None,registry=str(REG),mesh=None)
    snapshots=[]; times=[]
    for i in range(2):
        t=time.perf_counter()
        snapshot=refresh(args)
        times.append(time.perf_counter()-t)
        snapshots.append(snapshot)
        print(json.dumps(dict(pass_number=i+1,seconds=times[-1],built=snapshot["built"],
                              reused=snapshot["reused"],errors=snapshot["errors"])),flush=True)
        if snapshot["errors"]:
            raise RuntimeError("Refresh reported errors: "+json.dumps(snapshot["errors"]))
        if shutil.disk_usage(root).free<1073741824:
            raise RuntimeError("Reserve breached")
    first,second=snapshots
    expected={(s,p,n) for s,_,n,_,_ in FIXTURES for p in PRODUCTS}
    for snap in snapshots:
        observed={(r["station"],r["product"],r["acquisition"]) for r in snap["index"]}
        if observed!=expected or len(snap["index"])!=len(expected):
            raise RuntimeError(f"Product coverage mismatch: {observed ^ expected}")
    if (first["built"],first["reused"],second["built"],second["reused"])!=(len(expected),0,0,len(expected)):
        raise RuntimeError("Incremental refresh mismatch")
    histograms=0; task2=[]
    for entry in second["index"]:
        summary=read_json(args.cache/(entry["key"]+".json"))
        for record in summary["histograms"].values():
            for h in record["populations"].values():
                histograms+=1
                if sum(h["counts"])!=h["n_valid"] or h["n_valid"]+h["n_nonfinite"]+h["n_inactive"]!=h["n_total"]:
                    raise RuntimeError("Histogram count conservation failed")
        if entry["product"]=="calibrated":
            totals={}
            for pop in ("PRE","POS","REJECTED"):
                hs=[record["populations"][pop] for k,record in summary["histograms"].items() if k.endswith("_qsum_cal")]
                if len(hs)!=16:
                    raise RuntimeError("Wrong strip count")
                totals[pop]={"valid":sum(h["n_valid"] for h in hs),"nonfinite":sum(h["n_nonfinite"] for h in hs)}
            expected_pre,expected_pos=next((p,q) for s,_,_,p,q in FIXTURES if s==entry["station"])
            for pop,exp in (("PRE",expected_pre),("POS",expected_pos),("REJECTED",expected_pre-expected_pos)):
                if sum(totals[pop].values())!=exp:
                    raise RuntimeError("Task2 support mismatch")
            task2.append(dict(station=entry["station"],totals=totals))
    for view in views:
        view.verify_unchanged()
    if any(signature(p)!=sig for p,sig in source_signatures.items()):
        raise RuntimeError("Metadata source changed")
    size=sum(p.stat().st_size for p in args.cache.iterdir() if p.is_file())
    report=dict(tests=result.testsRun,test_seconds=tests_seconds,refresh_seconds=times,
        built=[first["built"],second["built"]],reused=[first["reused"],second["reused"]],
        products_by_station=dict(Counter(r["station"] for r in second["index"])),
        cache_bytes=size,histograms_checked=histograms,task2=task2,source_signatures_unchanged=True,
        metadata_rows={k:len(second[k]) for k in ("execution","calibration","simulation","parameters")},
        total_command_seconds=time.perf_counter()-start,browser_rendering_verified=False)
    text=json.dumps(report,indent=2,allow_nan=False)
    (root/"qualification.json").write_text(text+"\n",encoding="utf-8")
    print(text,flush=True)


if __name__=="__main__":
    main()
