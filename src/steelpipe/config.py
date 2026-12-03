"""Central configuration and schema constants for the SteelPipe ML pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Final

# Relative paths anchored to the repository root (no hardcoded machine paths)
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
DATA_DIR: Final[Path] = PROJECT_ROOT / "data"
RAW_DATA_DIR: Final[Path] = DATA_DIR / "raw"
DEFAULT_DATA_GLOB: Final[str] = "1505*.xlsx"
DEFAULT_EXCEL_PATH: Final[Path] = RAW_DATA_DIR / "1505 Raporu.xlsx"

ARTIFACTS_DIR: Final[Path] = PROJECT_ROOT / "artifacts"
METRICS_DIR: Final[Path] = ARTIFACTS_DIR / "metrics"
MODELS_DIR: Final[Path] = ARTIFACTS_DIR / "models"

# Excel ingestion parameters (header is on Excel row 2 -> 0-indexed row 1)
EXCEL_SHEET_NAME: Final[str] = "Sayfa1"
EXCEL_HEADER_ROW: Final[int] = 1

# Reproducibility and cross-validation parameters
RANDOM_STATE: Final[int] = 42
N_SPLITS: Final[int] = 5
DEFAULT_ANOMALY_CONTAMINATION: Final[float] = 0.05

# Canonical column names from the 1505 company report
GROUP_COLUMN: Final[str] = "Sipariş"
STOCK_COLUMN: Final[str] = "Stok no"
GRADE_COLUMN: Final[str] = "Sac kalite"
STRAIGHTENING_COLUMN: Final[str] = "Doğrultma Mak."

ID_COLUMNS: Final[tuple[str, ...]] = (GROUP_COLUMN, STOCK_COLUMN)

CHEMICAL_COLUMNS: Final[tuple[str, ...]] = (
    "C",
    "Mn",
    "Si",
    "Cr",
    "Mo",
    "V",
    "Ni",
    "Cu",
)

PROCESS_NUMERIC_COLUMNS: Final[tuple[str, ...]] = (
    "Sç.Def",
    "Fırın Sıc.",
    "Fırın Hız",
)

DERIVED_NUMERIC_COLUMNS: Final[tuple[str, ...]] = ("Ceq",)

RAW_NUMERIC_FEATURES: Final[tuple[str, ...]] = (
    CHEMICAL_COLUMNS + PROCESS_NUMERIC_COLUMNS
)

MODEL_NUMERIC_FEATURES: Final[tuple[str, ...]] = (
    CHEMICAL_COLUMNS + PROCESS_NUMERIC_COLUMNS + DERIVED_NUMERIC_COLUMNS
)

MODEL_CATEGORICAL_FEATURES: Final[tuple[str, ...]] = (
    GRADE_COLUMN,
    "Tav Fırını",
    "Soğuk Çek. Mak.",
)

MODEL_FEATURES: Final[tuple[str, ...]] = (
    MODEL_NUMERIC_FEATURES + MODEL_CATEGORICAL_FEATURES
)

# Explicitly excluded from model inputs: IDs/group keys and ~61%-missing Doğrultma Mak.
EXCLUDED_FEATURES: Final[tuple[str, ...]] = (
    GROUP_COLUMN,
    STOCK_COLUMN,
    STRAIGHTENING_COLUMN,
)

TARGET_TENSILE: Final[str] = "Çekme (Mpa)"
TARGET_YIELD: Final[str] = "Akma (Mpa)"
TARGET_COLUMNS: Final[tuple[str, ...]] = (TARGET_TENSILE, TARGET_YIELD)

EXPECTED_RAW_COLUMNS: Final[tuple[str, ...]] = (
    GROUP_COLUMN,
    STOCK_COLUMN,
    GRADE_COLUMN,
    *CHEMICAL_COLUMNS,
    "Sç.Def",
    "Tav Fırını",
    "Fırın Sıc.",
    "Fırın Hız",
    "Soğuk Çek. Mak.",
    STRAIGHTENING_COLUMN,
    TARGET_TENSILE,
    TARGET_YIELD,
)

# IIW Carbon Equivalent definition: C + Mn/6 + (Cr + Mo + V)/5 + (Ni + Cu)/15
CEQ_COLUMN: Final[str] = "Ceq"
CEQ_FORMULA_NAME: Final[str] = "IIW"
CEQ_FORMULA_EXPR: Final[str] = "C + Mn/6 + (Cr + Mo + V)/5 + (Ni + Cu)/15"
CEQ_WEIGHTS: Final[dict[str, float]] = {
    "C": 1.0,
    "Mn": 1.0 / 6.0,
    "Cr": 1.0 / 5.0,
    "Mo": 1.0 / 5.0,
    "V": 1.0 / 5.0,
    "Ni": 1.0 / 15.0,
    "Cu": 1.0 / 15.0,
}

# Reference success criteria from AGENTS.md
REFERENCE_BENCHMARKS: Final[dict[str, float]] = {
    "r2_min": 0.85,
    "rmse_max_mpa": 30.0,
}

# Grade-level error analysis configuration (top 6 frequent steel grades: n >= 65)
TOP_GRADE_MIN_COUNT: Final[int] = 65
TOP_GRADES_LIMIT: Final[int] = 6


def to_relative_path(path: Path, base: Path = PROJECT_ROOT) -> str:
    """Return a POSIX-style relative path string when inside ``base``."""
    resolved_path = path.resolve()
    resolved_base = base.resolve()
    try:
        return resolved_path.relative_to(resolved_base).as_posix()
    except ValueError:
        return resolved_path.as_posix()
