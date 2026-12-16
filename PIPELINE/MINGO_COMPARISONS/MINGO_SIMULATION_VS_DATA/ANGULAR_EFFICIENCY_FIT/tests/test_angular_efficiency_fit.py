"""Focused numerical and selection regressions for the exploratory fit."""
import numpy as np
import pytest

from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.fit_angular_efficiency import (
    bin_results, fit_efficiency, probability, probe_sample, trigger_sets,
)


def test_normal_incidence_and_angle_law():
    theta = np.radians([0., 30., 60., 90.])
    p = probability(theta, .8)
    assert p[0] == pytest.approx(.8)
    assert p[2] == pytest.approx(.96)
    assert np.all(np.diff(p) >= 0)
    np.testing.assert_array_equal(probability(theta, 0.), 0.)
    np.testing.assert_array_equal(probability(theta, 1.), 1.)
    with pytest.raises(ValueError):
        probability([60.], .8)


def test_unbinned_fit_recovers_independent_synthetic_model():
    rng = np.random.default_rng(12345)
    theta = rng.uniform(0., np.pi/3, 50000)
    # Independent generative expression, not a call to the fitted probability.
    hit = rng.random(len(theta)) < 1-.2**(1/np.cos(theta))
    result = fit_efficiency(theta, hit)
    assert result["status"] == "fit"
    assert abs(result["epsilon0"]-.8) < .01
    assert result["ci95_low"] < result["epsilon0"] < result["ci95_high"]
    assert result["delta_aic"] > 0
    assert result["n"] == len(theta)


@pytest.mark.parametrize("detected, expected", [(False, 0.), (True, 1.)])
def test_boundary_no_fake_finite_interval(detected, expected):
    result = fit_efficiency(np.zeros(100), np.full(100, detected, dtype=bool))
    assert result["status"] == "boundary" and result["epsilon0"] == expected
    assert result["ci95_low"] is None and result["ci95_high"] is None


def test_empty_and_sparse_are_not_fitted():
    assert fit_efficiency(np.array([]), np.array([], dtype=bool))["status"] == "insufficient_tracks"
    assert fit_efficiency(np.zeros(9), np.ones(9, dtype=bool))["epsilon0"] is None


def test_target_does_not_select_its_own_angle_or_denominator():
    z = np.array([0., 65., 130., 195.])
    x = np.tile(.2*z, (4, 1))
    y = np.tile(.1*z, (4, 1))
    active = np.ones((4, 4), dtype=bool)
    active[1, 1] = False
    x[1, 1] = y[1, 1] = np.nan  # target missing; still an eligible trial
    x[2, 1] = y[2, 1] = 10000.  # target outlier; must not change its track
    active[3, 0] = False  # missing reference; exclude
    theta, hit = probe_sample(x, y, active, z, 1, trigger_sets(["13"]))
    np.testing.assert_allclose(theta, np.arctan(np.hypot(.2, .1)))
    np.testing.assert_array_equal(hit, [True, False, True])
    assert probe_sample(x, y, active, z, 1, trigger_sets(["12", "23"])) is None


def test_fiducial_and_reference_residual_are_target_blind():
    z = np.arange(4)*100.
    x = np.zeros((2, 4)); y = x.copy()
    x[1, [0, 2, 3]] = 200.
    active = np.ones((2, 4), dtype=bool)
    theta, hit = probe_sample(x, y, active, z, 1, trigger_sets(["13"]))
    assert len(theta) == 1 and hit[0]
    x[0, 2] = 50.
    theta, _ = probe_sample(x, y, active, z, 1, trigger_sets(["13"]),
                            max_reference_residual_mm=1.)
    assert len(theta) == 0


def test_bin_expectation_uses_actual_angles_and_retains_empty_bins():
    theta = np.radians([1., 29.])
    hit = np.array([True, False])
    rows = bin_results(theta, hit, {"epsilon0": .8}, [0., 30., 60.])
    assert rows[0]["n"] == 2 and rows[0]["k"] == 1
    assert rows[0]["predicted"] == pytest.approx(probability(theta, .8).mean())
    assert rows[1]["n"] == 0 and rows[1]["observed"] is None


