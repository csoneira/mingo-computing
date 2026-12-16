"""Shared Digital Twin configuration contracts, with units in the field names."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, TypeAdapter, ValidationInfo, field_validator

from .sim_utils_geometry import build_readout_geometry, resolve_active_area_bounds


Finite = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Positive = Annotated[Finite, Field(gt=0)]
NonNegative = Annotated[Finite, Field(ge=0)]
AngularExponent = Annotated[Finite, Field(gt=-1)]
Efficiency = Annotated[Finite, Field(ge=0, le=1)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]
PlanePositions = tuple[Finite, Finite, Finite, Finite]
PlaneEfficiencies = tuple[Efficiency, Efficiency, Efficiency, Efficiency]
OffsetRow = tuple[Finite, Finite, Finite, Finite]
OffsetMatrix = tuple[OffsetRow, OffsetRow, OffsetRow, OffsetRow]


def _normalize_random(value: object) -> object:
    if isinstance(value, str) and value.lower() == "random":
        return "random"
    return value


Random = Annotated[Literal["random"], BeforeValidator(_normalize_random)]
_positions = TypeAdapter(PlanePositions)
_efficiencies = TypeAdapter(PlaneEfficiencies)
_angular_exponent = TypeAdapter(AngularExponent)


def validate_plane_positions(value: object) -> PlanePositions:
    return _positions.validate_python(value)


def validate_plane_efficiencies(value: object) -> PlaneEfficiencies:
    return _efficiencies.validate_python(value)


def validate_angular_exponent(value: object) -> float:
    return _angular_exponent.validate_python(value)


def validate_trigger_combinations(values: object, source: str) -> list[str]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"{source} must contain at least one trigger combination")
    triggers = []
    for value in values:
        text = str(value).strip().removesuffix(".0")
        if not re.fullmatch(r"[1-4]{1,4}", text) or len(set(text)) != len(text):
            raise ValueError(f"{source} has invalid trigger combination {value!r}")
        if text not in triggers:
            triggers.append(text)
    return triggers


class SimulationConfig(BaseModel):
    # Step-specific settings outside this shared contract remain owned by their steps.
    model_config = ConfigDict(extra="ignore")

    chunk_rows: PositiveInt | None = None  # null selects unchunked processing
    flux_cm2_min: Positive | list[Positive] | Random | None = None
    cos_n: AngularExponent | list[AngularExponent] | Random | None = None
    efficiencies: Efficiency | list[Efficiency] | list[PlaneEfficiencies] | Random | None = None
    z_positions: PlanePositions | Random | None = None  # legacy key, in mm
    z_positions_override_mm: PlanePositions | Annotated[list[PlanePositions], Field(min_length=1)] | None = None
    # Validate explicit physical settings before loading any event population.
    xlim_mm: Positive = 1250.0
    ylim_mm: Positive = 1250.0
    z_plane_mm: Finite = 100.0
    c_mm_per_ns: Positive = 299.792458
    townsend_alpha_per_mm: NonNegative = 0.1
    lorentzian_gamma_mm: Positive | None = None
    avalanche_width_mm: Positive = 40.0
    induced_charge_fraction: Efficiency = 1.0
    qdiff_width: NonNegative = 0.0
    charge_threshold_fc: NonNegative | None = None
    charge_threshold: NonNegative | None = None
    tfront_offsets: OffsetMatrix | None = None
    tback_offsets: OffsetMatrix | None = None
    qfront_offsets: OffsetMatrix | None = None
    qback_offsets: OffsetMatrix | None = None
    avalanche_gap_mm: Positive = 1.0
    avalanche_electron_sigma: NonNegative = 0.0  # lognormal spread, dimensionless
    jitter_width_ns: NonNegative = 10.0
    tdc_sigma_ns: NonNegative = 0.016
    time_sigma_ns: NonNegative = 0.0
    t_fee_sigma_ns: NonNegative = 0.0
    q_fee_sigma_ns: NonNegative = 0.0
    x_noise_mm: NonNegative = 0.0
    trigger_combinations: list[str] | None = None

    @field_validator("trigger_combinations", mode="before")
    @classmethod
    def _validate_triggers(cls, value: object) -> list[str]:
        return validate_trigger_combinations(value, "trigger_combinations")

    @field_validator("flux_cm2_min", "cos_n", "efficiencies")
    @classmethod
    def _validate_scan_parameters(cls, value, info: ValidationInfo):
        stage = (info.context or {}).get("step")
        if stage == 0:
            if value == "random" or (isinstance(value, list) and (
                len(value) not in (1, 2) or isinstance(value[0], tuple)
            )):
                raise ValueError("expected a scalar, a single value, or a two-value range")
            if isinstance(value, list) and len(value) == 2 and value[0] > value[1]:
                raise ValueError("range must satisfy min <= max")
        if stage == 3 and info.field_name == "efficiencies" and value not in (None, "random"):
            if not isinstance(value, list) or not value:
                raise ValueError("expected a four-plane efficiency vector or a list of vectors")
            if not isinstance(value[0], tuple):
                validate_plane_efficiencies(value)
        return value


def validate_simulation_config(config: dict, *, step: int | None = None) -> None:
    SimulationConfig.model_validate(config, context={"step": step})
    if "charge_threshold_fc" in config and "charge_threshold" in config:
        raise ValueError("Configure only one of charge_threshold_fc or charge_threshold")
    for key in ("charge_threshold_fc", "charge_threshold", "tfront_offsets",
                "tback_offsets", "qfront_offsets", "qback_offsets"):
        if key in config and config[key] is None:
            raise ValueError(f"{key} must not be null")
    if "charge_conversion_model" in config:
        model = str(config["charge_conversion_model"]).strip().lower()
        if model not in {"linear_q_to_time_factor", "tot_curve_inverse"}:
            raise ValueError("Invalid charge_conversion_model")
        if model == "linear_q_to_time_factor" and "q_to_time_factor" in config:
            try:
                TypeAdapter(Positive).validate_python(config["q_to_time_factor"])
            except ValueError as exc:
                raise ValueError("q_to_time_factor must be finite and positive") from exc
    if "active_area_bounds_mm" in config or "bounds_mm" in config:
        resolve_active_area_bounds(config, warn_deprecated=False)
    if config.get("readout_geometry_mm") is not None:
        build_readout_geometry(config)
