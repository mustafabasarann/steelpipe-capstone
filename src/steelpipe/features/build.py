"""Turn validated records into model inputs. Nothing here is learned from data."""

from __future__ import annotations

from typing import Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict

CarbonEquivalent = Literal["none", "iiw", "company"]

NUMERIC = (
    "c", "mn", "si", "cr", "mo", "v", "ni", "cu",
    "deformation", "furnace_temp", "furnace_speed",
)  # fmt: skip
CATEGORICAL = ("grade", "furnace", "draw_machine")


class FeatureSpec(BaseModel):
    """Feature choices that experiments compare (docs/decisions/0003-carbon-equivalent.md)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    carbon_equivalent: CarbonEquivalent = "company"
    use_grade: bool = True

    @property
    def label(self) -> str:
        return f"ceq={self.carbon_equivalent} grade={'yes' if self.use_grade else 'no'}"

    @property
    def numeric(self) -> list[str]:
        return [*NUMERIC, *([] if self.carbon_equivalent == "none" else ["ceq"])]

    @property
    def categorical(self) -> list[str]:
        return [name for name in CATEGORICAL if self.use_grade or name != "grade"]


def carbon_equivalent(frame: pd.DataFrame, kind: CarbonEquivalent) -> pd.Series:
    """IIW formula, or the company's variant that also counts silicon with manganese."""
    if kind == "none":
        raise ValueError("no carbon equivalent was requested")
    manganese = frame["mn"] + (frame["si"] if kind == "company" else 0)
    return (
        frame["c"]
        + manganese / 6
        + (frame["cr"] + frame["mo"] + frame["v"]) / 5
        + (frame["ni"] + frame["cu"]) / 15
    )


def build_features(frame: pd.DataFrame, spec: FeatureSpec) -> pd.DataFrame:
    """Select the allowed inputs. Identifiers and targets can never pass through."""
    features = frame[[*NUMERIC, *spec.categorical]].copy()
    if spec.carbon_equivalent != "none":
        features["ceq"] = carbon_equivalent(frame, spec.carbon_equivalent)
    return features[[*spec.numeric, *spec.categorical]]
