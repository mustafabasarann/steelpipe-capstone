"""Error metrics and their uncertainty (docs/decisions/0001-grouped-evaluation.md).

`predictions` arrays have one row per repeat and one column per record, so every repeat is
scored once on all records instead of averaging unequal folds.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_CHUNK = 20_000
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
    yields a paired comparison. The draws describe which orders were recorded, not the
    variation from refitting on other orders, so intervals are somewhat too narrow.
    """
    error = np.atleast_2d(predictions) - truth
    labels, names = pd.factorize(groups)
    count = len(names)

    def per_group(values: np.ndarray) -> np.ndarray:
        rows = np.atleast_2d(values)
        return np.stack([np.bincount(labels, row, minlength=count) for row in rows], axis=1)

    centred = truth - truth.mean()
    sizes, sums, squares = (per_group(v) for v in (np.ones(len(truth)), centred, centred**2))
    absolute, squared = per_group(np.abs(error)), per_group(np.square(error))
    rng = np.random.default_rng(seed)
    parts = []
    for start in range(0, draws, BOOTSTRAP_CHUNK):  # bounded memory for many draws
        size = min(BOOTSTRAP_CHUNK, draws - start)
        weights = rng.multinomial(count, np.full(count, 1 / count), size=size).astype(float)
        records = weights @ sizes
        total = weights @ squares - (weights @ sums) ** 2 / records
        residual = weights @ squared
        parts.append(
            (
                ((weights @ absolute) / records).mean(axis=1),
                np.sqrt(residual / records).mean(axis=1),
                (1 - residual / total).mean(axis=1),
            )
        )
    return dict(zip(METRICS, map(np.concatenate, zip(*parts, strict=True)), strict=True))


def interval(draws: np.ndarray, level: float = 0.95) -> list[float]:
    tail = (1 - level) / 2
    return [float(value) for value in np.quantile(draws, [tail, 1 - tail])]
