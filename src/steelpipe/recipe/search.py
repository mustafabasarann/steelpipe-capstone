"""Rank recorded process settings by how safely they reach a strength target.

Candidates are complete settings that the company recorded together for the same grade. No
value is interpolated, so a suggestion can never leave the observed support.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

SETTING = ("furnace", "draw_machine", "furnace_temp", "furnace_speed", "deformation")


@dataclass(frozen=True)
class Target:
    """Wanted strength in MPa; either side may be open."""

    low: float | None = None
    high: float | None = None

    def __post_init__(self) -> None:
        if self.low is not None and self.high is not None and self.low >= self.high:
            raise ValueError("Hedefin alt sınırı üst sınırdan küçük olmalı.")

    @property
    def is_open(self) -> bool:
        return self.low is None and self.high is None

    def room(self, values: np.ndarray, margin: float) -> np.ndarray:
        """Distance to the nearest limit in error margins.

        At least 1: the whole 90% interval is inside. Between 0 and 1: only the estimate is.
        Below 0: the estimate itself misses the target.
        """
        room = np.full(len(values), np.inf)
        if self.low is not None:
            room = np.minimum(room, (values - self.low) / margin)
        if self.high is not None:
            room = np.minimum(room, (self.high - values) / margin)
        return room


def recorded_settings(frame: pd.DataFrame) -> pd.DataFrame:
    """Every distinct process setting per grade with what was measured there."""
    return (
        frame.groupby(["grade", *SETTING], as_index=False)
        .agg(
            records=("uts", "size"),
            orders=("order_id", "nunique"),
            measured_uts=("uts", "mean"),
            measured_ys=("ys", "mean"),
        )
        .reset_index(drop=True)
    )


def rank(
    candidates: pd.DataFrame, targets: dict[str, Target], margins: dict[str, float]
) -> pd.DataFrame:
    """Sort candidates with columns uts and ys (estimates) by their smallest room.

    Equal estimates are ordered by the number of orders behind them.
    """
    if all(target.is_open for target in targets.values()):
        raise ValueError("En az bir hedef sınırı girin.")
    room = np.minimum.reduce(
        [targets[name].room(candidates[name].to_numpy(), margins[name]) for name in targets]
    )
    return (
        candidates.assign(room=room)
        .sort_values(["room", "orders"], ascending=False, kind="stable")
        .reset_index(drop=True)
    )
