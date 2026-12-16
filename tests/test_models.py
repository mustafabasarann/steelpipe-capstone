import numpy as np
import pandas as pd
import pytest
from conftest import graded_records

from steelpipe.features.build import FeatureSpec, build_features, carbon_equivalent
from steelpipe.models.registry import AVERAGE, MODELS, make_model

SPEC = FeatureSpec()


def test_carbon_equivalent_formulas():
    row = pd.DataFrame([dict(c=0.1, mn=0.6, si=0.3, cr=0.05, mo=0.03, v=0.02, ni=0.1, cu=0.05)])
    assert carbon_equivalent(row, "iiw").item() == pytest.approx(0.1 + 0.1 + 0.02 + 0.01)
    assert carbon_equivalent(row, "company").item() == pytest.approx(0.1 + 0.15 + 0.02 + 0.01)


@pytest.mark.parametrize("kind", ["none", "iiw", "company"])
@pytest.mark.parametrize("use_grade", [True, False])
def test_features_never_contain_identifiers_or_targets(
    make_dataset, contract, records, kind, use_grade
):
    spec = FeatureSpec(carbon_equivalent=kind, use_grade=use_grade)
    columns = set(build_features(make_dataset(records).frame, spec).columns)
    expected = set(contract.inputs) | ({"ceq"} if kind != "none" else set())
    assert columns == expected - (set() if use_grade else {"grade"})


@pytest.mark.parametrize("name", MODELS)
def test_models_handle_blanks_and_unseen_categories(make_dataset, records, name):
    frame = make_dataset(records).frame
    model = make_model(name, SPEC, seed=0)
    model.fit(build_features(frame, SPEC), frame["uts"])
    records[0].update(grade="NEW", furnace=None, si=None)
    prediction = model.predict(build_features(make_dataset(records).frame, SPEC))
    assert prediction.shape == (40,)
    assert np.isfinite(prediction).all()


def test_average_is_the_mean_of_ridge_and_xgboost(make_dataset):
    frame = make_dataset(graded_records()).frame
    features = build_features(frame, SPEC)
    found = {
        name: make_model(name, SPEC, seed=3).fit(features, frame["ys"]).predict(features)
        for name in ("ridge", "xgboost", AVERAGE)
    }
    np.testing.assert_allclose(found[AVERAGE], (found["ridge"] + found["xgboost"]) / 2)
    with pytest.raises(ValueError, match="no settings"):
        make_model(AVERAGE, SPEC, 0, {"alpha": 1.0})


def test_grade_mean_uses_grade_and_falls_back_to_overall_mean():
    X = pd.DataFrame({"grade": ["A", "A", "B"]})
    model = make_model("grade_mean", SPEC, seed=0).fit(X, pd.Series([1.0, 3.0, 8.0]))
    assert model.predict(pd.DataFrame({"grade": ["A", "B", "Z"]})).tolist() == [2.0, 8.0, 4.0]


def test_unknown_model_and_grade_mean_without_grade_are_rejected():
    with pytest.raises(ValueError, match="unknown model"):
        make_model("magic", SPEC, seed=0)
    with pytest.raises(ValueError, match="needs the grade"):
        make_model("grade_mean", FeatureSpec(use_grade=False), seed=0)
