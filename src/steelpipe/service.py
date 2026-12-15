"""The only module the user interface talks to."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from steelpipe.anomaly.reference import CHECKS
from steelpipe.data.groups import ELEMENTS
from steelpipe.evaluation.experiment import GRADE_MIN_RECORDS
from steelpipe.explain.shap_report import contributions
from steelpipe.features.build import NUMERIC, build_features
from steelpipe.models import bundle as bundles
from steelpipe.recipe.search import SETTING, Target, rank

LABELS = {
    "c": "C", "mn": "Mn", "si": "Si", "cr": "Cr", "mo": "Mo", "v": "V", "ni": "Ni", "cu": "Cu",
    "ceq": "Ceq", "deformation": "Sç.Def",
    "furnace_temp": "Fırın sıcaklığı", "furnace_speed": "Fırın hızı",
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


@dataclass(frozen=True)
class Explanation:
    """`base` plus all contributions equals the estimate, in MPa."""

    base: float
    contributions: dict[str, float]


@dataclass(frozen=True)
class Comparison:
    first: Prediction
    second: Prediction
    changed: dict[str, tuple]
    difference: dict[str, float]
    clear: dict[str, bool]  # larger than the error margin of either estimate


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
        uts, ys = (
            self._estimate(target, inputs.grade, self._values(target, frame)[0])
            for target in ("uts", "ys")
        )
        warnings = self._warnings(inputs, frame)
        if ys.value >= uts.value:
            warnings.append("Akma tahmini Çekme tahmininden küçük değil. Bu sonucu kullanmayın.")
        return Prediction(uts, ys, tuple(warnings))

    def explain(self, inputs: PipeInputs) -> dict[str, Explanation]:
        """What moved each estimate away from the average; associations, not causes."""
        frame, result = pd.DataFrame([inputs.model_dump()]), {}
        for target, model in self._bundle.models.items():
            spec = self._bundle.features[target]
            table, base = contributions(
                model, build_features(self._bundle.inputs, spec), build_features(frame, spec)
            )
            result[target] = Explanation(base, table.iloc[0].to_dict())
        return result

    def compare(self, first: PipeInputs, second: PipeInputs) -> Comparison:
        """Second recipe minus first recipe."""
        before, after = self.predict(first), self.predict(second)
        changed = {
            name: (value, getattr(second, name))
            for name, value in first.model_dump().items()
            if value != getattr(second, name)
        }
        difference = {
            name: getattr(after, name).value - getattr(before, name).value for name in ("uts", "ys")
        }
        clear = {
            name: abs(difference[name])
            > max(getattr(before, name).margin, getattr(after, name).margin)
            for name in difference
        }
        return Comparison(before, after, changed, difference, clear)

    def find_settings(self, inputs: PipeInputs, uts: Target, ys: Target) -> pd.DataFrame:
        """Recorded process settings of this grade, ranked for the given chemistry.

        Adds the estimates, `room` (see `Target.room`) and `unseen`: this chemistry together
        with that setting is not close to any record.
        """
        settings = self._bundle.settings
        found = settings[settings["grade"] == inputs.grade].reset_index(drop=True)
        if found.empty:
            return found.assign(uts=[], ys=[], room=[], unseen=[])
        chemistry = {name: getattr(inputs, name) for name in ELEMENTS}
        frame = found[["grade", *SETTING]].assign(**chemistry)
        found = found.assign(
            uts=self._values("uts", frame),
            ys=self._values("ys", frame),
            unseen=self._bundle.profile.distance(frame) > 1,
        )
        found = found[found["ys"] < found["uts"]]
        margins = {name: self._margin(name, inputs.grade)[0] for name in ("uts", "ys")}
        return rank(found, {"uts": uts, "ys": ys}, margins)

    def _values(self, target: str, frame: pd.DataFrame) -> np.ndarray:
        features = build_features(frame, self._bundle.features[target])
        return np.asarray(self._bundle.models[target].predict(features), dtype=float)

    def _margin(self, target: str, grade: str) -> tuple[float, bool]:
        margins = self.info["error_margins"][target]
        specific = margins["by_grade"].get(grade)
        return specific or margins["rare"], specific is not None

    def _estimate(self, target: str, grade: str, value: float) -> Estimate:
        return Estimate(float(value), *self._margin(target, grade))

    def _warnings(self, inputs: PipeInputs, frame: pd.DataFrame) -> list[str]:
        warnings = []
        records = self._support.get(inputs.grade, {"records": 0})["records"]
        if 0 < records < GRADE_MIN_RECORDS:
            warnings.append(
                f"{inputs.grade} kalitesinden yalnız {records} kayıt var. "
                "Hata payı, az kaydı olan tüm kalitelerin ortak değeridir; "
                "bu kalitede farklı olabilir."
            )
        for finding in self._bundle.profile.check(frame):
            if CHECKS[finding.code].severity == "warning":
                label = f"{LABELS[finding.column]}: " if finding.column else ""
                warnings.append(f"{label}{CHECKS[finding.code].message} {finding.detail}")
        return warnings


def load_service(folder: Path | None = None) -> PredictionService:
    return PredictionService(bundles.load_bundle(folder or bundles.BUNDLE_DIR))
