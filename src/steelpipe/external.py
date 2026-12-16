"""Knowledge from published data, without any company record.

Tensile tests of cold-drawn tubes come from papers (configs/external/drawn_tubes.toml). Two open
files (CC BY 4.0) stay outside git: a steel catalogue (Mendeley jmwb9ddd43) and tests of reused
building members (Zenodo 19000367). See docs/knowledge/external_datasets.md.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from steelpipe.data.contract import PROJECT_ROOT, DataError
from steelpipe.data.groups import ELEMENTS
from steelpipe.features.build import carbon_equivalent

TUBES = PROJECT_ROOT / "configs" / "external" / "drawn_tubes.toml"
FILES = PROJECT_ROOT / "data" / "external"  # not in git
CATALOGUE = "mendeley_jmwb9ddd43.xlsx"
MEMBERS = "zenodo_19000367.xlsx"
SHA256 = {
    CATALOGUE: "eaa89971150cff2bd97d8a1fe20b21e908731fcf755b37155608b1200235b484",
    MEMBERS: "542f8c1a95f2c22b504fb440faa91212b4330621b9e00bebcd452d02e1e849b0",
}
# Position of each value in the member file, which has a two-line header.
MEMBER_COLUMNS = {
    13: "ys", 15: "uts", 31: "c", 32: "si", 33: "mn", 37: "cu", 38: "ni", 39: "cr", 40: "mo",
    44: "v",
}  # fmt: skip
START = (250.0, 700.0, 400.0, 0.5)
BOUNDS = ([0.0, 0.0, 0.0, 0.1], [900.0, 3000.0, 2000.0, 1.5])
# Word in the catalogue's process text -> indicator column.
PROCESSES = {
    "cold_drawn": "cold drawn", "cold_rolled": "cold rolled", "hot_rolled": "hot rolled",
    "normalised": "normaliz", "annealed": "anneal", "quenched": "quench", "tempered": "temper",
    "stress_relieved": "stress relie",
}  # fmt: skip


def load_tubes(path: Path = TUBES) -> pd.DataFrame:
    """One line per published test; `deformation` is the ratio of areas before and after."""
    rows = []
    for series in tomllib.loads(path.read_text(encoding="utf-8"))["series"]:
        tests = zip(series["reduction"], series["uts"], series["ys"], strict=True)
        chemistry = series.get("chemistry", dict.fromkeys(ELEMENTS, np.nan))
        rows += [
            {"steel": series["steel"], **chemistry, "deformation": 1 / (1 - cut / 100),
             "uts": float(uts), "ys": float(ys)}
            for cut, uts, ys in tests
        ]  # fmt: skip
    return pd.DataFrame(rows)


@dataclass(frozen=True)
class DrawingLaw:
    """strength = a + b * Ceq + k * strain^n, with strain = ln(deformation) and IIW Ceq."""

    a: float
    b: float
    k: float
    n: float

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        return _law(
            (self.a, self.b, self.k, self.n),
            carbon_equivalent(frame, "iiw").to_numpy(),
            frame["deformation"].to_numpy(),
        )


def _law(values, ceq: np.ndarray, deformation: np.ndarray) -> np.ndarray:
    strain = np.log(np.maximum(deformation, 1 + 1e-9))
    return values[0] + values[1] * ceq + values[2] * strain ** values[3]


def fit_law(frame: pd.DataFrame, target: str, weights: np.ndarray | None = None) -> DrawingLaw:
    ceq = carbon_equivalent(frame, "iiw").to_numpy()
    deformation, strength = frame["deformation"].to_numpy(), frame[target].to_numpy()
    root = np.sqrt(np.ones(len(frame)) if weights is None else weights)
    found = least_squares(
        lambda v: root * (_law(v, ceq, deformation) - strength),
        START, bounds=BOUNDS, x_scale=(100, 100, 100, 0.1),
    )  # fmt: skip
    return DrawingLaw(*map(float, found.x))


def published_law(target: str) -> DrawingLaw:
    """Fitted to the published tubes with a known chemistry; every steel has equal weight."""
    tubes = load_tubes().dropna()
    size = tubes.groupby("steel")["steel"].transform("size").to_numpy()
    return fit_law(tubes, target, 1 / size)


def _audited(name: str) -> Path:
    path = FILES / name
    if not path.exists() or sha256(path.read_bytes()).hexdigest() != SHA256[name]:
        raise DataError(f"{path} is missing or is not the file that was audited")
    return path


def load_catalogue() -> pd.DataFrame:
    """Catalogue rows with a chemistry near low-alloy tube steel, in canonical columns."""
    raw = pd.read_excel(_audited(CATALOGUE))
    names = {element.capitalize(): element for element in ELEMENTS}
    strengths = {"(Ultimate) Tensile strength (MPa)": "uts", "Yield strength (MPa)": "ys"}
    frame = raw.rename(columns=names | strengths)
    text = raw["Processing condition"].str.lower()
    for name, word in PROCESSES.items():
        frame[name] = text.str.contains(word, regex=False).astype(float)
    near = (
        frame["c"].between(0.04, 0.30) & frame["mn"].between(0.3, 1.6)
        & (frame["cr"] <= 0.35) & (frame["ni"] <= 0.35) & (frame["mo"] <= 0.1)
        & (frame["ys"] < frame["uts"])
    )  # fmt: skip
    columns = [*ELEMENTS, *PROCESSES, "uts", "ys"]
    return frame.loc[near, columns].astype(float).reset_index(drop=True)


def load_members() -> pd.DataFrame:
    """Tests of reused structural members with a full chemistry; "<0,01" counts as 0.01."""
    raw = pd.read_excel(_audited(MEMBERS), header=None, dtype=str).iloc[6:]
    frame = raw[list(MEMBER_COLUMNS)].rename(columns=MEMBER_COLUMNS)
    text = frame.apply(lambda column: column.str.replace("<", "").str.replace(",", "."))
    return text.apply(pd.to_numeric, errors="coerce").dropna().reset_index(drop=True)


def chemistry_prior(published: pd.DataFrame, target: str, frame: pd.DataFrame) -> np.ndarray:
    """Strength of each chemistry learnt from published rows alone.

    If the rows tell the process, the estimate is for the cold-drawn state.
    """
    inputs = [*ELEMENTS, *(name for name in PROCESSES if name in published)]
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(published[inputs], published[target])
    state = dict.fromkeys(PROCESSES, 0.0) | {"cold_drawn": 1.0}
    return model.predict(frame[list(ELEMENTS)].assign(**state)[inputs])
