"""How much the measurement varies when every recorded input is identical."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class NoiseFloor:
    """Pooled spread within sets of identical inputs.

    `r2_ceiling` is an estimate for the current inputs, not a physical limit: unrecorded
    causes such as double drawing are part of the spread.
    """

    sd: float
    degrees_of_freedom: int
    sets: int
    r2_ceiling: float


def noise_floor(values: pd.Series, input_ids: pd.Series) -> NoiseFloor:
    by_input = values.groupby(input_ids)
    repeated = by_input.transform("size") > 1
    sets = int(input_ids[repeated].nunique())
    freedom = int(repeated.sum()) - sets
    if freedom < 1:
        raise ValueError("no repeated inputs to estimate the noise floor from")
    residual = (values - by_input.transform("mean"))[repeated]
    variance = float(np.square(residual).sum()) / freedom
    return NoiseFloor(variance**0.5, freedom, sets, 1 - variance / float(values.var()))
