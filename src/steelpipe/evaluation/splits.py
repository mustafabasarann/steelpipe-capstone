"""Fixed splits of the evaluation protocol (docs/decisions/0001-grouped-evaluation.md).

Memberships are stored in `configs/splits_v1.json`, so a library update cannot silently
change which records a model is tested on.
"""

from __future__ import annotations

import json
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, train_test_split

from steelpipe.data.contract import PROJECT_ROOT, DataError

SPLITS_PATH = PROJECT_ROOT / "configs" / "splits_v1.json"
# Freezes the protocol: any change to the stored file is rejected on load.
SPLITS_SHA256 = "5f67694b879c87036574d87629d89e04326e72b0d8c03af621efc3e6ae09d306"
FOLDS = 5
REPEATS = 10
RANDOM_SEEDS = 100
RANDOM_TEST_SIZE = 0.2


@dataclass(frozen=True)
class Split:
    """Row positions of one train/test division."""

    scheme: str
    repeat: int
    fold: int
    train: np.ndarray
    test: np.ndarray


def grouped_folds(groups: pd.Series, grades: pd.Series, folds: int, seed: int) -> np.ndarray:
    """Assign whole groups to folds while keeping the grade mix of the folds similar."""
    if groups.nunique() < folds:
        raise DataError(f"{folds} folds need at least {folds} groups, found {groups.nunique()}")
    splitter = StratifiedGroupKFold(folds, shuffle=True, random_state=seed)
    fold_of_record = np.empty(len(groups), dtype=int)
    with warnings.catch_warnings():
        # Rare grades cannot be present in every fold; that is expected and reported.
        warnings.filterwarnings("ignore", message="The least populated class")
        for fold, (_, test) in enumerate(splitter.split(groups, grades, groups)):
            fold_of_record[test] = fold
    return fold_of_record


def random_test_mask(count: int, seed: int) -> np.ndarray:
    """Test membership of the historical 80/20 experiment for one seed."""
    test = train_test_split(np.arange(count), test_size=RANDOM_TEST_SIZE, random_state=seed)[1]
    mask = np.zeros(count, dtype=int)
    mask[test] = 1
    return mask


def build_manifest(groups: pd.Series, grades: pd.Series, data_sha256: str) -> dict:
    """Describe every protocol split; character i of a string belongs to record i."""

    def encode(values: np.ndarray) -> str:
        return "".join(map(str, values))

    return {
        "data_sha256": data_sha256,
        "records": len(groups),
        "groups": int(groups.nunique()),
        "groups_sha256": _digest(groups),
        "grouped": [encode(grouped_folds(groups, grades, FOLDS, seed)) for seed in range(REPEATS)],
        "random": [encode(random_test_mask(len(groups), seed)) for seed in range(RANDOM_SEEDS)],
    }


def _digest(groups: pd.Series) -> str:
    return sha256("\n".join(f"{row} {group}" for row, group in groups.items()).encode()).hexdigest()


def write_manifest(manifest: dict, path: Path = SPLITS_PATH) -> None:
    """Write once. An existing protocol is never replaced."""
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(manifest, file, indent=1)
        file.write("\n")


def load_manifest(
    groups: pd.Series,
    data_sha256: str,
    path: Path = SPLITS_PATH,
    pinned: str | None = SPLITS_SHA256,
) -> dict:
    """Load the frozen splits and prove that they fit this data and respect its groups."""
    content = path.read_bytes()
    if pinned is not None and sha256(content).hexdigest() != pinned:
        raise DataError("the stored splits differ from the frozen protocol")
    manifest = json.loads(content)
    expected = (data_sha256, len(groups), _digest(groups))
    if (manifest["data_sha256"], manifest["records"], manifest["groups_sha256"]) != expected:
        raise DataError("the stored splits belong to different data or groups")
    if (len(manifest["grouped"]), len(manifest["random"])) != (REPEATS, RANDOM_SEEDS):
        raise DataError("the stored splits are incomplete")
    for scheme, allowed in (("grouped", set(map(str, range(FOLDS)))), ("random", {"0", "1"})):
        for membership in manifest[scheme]:
            if len(membership) != len(groups) or set(membership) != allowed:
                raise DataError(f"a stored {scheme} split is malformed")
    for membership in manifest["grouped"]:
        folds = pd.Series(list(membership), index=groups.index)
        if folds.groupby(groups).nunique().max() != 1:
            raise DataError("a stored split divides a group")
    return manifest


def iter_splits(manifest: dict, scheme: str) -> Iterator[Split]:
    """Yield splits of 'grouped' (repeats x folds) or 'random' (one per seed)."""
    if scheme not in ("grouped", "random"):
        raise ValueError(f"unknown split scheme: {scheme}")
    tests = range(FOLDS) if scheme == "grouped" else (1,)
    for repeat, membership in enumerate(manifest[scheme]):
        codes = np.array(list(membership), dtype=int)
        for code in tests:
            fold = code if scheme == "grouped" else 0
            yield Split(
                scheme, repeat, fold, np.flatnonzero(codes != code), np.flatnonzero(codes == code)
            )
