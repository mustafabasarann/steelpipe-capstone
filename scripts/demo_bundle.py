"""Train a bundle on invented records: for screenshots and as a demo without company data.

Usage: python scripts/demo_bundle.py
       $env:STEELPIPE_BUNDLE = "artifacts/models/demo"; streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import shutil
from io import BytesIO
from pathlib import Path

import numpy as np
from openpyxl import Workbook

from steelpipe.data.contract import PROJECT_ROOT, load_contract
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import parse_workbook
from steelpipe.evaluation.experiment import ExperimentConfig, run_experiment
from steelpipe.evaluation.splits import build_manifest
from steelpipe.models.bundle import ModelConfig, train_bundle
from steelpipe.models.registry import AVERAGE

FOLDER = PROJECT_ROOT / "artifacts" / "models" / "demo"
GRADES = {"ORNEK-A": (0.08, 520, 440), "ORNEK-B": (0.17, 640, 580), "ORNEK-C": (0.35, 780, 690)}


def demo_workbook(path: Path, orders_per_grade: int = 30, per_order: int = 4) -> bytes:
    rng, contract, book = np.random.default_rng(7), load_contract(), Workbook()
    book.active.append(["Yapay ornek veri"])
    book.active.append(contract.headers)
    serial = 0
    for grade, (carbon, uts, ys) in GRADES.items():
        for order in range(orders_per_grade):
            c, mn = carbon + rng.normal(0, 0.008), 0.6 + rng.normal(0, 0.04)
            deformation = round(float(rng.choice([1.3, 1.4, 1.5, 1.6])), 2)
            speed = float(rng.choice([30, 40, 50, 60]))
            temperature = float(rng.choice([925, 930, 935]))
            shift = 250 * (deformation - 1.45) + 0.4 * (speed - 45) + 900 * (c - carbon)
            for _ in range(per_order):
                serial += 1
                record = {
                    "order_id": f"2099-{(serial - 1) // per_order + 1000}",
                    "stock_id": f"ORNEK{serial}",
                    "grade": grade, "c": round(c, 4), "mn": round(mn, 3), "si": 0.02, "cr": 0.03,
                    "mo": 0.001, "v": 0.001, "ni": 0.02, "cu": 0.03, "deformation": deformation,
                    "furnace": f"Fırın {1 + order % 2}", "furnace_temp": temperature,
                    "furnace_speed": speed, "draw_machine": f"Makine {1 + order % 3}",
                    "straightener": None, "uts": round(uts + shift + rng.normal(0, 8)),
                    "ys": round(ys + shift + rng.normal(0, 18)),
                }  # fmt: skip
                book.active.append([record[column.name] for column in contract.columns])
    buffer = BytesIO()
    book.save(buffer)
    path.write_bytes(buffer.getvalue())
    return buffer.getvalue()


def main() -> None:
    contract = load_contract()
    shutil.rmtree(FOLDER, ignore_errors=True)  # only ever holds generated demo files
    FOLDER.mkdir(parents=True)
    dataset = parse_workbook(demo_workbook(FOLDER / "ornek-veri.xlsx"), contract)
    manifest = build_manifest(
        group_ids(dataset.frame, contract), dataset.frame["grade"], dataset.sha256
    )
    config = ExperimentConfig(
        name="demo",
        purpose="invented data",
        scheme="grouped",
        models=("grade_mean", "ridge", "xgboost", AVERAGE),
        features={"carbon_equivalent": "iiw"},
    )
    run_experiment(config, dataset, contract, manifest, FOLDER)
    model = ModelConfig(status="demo", experiment="demo", models={"uts": "xgboost", "ys": AVERAGE})
    train_bundle(model, dataset, FOLDER, FOLDER)
    print(f"demo bundle: {FOLDER}")


if __name__ == "__main__":
    main()
