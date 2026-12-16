"""Warnings that compare a record with the verified company records.

"Unusual" always means "not seen in the reference records", never "wrong" and never
"outside an approved production limit".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import NearestNeighbors

from steelpipe.data.groups import ELEMENTS
from steelpipe.data.quality import Check
from steelpipe.features.build import NUMERIC

PROCESS = ("deformation", "furnace_temp", "furnace_speed")
MACHINES = ("furnace", "draw_machine")
# Share of the reference records themselves that the two learned checks would flag.
REFERENCE_FLAG_SHARE = 0.01
# Small excesses are normal: every new order widens the known range a little. Only values more
# than this share of the overall spread beyond the range of their grade are reported.
RANGE_TOLERANCE = 0.1
# 89% of the records lie within 925-935 °C, so a share of the spread would be below the
# accuracy of a furnace measurement. Assumption until the company states its accuracy.
MIN_SLACK = {"furnace_temp": 5.0}
MIN_MACHINE_RECORDS = 30  # with fewer records a new machine is expected, not unusual
STRENGTH = ("uts", "ys", "ratio")  # measured strength and yield/tensile ratio
MIN_GRADE_RECORDS = 5  # fewer records cannot describe a range
PLACEHOLDER = re.compile(r"^[\W_]*$|^(yok|bos|boş|na|n/a|none|test)$", re.IGNORECASE)

CHECKS = {
    "unknown_grade": Check("warning", "Kalite referans kayıtlarda yok."),
    "grade_spelling": Check("warning", "Kalite adı bilinen bir kalitenin farklı yazımı olabilir."),
    "placeholder_order": Check("warning", "Sipariş alanı gerçek bir numara gibi görünmüyor."),
    "few_grade_records": Check("info", "Bu kalitede aralık kontrolü yapılamadı."),
    "chemistry_outside_grade": Check("warning", "Bu kalitede gözlenen aralığın dışında."),
    "chemistry_like_other_grade": Check("warning", "Kimya başka bir kaliteye daha çok benziyor."),
    "process_outside_grade": Check("warning", "Bu kalitede gözlenen aralığın dışında."),
    "strength_outside_grade": Check("warning", "Ölçüm, gözlenen aralığın dışında."),
    "ratio_outside_grade": Check("warning", "Akma/Çekme oranı alışılmadık."),
    "machine_new_for_grade": Check("warning", "Bu kalite bu makinede hiç kaydedilmemiş."),
    "unseen_combination": Check(
        "warning", "Bu kalitede benzer kayıt bulunamadı, tahmin dayanaksız olabilir."
    ),
    "isolated_record": Check("info", "Kayıt, genel örüntüden ayrışıyor (Isolation Forest)."),
}


def normalised_name(value: str) -> str:
    return re.sub(r"[\W_]", "", value).casefold()


@dataclass(frozen=True)
class Finding:
    """One warning about one record; `detail` is ready to show in Turkish."""

    row_id: str
    code: str
    column: str
    detail: str


class ReferenceProfile:
    """What the reference records look like, and checks of new records against it."""

    def fit(self, frame: pd.DataFrame, groups: pd.Series) -> ReferenceProfile:
        parts = {str(name): part for name, part in frame.groupby("grade")}
        self.records_ = {name: len(part) for name, part in parts.items()}
        self.low_ = frame.groupby("grade")[list(NUMERIC)].min()
        self.high_ = frame.groupby("grade")[list(NUMERIC)].max()
        self.centre_ = frame.groupby("grade")[list(ELEMENTS)].median()
        self.machines_ = {
            name: {column: set(part[column].dropna()) for column in MACHINES}
            for name, part in parts.items()
        }
        self.medians_ = frame[list(NUMERIC)].median()
        spread = frame[list(NUMERIC)].quantile(0.95) - frame[list(NUMERIC)].quantile(0.05)
        self.spread_ = spread.where(spread > 0, 1.0)
        strength = _strength(frame)
        self.strength_low_ = strength.groupby(frame["grade"]).min()
        self.strength_high_ = strength.groupby(frame["grade"]).max()
        self.strength_spread_ = strength.quantile(0.95) - strength.quantile(0.05)
        self.forest_ = IsolationForest(n_estimators=300, random_state=0).fit(self._scaled(frame))
        scores = -self.forest_.score_samples(self._scaled(frame))
        self.isolation_limit_ = float(np.quantile(scores, 1 - REFERENCE_FLAG_SHARE))
        distances = self._distance_without_own_group(frame, groups)
        self.distance_limit_ = float(np.nanquantile(distances, 1 - REFERENCE_FLAG_SHARE))
        self.neighbours_ = {
            name: NearestNeighbors(n_neighbors=1).fit(self._scaled(part))
            for name, part in parts.items()
        }
        return self

    def _scaled(self, frame: pd.DataFrame) -> np.ndarray:
        """Numeric inputs in units of the reference 5-95% range; blanks take the median."""
        values = frame[list(NUMERIC)].astype(float).fillna(self.medians_)
        return ((values - self.medians_) / self.spread_).to_numpy()

    def _distance_without_own_group(self, frame: pd.DataFrame, groups: pd.Series) -> np.ndarray:
        """Distance to the nearest record of the same grade from another order group, or NaN."""
        points, labels, grades = self._scaled(frame), groups.to_numpy(), frame["grade"].to_numpy()
        result = np.full(len(points), np.nan)
        for label, grade in set(zip(labels, grades, strict=True)):
            same_grade = grades == grade
            own, others = same_grade & (labels == label), same_grade & (labels != label)
            if others.any():
                nearest = NearestNeighbors(n_neighbors=1).fit(points[others])
                result[own] = nearest.kneighbors(points[own])[0][:, 0]
        return result

    def distance(self, frame: pd.DataFrame) -> np.ndarray:
        """Distance to the nearest record of the same grade, in units of `distance_limit_`.

        NaN for an unknown grade.
        """
        points, result = self._scaled(frame), np.full(len(frame), np.nan)
        grades = frame["grade"].to_numpy()
        for grade in set(grades) & set(self.neighbours_):
            own = grades == grade
            result[own] = self.neighbours_[grade].kneighbors(points[own])[0][:, 0]
        return result / self.distance_limit_

    def unusual_ratio(self, grade: str, ratio: float) -> str | None:
        """Describe a yield/tensile ratio outside the records of the grade."""
        return self._outside_strength(grade, "ratio", ratio)

    def _outside_strength(self, grade: str, name: str, value: float) -> str | None:
        """A grade with too few records is compared with the range of all records."""
        if pd.isna(value):
            return None
        own = self.records_.get(grade, 0) >= MIN_GRADE_RECORDS
        low = self.strength_low_.loc[grade, name] if own else self.strength_low_[name].min()
        high = self.strength_high_.loc[grade, name] if own else self.strength_high_[name].max()
        slack = RANGE_TOLERANCE * self.strength_spread_[name]
        if low - slack <= value <= high + slack:
            return None
        digits = 2 if name == "ratio" else 0
        shown, low, high = (_number(round(float(v), digits)) for v in (value, low, high))
        scope = "gözlenen aralık" if own else "tüm kayıtlarda gözlenen aralık"
        return f"{shown}; {scope} {low}–{high}."

    def check(self, frame: pd.DataFrame) -> list[Finding]:
        """Warnings for records with the canonical columns; `order_id` is optional."""
        complete = frame[list(NUMERIC)].notna().all(axis=1).to_numpy()
        distance = self.distance(frame)
        isolation = -self.forest_.score_samples(self._scaled(frame))
        findings = []
        for position, (row_id, record) in enumerate(frame.iterrows()):
            found = [*self._identity(record), *self._within_grade(record)]
            if "uts" in frame and "ys" in frame:
                found += self._measured(record)
            if complete[position] and distance[position] > 1:
                found.append(
                    (
                        "unseen_combination",
                        "",
                        "Girdiler tek tek olağan olsa da birlikte görülmemiş.",
                    )
                )
            if complete[position] and isolation[position] > self.isolation_limit_:
                found.append(("isolated_record", "", "Olağan dışı, ama hatalı demek değildir."))
            findings += [Finding(str(row_id), *item) for item in found]
        return findings

    def _identity(self, record: pd.Series):
        order, grade = record.get("order_id"), record["grade"]
        if isinstance(order, str) and PLACEHOLDER.match(order.strip()):
            yield "placeholder_order", "order_id", "Gruplama için gerçek sipariş numarası gerekir."
        if pd.isna(grade):
            return
        if grade not in self.records_:
            similar = [k for k in self.records_ if normalised_name(k) == normalised_name(grade)]
            if similar:
                yield "grade_spelling", "grade", f"{similar[0]} kastedilmiş olabilir."
            else:
                yield "unknown_grade", "grade", "Tahmin bu kalite için sınanmadı."
        elif self.records_[grade] < MIN_GRADE_RECORDS:
            yield "few_grade_records", "grade", f"{self.records_[grade]} referans kayıt var."

    def _measured(self, record: pd.Series):
        values = {"uts": record["uts"], "ys": record["ys"]}
        for name, value in values.items():
            detail = self._outside_strength(record["grade"], name, value)
            if detail:
                yield "strength_outside_grade", name, f"{detail} Ölçümü ve birimi doğrulayın."
        if pd.notna(values["uts"]) and pd.notna(values["ys"]) and values["uts"] > 0:
            detail = self.unusual_ratio(record["grade"], values["ys"] / values["uts"])
            if detail:
                yield "ratio_outside_grade", "ys", f"{detail} Numuneyi ve ölçümü kontrol edin."

    def _within_grade(self, record: pd.Series):
        grade = record["grade"]
        if pd.isna(grade) or self.records_.get(grade, 0) < MIN_GRADE_RECORDS:
            return
        outside_chemistry = False
        for name in NUMERIC:
            low, high = self.low_.loc[grade, name], self.high_.loc[grade, name]
            slack = max(RANGE_TOLERANCE * self.spread_[name], MIN_SLACK.get(name, 0))
            if pd.notna(record[name]) and not low - slack <= record[name] <= high + slack:
                chemistry = name in ELEMENTS
                outside_chemistry |= chemistry
                yield (
                    "chemistry_outside_grade" if chemistry else "process_outside_grade",
                    name,
                    f"{_number(record[name])}; gözlenen aralık {_number(low)}–{_number(high)}. "
                    "Değeri ve birimi doğrulayın.",
                )
        if outside_chemistry and record[list(ELEMENTS)].notna().all():
            nearest = self._nearest_grade(record)
            if nearest != grade:
                yield "chemistry_like_other_grade", "grade", f"En yakın kalite {nearest}."
        for name in MACHINES if self.records_[grade] >= MIN_MACHINE_RECORDS else ():
            if pd.notna(record[name]) and record[name] not in self.machines_[grade][name]:
                yield "machine_new_for_grade", name, f"{record[name]}"

    def _nearest_grade(self, record: pd.Series) -> str:
        values = record[list(ELEMENTS)].astype(float)
        gap = (self.centre_ - values) / self.spread_[list(ELEMENTS)]
        return str(np.square(gap).sum(axis=1).idxmin())


def _strength(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[["uts", "ys"]].astype(float).assign(ratio=frame["ys"] / frame["uts"])


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")
