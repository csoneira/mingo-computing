"""Coverage and retry checks for the Copernicus daily cache."""

from datetime import date

import pandas as pd
import xarray as xr

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.COPERNICUS.STEP_1.copernicus_bring import (
    _ensure_netcdf, parse_existing_days,
)


def _write_netcdf(path, day, hours):
    xr.Dataset(
        {"t2m": (("valid_time",), list(range(hours)))},
        coords={"valid_time": pd.date_range(day, periods=hours, freq="h")},
    ).to_netcdf(path, engine="netcdf4")


def test_incomplete_cache_replaced_only_by_complete_download(tmp_path):
    day = date(2026, 9, 25)
    target = tmp_path / "cache.nc"
    _write_netcdf(target, day, 3)
    original = target.read_bytes()

    class Client:
        def __init__(self, hours):
            self.hours = hours
            self.calls = 0

        def retrieve(self, dataset, request, destination):
            self.calls += 1
            _write_netcdf(destination, day, self.hours)

    incomplete = Client(3)
    assert not _ensure_netcdf(incomplete, "dataset", {}, target, "ground", day, ("t2m",))
    assert target.read_bytes() == original

    complete = Client(24)
    assert _ensure_netcdf(complete, "dataset", {}, target, "ground", day, ("t2m",))
    assert complete.calls == 1

    cached = Client(3)
    assert _ensure_netcdf(cached, "dataset", {}, target, "ground", day, ("t2m",))
    assert cached.calls == 0


def test_partial_daily_csv_is_requested_again(tmp_path):
    day = date(2026, 9, 25)
    month = tmp_path / "2026" / "09"
    month.mkdir(parents=True)
    target = month / "copernicus_2026_09_25.csv"
    pd.DataFrame({"Time": pd.date_range(day, periods=3, freq="h")}).to_csv(target, index=False)
    assert day not in parse_existing_days(tmp_path)
    pd.DataFrame({"Time": pd.date_range(day, periods=24, freq="h")}).to_csv(target, index=False)
    assert day in parse_existing_days(tmp_path)
