"""Reference models. Every learned step lives in the pipeline, so it only sees training data."""

from __future__ import annotations

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor, VotingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.validation import check_is_fitted
from xgboost import XGBRegressor

from steelpipe.features.build import FeatureSpec

AVERAGE = "ridge_xgboost_average"  # equal weights, see docs/decisions/0009
# From simplest to most complex.
MODELS = ("mean", "grade_mean", "ridge", "random_forest", "lightgbm", "xgboost", "mlp", AVERAGE)


class GradeMeanRegressor(RegressorMixin, BaseEstimator):
    """Predict the training mean of the grade, or the overall mean for an unseen grade."""

    def fit(self, X: pd.DataFrame, y: pd.Series) -> GradeMeanRegressor:
        target = np.asarray(y, dtype=float)
        self.mean_ = float(target.mean())
        self.by_grade_ = pd.Series(target).groupby(X["grade"].to_numpy()).mean().to_dict()
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        check_is_fitted(self)
        return X["grade"].map(self.by_grade_).fillna(self.mean_).to_numpy(dtype=float)


def _preprocess(spec: FeatureSpec, scale: bool) -> ColumnTransformer:
    numeric = [SimpleImputer(strategy="median"), *([StandardScaler()] if scale else [])]
    categorical = make_pipeline(
        SimpleImputer(strategy="most_frequent"),
        OneHotEncoder(handle_unknown="ignore", sparse_output=False),
    )
    return ColumnTransformer(
        [("num", make_pipeline(*numeric), spec.numeric), ("cat", categorical, spec.categorical)],
        verbose_feature_names_out=False,
    )


def make_model(
    name: str, spec: FeatureSpec, seed: int, params: dict | None = None, n_jobs: int = 1
) -> BaseEstimator:
    """Create an unfitted model.

    Without `params`, tree settings are those of the archived 100-run experiment.
    """
    params = params or {}
    if name == "mean":
        return DummyRegressor()
    if name == "grade_mean":
        if not spec.use_grade:
            raise ValueError("grade_mean needs the grade column")
        return GradeMeanRegressor()
    if name == AVERAGE:
        if params:
            raise ValueError("the average has no settings of its own")
        members = ("ridge", "xgboost")
        return VotingRegressor([(m, make_model(m, spec, seed, n_jobs=n_jobs)) for m in members])
    if name == "ridge":
        return Pipeline(
            [
                ("prepare", _preprocess(spec, scale=True)),
                ("model", Ridge(**{"alpha": 1.0} | params)),
            ]
        )
    if name == "mlp":
        # L-BFGS suits a few hundred records; the target is scaled like the inputs.
        settings = {"hidden_layer_sizes": (32,), "alpha": 1.0, "activation": "tanh"} | params
        network = MLPRegressor(solver="lbfgs", max_iter=400, random_state=seed, **settings)
        model = TransformedTargetRegressor(network, transformer=StandardScaler())
        return Pipeline([("prepare", _preprocess(spec, scale=True)), ("model", model)])
    common = {"n_estimators": 200, "random_state": seed, "n_jobs": n_jobs}
    if name == "random_forest":
        model = RandomForestRegressor(**common | params)
    elif name == "lightgbm":
        defaults = {"learning_rate": 0.05, "num_leaves": 15, "verbosity": -1}
        model = LGBMRegressor(**common | defaults | params)
    elif name == "xgboost":
        defaults = {
            "learning_rate": 0.05, "max_depth": 4, "subsample": 0.9, "colsample_bytree": 0.9,
        }  # fmt: skip
        model = XGBRegressor(**common | defaults | params)
    else:
        raise ValueError(f"unknown model: {name}")
    prepare = _preprocess(spec, scale=False).set_output(transform="pandas")
    return Pipeline([("prepare", prepare), ("model", model)])
