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
    load_predictions,
    prediction_matrix,
)
from steelpipe.features.build import CATEGORICAL, NUMERIC, FeatureSpec, build_features
from steelpipe.models.registry import make_model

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
    features: FeatureSpec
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


def train_bundle(
    config: ModelConfig,
    dataset: Dataset,
    folder: Path = BUNDLE_DIR,
    experiments: Path = EXPERIMENTS_DIR,
) -> dict:
    """Fit on all records with exactly the features that the cited experiment evaluated."""
    predictions = load_predictions(config.experiment, dataset.sha256, experiments)
    record = json.loads(
        (experiments / config.experiment / "result.json").read_text(encoding="utf-8")
    )
    if set(config.models) != set(TARGETS):
        raise DataError("the model configuration must name a model for every target")
    features = FeatureSpec.model_validate(record["config"]["features"])
    frame = dataset.frame
    inputs = build_features(frame, features)
    models = {
        target: make_model(name, features, seed=0).fit(inputs, frame[target])
        for target, name in config.models.items()
    }
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, folder / "models.joblib")
    info = {
        "status": config.status,
        "experiment": config.experiment,
        "models": config.models,
        "features": features.model_dump(),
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
        FeatureSpec.model_validate(info["features"]),
        info,
    )
