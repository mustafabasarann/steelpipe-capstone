"""Harder secondary tests: unseen melts, and the newest orders predicted from older ones."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from steelpipe.data.contract import DataError

ORDER_NUMBER = re.compile(r"^(\d{4})-(\d+)$")


def _order_age(frame: pd.DataFrame) -> pd.Series:
    """Year and serial number of every record's order; orders are numbered in this way."""
    parsed = [ORDER_NUMBER.match(str(order)) for order in frame["order_id"]]
    if not all(parsed):
        raise DataError("an order number does not have the form year-serial")
    age = pd.Series([(int(m[1]), int(m[2])) for m in parsed], index=frame.index)
    return age


def chronological_split(
    frame: pd.DataFrame, groups: pd.Series, test_share: float = 0.2
) -> tuple[np.ndarray, np.ndarray]:
    """Positions of training and test records; the newest orders form the test part.

    Older records that share a group with a test record are
    left out of training, so the two parts stay as separate as the grouped folds.
    """
    age = _order_age(frame)
    newest_first = sorted(set(age), reverse=True)
    sizes, chosen, total = age.value_counts(), set(), 0
    for order in newest_first:
        if total >= test_share * len(frame):
            break
        chosen.add(order)
        total += sizes[order]
    test = age.isin(chosen).to_numpy()
    related = groups.isin(set(groups[test])).to_numpy()
    return np.flatnonzero(~test & ~related), np.flatnonzero(test)


def rolling_splits(
    frame: pd.DataFrame, groups: pd.Series, blocks: int, test_share: float
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Consecutive blocks of the newest orders, each predicted from older, unrelated orders.

    Together the blocks hold about `test_share` of the records. Orders stay whole.
    """
    age = _order_age(frame)
    per_order = age.value_counts().sort_index()
    older_share = per_order.cumsum().shift(fill_value=0) / len(frame)
    # The small term keeps an order that starts exactly on a boundary in the later block.
    block = np.floor((older_share - (1 - test_share)) / test_share * blocks + 1e-9)
    of_record = age.map(block).to_numpy()
    splits = []
    for number in range(blocks):
        test = of_record == number
        related = groups.isin(set(groups[test])).to_numpy()
        splits.append((np.flatnonzero((of_record < number) & ~related), np.flatnonzero(test)))
    return splits
