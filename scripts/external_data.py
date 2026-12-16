"""Experiment 0015: does published data improve the final models? Rules were written beforehand."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel

from steelpipe.data.contract import load_contract
from steelpipe.data.groups import chemistry_group_ids, group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import GRADE_MIN_RECORDS, TARGETS, record_run
from steelpipe.evaluation.sensitivity import rolling_splits
from steelpipe.evaluation.splits import FOLDS, grouped_folds
from steelpipe.external import (
    chemistry_prior,
    fit_law,
    load_catalogue,
    load_members,
    load_tubes,
    published_law,
)
from steelpipe.features.build import CATEGORICAL, FeatureSpec, build_features
from steelpipe.models.registry import AVERAGE, make_model

SPEC = FeatureSpec(carbon_equivalent="iiw")
LEARNERS = {"uts": "xgboost", "ys": AVERAGE}  # the final models, docs/decisions/0009
VARIANTS = (
    "base",
    "tube_law_alone",  # published law, no company data
    "tube_feature",  # its estimate as one more input
    "tube_residual",  # the model learns what the law misses
    "own_law_residual",  # control: same equation, fitted to the company's training records
    "pooled_tubes",
    "catalogue_feature",
    "catalogue_residual",
    "pooled_catalogue",
    "weighted_catalogue",  # the same rows, each with a tenth of a company record's weight
    "members_feature",
)
WEIGHT = 0.1
TESTS = ("new_orders", "unseen_melts", "forward_in_time", "unseen_grade")


class ExternalData(BaseModel):
    name: str = "0015-external-data"
    purpose: str = "Compare ways of adding published data with the final models"
    seeds: tuple[int, ...] = tuple(range(300, 320))
    blocks: int = 6
    forward_share: float = 0.6
    forward_seeds: int = 5
    grade_seeds: int = 5
    draws: int = 20_000
    level: float = 0.05
    worst_allowed: float = 1.02


def _with_prior(spec: FeatureSpec) -> SimpleNamespace:
    return SimpleNamespace(
        numeric=[*spec.numeric, "prior"], categorical=spec.categorical, use_grade=spec.use_grade
    )


def outside_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Published rows as company rows: unknown numbers stay blank, names become EXTERNAL."""
    numeric = {"furnace_temp": np.nan, "furnace_speed": np.nan}
    if "deformation" not in frame:
        numeric["deformation"] = np.nan
    return frame.assign(**numeric, **dict.fromkeys(CATEGORICAL, "EXTERNAL"))


def fit_weighted(learner, seed, inputs, truth, weights):
    """The registry models accept no weights as a whole, so the average is built here."""
    names = ("ridge", "xgboost") if learner == AVERAGE else (learner,)
    models = [make_model(name, SPEC, seed) for name in names]
    for model in models:
        model.fit(inputs, truth, model__sample_weight=weights)
    return lambda new: np.mean([model.predict(new) for model in models], axis=0)


def predict_variant(variant, target, seed, train: pd.DataFrame, test: pd.DataFrame, outside):
    """Estimates for `test`; only `train` and published data are used."""
    learner = LEARNERS[target]
    inputs, truth, new = build_features(train, SPEC), train[target], build_features(test, SPEC)
    if variant == "base":
        return make_model(learner, SPEC, seed).fit(inputs, truth).predict(new)
    if variant.startswith(("pooled", "weighted")):
        extra = outside_rows(outside["tubes" if variant == "pooled_tubes" else "catalogue"])
        both = pd.concat([train, extra], ignore_index=True)
        share = WEIGHT if variant.startswith("weighted") else 1.0
        weights = np.r_[np.ones(len(train)), np.full(len(extra), share)]
        return fit_weighted(learner, seed, build_features(both, SPEC), both[target], weights)(new)
    if variant == "own_law_residual":
        law = fit_law(train, target)
        before, after = law.predict(train), law.predict(test)
    elif variant.startswith("tube"):
        law = outside["law"][target]
        before, after = law.predict(train), law.predict(test)
    else:
        rows = outside[variant.removesuffix("_feature").removesuffix("_residual")]
        before, after = (chemistry_prior(rows, target, part) for part in (train, test))
    if variant.endswith("alone"):
        return after
    if variant.endswith("feature"):
        model = make_model(learner, _with_prior(SPEC), seed)
        return model.fit(inputs.assign(prior=before), truth).predict(new.assign(prior=after))
    model = make_model(learner, SPEC, seed).fit(inputs, truth - before)
    return after + model.predict(new)


def tasks(config, frame, groups, melts):
    result = []
    for name, labels in (("new_orders", groups), ("unseen_melts", melts)):
        for seed in config.seeds:
            folds = grouped_folds(labels, frame["grade"], FOLDS, seed)
            result += [
                (name, seed, np.flatnonzero(folds != k), np.flatnonzero(folds == k))
                for k in range(FOLDS)
            ]
    for train, test in rolling_splits(frame, groups, config.blocks, config.forward_share):
        result += [("forward_in_time", s, train, test) for s in range(config.forward_seeds)]
    for grade in frame["grade"].unique():
        test = (frame["grade"] == grade).to_numpy()
        related = groups.isin(set(groups[test])).to_numpy()
        split = np.flatnonzero(~related), np.flatnonzero(test)
        result += [("unseen_grade", s, *split) for s in range(config.grade_seeds)]
    return result


