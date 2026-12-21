"""The essential guide selects by filenames and never reads report/sidecar content."""
import csv
import fcntl
import importlib.util
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("guide_essential",HERE.parent/"guide_step1.py")
guide=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)

A="mi0126317171353"
B="mi0126317172949"
C="mi0126317191354"


@pytest.fixture(autouse=True)
def legacy_stub_population(monkeypatch):
    # This suite's executor writes opaque selftrigger placeholders. Exercise
    # the historical coincidence-only path; dedicated tests use real Parquet.
    monkeypatch.setattr(guide,"has_events",lambda path: not path.name.startswith("selftrigger_"))


def ready(root,*names):
    for name in names:
        (root/"inbox"/f"{name}.dat").write_bytes(name.encode())


def policy(tmp_path,count=2,hours=2.0):
    path=tmp_path/"join.yaml"
    path.write_text(f"joined_analysis_files: {count}\njoined_analysis_time_tolerance_hours: {hours}\n")
    return path


def dictionary(tmp_path):
    path=tmp_path/"run.csv"
    path.write_text("test dictionary\nconf,start,end,P1,P2,P3,P4\n17,2026-01-01,2026-12-31,0,90,190,420\n")
    return path


def stub_executor(calls,fail_task=None):
    def execute(argv):
        task=guide.NAMES.index(Path(argv[1]).stem)
        sources=[Path(argv[i+1]) for i,k in enumerate(argv) if k=="--input-file"]
        outputs=[Path(argv[i+1]) for i,k in enumerate(argv) if k=="--output-dir"]
        names=[source.stem if task==0 else source.stem.removeprefix(guide.PREFIXES[task-1]+"_") for source in sources]
        calls.append((task,names))
        if task==fail_task:
            guide.append_observation(Path(argv[argv.index("--progress-file")+1]),names,0.4)
            raise RuntimeError("Injected task failure")
        for name,output in zip(names,outputs):
            output.mkdir()
            width=(64,32,16,4,1)[task]
            dtype=(np.uint64,np.uint32,np.uint16,np.uint8,np.uint8)[task]
            # Deliberately unequal occupancy and different joined-file ratios.
            pre=np.array(([1,1,0] if width==1 else [3,1,0]) if name==A else [1,0,0],dtype=dtype)
            pos=np.array(([1,0,0] if width==1 else [1,1,0]) if name==A else [1,0,0],dtype=dtype)
            condition=~(pre & ~pos)
            if width<8:
                condition &= dtype((1<<width)-1)
            prefix=f"activity_{width}bit"
            pd.DataFrame({prefix+"_pre":pre,prefix+"_filter":condition,prefix+"_pos":pos}).to_parquet(
                output/f"{guide.PREFIXES[task]}_{name}.parquet",index=False)
            if task==0:
                for prefix in ("selftrigger_raw","auxiliary"):
                    (output/f"{prefix}_{name}.parquet").write_bytes(b"partition")
            if task==4:
                (output/f"fitted_science_{name}.parquet").write_bytes(b"science")
            if task==2:
                destination=Path(argv[argv.index("--calibration-dir")+1])
                (destination/f"calibration_{name}.json").write_text("opaque calibration")
    return execute


def test_filename_selection_without_opening_data_or_metadata(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,C,B,A,"mi0226317171353")
    table=pd.read_csv(dictionary(tmp_path),skiprows=1)
    original=Path.open
    def forbidden(self,*args,**kwargs):
        if self.suffix in (".dat",".json",".parquet"):
            raise AssertionError("selection opened an acquisition or metadata")
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,"open",forbidden)
    group=guide.choose_group(root,"1",3,2.,3,table)
    assert [path.stem for path in group]==[A,B]
    assert len(list((root/"inbox").iterdir()))==4


