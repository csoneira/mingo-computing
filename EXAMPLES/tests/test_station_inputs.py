"""Exercise the actual checked-in example data via sealed ingress and Tasks 0/1."""
import pandas as pd
import pytest

from EXAMPLES.run_station_example import EXAMPLES, STATIONS, run_example


@pytest.mark.parametrize("station", STATIONS)
def test_station_example_ingress_and_reconstruction(tmp_path, station):
    source = EXAMPLES / f"MINGO0{station}" / f"mi0{station}25001120000.dat"
    original = source.read_bytes()
    rows = [line.split() for line in original.decode("ascii").splitlines()
            if not line.startswith("#")]
    assert len(rows) == 128
    assert all(len(row) == 71 for row in rows)
    work = run_example(station, tmp_path / "example")
    assert source.read_bytes() == original
    assert (work / "station" / "inbox" / source.name).read_bytes() == original
    assert not list((work / "sealed").iterdir())
    frames = {prefix: pd.read_parquet(work / "task0" / f"{prefix}_{source.stem}.parquet")
              for prefix in ("raw", "selftrigger_raw", "auxiliary")}
    for prefix, count, code in (("raw", 120, 1), ("selftrigger_raw", 4, 2), ("auxiliary", 4, 7)):
        assert len(frames[prefix]) == count
        assert frames[prefix]["acquisition_type"].eq(code).all()
        assert frames[prefix]["param_hash"].eq("fixture-mingo00-v1" if station == "0" else "").all()
    raw = frames["raw"]
    cleaned = pd.read_parquet(work / "task1" / f"cleaned_{source.stem}.parquet")
    assert cleaned["event_id"].tolist() == raw["event_id"].tolist()
    assert len(cleaned) == 120
    if station == "2":
        # conf=1 exercises the historical P4 strips 3/4 wiring swap.
        assert raw.iloc[0]["p4_s4_ef_q"] == 26.0
        assert raw.iloc[0]["p4_s3_ef_q"] == 0.0
