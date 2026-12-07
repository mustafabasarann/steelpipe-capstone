"""Cross-validation evaluation, split manifests, and grade-level error analysis.

Owner: Gökhan (evaluation.py).
Compares Random 5-Fold KFold vs Sipariş-based 5-Fold GroupKFold on identical data.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, KFold

from .config import (
    GRADE_COLUMN,
    GROUP_COLUMN,
    METRICS_DIR,
    N_SPLITS,
    RANDOM_STATE,
    REFERENCE_BENCHMARKS,
    TARGET_COLUMNS,
    TARGET_TENSILE,
    TARGET_YIELD,
    TOP_GRADE_MIN_COUNT,
    TOP_GRADES_LIMIT,
)
from .data_loader import DataValidationReport
from .models import BEST_MODEL_NAME, MODEL_ORDER, build_model_pipeline


@dataclass(frozen=True)
class EvaluationResult:
    """Container for cross-validation comparison, error diagnostics, and split manifest."""

    cv_summary_df: pd.DataFrame
    cv_details: dict[str, Any]
    grade_errors_df: pd.DataFrame
    split_manifest: dict[str, Any]
    oof_predictions: dict[str, dict[str, dict[str, np.ndarray]]]
    yield_oof_diagnostics_df: pd.DataFrame | None = None


def build_cv_splits(
    df: pd.DataFrame,
    n_splits: int = N_SPLITS,
    random_state: int = RANDOM_STATE,
) -> tuple[list[tuple[np.ndarray, np.ndarray]], list[tuple[np.ndarray, np.ndarray]]]:
    """Create deterministic Random KFold and Sipariş-based GroupKFold splits."""
    if GROUP_COLUMN not in df.columns:
        raise KeyError(f"Group column '{GROUP_COLUMN}' is missing from DataFrame.")

    groups = df[GROUP_COLUMN].astype(str).to_numpy()
    n_unique_groups = len(np.unique(groups))
    if n_unique_groups < n_splits:
        raise ValueError(
            f"Cannot run {n_splits}-fold GroupKFold with only {n_unique_groups} unique '{GROUP_COLUMN}' groups."
        )

    random_splitter = KFold(
        n_splits=n_splits,
        shuffle=True,
        random_state=random_state,
    )
    group_splitter = GroupKFold(n_splits=n_splits)

    random_splits = list(random_splitter.split(df))
    group_splits = list(group_splitter.split(df, groups=groups))
    return random_splits, group_splits


def build_split_manifest(
    df: pd.DataFrame,
    random_splits: list[tuple[np.ndarray, np.ndarray]],
    group_splits: list[tuple[np.ndarray, np.ndarray]],
    validation_report: DataValidationReport | None = None,
    n_splits: int = N_SPLITS,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Create a reproducible split manifest documenting exact fold memberships."""
    groups = df[GROUP_COLUMN].astype(str).to_numpy()

    random_folds_manifest: list[dict[str, Any]] = []
    for fold_idx, (train_idx, val_idx) in enumerate(random_splits):
        random_folds_manifest.append(
            {
                "fold": fold_idx,
                "n_train": int(len(train_idx)),
                "n_val": int(len(val_idx)),
                "train_indices": [int(i) for i in train_idx.tolist()],
                "val_indices": [int(i) for i in val_idx.tolist()],
            }
        )

    group_folds_manifest: list[dict[str, Any]] = []
    for fold_idx, (train_idx, val_idx) in enumerate(group_splits):
        train_groups = sorted(set(groups[train_idx].tolist()))
        val_groups = sorted(set(groups[val_idx].tolist()))
        overlap = sorted(set(train_groups).intersection(val_groups))
        if overlap:
            raise AssertionError(
                f"GroupKFold leakage detected in fold {fold_idx}: overlapping orders {overlap}"
            )
        group_folds_manifest.append(
            {
                "fold": fold_idx,
                "n_train": int(len(train_idx)),
                "n_val": int(len(val_idx)),
                "n_train_groups": len(train_groups),
                "n_val_groups": len(val_groups),
                "zero_group_overlap": len(overlap) == 0,
                "train_groups": train_groups,
                "val_groups": val_groups,
                "train_indices": [int(i) for i in train_idx.tolist()],
                "val_indices": [int(i) for i in val_idx.tolist()],
            }
        )

    return {
        "dataset": {
            "source_path": (
                validation_report.source_path
                if validation_report is not None
                else "in-memory"
            ),
            "file_sha256": (
                validation_report.file_sha256
                if validation_report is not None
                else None
            ),
            "n_rows": int(len(df)),
            "group_column": GROUP_COLUMN,
            "n_unique_groups": int(len(np.unique(groups))),
        },
        "config": {
            "n_splits": n_splits,
            "random_state": random_state,
        },
        "protocols": {
            "random_kfold": {
                "splitter": "KFold",
                "shuffle": True,
                "random_state": random_state,
                "folds": random_folds_manifest,
            },
            "group_kfold": {
                "splitter": "GroupKFold",
                "group_column": GROUP_COLUMN,
                "folds": group_folds_manifest,
            },
        },
    }


