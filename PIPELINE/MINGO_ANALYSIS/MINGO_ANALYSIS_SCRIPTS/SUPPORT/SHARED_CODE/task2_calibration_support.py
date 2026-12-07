"""Explicit calibration mode and main-subsample support contracts.

The main subsample is not the recorded event population. An empty selection
does not authorize an estimator fallback or an alteration of event activity.
"""

from __future__ import annotations

import json

CALIBRATION_MODES = (
    "charge_side", "charge_front_back", "q_dif_t_dif_correction",
    "time_calibration", "time_dif_calibration",
)


def resolve_station_mode(raw, station_id: str | int, default: str = "make") -> str | None:
    """Resolve a scalar or station-indexed mode without losing explicit null.

    A station absent from a short list inherits the existing default. An
    explicit YAML null (scalar or list element) instead means skip.
    """
    station = int(station_id)
    if station < 0:
        raise ValueError(f"Invalid station index: {station}")
    if isinstance(raw, list):
        value = raw[station] if station < len(raw) else default
    else:
        value = raw
    if value is not None and value not in ("make", "file"):
        raise ValueError(f"Invalid calibration mode for station {station}: {value!r}; expected null, file or make")
    return value


class InsufficientCalibrationSample(RuntimeError):
    """The configured calibration cannot proceed with the selected support."""

    def __init__(self, support, *, config_path):
        self.support = dict(support)
        stage = support["empty_stage"]
        reason = ("charge zeroing and exact-topology row selection"
                  if stage == "exact_topology" else "raw T_sum row filter")
        super().__init__(
            f"Task 2 calibration sample is empty after {reason}. "
            f"Review {config_path}. "
            "No automatic calibration fallback or event rejection is authorized. "
            f"Support: {json.dumps(self.support, sort_keys=True)}"
        )


def assess_main_calibration_sample(
    *,
    input_rows: int,
    accepted_channel_rows: int,
    topology_rows: int,
    raw_tsum_rows: int | None,
    modes: dict,
    slewing_enabled: bool,
    slewing_diagnostics: bool,
    slewing_application: bool,
    config_path,
) -> dict:
    """Assess global sample support, not per-estimator convergence.

    The narrowly permitted empty-sample case requires all five calibration
    modes to be null, with the slewing stage and its execution switches off.
    File-mode constants and make-mode fallback require separate validation.
    """
    if set(modes) != set(CALIBRATION_MODES) or any(
        value is not None and value not in ("make", "file") for value in modes.values()
    ):
        raise ValueError("Invalid resolved Task 2 calibration modes")
    if not (0 <= accepted_channel_rows <= input_rows and 0 <= topology_rows <= input_rows):
        raise ValueError("Invalid Task 2 main calibration sample counts")
    if raw_tsum_rows is not None and not 0 <= raw_tsum_rows <= topology_rows:
        raise ValueError("Invalid Task 2 raw T_sum selection count")

    empty_stage = (
        "exact_topology" if topology_rows == 0 else
        "raw_tsum" if raw_tsum_rows == 0 else None
    )
    explicitly_disabled = (
        all(value is None for value in modes.values())
        and not slewing_enabled and not slewing_diagnostics and not slewing_application
    )
    support = {
        "status": ("nonempty_main_sample" if empty_stage is None else
                   "empty_explicitly_disabled" if explicitly_disabled else
                   "insufficient_main_sample"),
        "empty_stage": empty_stage,
        "input_rows": int(input_rows),
        "accepted_channel_rows": int(accepted_channel_rows),
        "topology_rows": int(topology_rows),
        "raw_tsum_rows": None if raw_tsum_rows is None else int(raw_tsum_rows),
        "modes": dict(modes),
        "slewing_enabled": bool(slewing_enabled),
        "slewing_diagnostics": bool(slewing_diagnostics),
        "slewing_application": bool(slewing_application),
    }
    if empty_stage is not None and not explicitly_disabled:
        raise InsufficientCalibrationSample(support, config_path=config_path)
    return support
