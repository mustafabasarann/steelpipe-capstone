"""The only module the user interface talks to."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from pydantic import BaseModel, ConfigDict, Field

from steelpipe.anomaly.reference import CHECKS, MIN_GRADE_RECORDS
from steelpipe.data import intake, quality
from steelpipe.data.contract import load_contract
from steelpipe.data.groups import ELEMENTS
from steelpipe.data.loader import parse_workbook
from steelpipe.data.quality import Check, quality_flags
from steelpipe.evaluation.experiment import GRADE_MIN_RECORDS
from steelpipe.explain.shap_report import contributions, join_chemistry
from steelpipe.features.build import CATEGORICAL, NUMERIC, build_features
from steelpipe.models import bundle as bundles
from steelpipe.recipe.search import SETTING, Target, rank

LABELS = {
    "c": "C", "mn": "Mn", "si": "Si", "cr": "Cr", "mo": "Mo", "v": "V", "ni": "Ni", "cu": "Cu",
    "ceq": "Ceq", "chemistry": "Kimyasal bileşim", "deformation": "Sç.Def",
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


SEVERITY = {"error": "Hata", "warning": "Uyarı", "info": "Bilgi"}
ESTIMATE_CHECKS = {
    # About 10% of correct measurements miss the 90% interval, so this alone is no warning.
    "far_from_estimate": Check("info", "Ölçüm, tahmin aralığının dışında."),
    "very_far_from_estimate": Check("warning", "Ölçüm, tahminden hata payının iki katından uzak."),
}
MISSING_INPUTS = (
    "Çap, et kalınlığı ve çift çekim bilgisi modelde yok. Çift çekilen veya alışılmadık ölçülü "
    "borularda hata gösterilenden büyük olabilir."
)
NOT_APPROVED = (
    "Karar destek çıktısıdır, firma onaylı değildir. Tek başına üretim veya sevk kararı için "
    "kullanılmaz; çekme testinin yerine geçmez."
)
FILE_LABELS = LABELS | {
    "order_id": "Sipariş", "stock_id": "Stok no", "uts": "Çekme", "ys": "Akma",
}  # fmt: skip


@dataclass(frozen=True)
class WorkbookCheck:
    records: int
    findings: pd.DataFrame  # one line per finding, most serious first
    estimates: pd.DataFrame


def empty_workbook() -> bytes:
    """A workbook with the expected headers and no records."""
    contract, book, buffer = load_contract(), Workbook(), BytesIO()
    for _ in range(contract.header_row - 1):
        book.active.append(["SteelPipe veri şablonu"])
    book.active.append(contract.headers)
    book.save(buffer)
    return buffer.getvalue()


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
        else:
            ratio = self._bundle.profile.unusual_ratio(inputs.grade, ys.value / uts.value)
            if ratio:
                warnings.append(f"Tahmin edilen Akma/Çekme oranı alışılmadık: {ratio}")
        return Prediction(uts, ys, tuple(warnings))

    def explain(self, inputs: PipeInputs) -> dict[str, Explanation]:
        """What moved each estimate away from the average; associations, not causes.

        Elements and the carbon equivalent computed from them are reported as one sum. They
        change together in the records, so the model can shift effects between them freely.
        """
        frame, result = pd.DataFrame([inputs.model_dump()]), {}
        for target, model in self._bundle.models.items():
            spec = self._bundle.features[target]
            table, base = contributions(
                model, build_features(self._bundle.inputs, spec), build_features(frame, spec)
            )
            result[target] = Explanation(base, join_chemistry(table).iloc[0].to_dict())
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

    def check_workbook(self, content: bytes) -> WorkbookCheck:
        """Check a new file with the company's columns. Records are only flagged."""
        contract = load_contract()
        dataset = parse_workbook(content, contract)
        frame = dataset.frame
        lines = [
            (row, flag.code, flag.column, "")
            for row, flag in quality_flags(dataset, contract).set_index("row_id").iterrows()
        ]
        lines += [(f.row_id, f.code, f.column, f.detail) for f in self._bundle.profile.check(frame)]
        usable = (frame[[*NUMERIC, *CATEGORICAL]].notna().all(axis=1)) & (
            frame[list(NUMERIC)] >= 0
        ).all(axis=1)
        estimates = pd.DataFrame(index=frame.index, columns=["uts", "ys"], dtype=float)
        if usable.any():
            for target in ("uts", "ys"):
                values = self._values(target, frame[usable])
                estimates.loc[usable, target] = values
                margins = [self._margin(target, grade)[0] for grade in frame["grade"][usable]]
                misses = np.abs(frame[target][usable] - values) / np.array(margins)
                lines += [
                    (
                        row,
                        "very_far_from_estimate" if miss > 2 else "far_from_estimate",
                        target,
                        f"Tahmin {estimates.loc[row, target]:.0f} MPa.",
                    )
                    for row, miss in misses.items()
                    if miss > 1
                ]
        checks = quality.CHECKS | CHECKS | ESTIMATE_CHECKS
        findings = pd.DataFrame(
            [
                {
                    "Excel satırı": int(row[1:]),
                    "Önem": SEVERITY[checks[code].severity],
                    "Alan": FILE_LABELS.get(column, ""),
                    "Uyarı": checks[code].message,
                    "Ayrıntı": detail,
                }
                for row, code, column, detail in lines
            ],
            columns=["Excel satırı", "Önem", "Alan", "Uyarı", "Ayrıntı"],
        )
        order = findings["Önem"].map(list(SEVERITY.values()).index)
        findings = (
            findings.assign(order=order)
            .sort_values(["order", "Excel satırı"], kind="stable")
            .drop(columns="order")
            .reset_index(drop=True)
        )
        table = pd.DataFrame(
            {
                "Excel satırı": [int(row[1:]) for row in frame.index],
                "Sac kalite": frame["grade"].to_numpy(),
                "Çekme ölçümü": frame["uts"].to_numpy(),
                "Çekme tahmini": estimates["uts"].round().to_numpy(),
                "Akma ölçümü": frame["ys"].to_numpy(),
                "Akma tahmini": estimates["ys"].round().to_numpy(),
            }
        )
        return WorkbookCheck(len(frame), findings, table)

    def compare_table(
        self, table: intake.RawTable, matches: dict[str, intake.Match]
    ) -> intake.Compatibility:
        """Compare any table with the company records after its columns were confirmed."""
        profile = self._bundle.profile
        strength = {
            name: (
                float(profile.strength_low_[name].min()),
                float(profile.strength_high_[name].max()),
            )
            for name in intake.TARGETS
        }
        records = intake.convert(table.frame, matches)
        result = intake.compare(records, self._bundle.inputs, strength)
        return replace(result, unreadable=intake.unreadable(table.frame, matches))

    def find_settings(self, inputs: PipeInputs, uts: Target, ys: Target) -> pd.DataFrame:
        """Recorded process settings of this grade, ranked for the given chemistry.

        Adds the estimates, `room` (see `Target.room`), `unseen` (no record of this grade is
        close to this chemistry and setting together) and `status`.
        """
        settings = self._bundle.settings
        found = settings[settings["grade"] == inputs.grade].reset_index(drop=True)
        if found.empty:
            return found.assign(uts=[], ys=[], unseen=[], room=[], status=[])
        chemistry = {name: getattr(inputs, name) for name in ELEMENTS}
        frame = found[["grade", *SETTING]].assign(**chemistry)
        found = found.assign(
            uts=self._values("uts", frame),
            ys=self._values("ys", frame),
            unseen=self._bundle.profile.distance(frame) > 1,
        )
        return rank(found, {"uts": uts, "ys": ys}, self.margins(inputs.grade))

    def margins(self, grade: str) -> dict[str, float]:
        """Error margins in MPa that apply to a grade."""
        return {name: self._margin(name, grade)[0] for name in ("uts", "ys")}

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
        if 0 < records < MIN_GRADE_RECORDS:
            warnings.append("Bu kalitede aralık kontrolü yapılamadı; kayıt sayısı yetersiz.")
        for finding in self._bundle.profile.check(frame):
            if CHECKS[finding.code].severity == "warning":
                label = f"{LABELS[finding.column]}: " if finding.column else ""
                warnings.append(f"{label}{CHECKS[finding.code].message} {finding.detail}")
        return warnings


def load_service(folder: Path | None = None) -> PredictionService:
    """Load the current model, or the folder named in STEELPIPE_BUNDLE (demo data)."""
    chosen = folder or os.environ.get("STEELPIPE_BUNDLE") or bundles.BUNDLE_DIR
    return PredictionService(bundles.load_bundle(Path(chosen)))