def compute_grade_error_table(
    df: pd.DataFrame,
    tensile_oof: np.ndarray,
    yield_oof: np.ndarray,
    min_count: int = TOP_GRADE_MIN_COUNT,
    top_n: int = TOP_GRADES_LIMIT,
) -> pd.DataFrame:
    """Compute per-steel-grade MAE and RMSE from GroupKFold out-of-fold predictions."""
    eval_df = pd.DataFrame(
        {
            GRADE_COLUMN: df[GRADE_COLUMN].astype(str).to_numpy(),
            "tensile_true": df[TARGET_TENSILE].astype(float).to_numpy(),
            "tensile_pred": np.asarray(tensile_oof, dtype=float),
            "yield_true": df[TARGET_YIELD].astype(float).to_numpy(),
            "yield_pred": np.asarray(yield_oof, dtype=float),
        }
    )

    counts = eval_df[GRADE_COLUMN].value_counts()
    frequent_grades = counts[counts >= min_count].index.tolist()
    if not frequent_grades:
        frequent_grades = counts.head(top_n).index.tolist()
    elif len(frequent_grades) > top_n:
        frequent_grades = frequent_grades[:top_n]

    total_rows = len(eval_df)
    rows: list[dict[str, Any]] = []
    for grade in frequent_grades:
        sub = eval_df[eval_df[GRADE_COLUMN] == grade]
        n = int(len(sub))
        t_mae = float(mean_absolute_error(sub["tensile_true"], sub["tensile_pred"]))
        t_rmse = float(
            np.sqrt(mean_squared_error(sub["tensile_true"], sub["tensile_pred"]))
        )
        y_mae = float(mean_absolute_error(sub["yield_true"], sub["yield_pred"]))
        y_rmse = float(
            np.sqrt(mean_squared_error(sub["yield_true"], sub["yield_pred"]))
        )
        rows.append(
            {
                GRADE_COLUMN: grade,
                "n": n,
                "share_pct": round(100.0 * n / total_rows, 2),
                "tensile_mae": round(t_mae, 4),
                "tensile_rmse": round(t_rmse, 4),
                "yield_mae": round(y_mae, 4),
                "yield_rmse": round(y_rmse, 4),
            }
        )

    return pd.DataFrame(rows)


def _summarize_yield_errors(frame: pd.DataFrame) -> dict[str, int | float]:
    """Summarize row errors and give each order equal weight in the order MAE."""
    by_order = frame.groupby(GROUP_COLUMN, sort=False, dropna=False).agg(
        mae=("absolute_error", "mean"),
        sse=("squared_error", "sum"),
    )
    total_sse = float(by_order["sse"].sum())
    largest_order_share = (
        100.0 * float(by_order["sse"].max()) / total_sse
        if total_sse > 0.0
        else np.nan
    )
    return {
        "n_rows": len(frame),
        "n_orders": len(by_order),
        "bias_mpa": round(float(frame["signed_error"].mean()), 4),
        "mae_mpa": round(float(frame["absolute_error"].mean()), 4),
        "order_weighted_mae_mpa": round(float(by_order["mae"].mean()), 4),
        "rmse_mpa": round(float(np.sqrt(frame["squared_error"].mean())), 4),
        "p90_abs_error_mpa": round(float(frame["absolute_error"].quantile(0.90)), 4),
        "largest_order_sse_share_pct": round(largest_order_share, 4),
    }


def compute_yield_oof_diagnostics(
    df: pd.DataFrame,
    yield_oof_by_model: Mapping[str, np.ndarray],
    group_splits: list[tuple[np.ndarray, np.ndarray]],
) -> pd.DataFrame:
    """Report pooled and per-fold Akma OOF errors overall and by steel grade.

    Predictions must follow the positional row order of df. Fold numbers match
    the zero-based split manifest. A blank fold indicates pooled predictions.
    Grade/fold combinations with no observations have zero support and blank metrics.
    """
    if not yield_oof_by_model:
        raise ValueError("At least one model's OOF predictions are required.")

    fold_for_row = np.full(len(df), -1, dtype=int)
    validation_count = np.zeros(len(df), dtype=int)
    for fold, (_, val_indices) in enumerate(group_splits):
        fold_for_row[val_indices] = fold
        np.add.at(validation_count, val_indices, 1)
    if not np.all(validation_count == 1):
        raise ValueError("Each row must occur in exactly one validation fold.")

    metadata = df[[GRADE_COLUMN, GROUP_COLUMN]].reset_index(drop=True)
    metadata["fold"] = fold_for_row
    actual_yield = df[TARGET_YIELD].to_numpy(dtype=float)
    rows: list[dict[str, Any]] = []
    for model_name, predictions in yield_oof_by_model.items():
        predictions = np.asarray(predictions, dtype=float)
        if predictions.shape != actual_yield.shape or not np.isfinite(predictions).all():
            raise ValueError(f"Expected one finite OOF prediction per row for {model_name}.")
        residuals = predictions - actual_yield
        model_rows = metadata.assign(
            signed_error=residuals,
            absolute_error=np.abs(residuals),
            squared_error=np.square(residuals),
        )
        grade_groups = model_rows.groupby(GRADE_COLUMN, sort=True, dropna=False)
        for grade, grade_rows in [(None, model_rows), *grade_groups]:
            labels = {
                "model": model_name,
                "scope": "overall" if grade is None else "grade",
                GRADE_COLUMN: grade,
            }
            rows.append({**labels, "fold": None, **_summarize_yield_errors(grade_rows)})
            by_fold = dict(tuple(grade_rows.groupby("fold", sort=False)))
            empty = grade_rows.iloc[:0]
            for fold in range(len(group_splits)):
                fold_summary = _summarize_yield_errors(by_fold.get(fold, empty))
                rows.append({**labels, "fold": fold, **fold_summary})

    diagnostics = pd.DataFrame(rows)
    diagnostics["fold"] = diagnostics["fold"].astype("Int64")
    return diagnostics


def evaluate_models(
    df: pd.DataFrame,
    validation_report: DataValidationReport | None = None,
    model_names: tuple[str, ...] = MODEL_ORDER,
    n_splits: int = N_SPLITS,
    random_state: int = RANDOM_STATE,
) -> EvaluationResult:
    """Evaluate all configured models under both Random KFold and Sipariş GroupKFold."""
    random_splits, group_splits = build_cv_splits(
        df=df,
        n_splits=n_splits,
        random_state=random_state,
    )
    split_manifest = build_split_manifest(
        df=df,
        random_splits=random_splits,
        group_splits=group_splits,
        validation_report=validation_report,
        n_splits=n_splits,
        random_state=random_state,
    )

    protocol_splits: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {
        "random_kfold": random_splits,
        "group_kfold": group_splits,
    }

    summary_rows: list[dict[str, Any]] = []
    detailed_records: list[dict[str, Any]] = []
    oof_predictions: dict[str, dict[str, dict[str, np.ndarray]]] = {
        protocol: {target: {} for target in TARGET_COLUMNS}
        for protocol in protocol_splits
    }

    for protocol_name, splits in protocol_splits.items():
        for target_col in TARGET_COLUMNS:
            y_all = df[target_col].astype(float).to_numpy()
            for model_name in model_names:
                oof_pred = np.full(len(df), np.nan, dtype=float)
                fold_metrics: list[dict[str, float | int]] = []

                for fold_idx, (train_idx, val_idx) in enumerate(splits):
                    X_train = df.iloc[train_idx]
                    y_train = y_all[train_idx]
                    X_val = df.iloc[val_idx]
                    y_val = y_all[val_idx]

                    # Fresh pipeline fit strictly on the training fold (zero leakage)
                    pipeline = build_model_pipeline(
                        model_name=model_name,
                        random_state=random_state,
                    )
                    pipeline.fit(X_train, y_train)
                    preds = np.asarray(pipeline.predict(X_val), dtype=float)
                    oof_pred[val_idx] = preds

                    fold_r2 = float(r2_score(y_val, preds))
                    fold_mae = float(mean_absolute_error(y_val, preds))
                    fold_rmse = float(np.sqrt(mean_squared_error(y_val, preds)))
                    fold_metrics.append(
                        {
                            "fold": fold_idx,
                            "n_val": int(len(val_idx)),
                            "r2": round(fold_r2, 6),
                            "mae": round(fold_mae, 6),
                            "rmse": round(fold_rmse, 6),
                        }
                    )

                if np.isnan(oof_pred).any():
                    raise RuntimeError(
                        f"Incomplete out-of-fold predictions for {protocol_name}/{target_col}/{model_name}."
                    )

                oof_predictions[protocol_name][target_col][model_name] = oof_pred

                r2_vals = [float(m["r2"]) for m in fold_metrics]
                mae_vals = [float(m["mae"]) for m in fold_metrics]
                rmse_vals = [float(m["rmse"]) for m in fold_metrics]

                summary_row: dict[str, Any] = {
                    "protocol": protocol_name,
                    "target": target_col,
                    "model": model_name,
                    "r2_mean": round(float(np.mean(r2_vals)), 4),
                    "r2_std": round(float(np.std(r2_vals, ddof=0)), 4),
                    "mae_mean": round(float(np.mean(mae_vals)), 4),
                    "mae_std": round(float(np.std(mae_vals, ddof=0)), 4),
                    "rmse_mean": round(float(np.mean(rmse_vals)), 4),
                    "rmse_std": round(float(np.std(rmse_vals, ddof=0)), 4),
                    "oof_r2": round(float(r2_score(y_all, oof_pred)), 4),
                    "oof_mae": round(float(mean_absolute_error(y_all, oof_pred)), 4),
                    "oof_rmse": round(
                        float(np.sqrt(mean_squared_error(y_all, oof_pred))), 4
                    ),
                }
                summary_rows.append(summary_row)
                detailed_records.append({**summary_row, "folds": fold_metrics})

    cv_summary_df = pd.DataFrame(summary_rows)

    best_model = (
        BEST_MODEL_NAME
        if BEST_MODEL_NAME in model_names
        else model_names[-1]
    )
    grade_errors_df = compute_grade_error_table(
        df=df,
        tensile_oof=oof_predictions["group_kfold"][TARGET_TENSILE][best_model],
        yield_oof=oof_predictions["group_kfold"][TARGET_YIELD][best_model],
    )

    cv_details: dict[str, Any] = {
        "config": {
            "n_splits": n_splits,
            "random_state": random_state,
            "group_column": GROUP_COLUMN,
            "best_model": best_model,
            "reference_benchmarks": REFERENCE_BENCHMARKS,
        },
        "results": detailed_records,
    }

    return EvaluationResult(
        cv_summary_df=cv_summary_df,
        cv_details=cv_details,
        grade_errors_df=grade_errors_df,
        split_manifest=split_manifest,
        oof_predictions=oof_predictions,
        yield_oof_diagnostics_df=compute_yield_oof_diagnostics(
            df, oof_predictions["group_kfold"][TARGET_YIELD], group_splits
        ),
    )


def save_evaluation_artifacts(
    result: EvaluationResult,
    metrics_dir: Path | None = None,
) -> dict[str, Path]:
    """Persist CV comparison, error diagnostics, and the split manifest."""
    out_dir = metrics_dir if metrics_dir is not None else METRICS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    cv_csv_path = out_dir / "cv_comparison.csv"
    cv_json_path = out_dir / "cv_comparison.json"
    grade_csv_path = out_dir / "grade_errors.csv"
    manifest_json_path = out_dir / "split_manifest.json"

    result.cv_summary_df.to_csv(cv_csv_path, index=False, encoding="utf-8-sig")
    cv_json_path.write_text(
        json.dumps(result.cv_details, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    result.grade_errors_df.to_csv(grade_csv_path, index=False, encoding="utf-8-sig")
    manifest_json_path.write_text(
        json.dumps(result.split_manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    paths = {
        "cv_comparison_csv": cv_csv_path,
        "cv_comparison_json": cv_json_path,
        "grade_errors_csv": grade_csv_path,
        "split_manifest_json": manifest_json_path,
    }
    if result.yield_oof_diagnostics_df is not None:
        diagnostics_path = out_dir / "yield_oof_diagnostics.csv"
        result.yield_oof_diagnostics_df.to_csv(
            diagnostics_path, index=False, encoding="utf-8-sig"
        )
        paths["yield_oof_diagnostics_csv"] = diagnostics_path
    return paths
