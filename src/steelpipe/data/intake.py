"""Read an unknown table, recognise its columns and compare it with the company records.

Everything here is computed. A language model may only propose a field for a column that the
rules did not recognise (see narrative/column_mapper.py), and a person confirms every match.
"""

from __future__ import annotations

import csv
import dataclasses
import re
import unicodedata
from dataclasses import dataclass
from io import BytesIO, StringIO
from pathlib import PurePath
from zipfile import BadZipFile

import numpy as np
import pandas as pd
from openpyxl.utils.exceptions import InvalidFileException
from sklearn.neighbors import NearestNeighbors

from steelpipe.data.contract import DataError
from steelpipe.data.groups import ELEMENTS
from steelpipe.features.build import CATEGORICAL, NUMERIC

TARGETS = ("uts", "ys")
PROCESS = ("deformation", "furnace_temp", "furnace_speed")
HEADER_SEARCH_ROWS = 15
MAX_ROWS = 200_000

# Complete, normalised headers. Short symbols are only safe as whole headers, never as parts.
ALIASES = {
    "c": ("c", "carbon", "karbon"),
    "mn": ("mn", "manganese", "mangan"),
    "si": ("si", "silicon", "silisyum"),
    "cr": ("cr", "chromium", "krom"),
    "mo": ("mo", "molybdenum", "molibden"),
    "v": ("v", "vanadium", "vanadyum"),
    "ni": ("ni", "nickel", "nikel"),
    "cu": ("cu", "copper", "bakir"),
    "grade": ("grade", "steel grade", "sac kalite", "celik kalitesi", "kalite", "grade id"),
    "furnace": ("furnace", "tav firini"),
    "draw_machine": ("draw machine", "soguk cek mak", "soguk cekme makinesi"),
    "deformation": ("sc def", "deformation", "reduction of area in drawing", "cold reduction"),
    "furnace_temp": (
        "firin sic", "firin sicakligi", "annealing temperature", "normalizing temperature",
        "furnace temperature", "tav sicakligi",
    ),
    "furnace_speed": ("firin hiz", "firin hizi", "furnace speed", "line speed"),
    "uts": (
        "uts", "rm", "ts", "su", "tensile strength", "ultimate tensile strength", "cekme",
        "cekme dayanimi", "cekme mukavemeti", "tensile",
    ),
    "ys": (
        "ys", "re", "reh", "rel", "rp0 2", "rp02", "sy", "yield strength", "akma",
        "akma dayanimi", "akma mukavemeti", "yield", "0 2 proof stress", "proof stress",
        "yield stress",
    ),
}  # fmt: skip
# Other properties that a table often holds. They are never matched and never sent to the model.
OTHER = re.compile(
    r"elong|uzama|dehnung|allongement|hard|sertlik|harte|durete|\bh(v|b|rb|rc|bw)\d*\b|impact|charpy|"
    r"darbe|fatigue|yorulma|diameter|\bcap\b|thickness|kalinlig|wandstarke|\bod\b|\bwt mm\b|"
    r"sulph|sulf|kukurt|schwefel|phosph|fosfor|temper(ed|ing)?\b|meneviş|menevis|quench|"
    r"^(s|p|n|al|ti|nb|b|w|co|sn|as|pb|fe|el|a5|a50|rp1 0|id|no)$"
)
# Words that only name a unit or a statistic; "wt_C" and "UTS avg" mean C and UTS.
FILLER = {"wt", "pct", "percent", "mass", "mpa", "ksi", "psi", "ppm", "avg", "mean", "value"}
UNITS = {
    "strength": {"MPa": 1.0, "N/mm²": 1.0, "GPa": 1000.0, "ksi": 6.894757, "psi": 0.006894757,
                 "kgf/mm²": 9.80665},
    "temperature": {"°C": (1.0, 0.0), "K": (1.0, -273.15), "°F": (5 / 9, -32 * 5 / 9)},
    "composition": {"%": 1.0, "ppm": 1e-4, "oran (0–1)": 100.0},
    # The company records the area before drawing divided by the area after it.
    "drawing": {"alan oranı (önce/sonra)": "ratio", "% alan küçülmesi": "reduction",
                "ln gerinim": "strain"},
}  # fmt: skip
RATIO, REDUCTION = "alan oranı (önce/sonra)", "% alan küçülmesi"
UNIT_TEXT = {
    "mpa": "MPa", "n/mm2": "N/mm²", "n/mm²": "N/mm²", "gpa": "GPa", "ksi": "ksi", "psi": "psi",
    "kg/mm2": "kgf/mm²", "kgf/mm2": "kgf/mm²", "kgf/mm²": "kgf/mm²", "kg/mm²": "kgf/mm²",
    "°c": "°C", "c": "°C", "degc": "°C", "℃": "°C", "k": "K", "°f": "°F", "f": "°F",
    "%": "%", "wt%": "%", "wt.%": "%", "mass%": "%", "wt": "%", "ppm": "ppm",
}  # fmt: skip
BRACKET = re.compile(r"[(\[]([^)\]]*)[)\]]")


