"""Groups of records that must never be split between training and test data."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from steelpipe.data.contract import DataContract


def identical_input_ids(frame: pd.DataFrame, contract: DataContract) -> pd.Series:
    """Number records so that equal measured inputs share a number; blanks equal blanks."""
    return frame.groupby(contract.inputs, dropna=False, sort=False).ngroup().rename("input_id")


def group_ids(frame: pd.DataFrame, contract: DataContract) -> pd.Series:
    """Connect records that share an order or have identical inputs, directly or in a chain.

    A missing order does not connect records. Each group is named after its first record.
    """
    orders = frame["order_id"].where(frame["order_id"].notna(), frame.index.to_series())
    count = len(frame)
    order_node = count + pd.factorize(orders)[0]
    input_node = order_node.max() + 1 + identical_input_ids(frame, contract).to_numpy()
    rows = np.arange(count)
    links = coo_matrix(
        (np.ones(2 * count), (np.r_[rows, rows], np.r_[order_node, input_node])),
        shape=(input_node.max() + 1,) * 2,
    )
    labels = connected_components(links, directed=False)[1][:count]
    first = pd.Series(frame.index, index=frame.index).groupby(labels).transform("first")
    return ("g" + first).rename("group_id")
