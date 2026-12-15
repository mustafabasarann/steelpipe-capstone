"""Harder secondary tests: unseen melts, and the newest orders predicted from older ones."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from steelpipe.data.contract import DataError

ORDER_NUMBER = re.compile(r"^(\d{4})-(\d+)$")


def chronological_split(
    frame: pd.DataFrame, groups: pd.Series, test_share: float = 0.2
) -> tuple[np.ndarray, np.ndarray]:
    """Positions of training and test records; the newest orders form the test part.

    Orders are numbered year-serial. Older records that share a group with a test record are
    left out of training, so the two parts stay as separate as the grouped folds.
    """
    parsed = [ORDER_NUMBER.match(str(order)) for order in frame["order_id"]]
    if not all(parsed):
        raise DataError("an order number does not have the form year-serial")
    age = pd.Series([(int(m[1]), int(m[2])) for m in parsed], index=frame.index)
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