@dataclass(frozen=True)
class RawTable:
    frame: pd.DataFrame  # cells as read; column names are the original headers
    header_row: int
    notes: tuple[str, ...]


@dataclass(frozen=True)
class Match:
    field: str
    unit: str | None  # None: no unit needed, "" : unknown, the user must choose
    source: str  # "rule", "model" or "user"
    note: str = ""


def quantity(field: str) -> str | None:
    """Which kind of unit a field needs."""
    if field in TARGETS:
        return "strength"
    if field == "furnace_temp":
        return "temperature"
    if field == "deformation":
        return "drawing"
    return "composition" if field in ELEMENTS else None


def normalise(header: object) -> str:
    """Lower case, Turkish and accented letters folded, units and punctuation removed."""
    text = BRACKET.sub(" ", str(header)).replace("ı", "i").replace("İ", "i").casefold()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(letter for letter in text if not unicodedata.combining(letter))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def read_table(content: bytes, name: str) -> RawTable:
    """Read CSV or XLSX and find the header row. No value is changed."""
    notes = []
    if PurePath(name).suffix.lower() in {".csv", ".txt", ".tsv"}:
        raw = _read_text(content)
    else:
        try:
            sheets = pd.read_excel(BytesIO(content), sheet_name=None, header=None, dtype=object)
        except (BadZipFile, InvalidFileException, KeyError, ValueError) as error:
            raise DataError("the file is not a readable CSV or XLSX table") from error
        title, raw = max(sheets.items(), key=lambda item: item[1].notna().to_numpy().sum())
        if len(sheets) > 1:
            notes.append(f"{len(sheets)} sayfadan en dolu olan okundu: {title}.")
    raw = raw.replace(r"^\s*$", np.nan, regex=True).dropna(how="all").dropna(axis=1, how="all")
    if raw.empty or len(raw) < 2:
        raise DataError("the file contains no table")
    if len(raw) > MAX_ROWS:
        raise DataError(f"the file has more than {MAX_ROWS} rows")
    filled = raw.head(HEADER_SEARCH_ROWS).notna().sum(axis=1)
    header = int(np.flatnonzero(filled.to_numpy() >= 0.6 * filled.max())[0])
    names = [f"Sütun {i + 1}" if pd.isna(v) else str(v).strip()
             for i, v in enumerate(raw.iloc[header])]  # fmt: skip
    counted: dict[str, int] = {}
    unique = []
    for label in names:
        counted[label] = counted.get(label, 0) + 1
        unique.append(label if counted[label] == 1 else f"{label} ({counted[label]})")
    frame = raw.iloc[header + 1 :].copy()
    frame.columns = unique
    frame = frame.dropna(axis=1, how="all").reset_index(drop=True)
    if header:
        notes.append(f"Başlık {header + 1}. dolu satırda bulundu.")
    return RawTable(frame, header + 1, tuple(notes))


def _read_text(content: bytes) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise DataError("the text encoding of the file is not supported")
    lines = text.splitlines()[:50]
    counts = {mark: [line.count(mark) for line in lines if line.strip()] for mark in ";\t|,"}
    # The separator that appears equally often in most lines; a decimal comma does not.
    separator = max(
        counts, key=lambda m: (np.median(counts[m] or [0]) > 0) * _steadiness(counts[m])
    )
    try:
        rows = list(csv.reader(StringIO(text), delimiter=separator))
    except csv.Error as error:
        raise DataError("the file is not a readable CSV table") from error
    return pd.DataFrame(rows, dtype=object)


