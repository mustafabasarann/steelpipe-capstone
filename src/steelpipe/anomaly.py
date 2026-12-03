"""Non-destructive Isolation Forest anomaly detection.

Owner: Mustafa (anomaly.py).
Hard constraint: NEVER delete anomaly records; only flag and score them.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .config import (
    DEFAULT_ANOMALY_CONTAMINATION,
    METRICS_DIR,
    MODEL_CATEGORICAL_FEATURES,
    MODEL_NUMERIC_FEATURES,
    RANDOM_STATE,
)
from .features import add_engineered_features
from .preprocessing import build_preprocessor


def detect_anomalies(
    df: pd.DataFrame,
    contamination: float = DEFAULT_ANOMALY_CONTAMINATION,
    random_state: int = RANDOM_STATE,
) -> pd.DataFrame:
    """Flag and score suspicious records using Isolation Forest without deleting rows.

    Added columns:
        - ``anomaly_flag`` (bool): True when IsolationForest classifies the record as -1.
        - ``anomaly_score`` (float): Negated ``decision_function`` value so that higher
          scores indicate stronger anomaly suspicion (positive for flagged records).
    """
    if len(df) == 0:
        raise ValueError("Cannot run anomaly detection on an empty DataFrame.")

    enriched = add_engineered_features(df)
    preprocessor = build_preprocessor(
        numeric_features=MODEL_NUMERIC_FEATURES,
        categorical_features=MODEL_CATEGORICAL_FEATURES,
    )
    X_transformed = preprocessor.fit_transform(enriched)

    iso_forest = IsolationForest(
        contamination=contamination,
        random_state=random_state,
        n_jobs=1,
    )
    preds = iso_forest.fit_predict(X_transformed)
    decision_scores = iso_forest.decision_function(X_transformed)

    result = enriched.copy()
    result["anomaly_flag"] = (preds == -1).astype(bool)
    result["anomaly_score"] = np.asarray(-decision_scores, dtype=float)

    if len(result) != len(df):
        raise AssertionError(
            f"Row count mismatch after anomaly scoring: expected {len(df)}, got {len(result)}."
        )
    return result


def save_anomalies(
    df_anomalies: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """Save the full annotated anomaly table (all rows retained) to CSV."""
    target_path = (
        output_path if output_path is not None else METRICS_DIR / "anomalies.csv"
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)
    df_anomalies.to_csv(target_path, index=False, encoding="utf-8-sig")
    return target_path
