"""Model definitions, training pipelines, and serialization utilities.

Owner: Gökhan (models.py).
Trains separate models for Tensile (Çekme (Mpa)) and Yield (Akma (Mpa)).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Final

import joblib
from lightgbm import LGBMRegressor
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from .config import (
    MODEL_CATEGORICAL_FEATURES,
    MODEL_NUMERIC_FEATURES,
    MODELS_DIR,
    RANDOM_STATE,
    TARGET_TENSILE,
    TARGET_YIELD,
)
from .features import IIWCeqTransformer, InteractionFeaturesTransformer
from .preprocessing import build_preprocessor

MODEL_ORDER: Final[tuple[str, ...]] = (
    "dummy",
    "ridge",
    "random_forest",
    "xgboost",
    "lightgbm",
)

BEST_MODEL_NAME: Final[str] = "xgboost"

FINAL_MODEL_FILENAMES: Final[dict[str, str]] = {
    TARGET_TENSILE: "xgb_tensile.joblib",
    TARGET_YIELD: "xgb_yield.joblib",
}


def get_model_specs(random_state: int = RANDOM_STATE) -> dict[str, BaseEstimator]:
    """Return unfitted regressor specifications for all Phase 1.2 models."""
    return {
        "dummy": DummyRegressor(strategy="mean"),
        "ridge": Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("regressor", Ridge(alpha=1.0, random_state=random_state)),
            ]
        ),
        "random_forest": RandomForestRegressor(
            n_estimators=200,
            random_state=random_state,
            n_jobs=1,
        ),
        "xgboost": XGBRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=random_state,
            n_jobs=1,
            verbosity=0,
        ),
        "lightgbm": LGBMRegressor(
            n_estimators=200,
            learning_rate=0.05,
            random_state=random_state,
            n_jobs=1,
            verbosity=-1,
            force_col_wise=True,
        ),
    }


def build_model_pipeline(
    model_name: str,
    random_state: int = RANDOM_STATE,
    numeric_features: Sequence[str] = MODEL_NUMERIC_FEATURES,
    categorical_features: Sequence[str] = MODEL_CATEGORICAL_FEATURES,
    *,
    interaction_features: Sequence[str] = (),
) -> Pipeline:
    """Build an unfitted pipeline with IIW Ceq and opt-in row-wise interactions.

    All stateful transformers (imputers, encoder, optional Ridge scaler) and the
    estimator are fit strictly on training data to prevent data leakage.
    """
    specs = get_model_specs(random_state=random_state)
    if model_name not in specs:
        raise ValueError(
            f"Unknown model_name '{model_name}'. Expected one of {list(specs.keys())}."
        )

    interactions = tuple(dict.fromkeys(interaction_features))
    feature_steps: list[tuple[str, BaseEstimator]] = [("ceq", IIWCeqTransformer())]
    if interactions:
        feature_steps.append(
            ("interactions", InteractionFeaturesTransformer(interactions))
        )
        numeric_features = (
            *numeric_features,
            *(name for name in interactions if name not in numeric_features),
        )

    preprocessor = build_preprocessor(
        numeric_features=numeric_features,
        categorical_features=categorical_features,
    )

    return Pipeline(
        steps=[
            *feature_steps,
            ("preprocessor", preprocessor),
            ("model", specs[model_name]),
        ]
    )


def train_final_model(
    df: pd.DataFrame,
    target_col: str,
    model_name: str = BEST_MODEL_NAME,
    random_state: int = RANDOM_STATE,
) -> Pipeline:
    """Train a single-target regression pipeline on the provided dataset."""
    if target_col not in df.columns:
        raise KeyError(f"Target column '{target_col}' not found in DataFrame.")

    pipeline = build_model_pipeline(
        model_name=model_name,
        random_state=random_state,
    )
    y = df[target_col].astype(float)
    pipeline.fit(df, y)
    return pipeline


def save_model(model: Pipeline, output_path: Path) -> Path:
    """Persist a fitted pipeline with joblib, creating parent directories if needed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, output_path)
    return output_path


def load_model(model_path: Path) -> Pipeline:
    """Load a persisted sklearn Pipeline from disk."""
    loaded = joblib.load(model_path)
    if not isinstance(loaded, Pipeline):
        raise TypeError(f"Expected sklearn Pipeline at '{model_path}', got {type(loaded)}.")
    return loaded


def train_and_save_final_models(
    df: pd.DataFrame,
    models_dir: Path | None = None,
    model_name: str = BEST_MODEL_NAME,
    random_state: int = RANDOM_STATE,
) -> dict[str, Path]:
    """Train and save separate final models for Tensile and Yield strength."""
    target_dir = models_dir if models_dir is not None else MODELS_DIR
    saved_paths: dict[str, Path] = {}
    for target_col, filename in FINAL_MODEL_FILENAMES.items():
        fitted = train_final_model(
            df=df,
            target_col=target_col,
            model_name=model_name,
            random_state=random_state,
        )
        saved_paths[target_col] = save_model(fitted, target_dir / filename)
    return saved_paths