def _steadiness(counts: list[int]) -> float:
    values = np.array(counts or [0])
    return float((values == np.median(values)).mean())


def to_numbers(column: pd.Series) -> pd.Series:
    """Numbers as they are; text with a decimal comma only if no cell uses a decimal point."""
    if pd.api.types.is_numeric_dtype(column):
        return column.astype(float)
    text = column.map(lambda v: v.strip() if isinstance(v, str) else v)
    written = text[text.map(lambda v: isinstance(v, str))].astype(str)
    if (
        written.str.fullmatch(r"-?\d+,\d+").any()
        and not written.str.contains(".", regex=False).any()
    ):
        text = text.map(lambda v: v.replace(",", ".") if isinstance(v, str) else v)
    return pd.to_numeric(text, errors="coerce").astype(float).replace([np.inf, -np.inf], np.nan)


def profile(frame: pd.DataFrame) -> pd.DataFrame:
    """One line per column: how full, how numeric, and its range."""
    rows = []
    for name in frame:
        values, present = to_numbers(frame[name]), frame[name].notna()
        numbers = values.dropna()
        rows.append(
            {
                "column": name,
                "missing": float(1 - present.mean()),
                "numeric": float(numbers.size / max(present.sum(), 1)),
                "unique": int(frame[name].nunique()),
                "zeros": float((numbers == 0).mean()) if numbers.size else 0.0,
                "min": numbers.min() if numbers.size else np.nan,
                "median": numbers.median() if numbers.size else np.nan,
                "max": numbers.max() if numbers.size else np.nan,
            }
        )
    return pd.DataFrame(rows).set_index("column")


def recognise(columns: pd.DataFrame) -> dict[str, Match]:
    """Match columns to fields by their header. `columns` is the result of `profile`.

    A field claimed by two columns is left open: choosing one would be a guess.
    """
    claims: dict[str, list[str]] = {}
    for name, facts in columns.iterrows():
        for field, aliases in ALIASES.items():
            if _core(name) in aliases and plausible(field, facts):
                claims.setdefault(field, []).append(str(name))
    return {
        names[0]: Match(field, *unit_of(field, names[0], columns.loc[names[0]]))
        for field, names in claims.items()
        if len(names) == 1
    }


def is_other(header: object) -> bool:
    """True for a property that is known not to be one of the fields."""
    return bool(OTHER.search(_core(header)))


def _core(header: object) -> str:
    words = normalise(header).split()
    return " ".join([word for word in words if word not in FILLER] or words)


def plausible(field: str, facts: pd.Series) -> bool:
    """Numeric fields need numeric, non-negative columns; strengths are never near zero."""
    if field in CATEGORICAL:  # a grade can be a number such as 1010, a machine name cannot
        return field == "grade" or facts["numeric"] < 0.5
    if facts["numeric"] < 0.5 or facts["min"] < 0:
        return False
    if field in ELEMENTS:
        stated = "ppm" in str(facts.name).casefold()  # otherwise such numbers are strengths
        return facts["max"] <= 1e6 and (
            stated or not (facts["median"] > 100 and facts["max"] < 2000)
        )
    return not (field in TARGETS and facts["median"] < 0.1)


def unit_of(field: str, header: str, facts: pd.Series) -> tuple[str | None, str, str]:
    """Unit, source and note. A unit is taken from the header, or assumed and said so."""
    kind = quantity(field)
    if kind is None:
        unknown = "Firmadaki birimi de belirsiz; yalnız kabaca karşılaştırın."
        return None, "rule", unknown if field == "furnace_speed" else ""
    written = []
    for text in [*BRACKET.findall(str(header)), *re.split(r"[\s_,()\[\]]+", str(header))]:
        unit = UNIT_TEXT.get(text.strip().replace(" ", "").casefold())
        if kind == "drawing" and unit == "%":
            unit = REDUCTION
        if unit in UNITS[kind] and normalise(text) != normalise(header):
            written.append(unit)
    if written:  # "wt_ppm" is ppm: wt only says that it is by weight
        return "ppm" if "ppm" in written else written[0], "rule", "Birim başlıkta yazılı."
    assumed = suggest_unit(kind, facts["median"], facts["max"], facts["min"])
    if assumed:
        return assumed, "rule", f"Birim yazılmamış; değerlere göre {assumed} varsayıldı."
    return "", "rule", "Birim yazılmamış ve değerlerden anlaşılmıyor."


