"""STEP 9 must ignore obsolete cached prefixes during automatic selection."""
import pandas as pd
import pytest
from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_9 import step_9_threshold_to_trigger as step9

def row(first=11, done=0, step9_id=1):
    return {"done": done, **{f"step_{i}_id":first if i==1 else 1 for i in range(1,9)},
            "step_9_id":step9_id}

def test_pending_prefix_excludes_retired_and_incomplete_rows():
    mesh=pd.DataFrame([row(1,1),row(11),row(12,0,None)])
    assert step9._pending_trigger_prefixes(mesh)=={"SIM_RUN_011_001_001_001_001_001_001_001"}

def test_full_mesh_without_pending_rows_does_not_fallback():
    assert step9._pending_trigger_prefixes(pd.DataFrame([row(1,1)]))==set()

def test_standalone_configuration_preserved():
    assert step9._pending_trigger_prefixes(pd.DataFrame({"trigger_c1":["12"]})) is None

def test_invalid_done_value_fails_closed():
    with pytest.raises(ValueError):
        step9._pending_trigger_prefixes(pd.DataFrame([row(11,"invalid")]))

def test_automatic_selection_skips_old_input_before_reading(tmp_path,monkeypatch):
    inputs=tmp_path/"input"
    old=inputs/"SIM_RUN_001_001_001_001_001_001_001_001"
    new=inputs/"SIM_RUN_011_001_001_001_001_001_001_001"
    for p in (old,new):
        p.mkdir(parents=True)
        (p/"step_8_chunks.chunks.json").touch()
    mesh=pd.DataFrame([row(11)])
    runtime={"input_dir":str(inputs),"output_dir":str(tmp_path/"out"),
             "input_sim_run":"latest","input_glob":"**/step_8_chunks.chunks.json"}
    monkeypatch.setattr(step9,"load_step_configs",lambda *a: ({},runtime,runtime,None))
    monkeypatch.setattr(step9,"resolve_param_mesh",lambda *a: (mesh,tmp_path/"mesh.csv"))
    seen=[]
    def read(path,*args):
        seen.append(path.parent.name)
        assert path.parent==new
        return iter(()),{},True
    monkeypatch.setattr(step9,"iter_input_frames",read)
    monkeypatch.setattr(step9,"extract_step_id_chain",lambda meta:["011"]+["001"]*7)
    monkeypatch.setattr(step9,"_resolve_trigger_configuration",lambda *a: (["12","23","34","13"],"param_mesh","001"))
    monkeypatch.setattr(step9,"select_next_step_id",lambda *a:None)
    monkeypatch.setattr(step9.sys,"argv",["step9","--no-plots"])
    step9.main()
    assert seen==[new.name]
