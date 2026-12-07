"""Run the optional yield-strength ablation and nested CV experiments."""

from __future__ import annotations

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, GroupKFold

from .config import (
    GRADE_COLUMN,
    GROUP_COLUMN,
    METRICS_DIR,
    MODEL_CATEGORICAL_FEATURES,
    N_SPLITS,
    RANDOM_STATE,
    RAW_NUMERIC_FEATURES,
    TARGET_YIELD,
)
from .data_loader import load_validated_data
from .evaluation import build_cv_splits, compute_yield_oof_diagnostics
from .features import CEQ_DEFORMATION_INTERACTION, FURNACE_TEMPERATURE_SPEED_INTERACTION
from .models import MODEL_ORDER, build_model_pipeline

INNER_SPLITS = 3
XGB_GRID = [
    {"model__max_depth": [2], "model__min_child_weight": [3], "model__reg_lambda": [4.0]},
    {"model__max_depth": [3], "model__min_child_weight": [3], "model__reg_lambda": [4.0]},
    {"model__max_depth": [4], "model__min_child_weight": [5], "model__reg_lambda": [8.0]},
]
ABLATIONS = {
    "xgboost_ceq_deformation": (CEQ_DEFORMATION_INTERACTION,),
    "xgboost_furnace_temperature_speed": (FURNACE_TEMPERATURE_SPEED_INTERACTION,),
}
TUNED_MODEL = "xgboost_nested"
FOCUS_GRADES = ("6050", "S355J2C")


def run_yield_experiments(metrics_dir: Path = METRICS_DIR) -> pd.DataFrame:
    """Compare prespecified variants under identical outer validation splits."""
    df, report = load_validated_data()
    X = df.loc[:, [*RAW_NUMERIC_FEATURES, *MODEL_CATEGORICAL_FEATURES]]
    y = df[TARGET_YIELD].to_numpy(dtype=float)
    groups = df[GROUP_COLUMN].astype(str).to_numpy()
    random_splits, group_splits = build_cv_splits(df)
    comparisons: list[dict[str, str | float]] = []
    group_predictions: dict[str, np.ndarray] = {}
    selected_params: list[dict[str, str | int | float]] = []

    for protocol, splits in (("random_kfold", random_splits), ("group_kfold", group_splits)):
        predictions: dict[str, np.ndarray] = {}
        for variant in (*MODEL_ORDER, *ABLATIONS, TUNED_MODEL):
            model_name = variant if variant in MODEL_ORDER else "xgboost"
            oof = np.full(len(df), np.nan)
            fold_r2: list[float] = []
            fold_mae: list[float] = []
            fold_rmse: list[float] = []

            for fold, (train_idx, val_idx) in enumerate(splits):
                pipeline = build_model_pipeline(
                    model_name, interaction_features=ABLATIONS.get(variant, ())
                )
                X_train, y_train = X.iloc[train_idx], y[train_idx]
                if variant == TUNED_MODEL:
                    search = GridSearchCV(
                        pipeline,
                        param_grid=XGB_GRID,
                        scoring="neg_root_mean_squared_error",
                        cv=GroupKFold(n_splits=INNER_SPLITS),
                        n_jobs=1,
                        error_score="raise",
                    )
                    # The inner search receives only rows in the outer training split.
                    search.fit(X_train, y_train, groups=groups[train_idx])
                    pipeline = search.best_estimator_
                    selected_params.append({
                        "protocol": protocol, "fold": fold, **search.best_params_,
                    })
                else:
                    pipeline.fit(X_train, y_train)

                y_val = y[val_idx]
                pred = pipeline.predict(X.iloc[val_idx])
                oof[val_idx] = pred
                fold_r2.append(r2_score(y_val, pred))
                fold_mae.append(mean_absolute_error(y_val, pred))
                fold_rmse.append(root_mean_squared_error(y_val, pred))

            predictions[variant] = oof
            comparisons.append({
                "protocol": protocol,
                "model": variant,
                "r2_mean": float(np.mean(fold_r2)),
                "r2_std": float(np.std(fold_r2)),
                "mae_mean_mpa": float(np.mean(fold_mae)),
                "rmse_mean_mpa": float(np.mean(fold_rmse)),
                "oof_r2": r2_score(y, oof),
                "oof_mae_mpa": mean_absolute_error(y, oof),
                "oof_rmse_mpa": root_mean_squared_error(y, oof),
            })

        if protocol == "group_kfold":
            group_predictions = predictions

    comparison = pd.DataFrame(comparisons).round(4)
    group_diagnostics = compute_yield_oof_diagnostics(df, group_predictions, group_splits)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    comparison.to_csv(
        metrics_dir / "yield_experiment_comparison.csv", index=False, encoding="utf-8-sig"
    )
    group_diagnostics.to_csv(
        metrics_dir / "yield_experiment_diagnostics.csv", index=False, encoding="utf-8-sig"
    )
    settings = {
        "dataset_sha256": report.file_sha256,
        "n_rows": len(df),
        "outer_splits": N_SPLITS,
        "random_state": RANDOM_STATE,
        "inner_splitter": "GroupKFold",
        "inner_splits": INNER_SPLITS,
        "group_column": GROUP_COLUMN,
        "search_scoring": "neg_root_mean_squared_error",
        "ablation_features": ABLATIONS,
        "xgboost_grid": XGB_GRID,
        "selected_params": selected_params,
        "python": platform.python_version(),
        "packages": {
            name: version(name) for name in ("pandas", "scikit-learn", "xgboost", "lightgbm")
        },
    }
    (metrics_dir / "yield_experiment_settings.json").write_text(
        json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    focus = group_diagnostics[
        group_diagnostics[GRADE_COLUMN].isin(FOCUS_GRADES) & group_diagnostics["fold"].isna()
    ]
    print(comparison[comparison["protocol"] == "group_kfold"].to_string(index=False))
    print("\nGrade-level GroupKFold OOF errors (MPa)")
    print(
        focus[[GRADE_COLUMN, "model", "n_orders", "mae_mpa", "p90_abs_error_mpa"]]
        .to_string(index=False)
    )
    return comparison


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics-dir", type=Path, default=METRICS_DIR)
    args = parser.parse_args(argv)
    run_yield_experiments(metrics_dir=args.metrics_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
