"""Nested model selection (docs/decisions/0008-model-selection-rule.md).

Model family, feature options and settings are chosen on inner grouped folds of the training
part only. The outer folds just measure how well this whole procedure predicts new orders.
"""

from __future__ import annotations

import tomllib
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import optuna
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel, ConfigDict, Field
from sklearn.exceptions import ConvergenceWarning

from steelpipe.data.contract import DataContract
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import Dataset
from steelpipe.evaluation.experiment import (
    EXPERIMENTS_DIR,
    TARGETS,
    record_run,
    summarise_grouped,
)
from steelpipe.evaluation.splits import grouped_folds, iter_splits
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models.registry import make_model

SELECTED = "selected"
NETWORKS = {"16": (16,), "32": (32,), "64": (64,), "32-16": (32, 16)}
# Starting point of every search, so tuning can be compared with the untuned models.
REFERENCE_PARAMS = {
    "ridge": {"alpha": 1.0},
    "random_forest": {"max_features": 1.0, "min_samples_leaf": 1},
    "lightgbm": {
        "n_estimators": 200, "learning_rate": 0.05, "num_leaves": 15, "min_child_samples": 20,
        "subsample": 1.0, "colsample_bytree": 1.0, "reg_lambda": 0.01,
    },
    "xgboost": {
        "n_estimators": 200, "learning_rate": 0.05, "max_depth": 4, "min_child_weight": 1.0,
        "subsample": 0.9, "colsample_bytree": 0.9, "reg_lambda": 1.0,
    },
    "mlp": {"network": "32", "alpha": 1.0, "activation": "tanh"},
}  # fmt: skip


class NestedConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    purpose: str
    scheme: Literal["grouped"] = "grouped"
    families: tuple[str, ...] = Field(min_length=1)
    trials: int = Field(ge=1)
    inner_folds: int = Field(ge=2)


@dataclass(frozen=True)
class Choice:
    """A tuned model family with its error on the inner folds."""

    model: str
    features: FeatureSpec
    params: dict
    inner_mae: float

    def build(self, seed: int):
        return make_model(self.model, self.features, seed, self.params)

    def as_dict(self) -> dict:
        return {
            "model": self.model,
            "features": self.features.model_dump(),
            "params": self.params,
            "inner_mae": self.inner_mae,
        }


def load_nested_config(path: Path) -> NestedConfig:
    return NestedConfig.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


def suggest(trial: optuna.Trial, family: str) -> dict:
    if family == "ridge":
        return {"alpha": trial.suggest_float("alpha", 1e-2, 1e3, log=True)}
    if family == "random_forest":
        return {
            "max_features": trial.suggest_float("max_features", 0.2, 1.0),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 10),
        }
    if family == "mlp":
        return {
            "network": trial.suggest_categorical("network", list(NETWORKS)),
            "alpha": trial.suggest_float("alpha", 1e-2, 1e2, log=True),
            "activation": trial.suggest_categorical("activation", ["tanh", "relu"]),
        }
    boosting = {
        "n_estimators": trial.suggest_int("n_estimators", 50, 600, log=True),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.4, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-2, 30, log=True),
    }
    if family == "lightgbm":
        return boosting | {
            "num_leaves": trial.suggest_int("num_leaves", 4, 31),
            "min_child_samples": trial.suggest_int("min_child_samples", 5, 40),
        }
    if family == "xgboost":
        return boosting | {
            "max_depth": trial.suggest_int("max_depth", 2, 6),
            "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 20.0, log=True),
        }
    raise ValueError(f"no search space for model family: {family}")


def model_params(family: str, searched: dict) -> dict:
    """Translate searched values to constructor arguments."""
    params = dict(searched)
    if family == "mlp":
        params["hidden_layer_sizes"] = NETWORKS[params.pop("network")]
    if family == "lightgbm":
        params["subsample_freq"] = 1  # without it LightGBM ignores subsample
    return params


def inner_mae(
    family: str,
    spec: FeatureSpec,
    params: dict,
    frame: pd.DataFrame,
    target: str,
    folds: np.ndarray,
    seed: int,
) -> float:
    """MAE over all given records, each predicted by a model that did not see its group."""
    features, truth = build_features(frame, spec), frame[target].to_numpy()
    error = np.empty(len(frame))
    for fold in np.unique(folds):
        test = folds == fold
        model = make_model(family, spec, seed, params)
        model.fit(features[~test], frame[target][~test])
        error[test] = np.abs(model.predict(features[test]) - truth[test])
    return float(error.mean())


