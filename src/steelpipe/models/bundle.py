"""Train the served models on all records and store them with everything needed to trust them."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict

from steelpipe.data.contract import PROJECT_ROOT, DataError
from steelpipe.data.loader import Dataset
from steelpipe.environment import runtime_versions
from steelpipe.evaluation.experiment import (
    EXPERIMENTS_DIR,
    GRADE_MIN_RECORDS,
    TARGETS,
    ExperimentConfig,
    load_predictions,
    prediction_matrix,
)
from steelpipe.evaluation.tuning import SELECTED, Choice, choice_from_dict
from steelpipe.features.build import CATEGORICAL, NUMERIC, FeatureSpec, build_features

MODEL_CONFIG = PROJECT_ROOT / "configs" / "model.toml"
BUNDLE_DIR = PROJECT_ROOT / "artifacts" / "models" / "current"
ERROR_LEVEL = 0.9
# A pickled model is only reliable with the library versions that created it.
PINNED_LIBRARIES = ("python", "numpy", "pandas", "scikit-learn", "xgboost", "lightgbm")


class ModelConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["reference", "final"]
    experiment: str
    models: dict[Literal["uts", "ys"], str]


@dataclass(frozen=True)
class Bundle:
    models: dict[str, Any]
    features: dict[str, FeatureSpec]
    info: dict


def load_model_config(path: Path = MODEL_CONFIG) -> ModelConfig:
    return ModelConfig.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


def observed_support(frame: pd.DataFrame) -> dict:
    """What was recorded per grade: counts, numeric ranges and medians, machines used."""
    support = {}
    for grade, part in frame.groupby("grade"):
        support[str(grade)] = {
            "records": len(part),
            "numeric": {
                name: {
                    "min": float(part[name].min()),
                    "median": float(part[name].median()),
                    "max": float(part[name].max()),
                }
                for name in NUMERIC
            },
            "categorical": {
                name: {str(k): int(v) for k, v in part[name].value_counts().items()}
                for name in CATEGORICAL
                if name != "grade"
            },
        }
    return support


def error_margins(predictions: pd.DataFrame, frame: pd.DataFrame, models: dict) -> dict:
    """Error that 90% of grouped out-of-sample predictions stayed within.

    Main grades get their own margin. All smaller grades share one, because the overall margin
    is too narrow for them (experiment 0002).
    """
    margins = {}
    grades = frame["grade"].value_counts()
    rare = (frame["grade"].map(grades) < GRADE_MIN_RECORDS).to_numpy()
    for target, name in models.items():
        error = np.abs(prediction_matrix(predictions, target, name) - frame[target].to_numpy())
        margins[target] = {
            "overall": float(np.quantile(error, ERROR_LEVEL)),
            "rare": float(np.quantile(error[:, rare] if rare.any() else error, ERROR_LEVEL)),
            "by_grade": {
                str(grade): float(
                    np.quantile(error[:, (frame["grade"] == grade).to_numpy()], ERROR_LEVEL)
                )
                for grade, count in grades.items()
                if count >= GRADE_MIN_RECORDS
            },
        }
    return margins


def _choice(target: str, name: str, record: dict) -> Choice:
    if name == SELECTED:
        if "final" not in record:
            raise DataError("'selected' needs a nested tuning experiment")
        return choice_from_dict(record["final"][target]["choice"])
    if "final" in record:
        raise DataError("a nested tuning experiment only supports the model name 'selected'")
    (_, _, spec), *others = ExperimentConfig.model_validate(record["config"]).runs()
    if any(other != spec for _, _, other in others):
        raise DataError("the cited experiment must use a single feature set")
    return Choice(name, spec, {}, record["summary"][target]["models"][name]["mae"])


def train_bundle(
    config: ModelConfig,
    dataset: Dataset,
    folder: Path = BUNDLE_DIR,
    experiments: Path = EXPERIMENTS_DIR,
) -> dict:
    """Fit on all records exactly what the cited experiment evaluated.

    The model name "selected" means the nested selection procedure: its settings come from
    running the same procedure on all records, its error from the outer folds.
    """
    predictions = load_predictions(config.experiment, dataset.sha256, experiments)
    record = json.loads(
        (experiments / config.experiment / "result.json").read_text(encoding="utf-8")
    )
    if set(config.models) != set(TARGETS):
        raise DataError("the model configuration must name a model for every target")
    choices = {target: _choice(target, name, record) for target, name in config.models.items()}
    frame = dataset.frame
    models = {
        target: choice.build(seed=0).fit(build_features(frame, choice.features), frame[target])
        for target, choice in choices.items()
    }
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, folder / "models.joblib")
    info = {
        "status": config.status,
        "experiment": config.experiment,
        "evaluated_as": config.models,
        "models": {target: choice.as_dict() for target, choice in choices.items()},
        "records": len(frame),
        "data_sha256": dataset.sha256,
        "models_sha256": sha256((folder / "models.joblib").read_bytes()).hexdigest(),
        "versions": runtime_versions(),
        "metrics": {
            target: {
                metric: record["summary"][target]["models"][name][metric]
                for metric in ("mae", "rmse", "r2")
            }
            for target, name in config.models.items()
        },
        "error_level": ERROR_LEVEL,
        "error_margins": error_margins(predictions, frame, config.models),
        "support": observed_support(frame),
    }
    (folder / "bundle.json").write_text(
        json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    return info


def load_bundle(folder: Path = BUNDLE_DIR) -> Bundle:
    """Load a bundle made on this machine; refuse altered files and other library versions."""
    if not (folder / "bundle.json").is_file():
        raise DataError("no trained model found; run: python -m steelpipe train")
    info = json.loads((folder / "bundle.json").read_text(encoding="utf-8"))
    # The check precedes unpickling, which would otherwise execute an altered file.
    if sha256((folder / "models.joblib").read_bytes()).hexdigest() != info["models_sha256"]:
        raise DataError("the model file does not match its description; train again")
    current = runtime_versions()
    if any(info["versions"].get(name) != current[name] for name in PINNED_LIBRARIES):
        raise DataError("the model was made with other library versions; train again")
    return Bundle(
        joblib.load(folder / "models.joblib"),
        {
            target: FeatureSpec.model_validate(stored["features"])
            for target, stored in info["models"].items()
        },
        info,
    )
