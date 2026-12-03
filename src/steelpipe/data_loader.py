"""Read-only Excel data loading and schema validation utilities.

Owner: Mustafa (data_loader.py).
Raw Excel files under ``data/`` are strictly read-only and never modified.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import openpyxl
import pandas as pd

from .config import (
    DATA_DIR,
    DEFAULT_DATA_GLOB,
    EXCEL_HEADER_ROW,
    EXCEL_SHEET_NAME,
    EXPECTED_RAW_COLUMNS,
    GRADE_COLUMN,
    GROUP_COLUMN,
    ID_COLUMNS,
    MODEL_CATEGORICAL_FEATURES,
    RAW_NUMERIC_FEATURES,
    STRAIGHTENING_COLUMN,
    TARGET_COLUMNS,
    TARGET_TENSILE,
    TARGET_YIELD,
    to_relative_path,
)


@dataclass(frozen=True)
class DataValidationReport:
    """Structured schema and data-quality report for the raw company dataset."""

    source_path: str
    file_sha256: str | None
    sheet_name: str
    available_sheets: list[str]
    header_row_index: int
    n_rows: int
    n_columns: int
    columns: list[str]
    missing_required_columns: list[str]
    missing_target_columns: list[str]
    missing_values: dict[str, int]
    missing_rates: dict[str, float]
    straightening_missing_count: int
    straightening_missing_rate: float
    straightening_excluded_from_model: bool
    yield_ge_tensile_count: int
    yield_ge_tensile_indices: list[int]
    n_unique_orders: int
    n_unique_grades: int
    is_valid: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize the report to a JSON-compatible dictionary."""
        return asdict(self)


