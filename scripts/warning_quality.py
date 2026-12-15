"""Experiment 0008: false alarms, detection of corrupted records, and errors behind warnings."""

from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pydantic import BaseModel

from steelpipe.anomaly.reference import CHECKS, ReferenceProfile
from steelpipe.data.contract import load_contract
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import (
    GRADE_MIN_RECORDS,
    TARGETS,
    load_predictions,
    prediction_matrix,
    record_run,
)
from steelpipe.evaluation.splits import iter_splits, load_manifest
from steelpipe.evaluation.tuning import SELECTED

KG_PER_MM2 = 9.80665


class WarningQuality(BaseModel):
    name: str = "0008-warning-quality-b"
    purpose: str = "False alarms and detection of corrupted records with the revised rules"
    nested: str = "0005-nested-tuning"


def corruptions(test: pd.DataFrame, main_grades: list[str], rng) -> dict[str, pd.DataFrame]:
    other = [rng.choice([g for g in main_grades if g != grade]) for grade in test["grade"]]
    return {
        "kg/mm2 strength": test.assign(uts=test["uts"] / KG_PER_MM2, ys=test["ys"] / KG_PER_MM2),
        "swapped strength": test.assign(uts=test["ys"], ys=test["uts"]),
        "carbon x10": test.assign(c=test["c"] * 10),
        "temperature -100": test.assign(furnace_temp=test["furnace_temp"] - 100),
        "wrong grade": test.assign(grade=other),
    }


def warned(profile: ReferenceProfile, frame: pd.DataFrame) -> tuple[np.ndarray, Counter]:
    """Records with at least one warning, or with yield not below tensile (a quality error)."""
    findings = [f for f in profile.check(frame) if CHECKS[f.code].severity == "warning"]
    found = frame.index.astype(str).isin({f.row_id for f in findings})
    if "uts" in frame:
        found |= (frame["ys"] >= frame["uts"]).to_numpy()
    return found, Counter(code for _, code in {(f.row_id, f.code) for f in findings})


def _split(split, frame, groups, main_grades):
    profile = ReferenceProfile().fit(frame.iloc[split.train], groups.iloc[split.train])
    test = frame.iloc[split.test]
    rng = np.random.default_rng(100 * split.repeat + split.fold)
    clean, codes = warned(profile, test)
    inputs_only, _ = warned(profile, test.drop(columns=["uts", "ys"]))
    found = {
        name: warned(profile, changed)[0]
        for name, changed in corruptions(test, main_grades, rng).items()
    }
    return split, clean, inputs_only, found, codes


def main() -> None:
    contract, config = load_contract(), WarningQuality()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    manifest = load_manifest(groups, dataset.sha256)
    counts = frame["grade"].value_counts()
    main_grades = [str(g) for g in counts.index[counts >= GRADE_MIN_RECORDS]]
    is_main = frame["grade"].isin(main_grades).to_numpy()
    nested = load_predictions(config.nested, dataset.sha256)

    def work():
        parts = Parallel(n_jobs=6)(
            delayed(_split)(split, frame, groups, main_grades)
            for split in iter_splits(manifest, "grouped")
        )
        shape = (len(manifest["grouped"]), len(frame))
        clean, inputs_only = np.zeros(shape, bool), np.zeros(shape, bool)
        detected = {name: np.zeros(shape, bool) for name in parts[0][3]}
        codes = Counter()
        for split, flags, input_flags, found, seen in parts:
            clean[split.repeat, split.test] = flags
            inputs_only[split.repeat, split.test] = input_flags
            codes += seen
            for name, values in found.items():
                detected[name][split.repeat, split.test] = values
        errors = {}
        for target in TARGETS:
            error = np.abs(prediction_matrix(nested, target, SELECTED) - frame[target].to_numpy())
            errors[target] = {
                "mae_with_warning": float(error[inputs_only].mean()),
                "mae_without_warning": float(error[~inputs_only].mean()),
                "main_grades_with": float(error[inputs_only & is_main].mean()),
                "main_grades_without": float(error[~inputs_only & is_main].mean()),
            }
        return pd.DataFrame(), {
            "clean_records_warned": {
                "all": float(clean.mean()),
                "main_grades": float(clean[:, is_main].mean()),
                "other_grades": float(clean[:, ~is_main].mean()),
                "inputs_only": float(inputs_only.mean()),
            },
            "share_by_code": {k: v / clean.size for k, v in codes.most_common()},
            "detected": {
                name: {
                    "main_grades": float(flags[:, is_main].mean()),
                    "other_grades": float(flags[:, ~is_main].mean()),
                }
                for name, flags in detected.items()
            },
            "model_error": errors,
        }

    record = record_run(config, dataset, work)
    keys = ("clean_records_warned", "share_by_code", "detected", "model_error")
    print(json.dumps({key: record[key] for key in keys}, indent=1))


if __name__ == "__main__":
    main()
