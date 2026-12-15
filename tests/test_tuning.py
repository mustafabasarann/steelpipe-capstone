import numpy as np
import pandas as pd
import pytest
from conftest import graded_records

from steelpipe.data.contract import PROJECT_ROOT, DataError
from steelpipe.data.groups import group_ids
from steelpipe.evaluation import tuning
from steelpipe.evaluation.splits import build_manifest, iter_splits
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models import bundle as bundles
from steelpipe.models.registry import MODELS, make_model

SPEC = FeatureSpec()


@pytest.fixture
def data(make_dataset, contract):
    dataset = make_dataset(graded_records())
    groups = group_ids(dataset.frame, contract)
    manifest = build_manifest(groups, dataset.frame["grade"], dataset.sha256)
    return dataset, groups, manifest


def nested(families=("grade_mean", "ridge"), trials=3):
    return tuning.NestedConfig(
        name="nested", purpose="test", families=families, trials=trials, inner_folds=3
    )


def test_lowest_inner_error_wins_and_the_simpler_family_wins_a_tie():
    choices = [tuning.Choice(name, SPEC, {}, mae) for name, mae in (("a", 3), ("b", 2), ("c", 2))]
    assert tuning.select_model(choices).model == "b"


@pytest.mark.parametrize("family", list(tuning.REFERENCE_PARAMS))
def test_every_family_is_tuned_and_never_worse_than_its_start_inside(data, family):
    dataset, groups, _ = data
    frame = dataset.frame
    choice = tuning.tune_family(family, frame, groups, "uts", trials=3, inner_folds=3, seed=1)
    folds = tuning.grouped_folds(groups, frame["grade"], 3, 1)
    start = tuning.inner_mae(
        family,
        FeatureSpec(carbon_equivalent="iiw"),
        tuning.model_params(family, tuning.REFERENCE_PARAMS[family]),
        frame,
        "uts",
        folds,
        1,
    )
    assert choice.inner_mae <= start
    again = tuning.tune_family(family, frame, groups, "uts", trials=3, inner_folds=3, seed=1)
    assert again == choice
    model = choice.build(0).fit(build_features(frame, choice.features), frame["uts"])
    restored = tuning.choice_from_dict(choice.as_dict())
    same = restored.build(0).fit(build_features(frame, restored.features), frame["uts"])
    features = build_features(frame, choice.features)
    np.testing.assert_array_equal(model.predict(features), same.predict(features))


def test_starting_points_equal_the_untuned_models(data):
    frame = data[0].frame
    features = build_features(frame, SPEC)
    for family, searched in tuning.REFERENCE_PARAMS.items():
        params = tuning.model_params(family, searched)
        if family == "lightgbm":
            params["reg_lambda"] = 0.0  # the log-scaled search cannot contain the default 0
        tuned = make_model(family, SPEC, 0, params).fit(features, frame["ys"])
        plain = make_model(family, SPEC, 0).fit(features, frame["ys"])
        np.testing.assert_allclose(tuned.predict(features), plain.predict(features), err_msg=family)


def test_outer_test_records_cannot_influence_choice_or_prediction(data):
    dataset, groups, manifest = data
    split = next(iter_splits(manifest, "grouped"))
    changed = dataset.frame.copy()
    changed.iloc[split.test, changed.columns.get_indexer(["uts", "ys"])] = 1e6
    results = [
        tuning._outer_task("ridge", split.train, split.test, (1, 1), frame, groups, "uts", nested())
        for frame in (dataset.frame, changed)
    ]
    assert results[0][0] == results[1][0]
    np.testing.assert_array_equal(results[0][1], results[1][1])


def test_nested_run_reports_the_procedure_and_serves_its_final_choice(data, contract, tmp_path):
    dataset, _, manifest = data
    small = manifest | {"grouped": manifest["grouped"][:2]}
    record = tuning.run_nested(nested(), dataset, contract, small, tmp_path, n_jobs=1)
    assert len(record["outer_selections"]) == 20
    found = pd.read_parquet(tmp_path / "nested" / "predictions.parquet")
    for selection in record["outer_selections"]:
        key = [selection[name] for name in ("repeat", "fold", "target")]
        part = found[(found[["repeat", "fold", "target"]] == key).all(axis=1)]
        by_model = {name: rows["prediction"].tolist() for name, rows in part.groupby("model")}
        assert by_model["selected"] == by_model[selection["selected"]]
        best = min(selection["families"], key=lambda family: family["inner_mae"])
        assert best["model"] == selection["selected"]
    config = bundles.ModelConfig(
        status="final", experiment="nested", models={"uts": "selected", "ys": "selected"}
    )
    info = bundles.train_bundle(config, dataset, tmp_path / "bundle", tmp_path)
    assert info["models"]["ys"] == record["final"]["ys"]["choice"]
    assert info["metrics"]["ys"]["mae"] == record["summary"]["ys"]["models"]["selected"]["mae"]
    bundles.load_bundle(tmp_path / "bundle")
    named = config.model_copy(update={"models": {"uts": "ridge", "ys": "ridge"}})
    with pytest.raises(DataError, match="only supports the model name 'selected'"):
        bundles.train_bundle(named, dataset, tmp_path / "bundle", tmp_path)


def test_committed_nested_config_uses_known_families():
    config = tuning.load_nested_config(PROJECT_ROOT / "configs/experiment/nested_tuning.toml")
    assert set(config.families) <= set(MODELS)
