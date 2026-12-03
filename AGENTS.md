# SteelPipe Capstone — Agent & Team Rules

## Scope & Hard Constraints
- Raw company Excel files under `data/` are READ-ONLY. Never modify or commit `.xlsx` files.
- Always use relative paths (`pathlib.Path`) and run commands inside `.venv`.
- No external dataset pooling (e.g., Mendeley) and no CNN/LSTM in this phase.
- Never auto-delete anomaly records; only flag and score them.
- Do not fabricate verified furnace operating limits, tolerances, or energy/cost models.
- Fit all preprocessing strictly inside training folds (zero data leakage).

## Targets & Benchmarks
- Primary targets: `Çekme (Mpa)` (Tensile) and `Akma (Mpa)` (Yield).
- Reference success criteria: R² >= 0.85, RMSE <= 30 MPa.
- Always compare against simple baselines (`DummyRegressor`, `Ridge`) and evaluate both Random `KFold` and `Sipariş`-based `GroupKFold`.

## Team Ownership (Parallel Work)
- Mustafa: `data_loader.py`, `anomaly.py`, `app/streamlit_app.py`
- Gökhan: `features.py`, `models.py`, `evaluation.py`