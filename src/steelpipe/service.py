"""The only module the user interface talks to."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from steelpipe.evaluation.experiment import GRADE_MIN_RECORDS
from steelpipe.features.build import NUMERIC, build_features
from steelpipe.models import bundle as bundles

LABELS = {
    "c": "C", "mn": "Mn", "si": "Si", "cr": "Cr", "mo": "Mo", "v": "V", "ni": "Ni", "cu": "Cu",
    "deformation": "Sç.Def", "furnace_temp": "Fırın sıcaklığı", "furnace_speed": "Fırın hızı",
    "furnace": "Tav fırını", "draw_machine": "Soğuk çekme makinesi", "grade": "Sac kalite",
}  # fmt: skip


class PipeInputs(BaseModel):
    """One recipe. Only physically impossible values are refused; unusual ones are warned about."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    grade: str = Field(min_length=1)
    furnace: str = Field(min_length=1)
    draw_machine: str = Field(min_length=1)
    c: float = Field(gt=0, le=100)
    mn: float = Field(gt=0, le=100)
    si: float = Field(ge=0, le=100)
    cr: float = Field(ge=0, le=100)
    mo: float = Field(ge=0, le=100)
    v: float = Field(ge=0, le=100)
    ni: float = Field(ge=0, le=100)
    cu: float = Field(ge=0, le=100)
    deformation: float = Field(gt=0)
    furnace_temp: float = Field(gt=0)
    furnace_speed: float = Field(gt=0)


@dataclass(frozen=True)
class Estimate:
    """A prediction in MPa; `margin` held for 90% of predictions in order-grouped tests.

    The margin comes from the grade itself, or from all rarely recorded grades together.
    """

    value: float
    margin: float
    margin_is_grade_specific: bool

    @property
    def low(self) -> float:
        return self.value - self.margin

    @property
    def high(self) -> float:
        return self.value + self.margin


@dataclass(frozen=True)
class Prediction:
    uts: Estimate
    ys: Estimate
    warnings: tuple[str, ...]


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")


class PredictionService:
    def __init__(self, bundle: bundles.Bundle) -> None:
        self._bundle = bundle
        self.info = bundle.info
        self._support = bundle.info["support"]

    @property
    def grades(self) -> list[str]:
        """Grades from most to least recorded."""
        return sorted(self._support, key=lambda grade: -self._support[grade]["records"])

    def options(self, name: str) -> list[str]:
        """All recorded values of a categorical input, over every grade."""
        values = {v for part in self._support.values() for v in part["categorical"][name]}
        return sorted(values)

    def typical(self, grade: str) -> PipeInputs:
        """Medians and most frequent machines of a grade: a starting point, not a recipe."""
        part = self._support[grade]
        numeric = {name: part["numeric"][name]["median"] for name in NUMERIC}
        machines = {
            name: max(counts, key=counts.get) for name, counts in part["categorical"].items()
        }
        return PipeInputs(grade=grade, **numeric, **machines)

    def predict(self, inputs: PipeInputs) -> Prediction:
        frame = pd.DataFrame([inputs.model_dump()])
        uts, ys = (self._estimate(target, inputs.grade, frame) for target in ("uts", "ys"))
        warnings = self._support_warnings(inputs)
        if ys.value >= uts.value:
            warnings.append("Akma tahmini Çekme tahmininden küçük değil. Bu sonucu kullanmayın.")
        return Prediction(uts, ys, tuple(warnings))

    def _estimate(self, target: str, grade: str, frame: pd.DataFrame) -> Estimate:
        margins = self.info["error_margins"][target]
        specific = margins["by_grade"].get(grade)
        features = build_features(frame, self._bundle.features[target])
        value = float(self._bundle.models[target].predict(features)[0])
        return Estimate(value, specific or margins["rare"], specific is not None)

    def _support_warnings(self, inputs: PipeInputs) -> list[str]:
        part = self._support.get(inputs.grade)
        if part is None:
            return [f"{inputs.grade} kalitesi veride hiç yok. Tahmin güvenilir değildir."]
        warnings = []
        if part["records"] < GRADE_MIN_RECORDS:
            warnings.append(
                f"{inputs.grade} kalitesinden yalnız {part['records']} kayıt var. "
                "Hata payı, az kaydı olan tüm kalitelerin ortak değeridir; "
                "bu kalitede farklı olabilir."
            )
        for name in NUMERIC:
            value, seen = getattr(inputs, name), part["numeric"][name]
            if not seen["min"] <= value <= seen["max"]:
                warnings.append(
                    f"{LABELS[name]} = {_number(value)}, {inputs.grade} için gözlenen "
                    f"{_number(seen['min'])}–{_number(seen['max'])} aralığının dışında."
                )
        for name, counts in part["categorical"].items():
            if getattr(inputs, name) not in counts:
                warnings.append(
                    f"{inputs.grade} kalitesi {getattr(inputs, name)} ile hiç kaydedilmemiş "
                    f"({LABELS[name]})."
                )
        return warnings


def load_service(folder: Path | None = None) -> PredictionService:
    return PredictionService(bundles.load_bundle(folder or bundles.BUNDLE_DIR))
