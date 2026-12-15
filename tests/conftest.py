"""Synthetic workbooks with invented values; no company data is used in tests."""

from io import BytesIO

import numpy as np
import pytest
from openpyxl import Workbook

from steelpipe.data.contract import load_contract
from steelpipe.data.loader import parse_workbook


@pytest.fixture(scope="session")
def contract():
    return load_contract()


def synthetic_records(count: int = 40) -> list[dict]:
    """Ten orders of four records; within an order, records 0-1 and 2-3 repeat their inputs."""
    rng = np.random.default_rng(0)
    records = []
    for number in range(count):
        recipe = number // 2
        records.append(
            {
                "order_id": f"ORD-{number // 4}",
                "stock_id": f"STK-{number}",
                "grade": ["GA", "GB"][(number // 4) % 2],
                "c": 0.1 + recipe / 1000,
                "mn": 0.6,
                "si": 0.02,
                "cr": 0.02,
                "mo": 0.001,
                "v": 0.001,
                "ni": 0.02,
                "cu": 0.02,
                "deformation": 1.3,
                "furnace": "F1",
                "furnace_temp": 900,
                "furnace_speed": 30,
                "draw_machine": "M1",
                "straightener": None,
                "uts": 600 + float(rng.normal(0, 5)),
                "ys": 540 + float(rng.normal(0, 5)),
            }
        )
    return records


@pytest.fixture
def records():
    return synthetic_records()


@pytest.fixture
def make_workbook(contract):
    def build(records, headers=None) -> bytes:
        book = Workbook()
        sheet = book.active
        sheet.append(["Synthetic report"])
        sheet.append(headers or contract.headers)
        names = [column.name for column in contract.columns]
        for record in records:
            sheet.append([record[name] for name in names])
        buffer = BytesIO()
        book.save(buffer)
        return buffer.getvalue()

    return build


@pytest.fixture
def make_dataset(contract, make_workbook):
    return lambda records: parse_workbook(make_workbook(records), contract)
