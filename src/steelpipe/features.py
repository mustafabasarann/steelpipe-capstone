"""Leakage-free domain feature engineering (IIW Carbon Equivalent).

Owner: Gökhan (features.py).
"""

from __future__ import annotations

import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from .config import CEQ_COLUMN, CEQ_WEIGHTS


def compute_iiw_ceq(df: pd.DataFrame) -> pd.Series:
    """Compute IIW Carbon Equivalent strictly row-wise (zero data leakage).

    Formula:
        Ceq = C + Mn/6 + (Cr + Mo + V)/5 + (Ni + Cu)/15
    """
    missing_cols = [col for col in CEQ_WEIGHTS if col not in df.columns]
    if missing_cols:
        raise KeyError(
            f"Cannot compute IIW '{CEQ_COLUMN}'; missing chemical columns: {missing_cols}"
        )

    ceq = (
        df["C"].astype(float)
        + df["Mn"].astype(float) / 6.0
        + (
            df["Cr"].astype(float)
            + df["Mo"].astype(float)
            + df["V"].astype(float)
        )
        / 5.0
        + (df["Ni"].astype(float) + df["Cu"].astype(float)) / 15.0
    )
    return pd.Series(ceq, index=df.index, name=CEQ_COLUMN, dtype="float64")


def add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of ``df`` with the IIW ``Ceq`` column added/updated."""
    enriched = df.copy()
    enriched[CEQ_COLUMN] = compute_iiw_ceq(enriched)
    return enriched


class IIWCeqTransformer(BaseEstimator, TransformerMixin):
    """Stateless sklearn transformer that computes row-wise IIW ``Ceq``."""

    def fit(self, X: pd.DataFrame, y: pd.Series | None = None) -> "IIWCeqTransformer":
        """No parameters are learned from data (stateless, zero leakage)."""
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Return a copy of ``X`` with the row-wise IIW ``Ceq`` feature."""
        if not isinstance(X, pd.DataFrame):
            raise TypeError("IIWCeqTransformer expects a pandas DataFrame input.")
        return add_engineered_features(X)
