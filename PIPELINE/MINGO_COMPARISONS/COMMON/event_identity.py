"""Exact, file-local event identity for research comparisons.

Reject ambiguous or lossy conversions before any event alignment. Never use
row position or a simulation parameter hash as an event identity.
"""
from __future__ import annotations

import math
from numbers import Integral, Real
import re

import numpy as np
import pandas as pd

_LIMIT = 2**63


def _integer(value):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("boolean event_id")
    if isinstance(value, Integral):
        number = int(value)
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        number = int(value)
    elif isinstance(value, Real):
        # A floating representation cannot identify adjacent integers beyond
        # its mantissa precision, even when the stored value is integral.
        precision = np.finfo(type(value)).nmant + 1 if isinstance(value, np.floating) else 53
        if not math.isfinite(value) or value < 0 or value >= 2**precision or value % 1:
            raise ValueError("ambiguous floating event_id")
        number = int(value)
    else:
        raise ValueError("invalid event_id")
    if not 0 <= number < _LIMIT:
        raise ValueError("event_id outside signed int64 range")
    return number


def coerce_event_id(frame: pd.DataFrame, source_name: str) -> pd.DataFrame:
    if "event_id" not in frame.columns:
        raise KeyError(f"{source_name} does not contain 'event_id'.")
    values = frame["event_id"]
    try:
        if values.isna().any() or pd.api.types.is_bool_dtype(values.dtype):
            raise ValueError("missing or boolean event_id")
        if pd.api.types.is_integer_dtype(values.dtype):
            if len(values) and (int(values.min()) < 0 or int(values.max()) >= _LIMIT):
                raise ValueError("event_id outside signed int64 range")
            ids = values.to_numpy(dtype=np.int64)
        elif pd.api.types.is_float_dtype(values.dtype):
            dtype = getattr(values.dtype, "numpy_dtype", values.dtype)
            precision = np.finfo(dtype).nmant + 1
            numeric = values.to_numpy(dtype=dtype)
            if ((~np.isfinite(numeric)).any() or (numeric < 0).any()
                    or (numeric >= 2**precision).any() or (numeric % 1 != 0).any()):
                raise ValueError("ambiguous floating event_id")
            ids = numeric.astype(np.int64)
        else:
            ids = np.asarray([_integer(value) for value in values], dtype=np.int64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{source_name} contains invalid or ambiguous event_id values.") from exc
    if pd.Index(ids).has_duplicates:
        raise ValueError(f"{source_name} contains duplicate event_id values.")
    out = frame.copy()
    out["event_id"] = ids
    return out
