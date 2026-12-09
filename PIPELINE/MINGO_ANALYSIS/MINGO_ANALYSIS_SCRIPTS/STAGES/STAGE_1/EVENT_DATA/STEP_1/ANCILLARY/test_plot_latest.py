"""Scheduler policy tests with synthetic completed roots only."""
import os
import fcntl
from pathlib import Path
import subprocess
import csv

import pytest

from .plot_latest import latest_name,run,expected_files,PROFILE,check_output
from .test_ancillary import _fixture,_hashes

A="mi0126317171353"
B="mi0126317172949"


def station_root(parent,station):
    root=parent/f"station{station}"
    root.mkdir()
    (root/f".essential-step1-v3-station-{station}").touch()
    (root/"working").mkdir()
    return root


def stub(argv,**kwargs):
    task=int(argv[2].rsplit("_",1)[1])
    output=Path(argv[argv.index("--output")+1])
    output.mkdir()
    for name in expected_files(task):
        (output/name).write_bytes(b"\x89PNG\r\n\x1a\nfixture" if name.endswith(".png") else b"fixture\n")
    if task<2:
        return
    width={2:16,3:4,4:1}[task]
    def table(path,header,rows):
        with path.open("w",newline="",encoding="utf-8") as stream:
            writer=csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
    table(output/"activity_counts.csv",("task","bit","pre_count","pos_count","conditional_retention"),
          [(task,i,1,1,1) for i in range(width)])
    folder=output/"correlations"
    folder.mkdir()
    count=width if task!=4 else 1
    figures={"pattern_1111.png":count}
    if task==4:
        figures["tracks_all.png"]=1
    else:
        for i in range(width):
            key=f"p{i//4+1}_s{i%4+1}" if task==2 else f"p{i+1}"
            figures[f"element_{key}.png"]=1
    labels={2:("Qsum (cal.)","Qdif (cal.)","Tsum (ns)","Tdif (ns)"),
            3:("X (mm)","Y (mm)","Tsum (ns)","Qsum (cal.)"),
            4:("X0 (mm)","Y0 (mm)","xp","yp","s (ns/mm)")}[task]
    table(folder/"matrix_index.csv",("figure","selection","events","samples"),
          [(name,"fixture",1,n) for name,n in figures.items()])
    table(folder/"pattern_counts.csv",("pattern","packed_code","events","accepted_hits"),
          [(f"{i:04b}"[::-1],i,int(i in (0,15)),count if i==15 else 0) for i in range(16)])
    table(folder/"pair_statistics.csv",("figure","x","y","n","pearson_r"),
          [(name,x,y,n,"") for name,n in figures.items() for i,y in enumerate(labels) for x in labels[:i+1]])
    for name in figures:
        (folder/name).write_bytes(b"\x89PNG\r\n\x1a\nfixture")


def test_latest_by_filename_not_mtime(tmp_path):
    root=station_root(tmp_path,"1")
    paths=_fixture(root,A)
    _fixture(root,B)
    old=next(p for p in paths if p.name==f"fitted_{A}.parquet")
    os.utime(old,(2000000000,2000000000))
    assert latest_name(root,"1")==B


@pytest.mark.parametrize("task",range(5))
def test_three_station_scoped_dispatch_and_repeat(tmp_path,task):
    roots={s:station_root(tmp_path,s) for s in ("0","1","2")}
    paths=[p for s,root in roots.items() for p in _fixture(root,f"mi0{s}26317171353")]
    before=_hashes(paths)
    out=tmp_path/"plots"
    out.mkdir()
    calls=[]
    def execute(argv,**kwargs):
        calls.append(argv)
        assert argv[2].endswith(f".plot_task_{task}")
        assert kwargs["env"]["OMP_NUM_THREADS"]=="1"
        assert ("--by-plane-combination" in argv)==(task==4)
        stub(argv,**kwargs)
    first=run(task,roots,out,execute=execute)
    assert [r["status"] for r in first]==["rendered"]*3
    assert len(calls)==3
    again=run(task,roots,out,execute=execute)
    assert [r["status"] for r in again]==["already_rendered"]*3
    assert len(calls)==3
    assert _hashes(paths)==before


