"""Groups of records that must never be split between training and test data."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from steelpipe.data.contract import DataContract

ELEMENTS = ("c", "mn", "si", "cr", "mo", "v", "ni", "cu")


def identical_input_ids(frame: pd.DataFrame, contract: DataContract) -> pd.Series:
    """Number records so that equal measured inputs share a number; blanks equal blanks."""
    return frame.groupby(contract.inputs, dropna=False, sort=False).ngroup().rename("input_id")


def group_ids(frame: pd.DataFrame, contract: DataContract) -> pd.Series:
    """Connect records that share an order or have identical inputs, directly or in a chain.

    A missing order does not connect records. Each group is named after its first record.
    """
    return _connect(_orders(frame), identical_input_ids(frame, contract))


def chemistry_group_ids(frame: pd.DataFrame, contract: DataContract) -> pd.Series:
    """Larger groups that also connect equal grade and chemistry, probably the same melt.

    Only for a sensitivity check: far fewer groups remain, so they are not used for splits.
    """
    melt = frame.groupby(["grade", *ELEMENTS], dropna=False, sort=False).ngroup()
    return _connect(_orders(frame), identical_input_ids(frame, contract), melt)


def _orders(frame: pd.DataFrame) -> pd.Series:
    return frame["order_id"].where(frame["order_id"].notna(), frame.index.to_series())


def _connect(*keys: pd.Series) -> pd.Series:
    """Label records that are linked by any equal key, directly or through other records."""
    index, count = keys[0].index, len(keys[0])
    rows, nodes, total = np.arange(count), [], count
    for key in keys:
        codes = pd.factorize(key)[0]
        nodes.append(total + codes)
        total += codes.max() + 1
    links = coo_matrix(
        (np.ones(len(keys) * count), (np.tile(rows, len(keys)), np.concatenate(nodes))),
        shape=(total, total),
    )
    labels = connected_components(links, directed=False)[1][:count]
    first = pd.Series(index, index=index).groupby(labels).transform("first")
    return ("g" + first).rename("group_id")
