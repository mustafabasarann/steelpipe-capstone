"""Run a declared experiment on the frozen splits and keep everything needed to audit it."""

from __future__ import annotations

import json
import subprocess
import time
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel, ConfigDict, Field, field_validator

from steelpipe.data.contract import PROJECT_ROOT, DataContract, DataError
from steelpipe.data.groups import chemistry_group_ids, group_ids, identical_input_ids
from steelpipe.data.loader import Dataset
from steelpipe.environment import runtime_versions
from steelpipe.evaluation.metrics import (
    METRICS,
    group_bootstrap,
    interval,
    pooled_metrics,
)
from steelpipe.evaluation.noise import noise_floor
from steelpipe.evaluation.splits import SPLITS_SHA256, Split, iter_splits
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models.registry import make_model

EXPERIMENTS_DIR = PROJECT_ROOT / "artifacts" / "experiments"
TARGETS = ("uts", "ys")
COMPARISON_DRAWS = 20_000  # enough for stable bounds, see docs/decisions/0008
GRADE_MIN_RECORDS = 65  # decision 0001: no claims about smaller grades


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    purpose: str
    scheme: Literal["grouped", "random"]
    models: tuple[str, ...] = Field(min_length=1)
    features: tuple[FeatureSpec, ...] = Field(min_length=1)

    @field_validator("features", mode="before")
    @classmethod
    def _accept_one(cls, value: object) -> object:
        return [value] if isinstance(value, dict) else value

    def runs(self) -> list[tuple[str, str, FeatureSpec]]:
        """Label, model and features of every run; labels name the features if they vary."""
        runs = []
        for spec in self.features:
            for name in self.models:
                if name == "grade_mean" and not spec.use_grade:
                    continue
                label = f"{name} {spec.label}" if len(self.features) > 1 else name
                runs.append((label, name, spec))
        return runs


def load_config(path: Path) -> ExperimentConfig:
    return ExperimentConfig.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


def _fit_split(
    split: Split, config: ExperimentConfig, inputs: dict, targets: pd.DataFrame
) -> pd.DataFrame:
    parts = []
    for target in TARGETS:
        for label, name, spec in config.runs():
            features = inputs[spec]
            model = make_model(name, spec, seed=split.repeat)
            model.fit(features.iloc[split.train], targets[target].iloc[split.train])
            parts.append(
                pd.DataFrame(
                    {
                        "repeat": split.repeat,
                        "fold": split.fold,
                        "position": split.test,
                        "target": target,
                        "model": label,
                        "prediction": model.predict(features.iloc[split.test]),
                    }
                )
            )
    return pd.concat(parts, ignore_index=True)


def predict_splits(
    config: ExperimentConfig, frame: pd.DataFrame, manifest: dict, n_jobs: int = -1
) -> pd.DataFrame:
    """Out-of-sample predictions, one line per split, test record, target and model."""
    inputs = {spec: build_features(frame, spec) for spec in config.features}
    targets = frame[list(TARGETS)]
    parts = Parallel(n_jobs=n_jobs)(
        delayed(_fit_split)(split, config, inputs, targets)
        for split in iter_splits(manifest, config.scheme)
    )
    return pd.concat(parts, ignore_index=True)


def prediction_matrix(predictions: pd.DataFrame, target: str, model: str) -> np.ndarray:
    """Predictions of a grouped experiment as repeats x records."""
    chosen = predictions[(predictions["target"] == target) & (predictions["model"] == model)]
    # pivot, unlike pivot_table, fails on duplicates instead of averaging them
    matrix = chosen.pivot(index="repeat", columns="position", values="prediction")  # noqa: PD010
    if matrix.isna().to_numpy().any():
        raise ValueError("a grouped experiment must predict every record in every repeat")
    return matrix.to_numpy()


def summarise_grouped(
    predictions: pd.DataFrame, frame: pd.DataFrame, contract: DataContract
) -> dict:
    """Aggregate results: metrics with group-bootstrap intervals, noise, grades, comparisons."""
    groups = group_ids(frame, contract).to_numpy()
    inputs = identical_input_ids(frame, contract)
    grades = frame["grade"].value_counts()
    models = list(dict.fromkeys(predictions["model"]))
    summary = {}
    for target in TARGETS:
        truth = frame[target].to_numpy()
        noise = noise_floor(frame[target], inputs)
        matrices = {name: prediction_matrix(predictions, target, name) for name in models}
        draws = {name: group_bootstrap(truth, matrices[name], groups) for name in models}
        best = min(models, key=lambda name: pooled_metrics(truth, matrices[name])["mae"])
        results = {}
        for name in models:
            matrix = matrices[name]
            error = np.abs(matrix - truth)
            metrics = pooled_metrics(truth, matrix)
            results[name] = {
                **metrics,
                "interval_95": {metric: interval(draws[name][metric]) for metric in METRICS},
                "rmse_to_noise": metrics["rmse"] / noise.sd,
                "within_noise_sd": float((error <= noise.sd).mean()),
                "mae_minus_best_95": interval(draws[name]["mae"] - draws[best]["mae"]),
                "mae_by_grade": {
                    str(grade): {
                        "records": int(count),
                        "mae": float(error[:, (frame["grade"] == grade).to_numpy()].mean()),
                    }
                    for grade, count in grades.items()
                    if count >= GRADE_MIN_RECORDS
                },
            }
        summary[target] = {"noise": vars(noise), "best_mae": best, "models": results}
    return summary