def _errors(frame, outside, target, train, test, seed) -> np.ndarray:
    part, rest = frame.iloc[train], frame.iloc[test]
    truth = rest[target].to_numpy()
    return np.stack(
        [predict_variant(v, target, seed, part, rest, outside) - truth for v in VARIANTS]
    )


def evaluate(config, frame, outside, work, target, melts) -> dict:
    found = Parallel(n_jobs=6)(
        delayed(_errors)(frame, outside, target, train, test, seed) for _, seed, train, test in work
    )
    size = len(frame)
    labels, names = pd.factorize(melts)
    member = np.eye(len(names))[labels]
    weights = np.random.default_rng(0).multinomial(
        len(names), np.full(len(names), 1 / len(names)), config.draws
    )
    comparisons = len(TARGETS) * (len(VARIANTS) - 1)
    tail = config.level / comparisons / 2
    truth, tests = frame[target].to_numpy(), {}
    for name in TESTS:
        absolute, squared = np.zeros((len(VARIANTS), size)), np.zeros((len(VARIANTS), size))
        signed, count = np.zeros((len(VARIANTS), size)), np.zeros(size)
        for (test_name, _, _, test), error in zip(work, found, strict=True):
            if test_name == name:
                absolute[:, test] += np.abs(error)
                squared[:, test] += error**2
                signed[:, test] += error
                count[test] += 1
        seen = count > 0
        spread = float(np.average((truth - np.average(truth, weights=count)) ** 2, weights=count))
        per_melt = absolute @ member  # variants x melts
        drawn = (per_melt @ weights.T) / (member.T @ count @ weights.T)  # variants x draws
        rows = {}
        for position, variant in enumerate(VARIANTS):
            mse = squared[position].sum() / count.sum()
            against = drawn[position] - drawn[0]
            rows[variant] = {
                "mae": float(absolute[position].sum() / count.sum()),
                "rmse": float(np.sqrt(mse)),
                "r2": float(1 - mse / spread),
                "bias": float(signed[position].sum() / count.sum()),
                "mae_minus_base_95": np.quantile(against, [0.025, 0.975]).tolist(),
                "mae_minus_base_corrected": np.quantile(against, [tail, 1 - tail]).tolist(),
                "mae_by_grade": {
                    str(grade): float(absolute[position, own].sum() / count[own].sum())
                    for grade, records in frame["grade"].value_counts().items()
                    if records >= GRADE_MIN_RECORDS
                    and count[own := (frame["grade"] == grade).to_numpy() & seen].sum()
                },
            }
        tests[name] = {"records": int(seen.sum()), "variants": rows}
    return tests


def verdict(tests: dict, variant: str, config: ExternalData) -> dict:
    """The rule of docs/experiments/0015: clearly better somewhere and never notably worse."""
    decisive = TESTS[:3]
    rows = {name: tests[name]["variants"] for name in decisive}
    relative = {name: part[variant]["mae"] / part["base"]["mae"] for name, part in rows.items()}
    clear = [n for n, part in rows.items() if part[variant]["mae_minus_base_corrected"][1] < 0]
    lower_rmse = all(part[variant]["rmse"] <= part["base"]["rmse"] * 1.01 for part in rows.values())
    return {
        "relative_mae": relative,
        "clearly_better_in": clear,
        "better": bool(clear) and max(relative.values()) <= config.worst_allowed and lower_rmse,
    }


def main() -> None:
    contract, config = load_contract(), ExternalData()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    melts = chemistry_group_ids(frame, contract)
    outside = {
        "law": {target: published_law(target) for target in TARGETS},
        "tubes": load_tubes().dropna(),
        "catalogue": load_catalogue(),
        "members": load_members(),
    }
    work = tasks(config, frame, groups, melts)

    def run():
        results = {}
        for target in TARGETS:
            tests = evaluate(config, frame, outside, work, target, melts)
            results[target] = {
                "law": vars(outside["law"][target]),
                "tests": tests,
                "verdict": {v: verdict(tests, v, config) for v in VARIANTS[1:]},
            }
        rows = {name: len(outside[name]) for name in ("tubes", "catalogue", "members")}
        return pd.DataFrame(), {"outside_rows": rows, "results": results}

    record = record_run(config, dataset, run)
    for target in TARGETS:
        for name, part in record["results"][target]["tests"].items():
            print(f"\n{target} {name} ({part['records']} records)")
            table = pd.DataFrame(part["variants"]).T.drop(columns="mae_by_grade")
            print(table.map(lambda v: np.round(v, 2) if isinstance(v, list) else round(v, 3)))
        print(json.dumps(record["results"][target]["verdict"], indent=1))


if __name__ == "__main__":
    main()