def compute_file_sha256(path: Path) -> str:
    """Compute the SHA-256 hex digest of a file without modifying it."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def find_excel_file(
    data_dir: Path | None = None,
    pattern: str = DEFAULT_DATA_GLOB,
) -> Path:
    """Locate the raw company ``1505*.xlsx`` file recursively under ``data/``."""
    search_root = data_dir if data_dir is not None else DATA_DIR
    matches = sorted(
        p for p in search_root.rglob(pattern) if p.is_file() and not p.name.startswith("~$")
    )
    if not matches:
        raise FileNotFoundError(
            f"No Excel file matching '{pattern}' found under '{search_root}'."
        )
    return matches[0]


def inspect_excel_metadata(path: Path | None = None) -> dict[str, Any]:
    """Read workbook sheet names and basic dimensions in read-only mode."""
    excel_path = path if path is not None else find_excel_file()
    workbook = openpyxl.load_workbook(excel_path, read_only=True, data_only=True)
    try:
        sheet_names = list(workbook.sheetnames)
        active_sheet = (
            EXCEL_SHEET_NAME if EXCEL_SHEET_NAME in sheet_names else sheet_names[0]
        )
        ws = workbook[active_sheet]
        preview_rows: list[list[Any]] = []
        for idx, row in enumerate(ws.iter_rows(values_only=True)):
            if idx >= 3:
                break
            preview_rows.append(list(row))
        max_row = ws.max_row
        max_col = ws.max_column
    finally:
        workbook.close()

    return {
        "source_path": to_relative_path(excel_path),
        "file_sha256": compute_file_sha256(excel_path),
        "sheet_names": sheet_names,
        "selected_sheet": active_sheet,
        "header_row_index": EXCEL_HEADER_ROW,
        "excel_max_row": max_row,
        "excel_max_col": max_col,
        "preview_rows": preview_rows,
    }


def _normalize_string_series(series: pd.Series) -> pd.Series:
    """Convert non-null values to stripped strings while keeping blanks as NaN."""
    cleaned: list[str | float] = []
    for value in series:
        if pd.isna(value):
            cleaned.append(np.nan)
            continue
        if isinstance(value, (int, np.integer)):
            text = str(int(value))
        elif isinstance(value, (float, np.floating)) and float(value).is_integer():
            text = str(int(value))
        else:
            text = str(value).strip()
        cleaned.append(np.nan if text == "" else text)
    return pd.Series(cleaned, index=series.index, dtype="object")


def load_raw_data(
    path: Path | None = None,
    sheet_name: str | int = EXCEL_SHEET_NAME,
    header: int = EXCEL_HEADER_ROW,
) -> pd.DataFrame:
    """Load the company Excel report in read-only mode with normalized types."""
    excel_path = path if path is not None else find_excel_file()
    df = pd.read_excel(
        excel_path,
        sheet_name=sheet_name,
        header=header,
        engine="openpyxl",
    )
    df.columns = [str(col).strip() for col in df.columns]
    df = df.dropna(how="all").reset_index(drop=True)

    # Normalize string/categorical/ID columns so mixed Excel types (e.g. 1010 vs S215G)
    # are consistently strings and empty strings become true NaN values.
    string_cols = (
        *ID_COLUMNS,
        *MODEL_CATEGORICAL_FEATURES,
        STRAIGHTENING_COLUMN,
    )
    for col in string_cols:
        if col in df.columns:
            df[col] = _normalize_string_series(df[col])

    # Coerce raw numeric input and target columns to float
    for col in (*RAW_NUMERIC_FEATURES, *TARGET_COLUMNS):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def validate_schema(
    df: pd.DataFrame,
    source_path: Path | None = None,
    sheet_name: str = EXCEL_SHEET_NAME,
    available_sheets: list[str] | None = None,
    header_row_index: int = EXCEL_HEADER_ROW,
    strict: bool = True,
) -> DataValidationReport:
    """Validate dataset schema, target presence, physical consistency, and missingness."""
    present_cols = list(df.columns)
    required_cols = (
        GROUP_COLUMN,
        *RAW_NUMERIC_FEATURES,
        *MODEL_CATEGORICAL_FEATURES,
        *TARGET_COLUMNS,
    )
    missing_required = [col for col in required_cols if col not in df.columns]
    missing_targets = [col for col in TARGET_COLUMNS if col not in df.columns]

    n_rows = int(len(df))
    missing_values: dict[str, int] = {}
    missing_rates: dict[str, float] = {}
    for col in present_cols:
        na_count = int(df[col].isna().sum())
        missing_values[col] = na_count
        missing_rates[col] = round(na_count / n_rows, 6) if n_rows > 0 else 0.0

    if STRAIGHTENING_COLUMN in df.columns:
        straightening_missing_count = missing_values[STRAIGHTENING_COLUMN]
        straightening_missing_rate = missing_rates[STRAIGHTENING_COLUMN]
    else:
        straightening_missing_count = n_rows
        straightening_missing_rate = 1.0 if n_rows > 0 else 0.0

    yield_ge_tensile_indices: list[int] = []
    if TARGET_TENSILE in df.columns and TARGET_YIELD in df.columns:
        valid_mask = df[TARGET_TENSILE].notna() & df[TARGET_YIELD].notna()
        viol_mask = valid_mask & (df[TARGET_YIELD] >= df[TARGET_TENSILE])
        yield_ge_tensile_indices = [int(i) for i in df.index[viol_mask].tolist()]

    target_has_nulls = any(
        col in df.columns and int(df[col].isna().sum()) > 0 for col in TARGET_COLUMNS
    )
    group_has_nulls = (
        GROUP_COLUMN in df.columns and int(df[GROUP_COLUMN].isna().sum()) > 0
    )

    n_unique_orders = (
        int(df[GROUP_COLUMN].nunique(dropna=True)) if GROUP_COLUMN in df.columns else 0
    )
    n_unique_grades = (
        int(df[GRADE_COLUMN].nunique(dropna=True)) if GRADE_COLUMN in df.columns else 0
    )

    is_valid = (
        not missing_required
        and not missing_targets
        and not target_has_nulls
        and not group_has_nulls
        and n_rows > 0
    )

    report = DataValidationReport(
        source_path=to_relative_path(source_path) if source_path is not None else "in-memory",
        file_sha256=(
            compute_file_sha256(source_path)
            if source_path is not None and source_path.is_file()
            else None
        ),
        sheet_name=sheet_name,
        available_sheets=available_sheets if available_sheets is not None else [sheet_name],
        header_row_index=header_row_index,
        n_rows=n_rows,
        n_columns=int(df.shape[1]),
        columns=present_cols,
        missing_required_columns=missing_required,
        missing_target_columns=missing_targets,
        missing_values=missing_values,
        missing_rates=missing_rates,
        straightening_missing_count=straightening_missing_count,
        straightening_missing_rate=straightening_missing_rate,
        straightening_excluded_from_model=True,
        yield_ge_tensile_count=len(yield_ge_tensile_indices),
        yield_ge_tensile_indices=yield_ge_tensile_indices,
        n_unique_orders=n_unique_orders,
        n_unique_grades=n_unique_grades,
        is_valid=is_valid,
    )

    if strict and not is_valid:
        details: list[str] = []
        if missing_targets:
            details.append(f"missing target columns: {missing_targets}")
        if missing_required:
            details.append(f"missing required columns: {missing_required}")
        if target_has_nulls:
            details.append("target columns contain missing values")
        if group_has_nulls:
            details.append(f"group column '{GROUP_COLUMN}' contains missing values")
        if n_rows == 0:
            details.append("dataset has 0 rows")
        raise ValueError("Schema validation failed: " + "; ".join(details))

    return report


def load_validated_data(
    path: Path | None = None,
    strict: bool = True,
) -> tuple[pd.DataFrame, DataValidationReport]:
    """Find, load, and validate the raw 1505 Excel dataset."""
    excel_path = path if path is not None else find_excel_file()
    meta = inspect_excel_metadata(excel_path)
    sheet_name = str(meta["selected_sheet"])
    df = load_raw_data(
        path=excel_path,
        sheet_name=sheet_name,
        header=EXCEL_HEADER_ROW,
    )
    report = validate_schema(
        df=df,
        source_path=excel_path,
        sheet_name=sheet_name,
        available_sheets=list(meta["sheet_names"]),
        header_row_index=EXCEL_HEADER_ROW,
        strict=strict,
    )
    return df, report


def get_expected_columns() -> tuple[str, ...]:
    """Return the canonical 19 raw column names."""
    return EXPECTED_RAW_COLUMNS
