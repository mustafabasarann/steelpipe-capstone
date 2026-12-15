"""Read a workbook that follows the contract. The source file is never modified."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from math import isfinite
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import numpy as np
import pandas as pd
from openpyxl.utils.exceptions import InvalidFileException

from steelpipe.data.contract import (
    DataContract,
    DataError,
    company_workbook_path,
    load_contract,
)


@dataclass(frozen=True)
class Dataset:
    """Records indexed by `row_id` (Excel row), plus cells that were not valid numbers."""

    frame: pd.DataFrame
    unreadable: pd.DataFrame
    sha256: str


def row_id(excel_row: int) -> str:
    return f"r{excel_row:06d}"


def parse_workbook(content: bytes, contract: DataContract) -> Dataset:
    """Parse any workbook with the contract's headers, including new, unpinned files.

    Cells that should be numeric but are not become NaN and are marked in `unreadable`,
    so a single bad cell is reported instead of stopping the whole file.
    """
    try:
        sheets = pd.read_excel(
            BytesIO(content),
            sheet_name=None,
            header=None,
            dtype=object,
            engine="openpyxl",
            keep_default_na=False,
        )
    except (BadZipFile, InvalidFileException, ParseError, KeyError, ValueError) as error:
        raise DataError("the file is not a readable XLSX workbook") from error
    raw, *others = sheets.values()
    if any(not sheet.empty for sheet in others):
        raise DataError("the workbook must contain a single worksheet with data")

    first = contract.header_row - 1
    if len(raw) <= first or raw.iloc[first].tolist() != contract.headers:
        raise DataError(f"headers in Excel row {contract.header_row} do not match the contract")

    frame = raw.iloc[first + 1 :].copy()
    frame.columns = [column.name for column in contract.columns]
    frame.index = pd.Index([row_id(position + 1) for position in frame.index], name="row_id")
    frame = frame.map(lambda value: value.strip() if isinstance(value, str) else value)
    frame = frame.mask(frame.isna() | (frame == ""), np.nan)
    frame = frame.loc[frame.notna().any(axis=1)]
    if frame.empty:
        raise DataError("the workbook contains no records")

    unreadable = pd.DataFrame(False, index=frame.index, columns=frame.columns)
    for name in contract.names("numeric", "target"):
        is_number = frame[name].map(_is_finite_number)
        unreadable[name] = frame[name].notna() & ~is_number
        frame[name] = frame[name].where(is_number).astype(float)
    for name in contract.names("id", "group", "categorical", "unused"):
        frame[name] = frame[name].map(lambda value: value if pd.isna(value) else str(value))
    return Dataset(frame, unreadable, sha256(content).hexdigest())


def _is_finite_number(value: object) -> bool:
    if isinstance(value, bool | np.bool_) or not isinstance(value, int | float | np.number):
        return False
    try:
        return isfinite(float(value))
    except OverflowError:  # an integer with hundreds of digits
        return False


def load_company(contract: DataContract | None = None, path: Path | None = None) -> Dataset:
    """Load the pinned company workbook; any other file content is rejected."""
    contract = contract or load_contract()
    path = path or company_workbook_path()
    try:
        content = path.read_bytes()
    except OSError as error:
        raise DataError("the configured company workbook cannot be read") from error
    if sha256(content).hexdigest() != contract.sha256:
        raise DataError("the company workbook does not match the pinned SHA-256")
    dataset = parse_workbook(content, contract)
    if len(dataset.frame) != contract.expected_rows:
        raise DataError(f"expected {contract.expected_rows} records, found {len(dataset.frame)}")
    return dataset
