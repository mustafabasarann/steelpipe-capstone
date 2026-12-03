"""Leakage-free preprocessing pipeline definitions.

Every transformer built here must be fit strictly inside training folds.
"""

from __future__ import annotations

from collections.abc import Sequence

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .config import MODEL_CATEGORICAL_FEATURES, MODEL_NUMERIC_FEATURES


def build_preprocessor(
    numeric_features: Sequence[str] = MODEL_NUMERIC_FEATURES,
    categorical_features: Sequence[str] = MODEL_CATEGORICAL_FEATURES,
) -> ColumnTransformer:
    """Build an unfitted ColumnTransformer for numeric and categorical features.

    - Numeric features: median imputation.
    - Categorical features: most-frequent imputation + OneHotEncoder(handle_unknown='ignore').
    """
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, list(numeric_features)),
            ("cat", categorical_pipeline, list(categorical_features)),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )
