"""Command-line interface for running the SteelPipe Phase 1.2 ML pipeline.

Usage:
    python -m src.steelpipe.cli run-all
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .anomaly import detect_anomalies, save_anomalies
from .config import (
    ARTIFACTS_DIR,
    DEFAULT_ANOMALY_CONTAMINATION,
    N_SPLITS,
    RANDOM_STATE,
    to_relative_path,
)
from .data_loader import load_validated_data
from .evaluation import evaluate_models, save_evaluation_artifacts
from .models import train_and_save_final_models


def run_all(
    data_path: Path | None = None,
    artifacts_dir: Path | None = None,
    contamination: float = DEFAULT_ANOMALY_CONTAMINATION,
    n_splits: int = N_SPLITS,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Execute validation, CV evaluation, anomaly flagging, and final model export."""
    base_artifacts = artifacts_dir if artifacts_dir is not None else ARTIFACTS_DIR
    metrics_dir = base_artifacts / "metrics"
    models_dir = base_artifacts / "models"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load & validate raw Excel data (read-only)
    df, report = load_validated_data(path=data_path, strict=True)
    schema_report_path = metrics_dir / "schema_report.json"
    schema_report_path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # 2. Evaluate all models under Random KFold and Sipariş GroupKFold
    eval_result = evaluate_models(
        df=df,
        validation_report=report,
        n_splits=n_splits,
        random_state=random_state,
    )
    eval_paths = save_evaluation_artifacts(eval_result, metrics_dir=metrics_dir)

    # 3. Flag & score anomalies without deleting any records
    anomalies_df = detect_anomalies(
        df=df,
        contamination=contamination,
        random_state=random_state,
    )
    anomalies_path = save_anomalies(
        anomalies_df,
        output_path=metrics_dir / "anomalies.csv",
    )

    # 4. Train and save final XGBoost models (Tensile & Yield)
    model_paths = train_and_save_final_models(
        df=df,
        models_dir=models_dir,
        random_state=random_state,
    )

    n_anomalies = int(anomalies_df["anomaly_flag"].sum())
    print("=== SteelPipe Phase 1.2 Pipeline Summary ===")
    print(
        f"Source: {report.source_path} | Sheet: {report.sheet_name} "
        f"| Header row index: {report.header_row_index}"
    )
    print(
        f"Shape: {report.n_rows} rows x {report.n_columns} cols | "
        f"Unique Sipariş: {report.n_unique_orders} | Unique Sac kalite: {report.n_unique_grades}"
    )
    print(
        f"Doğrultma Mak. missing: {report.straightening_missing_count}/{report.n_rows} "
        f"({report.straightening_missing_rate * 100:.2f}%) [excluded from model inputs]"
    )
    print(f"Akma >= Çekme violations: {report.yield_ge_tensile_count}")
    print(
        f"Anomaly scan: {n_anomalies}/{len(anomalies_df)} flagged "
        f"(0 records deleted -> {to_relative_path(anomalies_path)})"
    )
    print("\n--- Cross-Validation Comparison (Random KFold vs Sipariş GroupKFold) ---")
    print(eval_result.cv_summary_df.to_string(index=False))
    print("\n--- Top Steel Grades Error Table (XGBoost, GroupKFold OOF) ---")
    print(eval_result.grade_errors_df.to_string(index=False))
    print("\n--- Saved Artifacts ---")
    for label, path in [
        ("schema_report", schema_report_path),
        *eval_paths.items(),
        ("anomalies_csv", anomalies_path),
        *[(f"model_{k}", v) for k, v in model_paths.items()],
    ]:
        print(f"  {label}: {to_relative_path(path)}")

    return {
        "schema_report": report.to_dict(),
        "cv_summary": eval_result.cv_summary_df,
        "grade_errors": eval_result.grade_errors_df,
        "n_anomalies": n_anomalies,
        "artifact_paths": {
            "schema_report_json": schema_report_path,
            **eval_paths,
            "anomalies_csv": anomalies_path,
            **model_paths,
        },
    }


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="python -m src.steelpipe.cli",
        description="SteelPipe Capstone Phase 1.2 ML Pipeline CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_all_parser = subparsers.add_parser(
        "run-all",
        help="Run schema validation, CV comparison, anomaly detection, and final model export.",
    )
    run_all_parser.add_argument(
        "--data-path",
        type=Path,
        default=None,
        help="Optional relative path to a 1505*.xlsx file (auto-discovered under data/ if omitted).",
    )
    run_all_parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Optional output directory for metrics and models (defaults to artifacts/).",
    )
    run_all_parser.add_argument(
        "--contamination",
        type=float,
        default=DEFAULT_ANOMALY_CONTAMINATION,
        help=f"Isolation Forest contamination rate (default: {DEFAULT_ANOMALY_CONTAMINATION}).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "run-all":
        run_all(
            data_path=args.data_path,
            artifacts_dir=args.artifacts_dir,
            contamination=args.contamination,
        )
        return 0
    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
