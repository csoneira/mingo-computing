"""Calibration metadata belongs to one reconstruction generation, not a filename."""

from __future__ import annotations

import re

import pandas as pd

GENERATION_FIELD = "task2_generation_id"
POLICY_FIELD = "task2_calibration_metadata_policy"
WRITE_IF_ENABLED = "write_if_enabled"
NO_NEW_MEASUREMENTS = "no_new_measurements"
NO_ACCEPTED_CHANNELS = "not_attempted_no_accepted_channels"
EMPTY_POPULATION = "not_attempted_empty_population"
CONFIGURED_SELFTRIGGER = "configured_selftrigger_calibration"

# Scope of the existing per-strip scientific calibration CSV is unchanged.
CALIBRATION_METADATA_PATTERN = re.compile(
    r"^P[1-4]_s[1-4]_((?:Q_FB|Q_TDIF)_coeffs(?:__[0-9]+)?|Q_sum|Q_F|Q_B|Q_crosstalk_[A-Za-z0-9_]+|Q_derivative_[A-Za-z0-9_]+|Q_gamma_[A-Za-z0-9_]+|Q_offset_[A-Za-z0-9_]+|Q_width_[A-Za-z0-9_]+|T_sum|T_dif|T_dif_FWHM_(?:ns|sample_count|status)|T_dif_softplus_[A-Za-z0-9_]+|T_slew_[A-Za-z0-9_]+)$"
)
CALIBRATION_IDENTITY_FIELDS = (
    "filename_base", "execution_timestamp", "param_hash",
    GENERATION_FIELD, POLICY_FIELD,
)


def is_calibration_metadata_column(column_name: str) -> bool:
    return bool(CALIBRATION_METADATA_PATTERN.match(column_name))


def should_drop_calibration_metadata_field(column_name: str) -> bool:
    return (column_name not in CALIBRATION_IDENTITY_FIELDS
            and not is_calibration_metadata_column(column_name))


def extract_calibration_metadata(metadata, remove_from_source=True):
    """Extract the original scientific fields and the explicit identity fields."""
    extracted = {key: metadata[key] for key in CALIBRATION_IDENTITY_FIELDS if key in metadata}
    for key in list(metadata):
        if isinstance(key, str) and is_calibration_metadata_column(key):
            extracted[key] = metadata[key]
            if remove_from_source:
                metadata.pop(key)
    return extracted


def calibration_generation_fields(attrs):
    """Get the generation and CSV policy from the actual Task 2 artifact."""
    generation = attrs.get("reconstruction_provenance", {}).get("2", {}).get("generation_id")
    policy = attrs.get(POLICY_FIELD)
    if not isinstance(generation, str) or not generation or policy not in {
        WRITE_IF_ENABLED, NO_NEW_MEASUREMENTS, NO_ACCEPTED_CHANNELS,
        EMPTY_POPULATION, CONFIGURED_SELFTRIGGER,
    }:
        raise ValueError("Task 2 artifact lacks an explicit calibration generation/policy")
    return {GENERATION_FIELD: generation, POLICY_FIELD: policy}


def select_generation_calibration_row(metadata: pd.DataFrame, *, basename: str, artifact_attrs):
    """Return one generation-bound row, or None when no verified row exists.

    A row selected here is associated with the artifact, not proof that all
    estimates in the row are valid or that every applied constant was fitted
    in this run. Legacy rows remain historical observations; never substitute
    them for a current generation. The explicit policy is authoritative.
    """
    if artifact_attrs.get(POLICY_FIELD) != WRITE_IF_ENABLED:
        return None
    identity = calibration_generation_fields(artifact_attrs)
    required = {"filename_base", GENERATION_FIELD, POLICY_FIELD}
    if not required.issubset(metadata.columns):
        return None
    matching = metadata.loc[
        metadata["filename_base"].astype("string").eq(str(basename)).fillna(False)
        & metadata[GENERATION_FIELD].astype("string").eq(identity[GENERATION_FIELD]).fillna(False)
    ]
    if matching.empty:
        return None
    if len(matching) != 1:
        raise ValueError(f"{basename}: ambiguous Task 2 calibration generation")
    row = matching.iloc[0]
    if pd.isna(row[POLICY_FIELD]) or row[POLICY_FIELD] != identity[POLICY_FIELD]:
        raise ValueError(f"{basename}: calibration metadata policy disagrees with artifact")
    return row.copy()
