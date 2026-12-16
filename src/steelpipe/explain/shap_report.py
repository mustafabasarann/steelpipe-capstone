"""SHAP contributions in MPa, summed back to the original inputs."""

from __future__ import annotations

import numpy as np
import pandas as pd
import shap
from sklearn.base import BaseEstimator
from sklearn.ensemble import VotingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline

from steelpipe.data.groups import ELEMENTS
from steelpipe.features.build import CATEGORICAL

BACKGROUND_RECORDS = 100


def _source(column: str, numeric: set[str]) -> str:
    """Original input behind a prepared column; one-hot columns are named '<input>_<value>'."""
    if column in numeric:
        return column
    return next(name for name in CATEGORICAL if column.startswith(f"{name}_"))


def contributions(
    model: BaseEstimator, background: pd.DataFrame, inputs: pd.DataFrame
) -> tuple[pd.DataFrame, np.ndarray]:
    """Contribution of every input to each prediction, and the base value.

    base + sum of contributions equals the prediction. They describe what the model uses; they
    do not show that changing an input changes the pipe.
    """
    if isinstance(model, VotingRegressor):  # an equal average, and contributions are additive
        parts = [contributions(member, background, inputs) for member in model.estimators_]
        tables, bases = zip(*parts, strict=True)
        return sum(tables) / len(tables), float(np.mean(bases))
    if not isinstance(model, Pipeline):  # the grade mean: the grade explains everything
        base = float(np.mean(model.predict(background)))
        table = pd.DataFrame(0.0, index=inputs.index, columns=inputs.columns)
        return table.assign(grade=model.predict(inputs) - base), base
    prepare, fitted = model.named_steps["prepare"], model.named_steps["model"]
    columns = list(prepare.get_feature_names_out())
    known, asked = (np.asarray(prepare.transform(X), dtype=float) for X in (background, inputs))
    if isinstance(fitted, Ridge):
        centre = known.mean(axis=0)
        values = (asked - centre) * np.ravel(fitted.coef_)
        base = float(fitted.predict(centre[None, :])[0])
    elif hasattr(fitted, "estimators_") or type(fitted).__name__ in (
        "LGBMRegressor",
        "XGBRegressor",
    ):
        explained = shap.TreeExplainer(fitted)(pd.DataFrame(asked, columns=columns))
        values = explained.values  # noqa: PD011 - a SHAP object, not a data frame
        base = float(np.ravel(explained.base_values)[0])
    else:
        rows = np.random.default_rng(0).choice(
            len(known), min(BACKGROUND_RECORDS, len(known)), replace=False
        )
        explainer = shap.PermutationExplainer(fitted.predict, known[rows], seed=0)
        explained = explainer(asked, max_evals=4 * len(columns) + 2, silent=True)
        values = explained.values  # noqa: PD011 - a SHAP object, not a data frame
        base = float(np.ravel(explained.base_values)[0])
    numeric = set(inputs.select_dtypes("number").columns)
    sources = [_source(column, numeric) for column in columns]
    table = pd.DataFrame(values, columns=columns, index=inputs.index).T.groupby(sources).sum().T
    return table[[name for name in inputs.columns if name in table]], base


def join_chemistry(table: pd.DataFrame) -> pd.DataFrame:
    """Sum the elements and the carbon equivalent: they change together in the records."""
    chemical = [name for name in table if name in (*ELEMENTS, "ceq")]
    rest = table.drop(columns=chemical)
    rest.insert(0, "chemistry", table[chemical].sum(axis=1))
    return rest


def importance_row(table: pd.DataFrame, inputs: pd.DataFrame) -> pd.DataFrame:
    """Mean absolute contribution per input, and whether larger values push the estimate up."""
    rows = []
    for name in table:
        direction = np.nan
        if pd.api.types.is_numeric_dtype(inputs[name]) and table[name].std() > 0:
            direction = float(inputs[name].corr(table[name], method="spearman"))
        rows.append(
            {
                "input": name,
                "mean_abs_mpa": float(table[name].abs().mean()),
                "direction": direction,
            }
        )
    return pd.DataFrame(rows)
