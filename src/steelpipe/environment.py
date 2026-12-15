"""Report the runtime so every experiment can record what it ran on."""

from __future__ import annotations

import platform
from importlib.metadata import PackageNotFoundError, version

RUNTIME_PACKAGES = (
    "numpy",
    "pandas",
    "openpyxl",
    "pydantic",
    "scikit-learn",
    "xgboost",
    "lightgbm",
    "optuna",
    "shap",
    "joblib",
    "streamlit",
    "plotly",
    "httpx",
    "fpdf2",
)


def runtime_versions() -> dict[str, str | None]:
    """Return Python and package versions; a missing package maps to None."""
    found: dict[str, str | None] = {"python": platform.python_version()}
    for name in RUNTIME_PACKAGES:
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    return found