def tune_family(
    family: str,
    frame: pd.DataFrame,
    groups: pd.Series,
    target: str,
    trials: int,
    inner_folds: int,
    seed: int,
) -> Choice:
    """Choose features and settings of one family using only the records in `frame`."""
    folds = grouped_folds(groups, frame["grade"], inner_folds, seed)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=ConvergenceWarning)
        if family == "grade_mean":
            spec = FeatureSpec(carbon_equivalent="none")
            return Choice(family, spec, {}, inner_mae(family, spec, {}, frame, target, folds, seed))

        def objective(trial: optuna.Trial) -> float:
            spec = FeatureSpec(
                carbon_equivalent=trial.suggest_categorical("ceq", ["none", "iiw", "company"]),
                use_grade=trial.suggest_categorical("grade", [True, False]),
            )
            params = model_params(family, suggest(trial, family))
            trial.set_user_attr("choice", (spec, params))
            return inner_mae(family, spec, params, frame, target, folds, seed)

        optuna.logging.set_verbosity(optuna.logging.WARNING)
        study = optuna.create_study(sampler=optuna.samplers.TPESampler(seed=seed))
        study.enqueue_trial({"ceq": "iiw", "grade": True, **REFERENCE_PARAMS[family]})
        study.optimize(objective, n_trials=trials)
    spec, params = study.best_trial.user_attrs["choice"]
    return Choice(family, spec, params, float(study.best_value))


def select_model(choices: list[Choice]) -> Choice:
    """The rule of decision 0008: lowest inner MAE; on an exact tie the first, simpler family."""
    return min(choices, key=lambda choice: choice.inner_mae)


def _outer_task(
    family: str,
    train: np.ndarray,
    test: np.ndarray,
    seeds: tuple[int, int],
    frame: pd.DataFrame,
    groups: pd.Series,
    target: str,
    config: NestedConfig,
) -> tuple[Choice, np.ndarray]:
    search_seed, model_seed = seeds
    part = frame.iloc[train]
    choice = tune_family(
        family, part, groups.iloc[train], target, config.trials, config.inner_folds, search_seed
    )
    if not len(test):  # the choice on all records has nothing left to predict
        return choice, np.empty(0)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=ConvergenceWarning)
        model = choice.build(model_seed).fit(build_features(part, choice.features), part[target])
    return choice, model.predict(build_features(frame.iloc[test], choice.features))


def run_nested(
    config: NestedConfig,
    dataset: Dataset,
    contract: DataContract,
    manifest: dict,
    output: Path = EXPERIMENTS_DIR,
    n_jobs: int = -1,
) -> dict:
    """Measure every tuned family and the full selection, then select once on all records."""
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)

    def work() -> tuple[pd.DataFrame, dict]:
        splits = list(iter_splits(manifest, config.scheme))
        outer = [(split, target) for split in splits for target in TARGETS]
        everything = np.arange(len(frame))
        tasks = [
            (family, split.train, split.test, (1000 + 10 * split.repeat + split.fold, split.repeat))
            + (frame, groups, target, config)
            for split, target in outer
            for family in config.families
        ] + [
            (family, everything, everything[:0], (0, 0), frame, groups, target, config)
            for target in TARGETS
            for family in config.families
        ]
        found = Parallel(n_jobs=n_jobs, verbose=1)(delayed(_outer_task)(*task) for task in tasks)
        size = len(config.families)
        blocks = [found[start : start + size] for start in range(0, len(found), size)]
        parts, selections = [], []
        for (split, target), block in zip(outer, blocks, strict=False):
            chosen = select_model([choice for choice, _ in block])
            named = {choice.model: prediction for choice, prediction in block}
            for label, prediction in (named | {SELECTED: named[chosen.model]}).items():
                parts.append(
                    pd.DataFrame(
                        {
                            "repeat": split.repeat,
                            "fold": split.fold,
                            "position": split.test,
                            "target": target,
                            "model": label,
                            "prediction": prediction,
                        }
                    )
                )
            selections.append(
                {
                    "repeat": split.repeat,
                    "fold": split.fold,
                    "target": target,
                    "selected": chosen.model,
                    "families": [choice.as_dict() for choice, _ in block],
                }
            )
        predictions = pd.concat(parts, ignore_index=True)
        final = {
            target: {
                "choice": select_model([choice for choice, _ in block]).as_dict(),
                "families": [choice.as_dict() for choice, _ in block],
            }
            for target, block in zip(TARGETS, blocks[len(outer) :], strict=True)
        }
        counts = {
            target: dict(Counter(s["selected"] for s in selections if s["target"] == target))
            for target in TARGETS
        }
        return predictions, {
            "summary": summarise_grouped(predictions, frame, contract),
            "selected_counts": counts,
            "final": final,
            "outer_selections": selections,
        }

    return record_run(config, dataset, work, output)


def choice_from_dict(stored: dict) -> Choice:
    params = {
        name: tuple(value) if isinstance(value, list) else value
        for name, value in stored["params"].items()
    }
    return Choice(
        stored["model"],
        FeatureSpec.model_validate(stored["features"]),
        params,
        stored["inner_mae"],
    )
