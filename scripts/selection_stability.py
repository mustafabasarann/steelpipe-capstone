"""Experiment 0009: does the selected family depend on the random seed? Closes gaps of 0006."""

from __future__ import annotations

import json
import warnings
from collections import Counter

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel

from steelpipe.data.contract import PROJECT_ROOT, load_contract
from steelpipe.data.groups import chemistry_group_ids, group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import (
    EXPERIMENTS_DIR,
    TARGETS,
    load_predictions,
    prediction_matrix,
    record_run,
)
from steelpipe.evaluation.metrics import group_bootstrap, interval
from steelpipe.evaluation.sensitivity import chronological_split
from steelpipe.evaluation.splits import FOLDS, REPEATS, grouped_folds
from steelpipe.evaluation.tuning import (
    SELECTED,
    _outer_task,
    choice_from_dict,
    load_nested_config,
    select_model,
    tune_family,
)
from steelpipe.features.build import build_features
from steelpipe.models.intervals import error_margins, margin_classes

NEWEST_SEEDS = (77, 0)  # the seeds of experiment 0006


class Stability(BaseModel):
    name: str = "0009-selection-stability"
    purpose: str = "Dependence of the selected family on the seed, and gaps of experiment 0006"
    nested: str = "0005-nested-tuning"
    seeds: tuple[int, ...] = tuple(range(101, 111))


def seed_study(config: Stability, frame, groups) -> dict:
    search = load_nested_config(PROJECT_ROOT / "configs/experiment/nested_tuning.toml")
    tasks = [(t, s, f) for t in TARGETS for s in config.seeds for f in search.families]
    found = Parallel(n_jobs=6)(
        delayed(tune_family)(f, frame, groups, t, search.trials, search.inner_folds, s)
        for t, s, f in tasks
    )
    result = {}
    for target in TARGETS:
        choices = {
            family: [c for c, (t, _, f) in zip(found, tasks, strict=True) if (t, f) == key]
            for family in search.families
            for key in [(target, family)]
        }
        errors = pd.DataFrame({f: [c.inner_mae for c in cs] for f, cs in choices.items()})
        winners = [select_model([choices[f][i] for f in choices]).model for i in errors.index]
        best = errors.mean().idxmin()
        distance = (errors[best] - errors[best].median()).abs()
        typical = errors.assign(distance=distance).sort_values(["distance", best]).index[0]
        result[target] = {
            "selected_counts": dict(Counter(winners)),
            "mean_inner_mae": errors.mean().to_dict(),
            "sd_inner_mae": errors.std().to_dict(),
            "recommended": choices[best][typical].as_dict() | {"seed": config.seeds[typical]},
        }
    return result


def newest(frame, groups, nested) -> dict:
    search = load_nested_config(PROJECT_ROOT / "configs/experiment/nested_tuning.toml")
    train, test = chronological_split(frame, groups)
    labels = groups.iloc[test].to_numpy()
    tasks = [(t, f) for t in TARGETS for f in search.families]
    found = Parallel(n_jobs=6)(
        delayed(_outer_task)(f, train, test, NEWEST_SEEDS, frame, groups, t, search)
        for t, f in tasks
    )
    estimates = {task: prediction for task, (_, prediction) in zip(tasks, found, strict=True)}
    result = {}
    for target in TARGETS:
        truth, result[target] = frame[target].to_numpy()[test], {}
        base = group_bootstrap(truth, estimates[target, "grade_mean"][None, :], labels, 20_000)
        for family in search.families:
            estimate = estimates[target, family]
            draws = group_bootstrap(truth, estimate[None, :], labels, 20_000)
            usual = prediction_matrix(nested, target, family)[:, test]
            result[target][family] = {
                "mae": float(np.abs(estimate - truth).mean()),
                "usual_mae": float(np.abs(usual - truth).mean()),
                "minus_grade_mean_95": interval(draws["mae"] - base["mae"]),
            }
    return result


def _melt_fold(choice, target, frame, test):
    warnings.filterwarnings("ignore")
    features = build_features(frame, choice.features)
    model = choice.build(0).fit(features[~test], frame[target][~test])
    return model.predict(features[test])


def unseen_melt_coverage(frame, contract, nested, final) -> dict:
    melts, classes = chemistry_group_ids(frame, contract), margin_classes(frame["grade"])
    folds = np.array([grouped_folds(melts, frame["grade"], FOLDS, s) for s in range(REPEATS)])
    result = {}
    for target in TARGETS:
        truth, choice = frame[target].to_numpy(), choice_from_dict(final[target]["choice"])
        usual = np.abs(prediction_matrix(nested, target, SELECTED) - truth)
        margins = error_margins(usual, frame["grade"])
        margin = classes.map(margins["by_grade"]).fillna(margins["rare"]).to_numpy()
        cells = [(r, folds[r] == k) for r in range(REPEATS) for k in range(FOLDS)]
        parts = Parallel(n_jobs=6)(delayed(_melt_fold)(choice, target, frame, m) for _, m in cells)
        error = np.empty(folds.shape)
        for (repeat, member), part in zip(cells, parts, strict=True):
            error[repeat, member] = np.abs(part - truth[member])
        inside = error <= margin
        result[target] = {
            "model": choice.model,
            "mae": float(error.mean()),
            "coverage": float(inside.mean()),
            "by_class": {
                str(name): float(inside[:, (classes == name).to_numpy()].mean())
                for name in classes.unique()
            },
        }
    return result


def main() -> None:
    warnings.filterwarnings("ignore")
    contract, config = load_contract(), Stability()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    nested = load_predictions(config.nested, dataset.sha256)
    stored = (EXPERIMENTS_DIR / config.nested / "result.json").read_text(encoding="utf-8")

    def work():
        return pd.DataFrame(), {
            "seeds": seed_study(config, frame, groups),
            "newest_orders": newest(frame, groups, nested),
            "unseen_melts": unseen_melt_coverage(
                frame, contract, nested, json.loads(stored)["final"]
            ),
        }

    record = record_run(config, dataset, work)
    print(json.dumps({k: record[k] for k in ("seeds", "newest_orders", "unseen_melts")}, indent=1))


if __name__ == "__main__":
    main()
