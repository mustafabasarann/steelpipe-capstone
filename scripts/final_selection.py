"""Experiment 0011: choose the final model of each target by a rule written beforehand."""

from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel

from steelpipe.data.contract import load_contract
from steelpipe.data.groups import chemistry_group_ids, group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import TARGETS, record_run
from steelpipe.evaluation.sensitivity import rolling_splits
from steelpipe.evaluation.splits import FOLDS, grouped_folds
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models.registry import make_model

FITTED = ("grade_mean", "ridge", "random_forest", "lightgbm", "xgboost")
AVERAGE = "ridge_xgboost_average"
CANDIDATES = (*FITTED, AVERAGE)  # from simplest to most complex
TESTS = ("new_orders", "unseen_melts", "forward_in_time")


class FinalSelection(BaseModel):
    name: str = "0011-final-selection"
    purpose: str = "Choose the final model of each target with three generalisation tests"
    seeds: tuple[int, ...] = tuple(range(200, 220))
    blocks: int = 6
    forward_share: float = 0.6
    forward_seeds: int = 5
    admissible: float = 1.05
    tie: float = 0.02
    draws: int = 5000


def choose(mae: np.ndarray, config: FinalSelection) -> int:
    """Index of the chosen candidate. `mae` is tests x candidates, simplest candidate first."""
    relative = mae / mae.min(axis=1, keepdims=True)
    worst = np.where(relative[0] <= config.admissible, relative.max(axis=0), np.inf)
    return int(np.flatnonzero(worst <= worst.min() + config.tie)[0])


def _errors(frame, features, target, train, test, seed) -> np.ndarray:
    """Signed errors, candidates x test records."""
    spec = FeatureSpec(carbon_equivalent="iiw")
    truth = frame[target].to_numpy()
    found = {}
    for name in FITTED:
        model = make_model(name, spec, seed)
        model.fit(features.iloc[train], frame[target].iloc[train])
        found[name] = model.predict(features.iloc[test])
    found[AVERAGE] = (found["ridge"] + found["xgboost"]) / 2
    return np.stack([found[name] for name in CANDIDATES]) - truth[test]


def tasks(config, frame, groups, melts) -> list[tuple[str, int, np.ndarray, np.ndarray]]:
    result = []
    for test_name, labels in (("new_orders", groups), ("unseen_melts", melts)):
        for seed in config.seeds:
            folds = grouped_folds(labels, frame["grade"], FOLDS, seed)
            result += [
                (test_name, seed, np.flatnonzero(folds != k), np.flatnonzero(folds == k))
                for k in range(FOLDS)
            ]
    for train, test in rolling_splits(frame, groups, config.blocks, config.forward_share):
        result += [("forward_in_time", s, train, test) for s in range(config.forward_seeds)]
    return result


def evaluate(config, frame, features, work, target, melts) -> dict:
    found = Parallel(n_jobs=6)(
        delayed(_errors)(frame, features, target, train, test, seed)
        for _, seed, train, test in work
    )
    shape = (len(TESTS), len(CANDIDATES), len(frame))
    absolute, squared, count = np.zeros(shape), np.zeros(shape), np.zeros((len(TESTS), len(frame)))
    for (name, _, _, test), error in zip(work, found, strict=True):
        position = TESTS.index(name)
        absolute[position][:, test] += np.abs(error)
        squared[position][:, test] += error**2
        count[position, test] += 1
    mae = absolute.sum(axis=2) / count.sum(axis=1, keepdims=True)
    rmse = np.sqrt(squared.sum(axis=2) / count.sum(axis=1, keepdims=True))
    chosen = choose(mae, config)

    labels, names = pd.factorize(melts)
    member = np.eye(len(names))[labels]  # records x melts
    weights = np.random.default_rng(0).multinomial(
        len(names), np.full(len(names), 1 / len(names)), config.draws
    )
    per_melt, size = absolute @ member, count @ member  # tests x candidates x melts, tests x melts
    drawn = np.einsum("tcm,dm->dtc", per_melt, weights) / (weights @ size.T)[:, :, None]
    picks = Counter(choose(draw, config) for draw in drawn)
    against = drawn - drawn[:, :, [chosen]]
    return {
        "chosen": CANDIDATES[chosen],
        "bootstrap_share": {CANDIDATES[i]: n / config.draws for i, n in picks.most_common()},
        "worst_relative_error": dict(
            zip(CANDIDATES, (mae / mae.min(axis=1, keepdims=True)).max(axis=0), strict=True)
        ),
        "tests": {
            name: {
                candidate: {
                    "mae": float(mae[t, c]),
                    "rmse": float(rmse[t, c]),
                    "relative_mae": float(mae[t, c] / mae[t].min()),
                    "mae_minus_chosen_95": np.quantile(against[:, t, c], [0.025, 0.975]).tolist(),
                }
                for c, candidate in enumerate(CANDIDATES)
            }
            for t, name in enumerate(TESTS)
        },
    }


def main() -> None:
    contract, config = load_contract(), FinalSelection()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    melts = chemistry_group_ids(frame, contract)
    features = build_features(frame, FeatureSpec(carbon_equivalent="iiw"))
    work = tasks(config, frame, groups, melts)

    def run():
        blocks = [
            {"train": len(train), "test": len(test)}
            for name, seed, train, test in work
            if name == "forward_in_time" and seed == 0
        ]
        results = {
            target: evaluate(config, frame, features, work, target, melts) for target in TARGETS
        }
        return pd.DataFrame(), {"forward_blocks": blocks, "results": results}

    record = record_run(config, dataset, run)
    print(json.dumps({k: record[k] for k in ("forward_blocks", "results")}, indent=1))


if __name__ == "__main__":
    main()