def suggest_unit(kind: str, median: float, largest: float, smallest: float) -> str:
    """A unit only where the size of the values leaves one reasonable choice, otherwise ''."""
    if kind == "strength":
        # 15-150 could be ksi or kgf/mm², so it stays open.
        return "MPa" if 150 < median < 3000 else "GPa" if largest < 5 else ""
    if kind == "temperature":
        return ""  # 900 can be °C, K or °F
    if kind == "drawing":  # 0.3 can be a strain or a reduction written as a fraction
        if smallest >= 1 and largest <= 4:
            return RATIO
        return REDUCTION if median >= 5 and largest < 100 else ""
    return "%" if largest <= 100 and median < 30 else ""


def convert(frame: pd.DataFrame, matches: dict[str, Match]) -> pd.DataFrame:
    """Canonical columns in company units. Fields without a match or unit stay empty."""
    fields = [match.field for match in matches.values()]
    if len(set(fields)) != len(fields):
        raise DataError("two columns are matched to the same field")
    result = pd.DataFrame(index=frame.index, columns=[*NUMERIC, *CATEGORICAL, *TARGETS])
    result = result.astype({name: float for name in (*NUMERIC, *TARGETS)})
    for column, match in matches.items():
        if match.field in CATEGORICAL:
            result[match.field] = frame[column].map(lambda v: v if pd.isna(v) else str(v).strip())
            continue
        values, kind = to_numbers(frame[column]), quantity(match.field)
        if kind is None:
            result[match.field] = values
        elif match.unit:
            result[match.field] = _to_company(values, UNITS[kind][match.unit])
    return result


def _to_company(values: pd.Series, rule: float | tuple | str) -> pd.Series:
    if rule == "reduction":  # 100% or more leaves no tube
        return 1 / (1 - values.where(values < 100) / 100)
    if rule == "strain":
        return np.exp(values.where(values < 5))
    if rule == "ratio":
        return values
    scale, shift = rule if isinstance(rule, tuple) else (rule, 0.0)
    return values * scale + shift


def unreadable(frame: pd.DataFrame, matches: dict[str, Match]) -> dict[str, int]:
    """Filled cells that gave no number, such as "<0.01" or "610 MPa", per matched column."""
    result = convert(frame, matches)
    lost = {
        column: int((frame[column].notna() & result[match.field].isna()).sum())
        for column, match in matches.items()
        if match.field not in CATEGORICAL and match.unit != ""
    }
    return {column: count for column, count in lost.items() if count}


LEVELS = {
    "direct": "Doğrudan kullanıma potansiyel olarak uygun",
    "conditional": "Belirli dönüşümler ve doğrulamalar sonrasında kullanılabilir",
    "transfer": "Transfer learning veya ön eğitim için araştırılabilir",
    "reference": "Yalnızca karşılaştırma ve literatür desteği için uygun",
    "unsuitable": "Mevcut projeye uygun değil",
}


@dataclass(frozen=True)
class Compatibility:
    records: int
    usable: int  # records with chemistry and at least one valid strength
    ranges: pd.DataFrame  # per numeric field: both ranges and the share inside
    missing: tuple[str, ...]  # model inputs that the table does not have
    impossible: int  # yield strength not below tensile strength, or not positive
    repeated: int  # records whose chemistry and strengths already occurred
    recipes: int  # different chemistries among the usable records
    shared_chemistries: int  # different chemistries that the company also recorded exactly
    near_share: float  # usable records whose chemistry is as close as company melts are
    level: str
    unreadable: dict[str, int] = dataclasses.field(default_factory=dict)  # see unreadable()


