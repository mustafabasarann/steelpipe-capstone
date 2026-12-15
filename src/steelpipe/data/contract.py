"""Structure of the company workbook, read from `configs/data.toml`."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONTRACT_PATH = PROJECT_ROOT / "configs" / "data.toml"
LOCAL_PATH = PROJECT_ROOT / "configs" / "data.local.toml"

Role = Literal["id", "group", "numeric", "categorical", "target", "unused"]


class DataError(ValueError):
    """The data does not match the contract. Messages never contain cell values."""


class Column(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    source: str
    role: Role


class DataContract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    header_row: int = Field(ge=1)
    expected_rows: int = Field(ge=1)
    columns: tuple[Column, ...]

    @model_validator(mode="after")
    def _unique_columns(self) -> DataContract:
        for attribute in ("name", "source"):
            values = [getattr(column, attribute) for column in self.columns]
            if len(set(values)) != len(values):
                raise ValueError(f"column {attribute} values must be unique")
        return self

    def names(self, *roles: Role) -> list[str]:
        return [column.name for column in self.columns if column.role in roles]

    @property
    def headers(self) -> list[str]:
        return [column.source for column in self.columns]

    @property
    def inputs(self) -> list[str]:
        """Measured model inputs. Identifiers are never inputs."""
        return self.names("numeric", "categorical")


def load_contract(path: Path = CONTRACT_PATH) -> DataContract:
    return DataContract.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


def company_workbook_path(path: Path = LOCAL_PATH) -> Path:
    """Return the private workbook location configured on this machine."""
    if not path.is_file():
        raise DataError(f"{path.name} is missing; see the comment in configs/data.toml")
    try:
        workbook = tomllib.loads(path.read_text(encoding="utf-8")).get("workbook")
    except tomllib.TOMLDecodeError as error:
        raise DataError(f"{path.name} is not valid; write the path in single quotes") from error
    if not workbook:
        raise DataError(f"{path.name} must define 'workbook'")
    return Path(workbook)
