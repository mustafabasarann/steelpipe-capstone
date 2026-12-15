"""Record-level checks. They only add flags; no record is changed or removed."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from steelpipe.data.contract import DataContract
from steelpipe.data.groups import identical_input_ids
from steelpipe.data.loader import Dataset

ELEMENTS = ("c", "mn", "si", "cr", "mo", "v", "ni", "cu")
MUST_BE_POSITIVE = ("c", "mn", "deformation", "furnace_temp", "furnace_speed", "uts", "ys")


@dataclass(frozen=True)
class Check:
    severity: str  # error: physically or structurally wrong; info: context, not a defect
    message: str  # shown to the user


CHECKS = {
    "missing_value": Check("error", "Zorunlu alan boş."),
    "unreadable_number": Check("error", "Sayı beklenen alanda sayı olmayan bir değer var."),
    "not_positive": Check("error", "Pozitif olması gereken değer sıfır veya negatif."),
    "negative_element": Check("error", "Kimyasal bileşim negatif olamaz."),
    "yield_not_below_tensile": Check("error", "Akma, Çekme değerinden küçük olmalı."),
    "duplicate_stock_id": Check("info", "Aynı stok numarası birden fazla kayıtta var."),
    "repeat_inputs": Check("info", "Aynı girdilere sahip başka kayıt var, tekrar test olabilir."),
    "zero_element": Check("info", "Element sıfır: yok mu, ölçülmedi mi belirsiz."),
}


def quality_flags(dataset: Dataset, contract: DataContract) -> pd.DataFrame:
    """Return one line per finding with columns row_id, code, column and severity."""
    frame, found = dataset.frame, []

    def add(code: str, column: str, mask: pd.Series) -> None:
        found.extend((row, code, column) for row in frame.index[mask.to_numpy(dtype=bool)])

    for name in contract.names("id", "group", "numeric", "categorical", "target"):
        add("missing_value", name, frame[name].isna() & ~dataset.unreadable[name])
        add("unreadable_number", name, dataset.unreadable[name])
    for name in MUST_BE_POSITIVE:
        add("not_positive", name, frame[name] <= 0)
    for name in ELEMENTS:
        if name not in MUST_BE_POSITIVE:
            add("negative_element", name, frame[name] < 0)
            add("zero_element", name, frame[name] == 0)
    add("yield_not_below_tensile", "ys", frame["ys"] >= frame["uts"])
    add(
        "duplicate_stock_id",
        "stock_id",
        frame["stock_id"].notna() & frame["stock_id"].duplicated(keep=False),
    )
    add("repeat_inputs", "", identical_input_ids(frame, contract).duplicated(keep=False))

    flags = pd.DataFrame(found, columns=["row_id", "code", "column"])
    flags["severity"] = flags["code"].map(lambda code: CHECKS[code].severity)
    return flags