def compare(frame: pd.DataFrame, reference: pd.DataFrame, strength: dict) -> Compatibility:
    """Compare canonical records with the company inputs.

    `strength` holds the lowest and highest company value of both targets. The level is a
    screening result: product form, final heat treatment and test method are not in a table, so
    no level allows common training without further checks.
    """
    targets = frame[list(TARGETS)]
    impossible = (targets <= 0).any(axis=1) | (targets["ys"] >= targets["uts"])
    chemistry = frame[["c", "mn"]].notna().all(axis=1)
    usable = chemistry & targets.notna().any(axis=1) & ~impossible
    part = frame[usable]
    rows = {}
    for name in (*NUMERIC, *TARGETS):
        values = frame[name].dropna()
        if name in TARGETS:
            low, high = strength[name]
        else:
            low, high = float(reference[name].min()), float(reference[name].max())
        rows[name] = {
            "records": int(values.size),
            "filled": values.size / max(len(frame), 1),
            "min": values.min() if values.size else np.nan,
            "median": values.median() if values.size else np.nan,
            "max": values.max() if values.size else np.nan,
            "company_min": low,
            "company_max": high,
            "inside": float(values.between(low, high).mean()) if values.size else np.nan,
        }
    ranges = pd.DataFrame(rows).T
    elements = [name for name in ELEMENTS if frame[name].notna().any()]
    near = _near(part, reference, elements) if len(part) and len(elements) else np.array([])
    columns = [*elements, *TARGETS]
    own = set(map(tuple, reference[elements].round(4).to_numpy())) if elements else set()
    seen = set(map(tuple, part[elements].round(4).to_numpy())) if elements else set()
    missing = tuple(name for name in (*NUMERIC, *CATEGORICAL) if frame[name].isna().all())
    near_share = float(near.mean()) if near.size else 0.0
    return Compatibility(
        records=len(frame),
        usable=int(usable.sum()),
        ranges=ranges,
        missing=missing,
        impossible=int(impossible.sum()),
        repeated=int(part.duplicated(columns).sum()),
        recipes=len(seen),
        shared_chemistries=len(seen & own),
        near_share=near_share,
        level=_level(frame, int(usable.sum()), near_share, ranges),
    )


def _near(part: pd.DataFrame, reference: pd.DataFrame, elements: list[str]) -> np.ndarray:
    """Is the chemistry within the distance that separates neighbouring company chemistries?

    Distances use the company's 5-95% ranges. The limit is the 95% quantile of the distance from
    each company chemistry to the nearest different one. Blank elements are treated as unknown
    and replaced by the company median, which favours the new table.
    """
    melts = reference[elements].drop_duplicates()
    spread = reference[elements].quantile(0.95) - reference[elements].quantile(0.05)
    spread = spread.where(spread > 0, 1.0)
    own = (melts / spread).to_numpy()
    if len(own) < 3:
        return np.zeros(len(part), dtype=bool)
    tree = NearestNeighbors(n_neighbors=2).fit(own)
    limit = np.quantile(tree.kneighbors(own)[0][:, 1], 0.95)
    points = (part[elements].fillna(reference[elements].median()) / spread).to_numpy()
    return tree.kneighbors(points, n_neighbors=1)[0][:, 0] <= limit


def _level(frame: pd.DataFrame, usable: int, near_share: float, ranges: pd.DataFrame) -> str:
    if frame[list(TARGETS)].isna().all(axis=None) or frame[["c", "mn"]].isna().all(axis=None):
        return "unsuitable"
    if near_share * usable < 20:
        return "reference" if usable else "unsuitable"
    inputs = frame[[*NUMERIC, *CATEGORICAL, *TARGETS]].notna().mean()
    process, inside = list(PROCESS), ranges["inside"].astype(float)
    compared = [*process, *TARGETS]
    if near_share >= 0.8 and inputs.min() >= 0.8 and inside[compared].min() >= 0.8:
        return "direct"
    present = [name for name in compared if inputs[name] > 0]
    if near_share >= 0.5 and inputs[process].min() >= 0.5 and inside[present].min() >= 0.5:
        return "conditional"
    return "transfer"
