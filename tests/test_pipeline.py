"""Unit and integration tests for the SteelPipe Phase 1.2 ML pipeline."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.steelpipe.anomaly import detect_anomalies
from src.steelpipe.config import (
    CEQ_COLUMN,
    GROUP_COLUMN,
    MODEL_CATEGORICAL_FEATURES,
    MODEL_FEATURES,
    MODEL_NUMERIC_FEATURES,
    RANDOM_STATE,
    STRAIGHTENING_COLUMN,
    TARGET_COLUMNS,
    TARGET_TENSILE,
    TARGET_YIELD,
)
from src.steelpipe.data_loader import (
    compute_file_sha256,
    find_excel_file,
    load_validated_data,
    validate_schema,
)
from src.steelpipe.evaluation import build_cv_splits
from src.steelpipe.features import (
    IIWCeqTransformer,
    add_engineered_features,
    compute_iiw_ceq,
)
from src.steelpipe.models import (
    MODEL_ORDER,
    build_model_pipeline,
    load_model,
    save_model,
    train_final_model,
)
from src.steelpipe.preprocessing import build_preprocessor


@pytest.fixture(scope="module")
def validated_dataset() -> tuple[pd.DataFrame, object]:
    """Load the read-only company Excel dataset once for the test module."""
    return load_validated_data(strict=True)


def test_data_loading_schema_and_readonly_integrity(validated_dataset: tuple[pd.DataFrame, object]) -> None:
    """Verify Excel schema, target presence, Doğrultma Mak. reporting, and read-only hash."""
    excel_path = find_excel_file()
    hash_before = compute_file_sha256(excel_path)

    df, report = load_validated_data(path=excel_path, strict=True)
    hash_after = compute_file_sha256(excel_path)

    assert hash_before == hash_after, "Raw Excel file hash changed during read!"
    assert report.is_valid is True
    assert report.n_rows == 833
    assert report.n_columns == 19
    assert report.header_row_index == 1
    assert report.missing_target_columns == []
    assert report.missing_required_columns == []
    assert report.yield_ge_tensile_count == 0
    assert report.straightening_missing_count == 508
    assert pytest.approx(report.straightening_missing_rate, abs=1e-4) == 508 / 833
    assert STRAIGHTENING_COLUMN not in MODEL_FEATURES
    assert len(MODEL_NUMERIC_FEATURES) == 12
    assert len(MODEL_CATEGORICAL_FEATURES) == 3
    assert len(MODEL_FEATURES) == 15
    assert df[TARGET_TENSILE].isna().sum() == 0
    assert df[TARGET_YIELD].isna().sum() == 0


def test_schema_validation_catches_missing_target_and_yield_gt_tensile(
    validated_dataset: tuple[pd.DataFrame, object],
) -> None:
    """Ensure validate_schema flags Akma >= Çekme and rejects missing targets."""
    df, _ = validated_dataset

    broken_target = df.drop(columns=[TARGET_YIELD])
    with pytest.raises(ValueError, match="missing target columns"):
        validate_schema(broken_target, strict=True)

    broken_physics = df.head(5).copy()
    broken_physics.loc[0, TARGET_YIELD] = broken_physics.loc[0, TARGET_TENSILE] + 10.0
    phys_report = validate_schema(broken_physics, strict=False)
    assert phys_report.yield_ge_tensile_count == 1
    assert phys_report.yield_ge_tensile_indices == [0]


def test_iiw_ceq_formula_accuracy_and_rowwise_isolation(
    validated_dataset: tuple[pd.DataFrame, object],
) -> None:
    """Verify IIW Ceq = C + Mn/6 + (Cr + Mo + V)/5 + (Ni + Cu)/15 exactly and row-wise."""
    synthetic = pd.DataFrame(
        {
            "C": [0.18, 0.25],
            "Mn": [1.20, 0.60],
            "Cr": [0.10, 0.50],
            "Mo": [0.05, 0.10],
            "V": [0.05, 0.00],
            "Ni": [0.15, 0.30],
            "Cu": [0.15, 0.00],
        }
    )
    expected_0 = 0.18 + 1.20 / 6.0 + (0.10 + 0.05 + 0.05) / 5.0 + (0.15 + 0.15) / 15.0
    expected_1 = 0.25 + 0.60 / 6.0 + (0.50 + 0.10 + 0.00) / 5.0 + (0.30 + 0.00) / 15.0

    ceq = compute_iiw_ceq(synthetic)
    assert ceq.name == CEQ_COLUMN
    assert np.allclose(ceq.to_numpy(), [expected_0, expected_1], atol=1e-12)

    # Row-wise independence: mutating row 0 must not alter row 1
    synthetic_mod = synthetic.copy()
    synthetic_mod.loc[0, "C"] = 9.99
    ceq_mod = compute_iiw_ceq(synthetic_mod)
    assert ceq_mod.iloc[1] == pytest.approx(expected_1, abs=1e-12)

    # Transformer must not mutate original DataFrame
    df, _ = validated_dataset
    raw_cols = list(df.columns)
    transformed = IIWCeqTransformer().fit_transform(df.head(10))
    assert CEQ_COLUMN not in raw_cols
    assert CEQ_COLUMN in transformed.columns
    assert transformed[CEQ_COLUMN].notna().all()


def test_preprocessing_zero_leakage_and_unknown_category_handling() -> None:
    """Confirm preprocessor fits strictly on train data without test leakage."""
    train_df = pd.DataFrame(
        {
            "C": [0.10, 0.20, 0.30],
            "Mn": [0.50, 0.60, 0.70],
            "Si": [0.20, 0.20, 0.20],
            "Cr": [0.04, 0.04, 0.04],
            "Mo": [0.01, 0.01, 0.01],
            "V": [0.01, 0.01, 0.01],
            "Ni": [0.02, 0.02, 0.02],
            "Cu": [0.03, 0.03, 0.03],
            "Sç.Def": [1.2, 1.4, 1.6],
            "Fırın Sıc.": [900.0, 920.0, 940.0],
            "Fırın Hız": [50.0, 55.0, 60.0],
            "Sac kalite": ["S215G", "S215G", "4238"],
            "Tav Fırını": ["TAV LOI", "TAV LOI", "TAV LOI-3"],
            "Soğuk Çek. Mak.": ["Soğuk Çekim-5", "Soğuk Çekim-5", "Entegre - 1"],
        }
    )
    val_df = pd.DataFrame(
        {
            "C": [np.nan, 9.99],
            "Mn": [0.60, 9.99],
            "Si": [0.20, 9.99],
            "Cr": [0.04, 9.99],
            "Mo": [0.01, 9.99],
            "V": [0.01, 9.99],
            "Ni": [0.02, 9.99],
            "Cu": [0.03, 9.99],
            "Sç.Def": [1.4, 99.0],
            "Fırın Sıc.": [np.nan, 9999.0],
            "Fırın Hız": [55.0, 999.0],
            "Sac kalite": ["UNSEEN_GRADE", np.nan],
            "Tav Fırını": ["TAV LOI", "UNSEEN_FURNACE"],
            "Soğuk Çek. Mak.": ["Soğuk Çekim-5", "Soğuk Çekim-5"],
        }
    )

    train_enriched = add_engineered_features(train_df)
    val_enriched = add_engineered_features(val_df)

    preprocessor = build_preprocessor()
    preprocessor.fit(train_enriched)

    # Record fitted train medians before transforming validation data
    num_imputer = preprocessor.named_transformers_["num"].named_steps["imputer"]
    fitted_medians_before = num_imputer.statistics_.copy()

    X_val = preprocessor.transform(val_enriched)
    fitted_medians_after = num_imputer.statistics_.copy()

    # Transforming validation set must NEVER alter fitted statistics
    assert np.array_equal(fitted_medians_before, fitted_medians_after)

    # Row 0 has NaN for C (index 0) and Fırın Sıc. (index 9): must get train medians 0.20 & 920.0
    c_idx = MODEL_NUMERIC_FEATURES.index("C")
    temp_idx = MODEL_NUMERIC_FEATURES.index("Fırın Sıc.")
    assert X_val[0, c_idx] == pytest.approx(0.20, abs=1e-12)
    assert X_val[0, temp_idx] == pytest.approx(920.0, abs=1e-12)

    # Unseen category must produce finite numeric output without raising
    assert np.isfinite(X_val).all()


def test_anomaly_detection_never_deletes_rows(
    validated_dataset: tuple[pd.DataFrame, object],
) -> None:
    """Confirm Isolation Forest flags/scores anomalies while preserving 100% of rows."""
    df, _ = validated_dataset
    result_1 = detect_anomalies(df, contamination=0.05, random_state=RANDOM_STATE)
    result_2 = detect_anomalies(df, contamination=0.05, random_state=RANDOM_STATE)

    assert len(result_1) == len(df) == 833
    assert result_1.index.equals(df.index)
    assert "anomaly_flag" in result_1.columns
    assert "anomaly_score" in result_1.columns
    assert result_1["anomaly_flag"].dtype == bool
    assert np.isfinite(result_1["anomaly_score"].to_numpy()).all()
    assert 0 < int(result_1["anomaly_flag"].sum()) < len(df)

    # Determinism check
    assert result_1["anomaly_flag"].equals(result_2["anomaly_flag"])
    assert np.allclose(
        result_1["anomaly_score"].to_numpy(),
        result_2["anomaly_score"].to_numpy(),
        atol=1e-12,
    )


def test_group_kfold_has_zero_order_overlap(
    validated_dataset: tuple[pd.DataFrame, object],
) -> None:
    """Confirm Sipariş-based GroupKFold has zero order leakage across all folds."""
    df, _ = validated_dataset
    _, group_splits = build_cv_splits(df, n_splits=5, random_state=RANDOM_STATE)
    orders = df[GROUP_COLUMN].astype(str).to_numpy()

    for train_idx, val_idx in group_splits:
        train_orders = set(orders[train_idx].tolist())
        val_orders = set(orders[val_idx].tolist())
        assert train_orders.isdisjoint(val_orders)


def test_models_fit_predict_and_joblib_roundtrip(
    validated_dataset: tuple[pd.DataFrame, object],
    tmp_path: Path,
) -> None:
    """Verify all configured models fit, predict finite outputs, and persist cleanly."""
    df, _ = validated_dataset
    _, group_splits = build_cv_splits(df, n_splits=5, random_state=RANDOM_STATE)
    train_idx, val_idx = group_splits[0]
    train_df = df.iloc[train_idx]
    val_df = df.iloc[val_idx]

    for target_col in TARGET_COLUMNS:
        for model_name in MODEL_ORDER:
            pipe = build_model_pipeline(model_name=model_name, random_state=RANDOM_STATE)
            pipe.fit(train_df, train_df[target_col].astype(float))
            preds = pipe.predict(val_df)
            assert preds.shape == (len(val_df),)
            assert np.isfinite(preds).all()

    # Final model persistence roundtrip (predicting directly from raw DataFrame)
    xgb_model = train_final_model(df=train_df, target_col=TARGET_TENSILE, model_name="xgboost")
    expected_preds = xgb_model.predict(val_df)
    model_file = save_model(xgb_model, tmp_path / "xgb_tensile_test.joblib")
    reloaded = load_model(model_file)
    reloaded_preds = reloaded.predict(val_df)

    assert np.allclose(expected_preds, reloaded_preds, atol=1e-12)