def test_joined_guide_and_independent_remainder(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,C,B,A)
    cfg=policy(tmp_path,2)
    run=dictionary(tmp_path)
    calls=[]
    original=Path.open
    def guarded(self,mode="r",*args,**kwargs):
        if self.parent==root/"metadata" and "r" in mode:
            raise AssertionError("guide read historical metadata")
        return original(self,mode,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,"open",guarded)
        targets=list(guide.process_ready(root,"1",run,None,max_files=2,
                         step1_config=cfg,execute=stub_executor(calls)))
    assert [p.stem for p in targets]==["fitted_"+A,"fitted_"+B]
    assert calls==[(0,[A]),(0,[B]),(1,[A]),(1,[B]),(2,[A,B]),
                   (3,[A]),(3,[B]),(4,[A]),(4,[B])]
    assert (root/"inbox"/f"{C}.dat").is_file()
    assert not list((root/"working").iterdir())
    before=targets[0].read_bytes()
    for task in range(5):
        with (root/"metadata"/f"task_{task}.csv").open() as stream:
            rows=list(csv.DictReader(stream))
        expected=([(A,"0.0"),(B,"0.0"),(A,"1.0"),(B,"1.0")] if task==2 else
                  [(A,"0.0"),(A,"1.0"),(B,"0.0"),(B,"1.0")])
        assert [(row["acquisition"],row["completion_fraction"]) for row in rows]==expected
        assert tuple(rows[0])==guide.STATUS_FIELDS
        for row in rows:
            if row["completion_fraction"]=="1.0":
                expected_retention=(0.5 if task==4 else 2/3) if row["acquisition"]==A else 1.0
                assert float(row["active_retention_fraction"])==pytest.approx(expected_retention)
            else:
                assert row["active_retention_fraction"]==""
    calls.clear()
    result=list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=stub_executor(calls)))
    assert len(result)==1 and result[0].stem=="fitted_"+C
    assert (2,[C]) in calls and targets[0].read_bytes()==before
    assert not list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=stub_executor(calls)))
    for name in (A,B,C):
        work=root/"completed"/name
        assert (work/f"{name}.dat").read_bytes()==name.encode()
        products=list(guide.task_lake_products(root,name))
        assert len(products)==8
        for relative,target in products:
            assert (work/relative).samefile(target)
            assert target.read_bytes()==(work/relative).read_bytes()
    assert sum(1 for _ in (root/guide.TASK_LAKE).rglob("*.parquet"))==24
    assert not list(root.rglob("complete.json"))


def test_interrupted_group_is_not_resumed_from_metadata(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A,B,C)
    cfg=policy(tmp_path,2)
    run=dictionary(tmp_path)
    with pytest.raises(RuntimeError,match="Injected"):
        list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=stub_executor([],2)))
    assert sorted(p.name for p in (root/"working").iterdir())==[A,B]
    assert (root/"inbox"/f"{C}.dat").is_file()
    assert not list((root/guide.TASK_LAKE).rglob("*.parquet"))
    with (root/"metadata/task_2.csv").open() as stream:
        rows=list(csv.DictReader(stream))
        assert [row["completion_fraction"] for row in rows]==["0.0","0.0","0.4","0.4"]
        assert [row["active_retention_fraction"] for row in rows]==[""]*4
    with pytest.raises(RuntimeError,match="Interrupted processing"):
        list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=stub_executor([])))


@pytest.mark.parametrize("kind",["completed","calibration",*range(8)])
def test_duplicate_is_rejected_before_claim(tmp_path,kind):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    targets={"completed":root/"completed"/A,
             "calibration":root/"metadata"/f"calibration_{A}.json",
             **{i:target for i,(_,target) in enumerate(guide.task_lake_products(root,A))}}
    targets[kind].touch()
    with pytest.raises(FileExistsError):
        guide.choose_group(root,"1",1,2.,1)
    assert (root/"inbox"/f"{A}.dat").is_file() and not list((root/"working").iterdir())


