"""Error metrics and their uncertainty (docs/decisions/0001-grouped-evaluation.md).

`predictions` arrays have one row per repeat and one column per record, so every repeat is
scored once on all records instead of averaging unequal folds.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

BOOTSTRAP_DRAWS = 2000
METRICS = ("mae", "rmse", "r2")


def pooled_metrics(truth: np.ndarray, predictions: np.ndarray) -> dict[str, float]:
    """Score each repeat on all records and average over repeats."""
    error = np.atleast_2d(predictions) - truth
    total = np.square(truth - truth.mean()).sum()
    squares = np.square(error)
    return {
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(squares.mean(axis=1)).mean()),
        "r2": float((1 - squares.sum(axis=1) / total).mean()),
    }


def group_bootstrap(
    truth: np.ndarray,
    predictions: np.ndarray,
    groups: np.ndarray,
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = 0,
) -> dict[str, np.ndarray]:
    """Metric values when whole groups are resampled.

    The same seed gives the same resampled groups, so subtracting the draws of two models
    yields a paired comparison.
    """
    error = np.atleast_2d(predictions) - truth
    labels, names = pd.factorize(groups)
    count = len(names)

    def per_group(values: np.ndarray) -> np.ndarray:
        rows = np.atleast_2d(values)
        return np.stack([np.bincount(labels, row, minlength=count) for row in rows], axis=1)

    weights = np.random.default_rng(seed).multinomial(count, np.full(count, 1 / count), size=draws)
    records = weights @ per_group(np.ones(len(truth)))
    centred = truth - truth.mean()
    total = weights @ per_group(centred**2) - (weights @ per_group(centred)) ** 2 / records
    squares = weights @ per_group(np.square(error))
    return {
        "mae": ((weights @ per_group(np.abs(error))) / records).mean(axis=1),
        "rmse": np.sqrt(squares / records).mean(axis=1),
        "r2": (1 - squares / total).mean(axis=1),
    }


def paired_mae_difference(
    truth: np.ndarray,
    first: np.ndarray,
    second: np.ndarray,
    groups: np.ndarray,
    draws: int,
    seed: int = 0,
) -> tuple[float, list[float]]:
    """MAE of `first` minus MAE of `second`, with a 95% interval from resampled groups.

    The interval covers which orders were recorded, not the variation from refitting the models
    on other orders, so it is somewhat too narrow.
    """
    difference = (np.abs(first - truth) - np.abs(second - truth)).mean(axis=0)
    labels, names = pd.factorize(groups)
    count = len(names)
    weights = np.random.default_rng(seed).multinomial(count, np.full(count, 1 / count), size=draws)
    values = (weights @ np.bincount(labels, difference)) / (weights @ np.bincount(labels))
    return float(difference.mean()), interval(values)


def interval(draws: np.ndarray, level: float = 0.95) -> list[float]:
    tail = (1 - level) / 2
    return [float(value) for value in np.quantile(draws, [tail, 1 - tail])]
