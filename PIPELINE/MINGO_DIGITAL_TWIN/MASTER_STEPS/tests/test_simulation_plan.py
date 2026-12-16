"""Pure planning: immutable snapshots, explicit sharing, no legacy identity."""
import copy
import json

import pytest

from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED import simulation_plan


def spec():
    row = {
        "cos_n": 2, "flux_cm2_min": 1.5, "n_tracks": 1000,
        **{f"z_p{i}": 65 * (i - 1) for i in range(1, 5)},
        **{f"eff_p{i}": .9 for i in range(1, 5)},
        **dict(zip((f"trigger_c{i}" for i in range(1, 5)), ["12", "23", "34", "13"])),
        "step_1_id": "001", "param_set_id": "", "done": 0,
    }
    configs = {str(i): {} for i in range(1, 11)}
    configs["1"] = {"flux_cm2_min": "random", "cos_n": "random", "chunk_rows": 100}
    configs["2"] = {"z_positions": "random", "normalize_to_first_plane": True}
    configs["3"] = {"efficiencies": "random"}
    return {
        "batch_id": "batch-A", "implementation_id": "code-and-environment-A",
        "master_seed": 123, "stage_configs": configs,
        "requests": [{"request_id": "A", "row": row, "share_group": "population"}],
    }


def plan(s):
    return json.loads(simulation_plan.build_plan(**s))


def chain(p, request):
    node_id = p["targets"][request]
    result = []
    while node_id is not None:
        result.append(node_id)
        node_id = p["nodes"][node_id]["parent_node_id"]
    return list(reversed(result))


def test_geometry_expansion_and_trigger_branch():
    s = spec()
    for name in ("B", "C", "D"):
        r = copy.deepcopy(s["requests"][0])
        r["request_id"] = name
        s["requests"].append(r)
    s["requests"][1]["row"]["z_p4"] = 220
    s["requests"][2]["row"]["eff_p1"] = .95
    s["requests"][3]["row"]["trigger_c4"] = "14"
    p = plan(s)
    a, b, c, d = (chain(p, name) for name in "ABCD")
    assert len(a) == 10
    assert a[:1] == b[:1] and a[1] != b[1]
    assert a[:2] == c[:2] and a[2] != c[2]
    assert a[:8] == d[:8] and a[8] != d[8]
    assert len(p["nodes"]) == 10 + 9 + 8 + 2


def test_private_replicates_and_batch_identity():
    s = spec()
    del s["requests"][0]["share_group"]
    other = copy.deepcopy(s["requests"][0])
    other["request_id"] = "B"
    s["requests"].append(other)
    p = plan(s)
    assert len(p["nodes"]) == 20
    assert chain(p, "A")[0] != chain(p, "B")[0]
    s["batch_id"] = "batch-B"
    assert not set(p["nodes"]) & set(plan(s)["nodes"])


def test_order_legacy_ids_and_snapshot():
    s = spec()
    second = copy.deepcopy(s["requests"][0])
    second["request_id"] = "B"
    s["requests"].append(second)
    original = simulation_plan.build_plan(**s)
    s["requests"].reverse()
    s["requests"][0]["row"]["step_1_id"] = "999"
    s["requests"][0]["row"]["param_set_id"] = 88
    assert simulation_plan.build_plan(**s) == original
    s["requests"][0]["row"]["flux_cm2_min"] = 2.0
    assert simulation_plan.build_plan(**s) != original
    assert json.loads(original)["targets"]["A"] == json.loads(original)["targets"]["B"]


@pytest.mark.parametrize("change", ["n_tracks", "fixed_setting", "code", "seed", "chunk"])
def test_changed_computation_invalidates_descendants(change):
    s = spec()
    before = plan(s)
    if change == "n_tracks":
        s["requests"][0]["row"]["n_tracks"] = 2000
    elif change == "fixed_setting":
        s["stage_configs"]["1"]["xlim_mm"] = 1300
    elif change == "code":
        s["implementation_id"] = "code-B"
    elif change == "seed":
        s["master_seed"] = 124
    else:
        s["stage_configs"]["1"]["chunk_rows"] = 200
    assert not set(before["nodes"]) & set(plan(s)["nodes"])


def test_fixed_seed_and_external_calibration():
    s = spec()
    s["stage_configs"]["1"]["seed"] = 42
    s["stage_configs"]["8"]["charge_conversion_model"] = "tot_curve_inverse"
    with pytest.raises(ValueError, match="calibration SHA-256"):
        plan(s)
    s["stage_configs"]["8"]["tot_calibration_sha256"] = "a" * 64
    p = plan(s)
    ids = chain(p, "A")
    assert p["nodes"][ids[0]]["configuration"]["seed"] == 42
    s["stage_configs"]["8"]["tot_calibration_sha256"] = "b" * 64
    new = chain(plan(s), "A")
    assert ids[:7] == new[:7] and ids[7] != new[7]


@pytest.mark.parametrize("field,value", [
    ("n_tracks", 0), ("n_tracks", 1.25), ("flux_cm2_min", float("nan")),
    ("cos_n", -1), ("eff_p1", 1.1), ("trigger_c1", "99"),
])
def test_bad_mesh_values(field, value):
    s = spec()
    s["requests"][0]["row"][field] = value
    with pytest.raises(ValueError):
        plan(s)


def test_unresolved_and_duplicate_requests():
    s = spec()
    s["stage_configs"]["4"]["unresolved"] = "random"
    with pytest.raises(ValueError, match="Unresolved"):
        plan(s)
    del s["stage_configs"]["4"]["unresolved"]
    s["requests"].append(copy.deepcopy(s["requests"][0]))
    with pytest.raises(ValueError, match="Duplicate request_id"):
        plan(s)