def test_configuration_transition_splits_group(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    names=("mi0126317235959","mi0126318000000")
    ready(root,*names)
    table=pd.DataFrame({"conf":[17,18],"start":["2026-11-13","2026-11-14"],
                        "end":["2026-11-13","2026-11-14"],"P1":[0,0],"P2":[90,100],
                        "P3":[190,200],"P4":[420,420]})
    assert [p.stem for p in guide.choose_group(root,"1",2,2.,2,table)]==[names[0]]


def test_station_lock_and_root_guard(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    run=dictionary(tmp_path)
    with pytest.raises(ValueError,match="initialized"):
        guide.prepare_root(root,"0")
    def fail(*a,**k):
        raise AssertionError("overlapping guide invocation")
    monkeypatch.setattr(guide,"process_ready",fail)
    monkeypatch.setattr(sys,"argv",["guide","-s","1","--root",str(root),"--run-config",str(run)])
    with (root/".step1.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        guide.main()


def test_nonpositive_limit_and_unvalidated_simulation_join(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    with pytest.raises(ValueError,match="positive"):
        list(guide.process_ready(root,"1",None,None,max_files=0))
    with pytest.raises(ValueError,match="simulation"):
        list(guide.process_ready(root,"0",None,None,step1_config=policy(tmp_path)))


def test_tracked_join_policy_default():
    assert guide.load_step1_settings(guide.STEP1_CONFIG)==(1,2.0,False,False)


def test_join_policy_reads_central_values(tmp_path):
    path=tmp_path/"config_step_1.yaml"
    path.write_text("joined_analysis_files: 3\njoined_analysis_time_tolerance_hours: 1.5\n")
    assert guide.load_step1_settings(path)==(3,1.5,False,False)


@pytest.mark.parametrize("config",[
    None,
    {},
    {"joined_analysis_files":1},
    {"joined_analysis_time_tolerance_hours":2},
    {"joined_analysis_files":0,"joined_analysis_time_tolerance_hours":2},
    {"joined_analysis_files":True,"joined_analysis_time_tolerance_hours":2},
    {"joined_analysis_files":1.5,"joined_analysis_time_tolerance_hours":2},
    {"joined_analysis_files":1,"joined_analysis_time_tolerance_hours":0},
    {"joined_analysis_files":1,"joined_analysis_time_tolerance_hours":-1},
    {"joined_analysis_files":1,"joined_analysis_time_tolerance_hours":True},
    {"joined_analysis_files":1,"joined_analysis_time_tolerance_hours":"2"},
    {"joined_analysis_files":1,"joined_analysis_time_tolerance_hours":float("inf")},
    {"joined_analysis_files":1,"joined_analysis_time_tolerance_hours":float("nan")},
])
def test_invalid_join_policy(tmp_path,config):
    import yaml
    path=tmp_path/"config_step_1.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError):
        guide.load_step1_settings(path)




def test_retention_settings_are_forwarded_to_tasks(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    # Exercise the shared policy validation independently of file execution.
    config=tmp_path/"config_step_1.yaml"
    config.write_text("joined_analysis_files: 1\njoined_analysis_time_tolerance_hours: 2\nkeep_previous: true\nkeep_ancillary: true\n")
    assert guide.load_step1_settings(config)==(1,2.0,True,True)
    ready(root,A)
    run=dictionary(tmp_path)
    observed=[]
    stub=stub_executor([])
    def execute(argv):
        task=guide.NAMES.index(Path(argv[1]).stem)
        observed.append((task,"--keep-previous" in argv,"--keep-ancillary" in argv))
        stub(argv)
    assert len(list(guide.process_ready(root,"1",run,None,step1_config=config,execute=execute)))==1
    assert observed==[(0,False,False),(1,False,False),(2,True,False),
                      (3,True,False),(4,True,True)]
    config.write_text(config.read_text().replace("keep_previous: true","keep_previous: 'true'"))
    with pytest.raises(ValueError,match="Retention flags"):
        guide.load_step1_settings(config)


def test_publication_interruption_preserves_guard_after_archive(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A,B)
    cfg=policy(tmp_path,2)
    run=dictionary(tmp_path)
    original=guide.os.link
    calls=[]
    def interrupted(source,target):
        # Both members must be completed before the first link is visible.
        assert (root/"completed"/A).is_dir() and (root/"completed"/B).is_dir()
        assert (root/"working"/guide.PUBLISHING).is_dir()
        calls.append(target)
        if len(calls)==3:
            raise OSError("Injected publication interruption")
        original(source,target)
    with monkeypatch.context() as patch:
        patch.setattr(guide.os,"link",interrupted)
        with pytest.raises(OSError,match="Injected publication"):
            list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=stub_executor([])))
    assert len(list((root/guide.TASK_LAKE).rglob("*.parquet")))==2
    assert (root/"working"/guide.PUBLISHING).is_dir()
    with pytest.raises(RuntimeError,match="Interrupted processing"):
        list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=stub_executor([])))


@pytest.mark.parametrize("damage",["missing","copied","symlink","orphan"])
def test_lake_inventory_fails_closed_even_with_empty_inbox(tmp_path,damage):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    run=dictionary(tmp_path)
    list(guide.process_ready(root,"1",run,None,execute=stub_executor([])))
    relative,target=next(iter(guide.task_lake_products(root,A)))
    source=root/"completed"/A/relative
    if damage=="orphan":
        next(iter(guide.task_lake_products(root,B)))[1].write_bytes(b"orphan")
    else:
        target.unlink()
        if damage=="copied":
            target.write_bytes(source.read_bytes())
        if damage=="symlink":
            target.symlink_to(source)
    with pytest.raises(RuntimeError,match="completed product|lake link differ|Orphan"):
        list(guide.process_ready(root,"1",run,None,execute=stub_executor([])))


def test_destination_preflight_precedes_archive_and_first_link(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    run=dictionary(tmp_path)
    stub=stub_executor([])
    collision=list(guide.task_lake_products(root,A))[-1][1]
    def execute(argv):
        stub(argv)
        if guide.NAMES.index(Path(argv[1]).stem)==4:
            collision.write_bytes(b"foreign")
    with pytest.raises(FileExistsError):
        list(guide.process_ready(root,"1",run,None,execute=execute))
    assert collision.read_bytes()==b"foreign"
    assert list((root/guide.TASK_LAKE).rglob("*.parquet"))==[collision]
    assert (root/"working"/A).is_dir()
    assert not (root/"completed"/A).exists()


def test_v2_root_is_not_implicitly_migrated(tmp_path):
    root=tmp_path/"old"
    root.mkdir()
    (root/".essential-step1-v2-station-1").touch()
    with pytest.raises(ValueError,match="initialized"):
        guide.prepare_root(root,"1")


def test_missing_science_product_prevents_group_publication(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    run=dictionary(tmp_path)
    stub=stub_executor([])
    def execute(argv):
        stub(argv)
        if guide.NAMES.index(Path(argv[1]).stem)==4:
            output=Path(argv[argv.index("--output-dir")+1])
            (output/f"fitted_science_{A}.parquet").unlink()
    with pytest.raises(RuntimeError,match="Missing Task 4 product"):
        list(guide.process_ready(root,"1",run,None,execute=execute))
    assert not list((root/guide.TASK_LAKE).rglob("*.parquet"))
    assert not (root/"completed"/A).exists()
    assert (root/"working"/A).is_dir()


def test_publication_sync_order_and_new_group_only(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    run=dictionary(tmp_path)
    ready(root,A)
    list(guide.process_ready(root,"1",run,None,execute=stub_executor([])))
    ready(root,B)
    original_file=guide.sync_file
    original_dir=guide.sync_directory
    original_link=guide.os.link
    calls=[]
    def file(path):
        calls.append(("file",Path(path)))
        original_file(path)
    def directory(path):
        calls.append(("dir",Path(path)))
        original_dir(path)
    def link(source,target):
        calls.append(("link",Path(target)))
        original_link(source,target)
    monkeypatch.setattr(guide,"sync_file",file)
    monkeypatch.setattr(guide,"sync_directory",directory)
    monkeypatch.setattr(guide.os,"link",link)
    list(guide.process_ready(root,"1",run,None,execute=stub_executor([])))
    assert not any(A in str(path) for _,path in calls)
    guard=root/"working"/guide.PUBLISHING
    first=next(i for i,(kind,_) in enumerate(calls) if kind=="link")
    last=max(i for i,(kind,_) in enumerate(calls) if kind=="link")
    assert ("dir",guard) in calls[:first]
    assert ("file",root/"metadata"/f"calibration_{B}.json") in calls[:first]
    assert ("dir",root/"completed") in calls[:first]
    for _,target in guide.task_lake_products(root,B):
        assert ("dir",target.parent) in calls[last+1:]
    assert calls[-1]==("dir",root/"working")
    assert not guard.exists()


@pytest.mark.parametrize("barrier",["file","lake_directory"])
def test_failed_sync_keeps_interrupted_state(tmp_path,monkeypatch,barrier):
    root=guide.prepare_root(tmp_path/"station","1",True)
    run=dictionary(tmp_path)
    ready(root,A)
    original_file=guide.sync_file
    original_dir=guide.sync_directory
    def file(path):
        if barrier=="file" and Path(path).suffix==".parquet":
            raise OSError("Injected fsync error")
        original_file(path)
    def directory(path):
        if barrier=="lake_directory" and root/guide.TASK_LAKE in Path(path).parents:
            raise OSError("Injected fsync error")
        original_dir(path)
    monkeypatch.setattr(guide,"sync_file",file)
    monkeypatch.setattr(guide,"sync_directory",directory)
    with pytest.raises(OSError,match="Injected fsync"):
        list(guide.process_ready(root,"1",run,None,execute=stub_executor([])))
    assert (root/"working"/guide.PUBLISHING).is_dir()
    with pytest.raises(RuntimeError,match="Interrupted processing"):
        list(guide.process_ready(root,"1",run,None,execute=stub_executor([])))
    if barrier=="file":
        assert not list((root/guide.TASK_LAKE).rglob("*.parquet"))
        assert (root/"working"/A).is_dir()
    else:
        assert (root/"completed"/A).is_dir()


def test_publication_missing_calibration_does_not_archive(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    run=dictionary(tmp_path)
    ready(root,A)
    stub=stub_executor([])
    def execute(argv):
        stub(argv)
        if guide.NAMES.index(Path(argv[1]).stem)==4:
            (root/"metadata"/f"calibration_{A}.json").unlink()
    with pytest.raises(RuntimeError,match="Missing or invalid completed product"):
        list(guide.process_ready(root,"1",run,None,execute=execute))
    assert not list((root/guide.TASK_LAKE).rglob("*.parquet"))
    assert (root/"working"/A).is_dir()


def test_disk_reserve_refuses_claim_before_task_execution(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    class Full:
        f_bavail=0
        f_frsize=4096
        f_files=100
        f_favail=1
    monkeypatch.setattr(guide.os,"statvfs",lambda path:Full())
    calls=[]
    with pytest.raises(OSError,match="Insufficient free space"):
        list(guide.process_ready(root,"1",dictionary(tmp_path),None,
                                  execute=stub_executor(calls),minimum_free_bytes=4096))
    assert not calls
    assert (root/"inbox"/f"{A}.dat").is_file()
    assert not list((root/"working").iterdir())


def test_disk_reserve_refuses_no_free_inodes(tmp_path,monkeypatch):
    class Full:
        f_bavail=1000
        f_frsize=4096
        f_files=100
        f_favail=0
    monkeypatch.setattr(guide.os,"statvfs",lambda path:Full())
    with pytest.raises(OSError,match="No free inodes"):
        guide.require_free_space(tmp_path,4096)


def test_station_filesystem_mismatch_refused_before_claim(tmp_path,monkeypatch):
    from types import SimpleNamespace
    root=guide.prepare_root(tmp_path/"station","1",True)
    original=Path.stat
    def device(path,*args,**kwargs):
        info=original(path,*args,**kwargs)
        if path==root/"metadata":
            return SimpleNamespace(st_dev=info.st_dev+1)
        return info
    monkeypatch.setattr(Path,"stat",device)
    with pytest.raises(OSError,match="one filesystem"):
        guide.require_single_filesystem(root)


def test_initialization_reserve_checked_before_root_creation(tmp_path,monkeypatch):
    root=tmp_path/"station"
    def fail(path,reserve):
        assert path==tmp_path and reserve==4096
        raise OSError("Insufficient free space")
    monkeypatch.setattr(guide,"require_free_space",fail)
    monkeypatch.setattr(sys,"argv",["guide","-s","1","--root",str(root),"--initialize",
                                  "--minimum-free-bytes","4096"])
    with pytest.raises(OSError,match="Insufficient free space"):
        guide.main()
    assert not root.exists()


def test_active_retention_undefined_and_mask_validation():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import active_retention_fraction
    for task,(width,dtype) in enumerate(zip((64,32,16,4,1),
                                           (np.uint64,np.uint32,np.uint16,np.uint8,np.uint8))):
        prefix=f"activity_{width}bit"
        def frame(pre,condition,pos):
            return pd.DataFrame({prefix+"_pre":np.array(pre,dtype=dtype),
                                 prefix+"_filter":np.array(condition,dtype=dtype),
                                 prefix+"_pos":np.array(pos,dtype=dtype)})
        assert np.isnan(active_retention_fraction(frame([],[],[]),task))
        assert np.isnan(active_retention_fraction(frame([0],[0],[0]),task))
        high=1<<(width-1)
        assert active_retention_fraction(frame([high],[high],[high]),task)==1.
        assert active_retention_fraction(frame([high],[0],[0]),task)==0.
        with pytest.raises(ValueError,match="transition"):
            active_retention_fraction(frame([0],[high],[high]),task)
        if width<8:
            with pytest.raises(ValueError,match="reserved"):
                active_retention_fraction(frame([1<<width],[0],[0]),task)


def test_execution_metadata_upgrade_preserves_history(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    path=root/"metadata/task_2.csv"
    old=[["acquisition","execution_date","completion_fraction"],
         ["historical","2026-01-01T00:00:00+00:00","0.0"],
         ["historical","2026-01-01T00:00:00+00:00","1.0"]]
    with path.open("w",newline="") as stream:
        csv.writer(stream).writerows(old)
    ready(root,A)
    assert len(list(guide.process_ready(root,"1",dictionary(tmp_path),None,
                                      execute=stub_executor([]))))==1
    with path.open(newline="") as stream:
        rows=list(csv.reader(stream))
    assert tuple(rows[0])==guide.STATUS_FIELDS
    assert rows[1:3]==[row+[""] for row in old[1:]]
    assert rows[3][-1]==""
    assert float(rows[4][-1])==pytest.approx(2/3)
    before=path.read_bytes(),path.stat().st_ino
    guide.ensure_status_schema(root,2)
    assert (path.read_bytes(),path.stat().st_ino)==before


def test_bad_execution_metadata_prevents_claim_without_rewrite(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    path=root/"metadata/task_2.csv"
    original=b"acquisition,execution_date,completion_fraction\\nmalformed,row\\n".replace(b"\\n",b"\n")
    path.write_bytes(original)
    ready(root,A)
    with pytest.raises(ValueError,match="Malformed historical"):
        list(guide.process_ready(root,"1",dictionary(tmp_path),None,execute=stub_executor([])))
    assert path.read_bytes()==original
    assert (root/"inbox"/f"{A}.dat").is_file()
    assert not list((root/"working").iterdir())


def test_opt_in_deferral_preserves_raw_and_continues(tmp_path):
    import subprocess
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A,B)
    cfg=policy(tmp_path,1)
    cfg.write_text(cfg.read_text()+"defer_insufficient_calibration: true\n")
    run=dictionary(tmp_path)
    calls=[]
    stub=stub_executor(calls)
    def execute(argv):
        if Path(argv[1]).stem==guide.NAMES[2] and A in str(argv):
            raise subprocess.CalledProcessError(guide.INSUFFICIENT_TIMING_EXIT,argv)
        stub(argv)
    targets=list(guide.process_ready(root,"1",run,None,max_files=2,
                                   step1_config=cfg,execute=execute))
    assert [p.stem for p in targets]==["fitted_"+B]
    work=root/"deferred"/A
    assert (work/f"{A}.dat").read_bytes()==A.encode()
    assert (work/"task1"/f"cleaned_{A}.parquet").is_file()
    assert (work/"deferral.json").is_file()
    assert not list((root/"working").iterdir())
    assert not (root/"metadata"/f"calibration_{A}.json").exists()
    assert len(list((root/guide.TASK_LAKE).rglob("*.parquet")))==8
    guide.validate_completed_lake(root,"1")
    ready(root,A.replace("mi01","mi0I"))
    with pytest.raises(FileExistsError,match="deferred"):
        guide.choose_group(root,"1",1,2.,1)


def test_timing_deferral_requires_explicit_policy(tmp_path):
    import subprocess
    root=guide.prepare_root(tmp_path/"station","1",True)
    ready(root,A)
    cfg=policy(tmp_path,1)
    run=dictionary(tmp_path)
    stub=stub_executor([])
    def execute(argv):
        if Path(argv[1]).stem==guide.NAMES[2]:
            raise subprocess.CalledProcessError(guide.INSUFFICIENT_TIMING_EXIT,argv)
        stub(argv)
    with pytest.raises(subprocess.CalledProcessError):
        list(guide.process_ready(root,"1",run,None,step1_config=cfg,execute=execute))
    assert (root/"working"/A).is_dir()
    assert not (root/"deferred").exists()
