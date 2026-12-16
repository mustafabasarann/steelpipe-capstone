"""Experiment 0007: does deleting unusual records help, and do warnings predict errors?

Deletion is decided from training folds only. The honest score always uses every test record.
The second score also drops unusual test records; it shows how such a cleanup flatters a model.
"""

from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel
from sklearn.ensemble import IsolationForest

from steelpipe.anomaly.reference import ReferenceProfile
from steelpipe.data.contract import load_contract
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import (
    TARGETS,
    load_predictions,
    prediction_matrix,
    record_run,
)
from steelpipe.evaluation.metrics import METRICS, group_bootstrap, interval, pooled_metrics
from steelpipe.evaluation.splits import iter_splits, load_manifest
from steelpipe.evaluation.tuning import SELECTED
from steelpipe.features.build import NUMERIC, FeatureSpec, build_features
from steelpipe.models.registry import make_model


class Deletion(BaseModel):
    name: str = "0007-anomaly-deletion"
    purpose: str = "Effect of deleting unusual training records; error of records with warnings"
    shares: tuple[float, ...] = (0.0, 0.02, 0.05, 0.10)
    models: tuple[str, ...] = ("ridge", "xgboost")
    nested: str = "0005-nested-tuning"


def _split(split, config, frame, features):
    warnings.filterwarnings("ignore")
    train, test = frame.iloc[split.train], frame.iloc[split.test]
    fills = train[list(NUMERIC)].median()
    known, asked = (part[list(NUMERIC)].fillna(fills) for part in (train, test))
    forest = IsolationForest(n_estimators=300, random_state=split.repeat).fit(known)
    train_score, test_score = -forest.score_samples(known), -forest.score_samples(asked)
    parts = []
    for share in config.shares:
        limit = np.quantile(train_score, 1 - share) if share else np.inf
        keep = train_score <= limit
        for target in TARGETS:
            for name in config.models:
                model = make_model(name, FeatureSpec(carbon_equivalent="iiw"), split.repeat)
                model.fit(features.iloc[split.train][keep], train[target][keep])
                parts.append(
                    pd.DataFrame(
                        {
                            "repeat": split.repeat,
                            "fold": split.fold,
                            "position": split.test,
                            "target": target,
                            "model": f"{name} {share:g}",
                            "prediction": model.predict(features.iloc[split.test]),
                            "unusual": test_score > limit,
                        }
                    )
                )
    return pd.concat(parts)


def warning_matrix(frame, groups, manifest) -> np.ndarray:
    """repeats x records: would the record get a warning if its order were new?"""
    flagged = np.zeros((len(manifest["grouped"]), len(frame)), dtype=bool)

    def one(split):
        profile = ReferenceProfile().fit(frame.iloc[split.train], groups.iloc[split.train])
        # Without the measured strength: a rule that reads it would make the result circular.
        findings = profile.check(frame.iloc[split.test].drop(columns=["uts", "ys"]))
        rows = {f.row_id for f in findings if f.code not in ("isolated_record",)}
        return split, frame.index[split.test].astype(str).isin(rows)

    for split, found in Parallel(n_jobs=-1)(
        delayed(one)(split) for split in iter_splits(manifest, "grouped")
    ):
        flagged[split.repeat, split.test] = found
    return flagged


def main() -> None:
    contract, config = load_contract(), Deletion()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    manifest = load_manifest(groups, dataset.sha256)
    features = build_features(frame, FeatureSpec(carbon_equivalent="iiw"))
    nested = load_predictions(config.nested, dataset.sha256)

    def work():
        found = pd.concat(
            Parallel(n_jobs=-1)(
                delayed(_split)(split, config, frame, features)
                for split in iter_splits(manifest, "grouped")
            ),
            ignore_index=True,
        )
        effect = {}
        for target in TARGETS:
            truth, effect[target] = frame[target].to_numpy(), {}
            for name in config.models:
                base = prediction_matrix(found, target, f"{name} 0")
                for share in config.shares:
                    label = f"{name} {share:g}"
                    matrix = prediction_matrix(found, target, label)
                    part = found[(found["target"] == target) & (found["model"] == label)]
                    usual = part[~part["unusual"]]
                    error = usual["prediction"].to_numpy() - truth[usual["position"]]
                    row = {
                        "all_test_records": pooled_metrics(truth, matrix),
                        "unusual_test_records_dropped": {
                            "share_dropped": float(part["unusual"].mean()),
                            "mae": float(np.abs(error).mean()),
                            "rmse": float(np.sqrt((error**2).mean())),
                        },
                    }
                    if share:
                        ids = groups.to_numpy()
                        before, after = (
                            group_bootstrap(truth, m, ids, 20_000) for m in (base, matrix)
                        )
                        row["deleted_minus_kept_95"] = {
                            m: interval(after[m] - before[m]) for m in METRICS
                        }
                    effect[target][label] = row
        flagged, warned = warning_matrix(frame, groups, manifest), {}
        for target in TARGETS:
            error = np.abs(prediction_matrix(nested, target, SELECTED) - frame[target].to_numpy())
            warned[target] = {
                "mae_with_warning": float(error[flagged].mean()),
                "mae_without_warning": float(error[~flagged].mean()),
            }
        warned["share_with_warning"] = float(flagged.mean())
        return found, {"deletion": effect, "warnings": warned}

    record = record_run(config, dataset, work)
    print(json.dumps({k: record[k] for k in ("deletion", "warnings")}, indent=1))


if __name__ == "__main__":
    main()
