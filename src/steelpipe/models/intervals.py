"""Error margins from grouped out-of-sample predictions, and proof that they hold.

Split conformal idea: the 90% quantile of absolute errors on orders the model never saw.
Main grades get their own margin; all smaller grades share one, because a single overall
margin is too narrow for them (experiment 0002).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from steelpipe.evaluation.experiment import GRADE_MIN_RECORDS

ERROR_LEVEL = 0.9
RARE = "rare"


def conformal_quantile(errors: np.ndarray, level: float = ERROR_LEVEL) -> float:
    """Quantile with the finite-sample correction of split conformal prediction."""
    errors = np.sort(np.ravel(errors))
    rank = int(np.ceil((len(errors) + 1) * level))
    return float(errors[min(rank, len(errors)) - 1])


def margin_classes(grades: pd.Series) -> pd.Series:
    """The grade itself if it has enough records, otherwise the shared rare class."""
    counts = grades.map(grades.value_counts())
    return grades.astype(str).where(counts >= GRADE_MIN_RECORDS, RARE)


def error_margins(errors: np.ndarray, grades: pd.Series) -> dict:
    """Margins from a repeats x records matrix of absolute errors."""
    classes = margin_classes(grades).to_numpy()
    by_class = {name: conformal_quantile(errors[:, classes == name]) for name in pd.unique(classes)}
    overall = conformal_quantile(errors)
    rare = by_class.pop(RARE, overall)
    return {"overall": overall, RARE: rare, "by_grade": by_class}


def measured_coverage(errors: np.ndarray, folds: np.ndarray, grades: pd.Series) -> dict:
    """Share of records inside margins that were computed without the record's own fold.

    Folds never share orders, so this is the coverage to expect for new orders. `errors` and
    `folds` are repeats x records.
    """
    classes = margin_classes(grades).to_numpy()
    inside = np.empty(errors.shape, dtype=bool)
    margins = np.empty(errors.shape)
    for repeat, (error, fold) in enumerate(zip(errors, folds, strict=True)):
        for held_out in np.unique(fold):
            for name in pd.unique(classes):
                member = classes == name
                known = error[member & (fold != held_out)]
                target = member & (fold == held_out)
                if target.any():
                    margin = conformal_quantile(known) if len(known) else np.inf
                    margins[repeat, target] = margin
                    inside[repeat, target] = error[target] <= margin
    result = {
        "overall": {"coverage": float(inside.mean()), "mean_margin": float(margins.mean())},
    }
    for name in pd.unique(classes):
        member = classes == name
        per_repeat = inside[:, member].mean(axis=1)
        result[name] = {
            "records": int(member.sum()),
            "coverage": float(inside[:, member].mean()),
            "lowest_repeat": float(per_repeat.min()),
            "mean_margin": float(margins[:, member].mean()),
        }
    return result