def compare_models(
    predictions: pd.DataFrame,
    frame: pd.DataFrame,
    contract: DataContract,
    draws: int = COMPARISON_DRAWS,
) -> pd.DataFrame:
    """Every model pair and metric of a grouped experiment: `first` minus `second`.

    Intervals are given for the protocol's groups and for the larger chemistry groups.
    """
    levels = {
        "order": group_ids(frame, contract).to_numpy(),
        "chemistry": chemistry_group_ids(frame, contract).to_numpy(),
    }
    rows = []
    for target in TARGETS:
        truth = frame[target].to_numpy()
        models = list(dict.fromkeys(predictions["model"]))
        matrices = {name: prediction_matrix(predictions, target, name) for name in models}
        values = {name: pooled_metrics(truth, matrix) for name, matrix in matrices.items()}
        samples = {
            (level, name): group_bootstrap(truth, matrix, groups, draws)
            for level, groups in levels.items()
            for name, matrix in matrices.items()
        }
        for first, second in combinations(models, 2):
            for metric in METRICS:
                row = {"target": target, "first": first, "second": second, "metric": metric}
                row["difference"] = values[first][metric] - values[second][metric]
                for level in levels:
                    bounds = interval(
                        samples[level, first][metric] - samples[level, second][metric]
                    )
                    row[f"{level}_low"], row[f"{level}_high"] = bounds
                rows.append(row)
    return pd.DataFrame(rows)


def load_predictions(name: str, data_sha256: str, folder: Path = EXPERIMENTS_DIR) -> pd.DataFrame:
    """Read the predictions of a finished grouped experiment on the given data."""
    result = folder / name / "result.json"
    if not result.is_file():
        raise DataError(f"experiment {name} has not been run on this machine")
    record = json.loads(result.read_text(encoding="utf-8"))
    if record["data_sha256"] != data_sha256 or record["config"]["scheme"] != "grouped":
        raise DataError(f"experiment {name} is not a grouped experiment on the same data")
    return pd.read_parquet(folder / name / "predictions.parquet")


def summarise_random(predictions: pd.DataFrame, frame: pd.DataFrame) -> dict:
    """Mean and spread of per-split metrics, as the archived experiment reported them."""
    rows = per_split_metrics(predictions, frame)
    summary: dict = {}
    for (target, name), part in rows.groupby(["target", "model"], sort=False):
        summary.setdefault(target, {})[name] = {
            metric: {"mean": float(part[metric].mean()), "sd": float(part[metric].std())}
            for metric in METRICS
        }
    return summary


def per_split_metrics(predictions: pd.DataFrame, frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (repeat, target, name), part in predictions.groupby(
        ["repeat", "target", "model"], sort=False
    ):
        truth = frame[target].to_numpy()[part["position"]]
        metrics = pooled_metrics(truth, part["prediction"].to_numpy())
        rows.append({"repeat": repeat, "target": target, "model": name, **metrics})
    return pd.DataFrame(rows)


def _git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=PROJECT_ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip()


def run_experiment(
    config: ExperimentConfig,
    dataset: Dataset,
    contract: DataContract,
    manifest: dict,
    output: Path = EXPERIMENTS_DIR,
) -> dict:
    """Run the experiment once and store its record."""

    def work() -> tuple[pd.DataFrame, dict]:
        predictions = predict_splits(config, dataset.frame, manifest)
        if config.scheme == "grouped":
            return predictions, {"summary": summarise_grouped(predictions, dataset.frame, contract)}
        return predictions, {"summary": summarise_random(predictions, dataset.frame)}

    return record_run(config, dataset, work, output)


def record_run(
    config: BaseModel,
    dataset: Dataset,
    work: Callable[[], tuple[pd.DataFrame, dict]],
    output: Path = EXPERIMENTS_DIR,
) -> dict:
    """Do the work, then store config, provenance, row-level predictions and results."""
    folder = output / config.name
    if folder.exists():  # a finished experiment is never replaced
        raise FileExistsError(f"experiment {config.name} already exists")
    started, clock = datetime.now(UTC), time.perf_counter()
    commit, dirty = _git("rev-parse", "HEAD"), bool(_git("status", "--porcelain"))
    predictions, results = work()
    record = {
        "config": config.model_dump(mode="json"),
        "started_utc": started.isoformat(timespec="seconds"),
        "seconds": round(time.perf_counter() - clock, 1),
        "git_commit": commit,
        "git_dirty": dirty,
        "data_sha256": dataset.sha256,
        "splits_sha256": SPLITS_SHA256,
        "versions": runtime_versions(),
        **results,
    }
    folder.mkdir(parents=True)
    predictions.to_parquet(folder / "predictions.parquet", index=False)
    (folder / "result.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    return record
