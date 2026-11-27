"""Tests for the current STEP 2 feature-column catalog API."""

from __future__ import annotations

import sys
from pathlib import Path

_INFERENCE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_INFERENCE_DIR))

from feature_columns_config import resolve_feature_columns_from_catalog


def test_compact_catalog_defaults_to_trigger_rates_not_raw_conversion_rates() -> None:
    available = [
        "post_tt_1234_rate_hz",
        "post_tt_123_rate_hz",
        "post_tt_234_rate_hz",
        "post_to_fit_tt_1234_rate_hz",
        "events_per_second_0_rate_hz",
    ]
    selected, info = resolve_feature_columns_from_catalog(
        catalog={
            "prefix": "post",
            "categories": {
                "trigger_type": {"enabled": True},
                "rate_histogram": {"enabled": False},
            },
        },
        available_columns=available,
    )

    assert selected == [
        "post_tt_1234_rate_hz",
        "post_tt_123_rate_hz",
        "post_tt_234_rate_hz",
    ]
    assert info["include_to_tt_rate_hz"] is False
    assert info["include_generic_rate_hz"] is False


def test_legacy_catalog_can_select_an_explicit_feature_list() -> None:
    selected, info = resolve_feature_columns_from_catalog(
        catalog={
            "selection_mode": "enabled",
            "columns": [
                {"column_name": "eff_empirical_1", "enabled": True},
                {"column_name": "post_tt_1234_rate_hz", "enabled": True},
                {"column_name": "post_tt_123_rate_hz", "enabled": False},
            ],
        },
        available_columns=[
            "eff_empirical_1",
            "post_tt_1234_rate_hz",
            "post_tt_123_rate_hz",
        ],
    )

    assert selected == ["eff_empirical_1", "post_tt_1234_rate_hz"]
    assert info["selection_mode"] == "enabled"