def _completed_fixture(root, name, z, *, simulated, seed):
    """Minimal publication-link fixture: only listed is decoded by this study."""
    import os
    import pandas as pd
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import PREFIXES

    root.mkdir()
    (root / f".essential-step1-v3-station-{name[3]}").touch()
    rng = np.random.default_rng(seed)
    n = 1200
    slopes = rng.uniform(-.25, .25, (n, 2))
    theta = np.arctan(np.hypot(slopes[:, 0], slopes[:, 1]))
    active = rng.random((n, 4)) < (1-.15**(1/np.cos(theta)))[:, None]
    pos = (active * (1 << np.arange(4))).sum(axis=1).astype(np.uint8)
    d = pd.DataFrame({"event_id": np.arange(n, dtype=np.int64),
                      "datetime": pd.Timestamp("2025-01-01"),
                      "acquisition_type": 1,
                      "param_hash": "a"*64 if simulated else None,
                      "activity_4bit_pre": pos,
                      "activity_4bit_filter": np.full(n, 15, dtype=np.uint8),
                      "activity_4bit_pos": pos})
    for p in range(4):
        d[f"p{p+1}_zpos"] = float(z[p])
        for j, coord in enumerate(("x", "y")):
            d[f"p{p+1}_{coord}pos"] = np.where(active[:, p], slopes[:, j]*z[p], np.nan)
    for task, prefix in enumerate(PREFIXES):
        names = (prefix, "selftrigger_raw", "auxiliary") if task == 0 else (prefix,)
        for product in names:
            lake = root/"lake/PARQUET_LAKE"/f"TASK_{task}"/f"{product}_{name}.parquet"
            archive = root/"completed"/name/f"task{task}"/lake.name
            archive.parent.mkdir(parents=True, exist_ok=True)
            lake.parent.mkdir(parents=True, exist_ok=True)
            if task == 3:
                d.to_parquet(archive, index=False)
            else:
                archive.write_bytes(b"unused fixture")
            os.link(archive, lake)
    science = root/"lake/PARQUET_LAKE/TASK_4/SCIENCE"/f"fitted_science_{name}.parquet"
    archive = root/"completed"/name/"task4"/science.name
    science.parent.mkdir(parents=True)
    archive.write_bytes(b"unused fixture")
    os.link(archive, science)


def test_completed_acquisition_pair_fit_and_outputs(tmp_path):
    import json
    import pandas as pd
    from PIPELINE.MINGO_COMPARISONS.MINGO_SIMULATION_VS_DATA.ANGULAR_EFFICIENCY_FIT.fit_angular_efficiency import run

    real, sim = tmp_path/"real", tmp_path/"sim"
    rname, sname = "mi0225001120000", "mi0025001120000"
    z = [0., 65., 130., 195.]
    _completed_fixture(real, rname, z, simulated=False, seed=3)
    _completed_fixture(sim, sname, z, simulated=True, seed=4)
    registry = tmp_path/"registry.csv"
    pd.DataFrame([{"file_name": sname+".dat", "param_hash": "a"*64,
                   **{f"z_plane_{p+1}": v for p,v in enumerate(z)},
                   "trigger_combinations": "['12','23','34','13']",
                   "efficiencies": "[0.85,0.85,0.85,0.85]"}]).to_csv(registry, index=False)
    spec = {"real": {"root": str(real), "acquisition": rname,
                      "trigger_combinations": ["12","23","34","13"],
                      "trigger_evidence": "synthetic fixture", "condition": "synthetic fixture"},
            "simulation": {"root": str(sim), "acquisition": sname, "registry": str(registry)}}
    spec_path = tmp_path/"spec.json"
    spec_path.write_text(json.dumps(spec))
    output = run(spec_path, tmp_path/"output")
    assert {p.name for p in output.iterdir()} == {"fits.csv","angular_bins.csv","angular_efficiency.png","study.json"}
    fits = pd.read_csv(output/"fits.csv")
    assert len(fits) == 8 and fits.status.eq("fit").all()
    assert fits.epsilon0.between(.78,.92).all()
    assert pd.read_csv(output/"angular_bins.csv").groupby(["dataset","plane"]).n.sum().sort_index().equals(
        fits.set_index(["dataset","plane"]).n.sort_index())
    metadata = json.loads((output/"study.json").read_text())
    assert metadata["samples"]["simulation"]["param_hash"] == "a"*64
    spec["real"]["trigger_combinations"] = ["1234"]
    spec_path.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="trigger combinations differ"):
        run(spec_path, tmp_path/"incompatible")
    assert not (tmp_path/"incompatible").exists()


    # No invented trigger/operating condition. Strict remains the default.
    spec["real"].pop("trigger_combinations")
    spec["real"].pop("trigger_evidence")
    spec["real"].pop("condition")
    spec_path.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="documented"):
        run(spec_path, tmp_path/"missing_provenance")
    assert not (tmp_path/"missing_provenance").exists()
    spec["mode"] = "descriptive"
    spec_path.write_text(json.dumps(spec))
    output = run(spec_path, tmp_path/"descriptive")
    rows = pd.read_csv(output/"fits.csv")
    assert rows.comparison_mode.eq("descriptive").all()
    assert rows.loc[rows.dataset.eq("real"), "trigger_provenance"].eq("unknown").all()
    assert rows.loc[rows.dataset.eq("real"), "status"].eq("fit").all()
    meta = json.loads((output/"study.json").read_text())
    assert meta["samples"]["real"]["trigger_combinations"] is None
    assert meta["samples"]["real"]["condition"] is None
    assert "NOT established" in meta["limitations"]
    spec["real"]["trigger_combinations"] = ["13"]
    spec_path.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="guessed"):
        run(spec_path, tmp_path/"guessed_trigger")
