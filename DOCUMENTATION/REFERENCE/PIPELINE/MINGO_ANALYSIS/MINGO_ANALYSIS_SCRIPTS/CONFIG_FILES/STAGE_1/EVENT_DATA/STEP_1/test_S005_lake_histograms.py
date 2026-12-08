import numpy as np
import pytest
from S005_lake_slowness import REF
from S005_lake_histograms import histogram,tail_statistics


def test_histogram_conserves_signed_population_and_explicit_overflow():
    result=histogram([-151.,-150.,-2.,0.,3.3,150.,151.])
    assert result["n"]==7
    assert sum(result["counts"])==5
    assert result["underflow"]==result["overflow"]==1


def test_tail_contributions_and_trim_sensitivity():
    x=np.r_[np.full(98,REF),REF-10,REF+30]
    r=tail_statistics(x)
    assert r["mean_minus_reference"]==pytest.approx(.2)
    assert r["median_minus_reference"]==pytest.approx(0.)
    assert r["trim_sensitivity"]["0.01"]["mean"]==pytest.approx(REF)
    d=r["symmetric_distance_diagnostics"]["5.0"]
    assert d["low_n"]==d["high_n"]==1
    assert d["low_contribution_to_mean_bias"]==pytest.approx(-.1)
    assert d["high_contribution_to_mean_bias"]==pytest.approx(.3)
    assert d["inside_contribution_to_mean_bias"]==pytest.approx(0.)
