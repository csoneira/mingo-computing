"""Operational tests of the minimal isolated acquisition runner."""
import csv
import importlib.util
import json
from pathlib import Path
import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("guide_essential",HERE/"guide_essential.py")
guide=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)


def test_claim_and_status_are_minimal_and_idempotent(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    work=guide.choose_work(root,"1")
    assert not dat.exists()
    assert (work/dat.name).read_bytes()==b"ready"
    assert guide.choose_work(root,"1")==work
    guide.record_status(root,0,work.name,0.,"2026-12-08T00:00:00+00:00")
    guide.record_status(root,0,work.name,1.)
    with (root/"metadata/task_0.csv").open() as f:
        rows=list(csv.DictReader(f))
    assert rows==[{"acquisition":work.name,"execution_date":"2026-12-08T00:00:00+00:00","completion_fraction":"1.0"}]
    with pytest.raises(ValueError,match="identity mismatch"):
        guide.prepare_root(root,"0")


def test_failed_task_retains_original_and_records_failure(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    def fail(argv):
        raise RuntimeError("injected failure")
    with pytest.raises(RuntimeError,match="injected failure"):
        guide.process_one(root,"1",None,None,execute=fail)
    work=root/"working"/dat.stem
    assert (work/dat.name).read_bytes()==b"ready"
    assert not list((root/"completed").iterdir())
    with (root/"metadata/task_0.csv").open() as f:
        assert list(csv.DictReader(f))[0]["completion_fraction"]=="-1.0"


def test_incomplete_stage_is_not_replayed(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    work=guide.choose_work(root,"1")
    (work/"task0").mkdir()
    def fail(argv):
        pytest.fail("Incomplete stage must not be silently overwritten")
    with pytest.raises(FileNotFoundError):
        guide.process_one(root,"1",None,None,execute=fail)


def test_empty_queue_and_wrong_station(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    (root/"inbox/mi0226317171353.dat").write_bytes(b"other station")
    assert guide.choose_work(root,"1") is None


def stub_executor(root,monkeypatch,*,tamper_earlier=False,fail_task=None):
    calls=[]
    def execute(argv):
        task=guide.NAMES.index(Path(argv[1]).stem)
        calls.append(task)
        if fail_task is not None and task==fail_task[0] and len(calls)==fail_task[1]:
            raise RuntimeError("injected interruption before stage output")
        source=Path(argv[argv.index("--input-file")+1])
        acquisition=(source.stem if task==0 else source.stem.removeprefix(guide.PREFIX[task-1]+"_"))
        marker={"contract":guide.CONTRACT,"task":task,
                "generation_id":f"{acquisition}:g{task}","input":str(source),
                "input_sha256":guide.sha256_file(source),"rows":{"coincidence":2},
                "upstream_generation_id":f"{acquisition}:g{task-1}",
                "config":{},"geometry":{},"calibration":{}}
        name=f"{guide.PREFIX[task]}_{acquisition}.parquet"
        marker["output"]=name
        if task<4:
            directory=Path(argv[argv.index("--output-dir")+1])
            directory.mkdir()
            (directory/name).write_bytes(f"stage {task}".encode())
            if task==0:
                for prefix in ("selftrigger_raw","auxiliary"):
                    (directory/f"{prefix}_{acquisition}.parquet").write_bytes(b"raw")
            guide.write_json(directory/"complete.json",marker)
        else:
            lake=root/"lake"
            flag="--append-scratch-lake-root" if lake.exists() else "--scratch-lake-root"
            assert argv[-2:]==[flag,str(lake)]
            directory=lake/"FITTED_LAKE"
            directory.mkdir(parents=True,exist_ok=True)
            target=directory/name
            target.write_bytes(b"fitted")
            guide.write_json(guide.fitted_manifest_path(target),marker)
            if tamper_earlier:
                (root/"working"/acquisition/"task1"/f"cleaned_{acquisition}.parquet").write_bytes(b"changed after consumption")

    monkeypatch.setattr(guide,"require_scratch_lake",lambda *args: None)
    monkeypatch.setattr(guide,"validate_fitted_product",
        lambda target: (range(2),json.loads(guide.fitted_manifest_path(target).read_text())))
    return calls,execute


@pytest.mark.parametrize("tamper_earlier",[False,True])
def test_archive_input_lineage_survives_rename_and_relocation(tmp_path, monkeypatch, tamper_earlier):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    acquisition=dat.stem
    calls,execute=stub_executor(root,monkeypatch,tamper_earlier=tamper_earlier)
    if tamper_earlier:
        with pytest.raises(ValueError,match="input changed"):
            guide.process_one(root,"1",None,None,execute=execute)
        assert not list((root/"completed").iterdir())
        assert not (root/"working"/acquisition/"complete.json").exists()
        assert calls==list(range(5))
        return
    target=guide.process_one(root,"1",None,None,execute=execute)
    assert calls==list(range(5))
    assert target.is_file()
    archive=root/"completed"/acquisition
    inputs=guide.verify_archived_inputs(root,acquisition)
    assert len(inputs)==5 and all(path.is_file() for path in inputs)
    assert inputs[0]==archive/dat.name
    assert inputs[-1]==archive/"task3"/f"listed_{acquisition}.parquet"
    fitted_manifest=json.loads(guide.fitted_manifest_path(target).read_text())
    assert not Path(fitted_manifest["input"]).exists()
    assert fitted_manifest["input_sha256"]==guide.sha256_file(inputs[-1])
    assert guide.process_one(root,"1",None,None,execute=execute) is None
    assert calls==list(range(5))
    moved=root.rename(tmp_path/"relocated")
    resolved=guide.verify_archived_inputs(moved,acquisition)
    assert resolved[-1].read_bytes()==b"stage 3"
    resolved[-1].write_bytes(b"changed")
    with pytest.raises(ValueError,match="input changed"):
        guide.verify_archived_inputs(moved,acquisition)


@pytest.mark.parametrize("recorded_hash",[None,"wrong"])
def test_resume_rejects_unbound_or_changed_input(tmp_path, recorded_hash):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    work=guide.choose_work(root,"1")
    output=work/"task0"
    output.mkdir()
    guide.write_json(output/"complete.json",{"contract":guide.CONTRACT,
        "input":str(work/dat.name),"input_sha256":recorded_hash})
    def fail(argv):
        pytest.fail("Existing unbound stage must not be re-executed")
    with pytest.raises(ValueError,match="stage input content identity"):
        guide.process_one(root,"1",None,None,execute=fail)
    assert (work/dat.name).read_bytes()==b"ready"
    assert not list((root/"completed").iterdir())


def test_bounded_batch_preserves_independent_acquisitions(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    names=["mi0126317171353","mi0126317181353","mi0126317191353"]
    names.append("mi0126317201353")
    for name in reversed(names):
        (root/"inbox"/(name+".dat")).write_bytes(name.encode())
    (root/"inbox/mi0226317171353.dat").write_bytes(b"other station")
    (root/"inbox/mi0126317000000.dat.part").write_bytes(b"not ready")
    calls,execute=stub_executor(root,monkeypatch)
    first,second,third,fourth=names
    def snapshot(name):
        archive=root/"completed"/name
        lake=root/"lake/FITTED_LAKE"
        paths=[p for p in archive.rglob("*") if p.is_file()]
        paths.extend([lake/f"fitted_{name}.parquet",
                      lake/f"fitted_{name}.complete.json",
                      root/"metadata"/f"calibration_{name}.json"])
        return {p:guide.sha256_file(p) for p in paths}
    batch=guide.process_ready(root,"1",None,None,max_files=2,execute=execute)
    assert next(batch).stem=="fitted_"+first
    before=snapshot(first)
    assert next(batch).stem=="fitted_"+second
    with pytest.raises(StopIteration):
        next(batch)
    assert calls==list(range(5))*2
    assert (root/"inbox"/(third+".dat")).is_file()
    assert before==snapshot(first)
    assert len(guide.verify_archived_inputs(root,first))==5
    assert len(guide.verify_archived_inputs(root,second))==5
    for task in range(5):
        with (root/"metadata"/f"task_{task}.csv").open() as f:
            rows=list(csv.DictReader(f))
        assert [row["acquisition"] for row in rows]==names[:2]
        assert all(row["completion_fraction"]=="1.0" for row in rows)
    # Omit max_files: exactly one independent acquisition, as before.
    assert [p.stem for p in guide.process_ready(root,"1",None,None,execute=execute)]==["fitted_"+third]
    assert (root/"inbox"/(fourth+".dat")).is_file()
    assert [p.stem for p in guide.process_ready(root,"1",None,None,max_files=5,execute=execute)]==["fitted_"+fourth]
    assert list(guide.process_ready(root,"1",None,None,max_files=5,execute=execute))==[]
    assert calls==list(range(5))*4
    assert before==snapshot(first)
    assert not list((root/"working").iterdir())
    assert sorted(p.name for p in (root/"inbox").iterdir())==[
        "mi0126317000000.dat.part","mi0226317171353.dat"]


def test_batch_stops_on_failure_and_resumes_completed_stages(tmp_path,monkeypatch):
    root=guide.prepare_root(tmp_path/"station","1",True)
    names=["mi0126317171353","mi0126317181353","mi0126317191353"]
    for name in names:
        (root/"inbox"/(name+".dat")).write_bytes(name.encode())
    calls,execute=stub_executor(root,monkeypatch,fail_task=(2,8))
    batch=guide.process_ready(root,"1",None,None,max_files=3,execute=execute)
    assert next(batch).stem=="fitted_"+names[0]
    with pytest.raises(RuntimeError,match="injected interruption"):
        next(batch)
    assert calls==[0,1,2,3,4,0,1,2]
    work=root/"working"/names[1]
    prior={p:guide.sha256_file(p) for p in work.rglob("*") if p.is_file()}
    assert (root/"inbox"/(names[2]+".dat")).is_file()
    with (root/"metadata/task_2.csv").open() as f:
        assert [row["completion_fraction"] for row in csv.DictReader(f)]==["1.0","-1.0"]
    # No partial stage exists, so only the unstarted output stage and its
    # successors run. Existing completed products are not reconstructed.
    assert [p.stem for p in guide.process_ready(root,"1",None,None,max_files=2,execute=execute)]==[
        "fitted_"+names[1],"fitted_"+names[2]]
    assert calls==[0,1,2,3,4,0,1,2,2,3,4,0,1,2,3,4]
    archive=root/"completed"/names[1]
    assert all(guide.sha256_file(archive/p.relative_to(work))==digest
               for p,digest in prior.items())
    for task in range(5):
        with (root/"metadata"/f"task_{task}.csv").open() as f:
            rows=list(csv.DictReader(f))
        assert [row["acquisition"] for row in rows]==names
        assert all(row["completion_fraction"]=="1.0" for row in rows)


@pytest.mark.parametrize("entry",["completed","parquet","manifest"])
def test_duplicate_or_incomplete_publication_not_claimed(tmp_path,entry):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    if entry=="completed":
        (root/"completed"/dat.stem).mkdir()
    else:
        lake=root/"lake/FITTED_LAKE"
        lake.mkdir(parents=True)
        target=lake/f"fitted_{dat.stem}.parquet"
        (target if entry=="parquet" else guide.fitted_manifest_path(target)).write_bytes(b"existing")
    with pytest.raises(FileExistsError,match="already published or incomplete"):
        guide.choose_work(root,"1")
    assert dat.read_bytes()==b"ready"
    assert not list((root/"working").iterdir())


def test_nonpositive_batch_limit_rejected(tmp_path):
    with pytest.raises(ValueError,match="positive"):
        list(guide.process_ready(tmp_path,"1",None,None,max_files=0))


def test_working_source_symlink_rejected(tmp_path):
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    work=guide.choose_work(root,"1")
    source=work/dat.name
    outside=tmp_path/"outside.dat"
    source.rename(outside)
    source.symlink_to(outside)
    with pytest.raises(ValueError,match="Incomplete input claim"):
        guide.choose_work(root,"1")
    assert outside.read_bytes()==b"ready"


def test_main_keeps_station_lock_for_batch(tmp_path,monkeypatch):
    import fcntl
    import sys

    root=guide.prepare_root(tmp_path/"station","1",True)
    dictionary=tmp_path/"run.csv"
    dictionary.touch()
    monkeypatch.setattr(guide,"get_repo_root",lambda: guide.CHECKOUT)
    monkeypatch.setattr(sys,"argv",["guide","-s","1","--root",str(root),
        "--run-config",str(dictionary),"--max-files","2"])
    calls=[]
    def batch(root_arg,station,config,registry,max_files):
        assert (root_arg,station,config,registry,max_files)==(root,"1",dictionary,None,2)
        for i in range(2):
            with (root/".step1.lock").open("a") as other:
                with pytest.raises(BlockingIOError):
                    fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
            calls.append(i)
            yield root/f"fitted_{i}.parquet"
    monkeypatch.setattr(guide,"process_ready",batch)
    with (root/".step1.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        guide.main()
        assert calls==[]
    guide.main()
    assert calls==[0,1]
    with (root/".step1.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_tracked_join_policy_default():
    assert guide.load_join_policy(guide.STEP1_CONFIG)==(1,2.0)


def test_join_policy_reads_central_values(tmp_path):
    path=tmp_path/"config_step_1.yaml"
    path.write_text("joined_analysis_files: 3\njoined_analysis_time_tolerance_hours: 1.5\n")
    assert guide.load_join_policy(path)==(3,1.5)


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
        guide.load_join_policy(path)


def test_unsupported_joint_mode_fails_before_claim(tmp_path,monkeypatch,capsys):
    import sys
    root=guide.prepare_root(tmp_path/"station","1",True)
    dat=root/"inbox/mi0126317171353.dat"
    dat.write_bytes(b"ready")
    dictionary=tmp_path/"run.csv"
    dictionary.touch()
    policy=tmp_path/"config_step_1.yaml"
    policy.write_text("joined_analysis_files: 2\njoined_analysis_time_tolerance_hours: 2\n")
    monkeypatch.setattr(guide,"STEP1_CONFIG",policy)
    monkeypatch.setattr(guide,"get_repo_root",lambda: guide.CHECKOUT)
    monkeypatch.setattr(sys,"argv",["guide","-s","1","--root",str(root),
        "--run-config",str(dictionary),"--max-files","2"])
    with pytest.raises(SystemExit) as exc:
        guide.main()
    assert exc.value.code==2
    assert "Joint reconstruction is not implemented" in capsys.readouterr().err
    assert dat.read_bytes()==b"ready"
    assert not list((root/"working").iterdir())
    assert not list((root/"metadata").iterdir())
    assert not (root/".step1.lock").exists()
