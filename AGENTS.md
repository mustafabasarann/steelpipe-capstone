# SteelPipe Capstone — Shared Agent & Team Constitution

This document is the shared project constitution for all contributors and AI coding agents working on this repository (**Mustafa — Google Antigravity**, **Gökhan — OpenAI Codex**). Follow every rule without exception.

---

## 1. Data Governance & Confidentiality (PRIVATE Repo)
- `data/raw/1505 Raporu.xlsx` is tracked inside this **PRIVATE** GitHub repository so both team members work on the exact same canonical 833-row dataset.
- `data/raw/1505 Raporu.xlsx` is **STRICTLY READ-ONLY**: code and agents must never modify, overwrite, re-save, or auto-clean the raw `.xlsx` file.
- **Confidentiality:** This repository contains proprietary company production data and must **NEVER** be made public.

## 2. Environment & Coding Standards
- Always use relative paths anchored to the repository root via `pathlib.Path` (never hardcode machine-specific absolute paths).
- Always specify explicit `encoding="utf-8"` when reading or writing text, JSON, and CSV files (preserve Turkish characters cleanly).
- Always run Python, CLI, pytest, and Streamlit commands inside `.venv`.
- Keep modules cleanly typed (Python type hints), deterministic (`RANDOM_STATE = 42`), and modular.

## 3. Scientific Scope & Hard Constraints
- **Primary targets:** `Çekme (Mpa)` (Tensile Strength) and `Akma (Mpa)` (Yield Strength).
- **Reference success criteria:** R² >= 0.85, RMSE <= 30 MPa.
- **Validation discipline:** Always compare against simple baselines (`DummyRegressor`, `Ridge`) and evaluate both Random 5-Fold `KFold` and `Sipariş`-based 5-Fold `GroupKFold` on identical data.
- **Zero data leakage:** Fit all preprocessing (`ColumnTransformer`, imputers, encoders, scalers) strictly inside training folds.
- **No external dataset pooling:** Do not merge external datasets (e.g., Mendeley) into company training data in this phase.
- **No CNN/LSTM:** Tabular ML models only in this phase.
- **Non-destructive anomaly handling:** Never auto-delete anomaly records; only flag (`anomaly_flag`) and score (`anomaly_score`) them for engineering review.
- **No fabricated process limits:** Never invent company-approved furnace operating limits, acceptance tolerances, or energy/cost models. Observed dataset ranges are strictly informational.

## 4. Public Contracts (Do Not Break)
The following interfaces and artifact schemas are shared contracts across the ML pipeline, tests, and Streamlit UI:
1. **Feature function signature:** `src.steelpipe.features.compute_iiw_ceq(df: pd.DataFrame) -> pd.Series`
2. **Metrics artifacts under `artifacts/metrics/`** (exact filenames and schemas):
   - `schema_report.json`
   - `cv_comparison.csv`
   - `cv_comparison.json`
   - `grade_errors.csv`
   - `anomalies.csv`
   - `split_manifest.json`
3. **Model artifacts under `artifacts/models/`:**
   - `artifacts/models/xgb_tensile.joblib`
   - `artifacts/models/xgb_yield.joblib`
4. **CLI entry point:** `python -m src.steelpipe.cli run-all`

> **Contract Change Rule:** If any of the public contracts above must change, `app/streamlit_app.py` and `tests/test_pipeline.py` **MUST** be updated together in the same Pull Request.

## 5. Parallel Module Ownership & Branch Rules
- **No direct commits or pushes to `main`:** Direct commit/push to `main` is **FORBIDDEN**. Every task must be developed on a dedicated branch and merged via Pull Request.
- **Mustafa (`mustafa/*` branches, Google Antigravity):**
  - `src/steelpipe/data_loader.py`
  - `src/steelpipe/anomaly.py`
  - `app/streamlit_app.py`
- **Gökhan (`gokhan/*` branches, OpenAI Codex):**
  - `src/steelpipe/features.py`
  - `src/steelpipe/models.py`
  - `src/steelpipe/evaluation.py`
- **Shared files:** `src/steelpipe/config.py`, `src/steelpipe/preprocessing.py`, `src/steelpipe/cli.py`, `requirements.txt`, `AGENTS.md`, `tests/` — modify only with prior team coordination and PR review.

## 6. Definition of Done (Completion Gate)
No task or Pull Request is considered complete until **both** commands below are executed inside `.venv` and pass with zero errors:
```powershell
.\.venv\Scripts\python.exe -m src.steelpipe.cli run-all
.\.venv\Scripts\python.exe -m pytest -v
```
