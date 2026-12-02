"""Reject corrupted observation IDs and verify file-scoped truth provenance."""

from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare_sidecar_with_simulated_data import coerce_event_id, load_simulation_metadata  # noqa: E402


@pytest.mark.parametrize("ids", [[1, 1], [1, 2.5], [1, None], [1, float("inf")]])
def test_corrupt_event_ids_are_rejected(ids):
    with pytest.raises(ValueError, match="event_id"):
        coerce_event_id(pd.DataFrame({"event_id": ids}), "fixture")


def test_truth_metadata_uses_exact_file_even_with_shared_hash(tmp_path):
    params = tmp_path / "params.csv"
    pd.DataFrame({
        "file_name": ["other.dat", "acquisition.dat"],
        "param_hash": ["same", "same"],
        "file_id": ["other-id", "acquisition-id"],
    }).to_csv(params, index=False)
    sidecar = pd.DataFrame({
        "file_name": ["acquisition.dat"],
        "param_hash": ["same"],
        "file_id": ["acquisition-id"],
    })
    result = load_simulation_metadata(params_csv=params, core="acquisition", sidecar_df=sidecar)
    assert result.file_name == "acquisition.dat"

    with pytest.raises(ValueError, match="file_id"):
        load_simulation_metadata(
            params_csv=params, core="acquisition", sidecar_df=sidecar.assign(file_id="other-id")
        )
    with pytest.raises(ValueError, match="file_name"):
        load_simulation_metadata(params_csv=params, core="other", sidecar_df=sidecar)
