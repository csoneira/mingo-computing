"""Explicit physical configuration and simulation/wiring boundaries."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import load_physics,geometry_from_rows
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_simulation_config import simulation_geometry
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.COIN_TRIGGER.TASK_0 import script_0_acq_to_raw as task0
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ingest_step1 import validate_delivery_configuration


def test_common_physical_configuration():
    physics=load_physics()
    assert physics["c_mm_ns"]==299.792458
    assert physics["tdiff_to_x"]==0.666666667*299.792458
    assert physics["strip_length_mm"]==300.
    assert physics["y_mm"]==[[-113.5,-49.5,14.5,96.],[-96.,-14.5,49.5,113.5]]*2
    assert physics["widths_mm"]==[[63.,63.,63.,98.],[98.,63.,63.,63.]]*2


def test_simulation_uses_only_explicit_registry(tmp_path):
    name="mi0026317171353"
    registry=tmp_path/"registry.csv"
    pd.DataFrame({"file_name":[name+".dat"],"param_hash":["abc"],
                  **{f"z_plane_{i}":[v] for i,v in enumerate([10.,100.,200.,430.],1)}}).to_csv(registry,index=False)
    z,identity=simulation_geometry(registry,name)
    assert identity=="abc"
    np.testing.assert_array_equal(z,[10.,100.,200.,430.])
    with pytest.raises(ValueError,match="conflict"):
        simulation_geometry(registry,name,param_hash="wrong")
    with pytest.raises(ValueError,match="Missing"):
        simulation_geometry(registry,"mi0026317171354")
    # Historical DAT hash fallback consults only the explicitly supplied registry.
    source=tmp_path/"mi0026317171354.dat"
    source.write_text("# param_hash=abc\n")
    z,identity=simulation_geometry(registry,source.stem,dat_path=source)
    assert identity=="abc"


def test_station2_wiring_uses_same_filename_configuration(tmp_path):
    run=tmp_path/"run.csv"
    run.write_text("test run dictionary\nconf,start,end,P1,P2,P3,P4\n1,2026-01-01,2026-12-31,0,90,190,420\n")
    source=tmp_path/"mi0226317171353.dat"
    mapping=task0.raw_channel_rename_map()
    raw=pd.DataFrame({key:[float(i)] for i,key in enumerate(mapping)})
    raw["column_6"]=1
    mapped=task0.map_measurements(raw,"2",run,source)
    expected=raw.rename(columns={**mapping,"column_6":"acquisition_type"})
    for end in ("ef","eb"):
        for quantity in ("q","t"):
            a,b=(f"p4_s{s}_{end}_{quantity}" for s in (3,4))
            assert mapped[a].iloc[0]==expected[b].iloc[0]
            assert mapped[b].iloc[0]==expected[a].iloc[0]


@pytest.mark.parametrize("station", ["3", "4"])
def test_station34_sealed_ingress_configuration(tmp_path, station):
    run=tmp_path/"run.csv"
    run.write_text("test run dictionary\nconf,start,end,P1,P2,P3,P4\n"
                   "1,2026-01-01,2026-12-31,0,90,190,420\n")
    source=tmp_path/f"mi0{station}26317171353.dat"
    source.write_bytes(b"sealed fixture")
    validate_delivery_configuration(source,station,run,None)


def test_simulation_filename_and_dat_header_must_agree(tmp_path):
    name="mi0026317171353"
    source=tmp_path/(name+".dat")
    registry=tmp_path/"registry.csv"
    pd.DataFrame({"file_name":[source.name],"param_hash":["abc"],
                  **{f"z_plane_{i}":[v] for i,v in enumerate([0.,90.,190.,420.],1)}}).to_csv(registry,index=False)
    for header in ("# param_hash=abc\n","1 2 3\n"):
        source.write_text(header)
        _,identity=simulation_geometry(registry,name,dat_path=source)
        assert identity=="abc"
    source.write_text("# param_hash=wrong\n")
    with pytest.raises(ValueError,match="DAT/hash conflict"):
        simulation_geometry(registry,name,dat_path=source)
    source.write_text("# param_hash=\n")
    with pytest.raises(ValueError,match="Empty simulation"):
        simulation_geometry(registry,name,dat_path=source)


@pytest.mark.parametrize("station", ["0", "1", "2", "3", "4"])
def test_scientific_configuration_is_independent_of_directory_depth(tmp_path, monkeypatch, station):
    """Relocating the exact task inputs must not change numerical settings."""
    from pathlib import Path
    from shutil import copytree
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import PHYSICS_CONFIG
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import (
        essential_task2_config, essential_task3_config, essential_task4_config,
    )

    physics = load_physics(PHYSICS_CONFIG)
    loaders = (
        (2, essential_task2_config.load_config, (PHYSICS_CONFIG,)),
        (3, essential_task3_config.load_config, ()),
        (4, essential_task4_config.load_config, (physics,)),
    )
    monkeypatch.chdir(tmp_path)
    for task, load, extra in loaders:
        name = f"TASK_{task}"
        source = PHYSICS_CONFIG.parent / name
        copytree(source, tmp_path / name)
        expected = load(source, station, *extra)
        # A one-component relative directory used to raise IndexError.
        assert load(Path(name), station, *extra) == expected
