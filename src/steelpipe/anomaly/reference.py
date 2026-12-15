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
MIN_GRADE_RECORDS = 5  # fewer records cannot describe a range
PLACEHOLDER = re.compile(r"^[\W_]*$|^(yok|bos|boş|na|n/a|none|test)$", re.IGNORECASE)

CHECKS = {
    "unknown_grade": Check("warning", "Kalite referans kayıtlarda yok."),
    "grade_spelling": Check("warning", "Kalite adı bilinen bir kalitenin farklı yazımı olabilir."),
    "placeholder_order": Check("warning", "Sipariş alanı gerçek bir numara gibi görünmüyor."),
    "few_grade_records": Check("info", "Bu kaliteden çok az referans kayıt var."),
    "chemistry_outside_grade": Check(
        "warning", "Element, bu kalitede gözlenen aralığın belirgin dışında."
    ),
    "chemistry_like_other_grade": Check("warning", "Kimya başka bir kaliteye daha çok benziyor."),
    "process_outside_grade": Check(
        "warning", "Proses değeri, bu kalitede gözlenen aralığın belirgin dışında."
    ),
    "machine_new_for_grade": Check("warning", "Bu kalite bu makinede hiç kaydedilmemiş."),
    "unseen_combination": Check("warning", "Girdilerin birlikte değeri hiçbir kayda yakın değil."),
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
        self.grades_ = {str(name): part for name, part in frame.groupby("grade")}
        self.records_ = {name: len(part) for name, part in self.grades_.items()}
        self.low_ = frame.groupby("grade")[list(NUMERIC)].min()
        self.high_ = frame.groupby("grade")[list(NUMERIC)].max()
        self.centre_ = frame.groupby("grade")[list(ELEMENTS)].median()
        self.machines_ = {
            name: {column: set(part[column].dropna()) for column in MACHINES}
            for name, part in self.grades_.items()
        }
        self.medians_ = frame[list(NUMERIC)].median()
        spread = frame[list(NUMERIC)].quantile(0.95) - frame[list(NUMERIC)].quantile(0.05)
        self.spread_ = spread.where(spread > 0, 1.0)
        self.forest_ = IsolationForest(n_estimators=300, random_state=0).fit(self._scaled(frame))
        scores = -self.forest_.score_samples(self._scaled(frame))
        self.isolation_limit_ = float(np.quantile(scores, 1 - REFERENCE_FLAG_SHARE))
        # A grade from a single order group is far from everything; it would inflate the limit.
        shared = groups.groupby(frame["grade"]).transform("nunique") > 1
        distances = self._distance_without_own_group(frame, groups)[shared.to_numpy()]
        self.distance_limit_ = float(np.quantile(distances, 1 - REFERENCE_FLAG_SHARE))
        self.neighbours_ = NearestNeighbors(n_neighbors=1).fit(self._scaled(frame))
        return self

    def _scaled(self, frame: pd.DataFrame) -> np.ndarray:
        """Numeric inputs in units of the reference 5-95% range; blanks take the median."""
        values = frame[list(NUMERIC)].astype(float).fillna(self.medians_)
        return ((values - self.medians_) / self.spread_).to_numpy()

    def _distance_without_own_group(self, frame: pd.DataFrame, groups: pd.Series) -> np.ndarray:
        """Distance from each reference record to the nearest record of another order group."""
        points, labels = self._scaled(frame), groups.to_numpy()
        result = np.empty(len(points))
        for label in np.unique(labels):
            own = labels == label
            nearest = NearestNeighbors(n_neighbors=1).fit(points[~own])
            result[own] = nearest.kneighbors(points[own])[0][:, 0]
        return result

    def distance(self, frame: pd.DataFrame) -> np.ndarray:
        """Distance to the nearest reference record, in units of `distance_limit_`."""
        return self.neighbours_.kneighbors(self._scaled(frame))[0][:, 0] / self.distance_limit_

    def check(self, frame: pd.DataFrame) -> list[Finding]:
        """Warnings for records with the canonical columns; `order_id` is optional."""
        complete = frame[list(NUMERIC)].notna().all(axis=1).to_numpy()
        distance = self.distance(frame)
        isolation = -self.forest_.score_samples(self._scaled(frame))
        findings = []
        for position, (row_id, record) in enumerate(frame.iterrows()):
            found = [*self._identity(record), *self._within_grade(record)]
            if complete[position] and distance[position] > 1:
                found.append(
                    ("unseen_combination", "", "En yakın referans kayda uzaklığı, sınırın "
                     f"{_number(round(distance[position], 1))} katı.")
                )  # fmt: skip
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

    def _within_grade(self, record: pd.Series):
        grade = record["grade"]
        if pd.isna(grade) or self.records_.get(grade, 0) < MIN_GRADE_RECORDS:
            return
        outside_chemistry = False
        for name in NUMERIC:
            low, high = self.low_.loc[grade, name], self.high_.loc[grade, name]
            slack = RANGE_TOLERANCE * self.spread_[name]
            if pd.notna(record[name]) and not low - slack <= record[name] <= high + slack:
                chemistry = name in ELEMENTS
                outside_chemistry |= chemistry
                yield (
                    "chemistry_outside_grade" if chemistry else "process_outside_grade",
                    name,
                    f"{_number(record[name])}; gözlenen aralık {_number(low)}–{_number(high)}.",
                )
        if outside_chemistry and record[list(ELEMENTS)].notna().all():
            nearest = self._nearest_grade(record)
            if nearest != grade:
                yield "chemistry_like_other_grade", "grade", f"En yakın kalite {nearest}."
        for name in MACHINES:
            if pd.notna(record[name]) and record[name] not in self.machines_[grade][name]:
                yield "machine_new_for_grade", name, f"{record[name]}"

    def _nearest_grade(self, record: pd.Series) -> str:
        values = record[list(ELEMENTS)].astype(float)
        gap = (self.centre_ - values) / self.spread_[list(ELEMENTS)]
        return str(np.square(gap).sum(axis=1).idxmin())


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")