def test_failure_does_not_publish_or_block_other_station(tmp_path):
    roots={s:station_root(tmp_path,s) for s in ("0","1","2")}
    for s,root in roots.items():
        _fixture(root,f"mi0{s}26317171353")
    out=tmp_path/"plots"
    out.mkdir()
    def execute(argv,**kwargs):
        if argv[argv.index("--root")+1]==str(roots["0"]):
            stub(argv,**kwargs)
            raise subprocess.CalledProcessError(1,argv)
        stub(argv,**kwargs)
    result=run(0,roots,out,execute=execute)
    assert [r["status"] for r in result]==["error","rendered","rendered"]
    assert not list((out/PROFILE/"mingo00/TASK_0").iterdir())
    assert (out/PROFILE/"mingo01/TASK_0"/A).is_dir()


def test_interrupted_publication_and_output_overlap(tmp_path):
    root=station_root(tmp_path,"1")
    _fixture(root,A)
    (root/"working/.publishing").mkdir()
    out=tmp_path/"plots"
    out.mkdir()
    result=run(0,{"1":root},out,execute=stub)
    assert result[0]["status"]=="error"
    assert not (out/PROFILE/"mingo01").exists()
    with pytest.raises(ValueError,match="disjoint"):
        run(0,{"1":root},root,execute=stub)


def test_empty_lake(tmp_path):
    root=station_root(tmp_path,"1")
    (root/"lake/PARQUET_LAKE/TASK_4").mkdir(parents=True)
    assert latest_name(root,"1") is None


def test_missing_newest_companion_fails_closed(tmp_path):
    root=station_root(tmp_path,"1")
    _fixture(root,A)
    paths=_fixture(root,B)
    paths[-1].unlink()
    out=tmp_path/"plots"
    out.mkdir()
    result=run(4,{"1":root},out,execute=stub)
    assert result[0]["status"]=="error"
    assert not (out/PROFILE/"mingo01").exists()


def test_busy_ancillary_lock_skips_without_plotting(tmp_path):
    root=station_root(tmp_path,"1")
    _fixture(root,A)
    out=tmp_path/"plots"
    out.mkdir()
    with (out/".diagnostics.lock").open("w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def forbidden(*args,**kwargs):
            pytest.fail("Busy scheduler must not launch a plot")
        assert run(1,{"1":root},out,execute=forbidden)==[{"status":"busy","task":1}]
    assert not (out/PROFILE/"mingo01").exists()


def test_incomplete_matrix_inventory_not_published(tmp_path):
    root=station_root(tmp_path,"1")
    _fixture(root,A)
    out=tmp_path/"plots"
    out.mkdir()
    def execute(argv,**kwargs):
        stub(argv,**kwargs)
        leaf=Path(argv[argv.index("--output")+1])
        (leaf/"correlations/pattern_1111.png").unlink()
    result=run(4,{"1":root},out,execute=execute)
    assert result[0]["status"]=="error"
    assert not list((out/PROFILE/"mingo01/TASK_4").iterdir())


def test_same_acquisition_different_source_not_silently_reused(tmp_path):
    a=tmp_path/"a"
    b=tmp_path/"b"
    a.mkdir()
    b.mkdir()
    r1,r2=station_root(a,"1"),station_root(b,"1")
    _fixture(r1,A)
    _fixture(r2,A)
    out=tmp_path/"plots"
    out.mkdir()
    assert run(1,{"1":r1},out,execute=stub)[0]["status"]=="rendered"
    assert run(1,{"1":r2},out,execute=stub)[0]["status"]=="error"


def test_matrix_index_cannot_omit_existing_group(tmp_path):
    root=station_root(tmp_path,"1")
    _fixture(root,A)
    out=tmp_path/"plots"
    out.mkdir()
    def execute(argv,**kwargs):
        stub(argv,**kwargs)
        leaf=Path(argv[argv.index("--output")+1])
        index=leaf/"correlations/matrix_index.csv"
        index.write_text("\n".join(line for line in index.read_text().splitlines()
                                    if not line.startswith("pattern_1111.png,"))+"\n")
        (leaf/"correlations/pattern_1111.png").unlink()
    assert run(2,{"1":root},out,execute=execute)[0]["status"]=="error"
