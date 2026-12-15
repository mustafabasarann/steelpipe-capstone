"""Experiment 0010: candidates of experiment 0009 and the served settings on the hard tests."""

from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
from pydantic import BaseModel
from selection_stability import unseen_melt_coverage

from steelpipe.data.contract import load_contract
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import (
    EXPERIMENTS_DIR,
    TARGETS,
    load_predictions,
    record_run,
)
from steelpipe.evaluation.sensitivity import chronological_split
from steelpipe.evaluation.tuning import choice_from_dict
from steelpipe.features.build import build_features


class CandidateCheck(BaseModel):
    name: str = "0010-candidate-check"
    purpose: str = "Hard tests of the candidates recommended by 0009; does not select"
    nested: str = "0005-nested-tuning"
    stability: str = "0009-selection-stability"


def _stored(name: str) -> dict:
    return json.loads((EXPERIMENTS_DIR / name / "result.json").read_text(encoding="utf-8"))


def main() -> None:
    warnings.filterwarnings("ignore")
    contract, config = load_contract(), CandidateCheck()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    nested = load_predictions(config.nested, dataset.sha256)
    untuned = {
        "model": "xgboost",
        "features": {"carbon_equivalent": "iiw", "use_grade": True},
        "params": {},
        "inner_mae": float("nan"),
    }
    served, seeds = _stored(config.nested)["final"], _stored(config.stability)["seeds"]
    sets = {
        "served": {t: {"choice": served[t]["choice"]} for t in TARGETS},
        "recommended": {t: {"choice": seeds[t]["recommended"]} for t in TARGETS},
        "untuned_xgboost": {t: {"choice": untuned} for t in TARGETS},
    }
    train, test = chronological_split(frame, groups)

    def newest(final: dict) -> dict:
        result = {}
        for target in TARGETS:
            choice = choice_from_dict(final[target]["choice"])
            features = build_features(frame, choice.features)
            model = choice.build(0).fit(features.iloc[train], frame[target].iloc[train])
            error = np.abs(model.predict(features.iloc[test]) - frame[target].to_numpy()[test])
            result[target] = float(error.mean())
        return result

    def work():
        return pd.DataFrame(), {
            "unseen_melts": {
                name: unseen_melt_coverage(frame, contract, nested, final)
                for name, final in sets.items()
            },
            "newest_mae": {name: newest(final) for name, final in sets.items()},
        }

    record = record_run(config, dataset, work)
    print(json.dumps({k: record[k] for k in ("unseen_melts", "newest_mae")}, indent=1))


if __name__ == "__main__":
    main()
