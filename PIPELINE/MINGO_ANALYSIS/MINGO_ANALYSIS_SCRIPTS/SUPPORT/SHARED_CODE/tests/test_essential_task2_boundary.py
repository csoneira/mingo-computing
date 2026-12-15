"""Task 2 configuration/geometry/strict-reader boundary tests."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task2_config import load_config


def test_active_station1_configuration():
    scripts=Path(__file__).resolve().parents[3]
    config=load_config(scripts/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2","1")
    assert config["charge_bounds"]["channel"]==[65.,100000.]
    assert config["raw_tsum_bounds"]==[-180.,-70.]
    assert config["tdif"]["fit_topology"]["plane_combination"]==["1111","1110","0111","1101","1011"]
    assert config["tdif"]["relative_threshold"]==0.1
    assert config["tdif"]["absolute_threshold"]==1.0
    assert config["post_tdif"]==[-1.5,1.5]
    assert config["post_qtdif"]==[-4.,4.]
    assert config["qfb"]["degree"]==4 and config["qtdif"]["degree"]==1
    assert config["relation_limits"]["same_strip"]["q_sum_sum_left"]==-20
    assert config["relation_limits"]["same_plane"]["q_sum_sum_left"]==10
    assert config["relation_limits"]["any"]["q_sum_dif_threshold"]==240
    assert config["gate_limits"]["qsum"]==[-1000.,100000.]
    assert config["geometry_constants"]["tdiff_to_x"]==pytest.approx(199.8616388,rel=1e-8)


def test_entrypoint_import_safe_and_geometry_missing_fails(tmp_path):
    scripts=Path(__file__).resolve().parents[3]
    path=scripts/"STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py"
    spec=importlib.util.spec_from_file_location("essential_task2_entry",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(ValueError,match="requires --run-config"):
        module.resolve_geometry("mi0126317171353","1",None,None,{})
    with pytest.raises(ValueError,match="requires --simulation-registry"):
        module.resolve_geometry("mi0026317171353","0",None,None,{})
    with pytest.raises(ValueError,match="Require cleaned_"):
        module.load_data(tmp_path/"raw_mi01.parquet","1")


def test_run_dictionary_geometry_and_provenance(tmp_path):
    scripts=Path(__file__).resolve().parents[3]
    path=scripts/"STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py"
    spec=importlib.util.spec_from_file_location("essential_task2_geometry",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    run=tmp_path/"input_file_mingo01.csv"
    run.write_text("test run dictionary\nconf,start,end,P1,P2,P3,P4\n16,2026-01-01,2026-12-07,0,150,300,450\n17,2026-12-07,2026-12-31,10,100,200,430\n",encoding="utf-8")
    geometry,identity=module.resolve_geometry("mi0126341100000","1",pd.read_csv(run,skiprows=1),None,
        {"y_mm":[[0,30,60,90]]*4,"c_mm_ns":300.,"tdiff_to_x":200.})
    assert geometry["z_mm"]==[0.,90.,190.,420.]
    assert identity=="17"


@pytest.mark.parametrize("station", ["0","1","2","3","4"])
def test_explicit_relation_policy_all_stations(station):
    scripts=Path(__file__).resolve().parents[3]
    config=load_config(scripts/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2",station)
    tlo,thi=(-220,-60) if station=="0" else (-200,-90)
    def row(qlo,qhi,qd,qs,dd,td,ts,tt):
        return dict(q_sum_sum_left=qlo,q_sum_sum_right=qhi,q_sum_dif_threshold=qd,
                    q_dif_sum_threshold=qs,q_dif_dif_threshold=dd,
                    t_sum_sum_left=tlo,t_sum_sum_right=thi,t_sum_dif_threshold=td,
                    t_dif_sum_threshold=ts,t_dif_dif_threshold=tt)
    assert config["relation_limits"] == {
        "same_strip":row(-20,650 if station=="0" else 300,0,10,0,0,2,0),
        "same_plane":row(10,50,10,40,40,5,2,2),
        "any":row(-5,400 if station=="0" else 300,320 if station=="0" else 240,40,40,5,2,2),
    }


def test_explicit_relation_policy_rejects_missing_limit():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task2_config import _relation_limits
    with pytest.raises(ValueError,match="Missing explicit relation limit"):
        _relation_limits({"essential_require_explicit_relations":True,
                          "Q_sum_left_cal":-20})
