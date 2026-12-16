import numpy as np
import pandas as pd
import pytest
from conftest import graded_records

from steelpipe.data.contract import DataError
from steelpipe.data.groups import group_ids
from steelpipe.evaluation.sensitivity import chronological_split, rolling_splits
from steelpipe.explain.shap_report import contributions, importance_row
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models.intervals import conformal_quantile, error_margins, measured_coverage
from steelpipe.models.registry import make_model


def test_conformal_quantile_uses_the_finite_sample_rank():
    assert conformal_quantile(np.arange(1, 10)) == 9  # rank ceil(10 * 0.9) = 9
    assert conformal_quantile(np.arange(1, 100)) == 90
    assert conformal_quantile(np.array([5.0])) == 5.0


def test_coverage_is_close_to_nominal_and_uses_only_other_folds():
    rng = np.random.default_rng(0)
    grades = pd.Series(["A"] * 400 + ["B"] * 400 + ["C"] * 40)
    scale = np.repeat([5.0, 30.0, 60.0], [400, 400, 40])
    errors = np.abs(rng.normal(0, scale, (10, 840)))
    folds = np.stack([rng.integers(0, 5, 840) for _ in range(10)])
    result = measured_coverage(errors, folds, grades)
    assert result["A"]["coverage"] == pytest.approx(0.9, abs=0.02)
    assert result["B"]["coverage"] == pytest.approx(0.9, abs=0.02)
    assert result["rare"]["records"] == 40
    assert result["B"]["mean_margin"] > 4 * result["A"]["mean_margin"]
    margins = error_margins(errors, grades)
    assert set(margins["by_grade"]) == {"A", "B"}
    assert margins["rare"] > margins["by_grade"]["B"]
    # One fold with huge errors is not covered: its own errors must not set its margin.
    folds[:] = np.repeat(np.arange(5), 168)
    errors[:, folds[0] == 0] = 1e6
    held_out = measured_coverage(errors, folds, pd.Series(["A"] * 840))
    assert held_out["overall"]["coverage"] < 0.85


@pytest.mark.parametrize(
    "name", ["grade_mean", "ridge", "random_forest", "lightgbm", "xgboost", "mlp"]
)
def test_contributions_add_up_to_the_prediction(make_dataset, name):
    frame = make_dataset(graded_records()).frame.assign(c=0.15, si=0.02)  # only the grade varies
    spec = FeatureSpec()
    features = build_features(frame, spec)
    model = make_model(name, spec, seed=0).fit(features, frame["uts"])
    asked = features.iloc[::20]
    table, base = contributions(model, features, asked)
    assert list(table.columns) == list(features.columns)
    np.testing.assert_allclose(base + table.sum(axis=1), model.predict(asked), atol=0.05)
    importance = importance_row(table, asked).set_index("input")["mean_abs_mpa"]
    assert importance.idxmax() == "grade"  # strength depends on the grade in this data
    assert importance["furnace_speed"] == pytest.approx(0, abs=1e-6)  # constant input


def test_direction_is_the_sign_of_the_relation():
    inputs = pd.DataFrame({"c": [0.1, 0.2, 0.3], "furnace_speed": [20.0, 40.0, 60.0]})
    table = pd.DataFrame({"c": [-5.0, 0.0, 5.0], "furnace_speed": [3.0, 0.0, -3.0]})
    direction = importance_row(table, inputs).set_index("input")["direction"]
    assert direction["c"] > 0 > direction["furnace_speed"]


def test_chronological_split_keeps_the_newest_orders_and_removes_relatives(
    make_dataset, contract, records
):
    for number, record in enumerate(records):
        order = number // 4
        record["order_id"] = f"{2020 + order // 5}" + f"-{100 + order % 5}"
    for name in contract.inputs:  # an old record repeats the inputs of the newest order
        records[0][name] = records[39][name]
    frame = make_dataset(records).frame
    train, test = chronological_split(frame, group_ids(frame, contract))
    assert test.tolist() == list(range(32, 40))
    assert train.tolist() == list(range(4, 32))
    frame.loc[frame.index[0], "order_id"] = "unknown"
    with pytest.raises(DataError, match="year-serial"):
        chronological_split(frame, group_ids(frame, contract))


def test_rolling_splits_only_learn_from_older_unrelated_orders(make_dataset, contract, records):
    for number, record in enumerate(records):
        record["order_id"] = f"{2020 + number // 20}-{100 + number // 2 % 10}"
    for name in contract.inputs:  # the oldest record repeats the inputs of the newest order
        records[0][name] = records[39][name]
    frame = make_dataset(records).frame
    groups = group_ids(frame, contract)
    splits = rolling_splits(frame, groups, blocks=3, test_share=0.6)
    assert [test.tolist() for _, test in splits] == [
        list(range(16, 24)), list(range(24, 32)), list(range(32, 40)),
    ]  # fmt: skip
    for train, test in splits:
        assert train.max() < test.min()
        assert set(groups.iloc[train]).isdisjoint(groups.iloc[test])
    assert 0 in splits[0][0]
    assert 0 not in splits[2][0]
