#!/usr/bin/env python3

"""Regression tests for STEP_0 station/date-range geometry selection."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.selection_config import extract_selection


def _load_step0_module():
    root = Path(__file__).resolve().parents[1]
    module_path = root / "STEP_0" / "step_0_setup_to_blank.py"
    spec = importlib.util.spec_from_file_location("step0_module", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _write_station_config(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "ignored,ignored,ignored,ignored,ignored,ignored,ignored,ignored,"
        "ignored,ignored,ignored,ignored\n"
    )
    columns = "station,conf,start,end,P1,P2,P3,P4,C1,C2,C3,C4\n"
    payload = []
    for row in rows:
        payload.append(
            ",".join(
                str(row[col])
                for col in ("station", "conf", "start", "end", "P1", "P2", "P3", "P4", "C1", "C2", "C3", "C4")
            )
        )
    path.write_text(header + columns + "\n".join(payload) + "\n", encoding="utf-8")


def test_step0_geometry_adaptation_uses_station_specific_date_ranges(tmp_path: Path) -> None:
    step0 = _load_step0_module()
    station_root = tmp_path / "ONLINE_RUN_DICTIONARY"
    _write_station_config(
        station_root / "STATION_1" / "input_file_mingo01.csv",
        [
            {
                "station": 1,
                "conf": 12,
                "start": "2024-04-24",
                "end": "2024-09-16",
                "P1": 0,
                "P2": 100,
                "P3": 200,
                "P4": 400,
                "C1": 12,
                "C2": 23,
                "C3": 34,
                "C4": 13,
            },
            {
                "station": 1,
                "conf": 13,
                "start": "2024-09-16",
                "end": "2024-11-01",
                "P1": 0,
                "P2": 65,
                "P3": 130,
                "P4": 195,
                "C1": 12,
                "C2": 23,
                "C3": 34,
                "C4": 13,
            },
            {
                "station": 1,
                "conf": 14,
                "start": "2024-11-01",
                "end": "2025-02-17",
                "P1": 0,
                "P2": 145,
                "P3": 290,
                "P4": 435,
                "C1": 12,
                "C2": 23,
                "C3": 34,
                "C4": 13,
            },
        ],
    )

    station_files = step0.list_station_config_files(station_root)
    selection = extract_selection(
        {
            "selection": {
                "stations": [0, 1],
                "date_ranges": [
                    {
                        "stations": [1],
                        "start": "2024-09-17",
                        "end": "2024-10-05",
                    }
                ],
            }
        }
    )

    selected_station_ids = step0._selected_station_ids_for_z_adaptation(station_files, selection)
    geometry_rows = step0._collect_geometry_trigger_rows(
        station_files,
        selected_station_ids=selected_station_ids,
        selection=selection,
    )

    assert selected_station_ids == [1]
    assert geometry_rows.to_dict("records") == [
        {"P1": 0, "P2": 65, "P3": 130, "P4": 195, "C1": "12", "C2": "23", "C3": "34", "C4": "13"}
    ]


def test_step0_reserves_leading_id_of_retained_downstream_runs(tmp_path: Path) -> None:
    step0 = _load_step0_module()
    # The upstream STEP_1_TO_2 directory has already been pruned.
    (tmp_path / "STEP_2_TO_3" / "SIM_RUN_004_001").mkdir(parents=True)
    (tmp_path / "STEP_10_TO_FINAL" /
     "SIM_RUN_027_001_001_001_001_001_001_001_001_001").mkdir(parents=True)
    # Ignore unrelated directories, regular files and malformed IDs.
    (tmp_path / "unrelated" / "SIM_RUN_099").mkdir(parents=True)
    (tmp_path / "STEP_10_TO_FINAL" / "SIM_RUN_999").touch()
    (tmp_path / "STEP_10_TO_FINAL" / "SIM_RUN_inf_001").mkdir()
    (tmp_path / "STEP_10_TO_FINAL" / "SIM_RUN_99.5_001").mkdir()
    assert step0._max_existing_step1_id(tmp_path) == 27


def test_step0_new_mesh_id_does_not_alias_pruned_upstream_lineage(tmp_path: Path) -> None:
    import pandas as pd

    step0 = _load_step0_module()
    (tmp_path / "STEP_10_TO_FINAL" /
     "SIM_RUN_007_001_001_001_001_001_001_001_001_001").mkdir(parents=True)
    common = dict(
        cos_n=2.0, n_tracks=1000, z_p1=0.0, z_p2=65.0,
        z_p3=130.0, z_p4=195.0, eff_p1=0.9, eff_p2=0.9,
        eff_p3=0.9, eff_p4=0.9, trigger_c1="12", trigger_c2="23",
        trigger_c3="34", trigger_c4="13",
    )
    mesh = pd.DataFrame([
        dict(common, flux_cm2_min=1.5, step_1_id="002"),
        dict(common, flux_cm2_min=2.1, step_1_id=pd.NA),
        dict(common, flux_cm2_min=2.1, step_1_id=pd.NA),
        dict(common, flux_cm2_min=2.2, step_1_id=pd.NA),
    ])
    assigned = step0._assign_step_ids(mesh, intersteps_dir=tmp_path)
    assert assigned["step_1_id"].tolist() == ["002", "008", "008", "009"]
    assert assigned["flux_cm2_min"].tolist() == mesh["flux_cm2_min"].tolist()
    assert mesh.loc[0, "step_1_id"] == "002"
    assert pd.isna(mesh.loc[1, "step_1_id"])
