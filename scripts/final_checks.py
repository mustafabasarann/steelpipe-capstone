"""Experiment 0013: how well the served 90% margins hold in the harder tests of experiment 0011."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from final_selection import FinalSelection, tasks
from joblib import Parallel, delayed
from pydantic import BaseModel

from steelpipe.data.contract import load_contract
from steelpipe.data.groups import chemistry_group_ids, group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import (
    TARGETS,
    load_predictions,
    prediction_matrix,
    record_run,
)
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models.bundle import load_model_config
from steelpipe.models.intervals import error_margins, margin_classes
from steelpipe.models.registry import make_model

SPEC = FeatureSpec(carbon_equivalent="iiw")


class FinalChecks(BaseModel):
    name: str = "0013-final-checks"
    purpose: str = "Coverage of the served margins on unseen melts and forward in time"
    experiment: str
    models: dict[str, str]


def _absolute_error(name, frame, features, target, train, test, seed) -> np.ndarray:
    model = make_model(name, SPEC, seed).fit(features.iloc[train], frame[target].iloc[train])
    return np.abs(model.predict(features.iloc[test]) - frame[target].to_numpy()[test])


def main() -> None:
    contract, served = load_contract(), load_model_config()
    config = FinalChecks(experiment=served.experiment, models=served.models)
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    melts, features = chemistry_group_ids(frame, contract), build_features(frame, SPEC)
    grouped = load_predictions(config.experiment, dataset.sha256)
    classes = margin_classes(frame["grade"])
    work = [t for t in tasks(FinalSelection(), frame, groups, melts) if t[0] != "new_orders"]

    def run():
        result = {}
        for target in TARGETS:
            name = config.models[target]
            usual = np.abs(prediction_matrix(grouped, target, name) - frame[target].to_numpy())
            margins = error_margins(usual, frame["grade"])
            margin = classes.map(margins["by_grade"]).fillna(margins["rare"]).to_numpy()
            found = Parallel(n_jobs=6)(
                delayed(_absolute_error)(name, frame, features, target, train, test, seed)
                for _, seed, train, test in work
            )
            result[target] = {"model": name}
            for wanted in ("unseen_melts", "forward_in_time"):
                parts = [
                    (error, error <= margin[test], classes.to_numpy()[test])
                    for (kind, _, _, test), error in zip(work, found, strict=True)
                    if kind == wanted
                ]
                error, inside, names = (np.concatenate(x) for x in zip(*parts, strict=True))
                result[target][wanted] = {
                    "mae": float(error.mean()),
                    "coverage": float(inside.mean()),
                    "by_class": {
                        str(c): {
                            "coverage": float(inside[names == c].mean()),
                            "records": int((classes == c).sum()),
                        }
                        for c in np.unique(names)
                    },
                }
        return pd.DataFrame(), {"results": result}

    record = record_run(config, dataset, run)
    print(json.dumps(record["results"], indent=1))


if __name__ == "__main__":
    main()
