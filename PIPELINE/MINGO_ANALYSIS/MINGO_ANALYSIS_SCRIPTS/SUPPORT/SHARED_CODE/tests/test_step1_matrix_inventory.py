"""Correlation inventory checks without event-payload reads or rendered figures."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY import plot_common, plot_latest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_profile import GROUPS, PlotProfile

LABELS={
    2:("Qsum (cal.)","Qdif (cal.)","Tsum (ns)","Tdif (ns)"),
    3:("X (mm)","Y (mm)","Tsum (ns)","Qsum (cal.)"),
    4:("X0 (mm)","Y0 (mm)","xp","yp","s (ns/mm)"),
}


def stub_matrix(values,labels,limits,title,output,name):
    # Exercise renderer enumeration and table writing without matplotlib output.
    for fmt in plot_common.FORMATS.get():
        (output/Path(name).with_suffix("."+fmt)).write_bytes(
            b"\x89PNG\r\n\x1a\n" if fmt=="png" else b"%PDF-1.4\n")
    return [{"x":x,"y":y,"n":len(values),"pearson_r":np.nan}
            for i,y in enumerate(labels) for x in labels[:i+1]]


def generate(tmp_path,monkeypatch,task,groups,formats=("png","pdf"),empty=False):
    monkeypatch.setattr(plot_common,"hexbin_matrix",stub_matrix)
    topology=np.array([3,3,1,0],dtype=np.uint8)
    token=plot_common.FORMATS.set(formats)
    try:
        if task==4:
            accepted=np.array([True,True,False,False])
            if empty:
                accepted[:]=False
            columns=("x0","y0","xp","yp","s")
            frame=pd.DataFrame({key:np.arange(4,dtype=float) for key in columns})
            plot_common.track_correlations(frame,accepted,LABELS[task],columns,tmp_path,"test",
                topology if "by_plane_combination" in groups else None)
        else:
            keys=plot_common.STRIPS if task==2 else tuple(f"p{p}" for p in range(1,5))
            variables=("a","b","c","d")
            support=np.zeros((4,len(keys)),dtype=bool)
            if not empty:
                support[:3,0]=True
                support[:2,4 if task==2 else 1]=True
            # Empty support corresponds to zero POS topology for element tasks.
            if empty:
                topology[:]=0
            frame=pd.DataFrame({f"{key}_{var}":np.arange(4,dtype=float)
                                for key in keys for var in variables})
            plot_common.element_correlations(frame,keys,variables,LABELS[task],support,
                topology if groups&{"pattern_correlations","element_pattern_correlations"} else None,
                tmp_path,"test",elements="element_correlations" in groups,
                patterns="pattern_correlations" in groups,
                element_patterns="element_pattern_correlations" in groups)
    finally:
        plot_common.FORMATS.reset(token)
    return tmp_path/"correlations",PlotProfile(task,"latest_completed",frozenset(groups),formats)


@pytest.mark.parametrize("task",[2,3])
@pytest.mark.parametrize("groups",[
    {"element_correlations"},{"pattern_correlations"},{"element_pattern_correlations"},
    {"element_correlations","pattern_correlations","element_pattern_correlations"},
])
def test_exact_element_inventory(tmp_path,monkeypatch,task,groups):
    folder,profile=generate(tmp_path,monkeypatch,task,groups)
    plot_latest.check_matrices(folder,task,profile)


@pytest.mark.parametrize("groups",[{"track_correlations"},{"track_correlations","by_plane_combination"}])
@pytest.mark.parametrize("empty",[True,False])
def test_track_inventory(tmp_path,monkeypatch,groups,empty):
    folder,profile=generate(tmp_path,monkeypatch,4,groups,empty=empty)
    plot_latest.check_matrices(folder,4,profile)


def rewrite_rows(path,transform):
    with path.open(newline="") as stream:
        reader=csv.DictReader(stream)
        header=reader.fieldnames
        rows=list(reader)
    with path.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=header)
        writer.writeheader()
        writer.writerows(transform(rows))


@pytest.mark.parametrize("task,groups,name",[
    (2,{"element_correlations"},"element_p1_s1.png"),
    (3,{"pattern_correlations"},"pattern_1100.png"),
    (3,{"element_pattern_correlations"},"pattern_1100_p1.png"),
    (4,{"track_correlations"},"tracks_all.png"),
])
def test_missing_matrix_cannot_hide_by_editing_index(tmp_path,monkeypatch,task,groups,name):
    folder,profile=generate(tmp_path,monkeypatch,task,groups)
    for fmt in profile.formats:
        (folder/Path(name).with_suffix("."+fmt)).unlink()
    for table in ("matrix_index.csv","pair_statistics.csv"):
        rewrite_rows(folder/table,lambda rows:[row for row in rows if row["figure"]!=name])
    with pytest.raises(ValueError,match="matrix inventory"):
        plot_latest.check_matrices(folder,task,profile)


def test_pooled_pattern_not_allowed_in_detailed_only_profile(tmp_path,monkeypatch):
    folder,profile=generate(tmp_path,monkeypatch,3,{"pattern_correlations","element_pattern_correlations"})
    profile=PlotProfile(3,profile.mode,frozenset({"element_pattern_correlations"}),profile.formats)
    with pytest.raises(ValueError,match="matrix name"):
        plot_latest.check_matrices(folder,3,profile)


def test_detailed_support_must_match_pooled_count(tmp_path,monkeypatch):
    folder,profile=generate(tmp_path,monkeypatch,2,{"element_pattern_correlations"})
    def corrupt(rows):
        for row in rows:
            if row["pattern"]=="1100" and row["element"]=="p1_s1":
                row["accepted_hits"]="1"
        return rows
    rewrite_rows(folder/"matrix_support.csv",corrupt)
    with pytest.raises(ValueError,match="Detailed/pooled"):
        plot_latest.check_matrices(folder,2,profile)


def test_dispatch_passes_exact_config_snapshot(tmp_path,monkeypatch):
    root=tmp_path/"station"
    root.mkdir()
    output=tmp_path/"plots"
    output.mkdir()
    config=tmp_path/"profile.yaml"
    settings={"plot_mode":"latest_completed","save_png":True,"save_pdf":False,
              "plots":{key:key=="channel_q" for key in GROUPS[1]}}
    config.write_text(yaml.safe_dump(settings))
    original=config.read_bytes()
    name="mi0126317171353"

    class View:
        def __init__(self,root,name,task):
            self.root,self.name,self.station,self.signatures=root,name,"1",{}
        def verify_unchanged(self):
            pass

    monkeypatch.setattr(plot_latest,"latest_name",lambda *args:name)
    monkeypatch.setattr(plot_latest,"CompletedAcquisition",View)
    def execute(argv,**kwargs):
        # Simulate an operator editing the source profile while a render starts.
        config.write_text("changed")
        snapshot=Path(argv[argv.index("--config")+1])
        assert snapshot!=config and snapshot.read_bytes()==original
        leaf=Path(argv[argv.index("--output")+1])
        leaf.mkdir()
        (leaf/"channel_q.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    result=plot_latest.run(1,{"1":root},output,config=config,execute=execute)[0]
    assert result["status"]=="rendered"
    identity=json.loads((Path(result["output"])/"source.json").read_text())
    assert identity["config_sha256"]==hashlib.sha256(original).hexdigest()
    assert identity["effective_profile"]["groups"]==["channel_q"]
