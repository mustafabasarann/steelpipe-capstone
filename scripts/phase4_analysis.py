"""Phase 4 follow-up for the final candidate: coverage, SHAP and sensitivity checks.

Reads experiment 0005 and stores aggregates in artifacts/experiments/0006-followup.
Nothing here may change the selected models.
"""

from __future__ import annotations

import json
import warnings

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
    ExperimentConfig,
    load_predictions,
    predict_splits,
    prediction_matrix,
    record_run,
)
from steelpipe.evaluation.metrics import METRICS, group_bootstrap, interval, pooled_metrics
from steelpipe.evaluation.sensitivity import chronological_split
from steelpipe.evaluation.splits import FOLDS, REPEATS, grouped_folds, iter_splits, load_manifest
from steelpipe.evaluation.tuning import (
    SELECTED,
    _outer_task,
    choice_from_dict,
    load_nested_config,
    select_model,
)
from steelpipe.explain.shap_report import contributions, importance_row
from steelpipe.features.build import build_features
from steelpipe.models.intervals import error_margins, measured_coverage

NESTED = "0005-nested-tuning"


class FollowUp(BaseModel):
    name: str = "0006-followup"
    purpose: str = "Coverage, SHAP and sensitivity of the final candidate"
    nested: str = NESTED


def fold_matrix(predictions: pd.DataFrame) -> np.ndarray:
    part = predictions[(predictions["target"] == "uts") & (predictions["model"] == SELECTED)]
    return part.pivot(index="repeat", columns="position", values="fold").to_numpy()  # noqa: PD010


def coverage(predictions: pd.DataFrame, frame: pd.DataFrame) -> dict:
    folds, result = fold_matrix(predictions), {}
    for target in TARGETS:
        error = np.abs(prediction_matrix(predictions, target, SELECTED) - frame[target].to_numpy())
        result[target] = {
            "margins": error_margins(error, frame["grade"]),
            "measured": measured_coverage(error, folds, frame["grade"]),
        }
    return result


def _explain_split(split, target, choice, frame):
    warnings.filterwarnings("ignore")
    features = build_features(frame, choice.features)
    train, test = features.iloc[split.train], features.iloc[split.test]
    model = choice.build(split.repeat).fit(train, frame[target].iloc[split.train])
    table, _ = contributions(model, train, test)
    return importance_row(table, test).assign(repeat=split.repeat, target=target)


def shap_summary(final: dict, frame: pd.DataFrame, manifest: dict) -> dict:
    rows = pd.concat(
        Parallel(n_jobs=-1)(
            delayed(_explain_split)(split, target, choice_from_dict(final[target]["choice"]), frame)
            for target in TARGETS
            for split in iter_splits(manifest, "grouped")
        )
    )
    per_repeat = rows.groupby(["target", "input", "repeat"], as_index=False).mean()
    result = {}
    for target, part in per_repeat.groupby("target"):
        table = part.groupby("input").agg(
            mean=("mean_abs_mpa", "mean"),
            low=("mean_abs_mpa", "min"),
            high=("mean_abs_mpa", "max"),
            direction=("direction", "mean"),
        )
        result[target] = (
            table.sort_values("mean", ascending=False).astype(object).where(table.notna(), None)
        ).to_dict("index")
    return result


def scores(truth, matrix, groups) -> dict:
    draws = group_bootstrap(truth, matrix, groups, 20_000)
    return pooled_metrics(truth, matrix) | {"interval_95": {m: interval(draws[m]) for m in METRICS}}


def unseen_melts(frame: pd.DataFrame, contract) -> dict:
    """Untuned reference models when test records never share grade and chemistry with training."""
    melts = chemistry_group_ids(frame, contract)
    manifest = {
        "grouped": [
            "".join(map(str, grouped_folds(melts, frame["grade"], FOLDS, seed)))
            for seed in range(REPEATS)
        ]
    }
    config = ExperimentConfig(
        name="unseen-melts",
        purpose="sensitivity",
        scheme="grouped",
        models=("grade_mean", "ridge", "xgboost"),
        features={"carbon_equivalent": "iiw"},
    )
    found = predict_splits(config, frame, manifest)
    return {
        target: {
            model: scores(
                frame[target].to_numpy(), prediction_matrix(found, target, model), melts.to_numpy()
            )
            for model in config.models
        }
        for target in TARGETS
    } | {"groups": int(melts.nunique())}


def newest_orders(frame: pd.DataFrame, groups: pd.Series, predictions: pd.DataFrame) -> dict:
    """Run the whole selection on older orders and predict the newest ones once."""
    config = load_nested_config(PROJECT_ROOT / "configs/experiment/nested_tuning.toml")
    train, test = chronological_split(frame, groups)
    tasks = [(family, target) for target in TARGETS for family in config.families]
    found = Parallel(n_jobs=-1)(
        delayed(_outer_task)(family, train, test, (77, 0), frame, groups, target, config)
        for family, target in tasks
    )
    result = {
        "train_records": len(train),
        "test_records": len(test),
        "test_orders": int(frame["order_id"].iloc[test].nunique()),
        "left_out_related": len(frame) - len(train) - len(test),
    }
    test_groups = groups.iloc[test].to_numpy()
    for target in TARGETS:
        block = [item for item, (_, t) in zip(found, tasks, strict=True) if t == target]
        chosen = select_model([choice for choice, _ in block])
        truth = frame[target].to_numpy()[test]
        named = {choice.model: prediction for choice, prediction in block}
        usual = prediction_matrix(predictions, target, SELECTED)[:, test]
        result[target] = {
            "selected": chosen.model,
            "by_family": {m: scores(truth, p[None, :], test_groups) for m, p in named.items()},
            "bias_selected": float((named[chosen.model] - truth).mean()),
            "same_records_in_grouped_folds": scores(truth, usual, test_groups),
        }
    return result


def main() -> None:
    warnings.filterwarnings("ignore")
    contract = load_contract()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    manifest = load_manifest(groups, dataset.sha256)
    predictions = load_predictions(NESTED, dataset.sha256)
    final = json.loads((EXPERIMENTS_DIR / NESTED / "result.json").read_text(encoding="utf-8"))[
        "final"
    ]

    def work():
        results = {
            "coverage": coverage(predictions, frame),
            "shap": shap_summary(final, frame, manifest),
            "unseen_melts": unseen_melts(frame, contract),
            "newest_orders": newest_orders(frame, groups, predictions),
        }
        return pd.DataFrame(), results

    record = record_run(FollowUp(), dataset, work)
    print(json.dumps({k: record[k] for k in ("coverage", "shap", "unseen_melts")}, indent=1))
    print(json.dumps(record["newest_orders"], indent=1))


if __name__ == "__main__":
    main()
