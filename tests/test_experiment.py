import json

import numpy as np
import pytest

from steelpipe.data.contract import PROJECT_ROOT
from steelpipe.data.groups import group_ids
from steelpipe.evaluation.experiment import (
    ExperimentConfig,
    load_config,
    predict_splits,
    prediction_matrix,
    run_experiment,
)
from steelpipe.evaluation.splits import build_manifest, iter_splits
from steelpipe.models.registry import MODELS


def config(scheme="grouped", models=("mean", "grade_mean", "ridge")):
    return ExperimentConfig(name="probe", purpose="test", scheme=scheme, models=models, features={})


@pytest.fixture
def data(make_dataset, contract, records):
    dataset = make_dataset(records)
    groups = group_ids(dataset.frame, contract)
    return dataset, build_manifest(groups, dataset.frame["grade"], dataset.sha256)


def test_grouped_run_predicts_every_record_once_per_repeat(data):
    dataset, manifest = data
    predictions = predict_splits(config(), dataset.frame, manifest, n_jobs=1)
    assert prediction_matrix(predictions, "uts", "ridge").shape == (10, 40)


def test_test_targets_cannot_influence_predictions(data):
    dataset, manifest = data
    split = next(iter_splits(manifest, "grouped"))
    one = {"grouped": manifest["grouped"][:1]}
    models = ("grade_mean", "ridge", "random_forest", "lightgbm", "xgboost")
    changed = dataset.frame.copy()
    changed.iloc[split.test, changed.columns.get_indexer(["uts", "ys"])] = 1e6

    def first_fold(frame):
        found = predict_splits(config(models=models), frame, one, n_jobs=1)
        return found[found["fold"] == split.fold]["prediction"].to_numpy()

    np.testing.assert_array_equal(first_fold(dataset.frame), first_fold(changed))


def test_run_is_reproducible_recorded_and_never_replaced(data, contract, tmp_path):
    dataset, manifest = data
    record = run_experiment(config(), dataset, contract, manifest, tmp_path / "a")
    again = run_experiment(config(), dataset, contract, manifest, tmp_path / "b")
    assert record["summary"] == again["summary"]
    stored = json.loads((tmp_path / "a/probe/result.json").read_text(encoding="utf-8"))
    assert stored["data_sha256"] == dataset.sha256
    assert stored["summary"]["ys"]["models"]["ridge"]["mae"] > 0
    best = stored["summary"]["uts"]["best_mae"]
    assert stored["summary"]["uts"]["models"][best]["mae_minus_best_95"] == [0, 0]
    with pytest.raises(FileExistsError):
        run_experiment(config(), dataset, contract, manifest, tmp_path / "a")


def test_random_scheme_reports_per_split_spread(data, contract, tmp_path):
    dataset, manifest = data
    record = run_experiment(config("random"), dataset, contract, manifest, tmp_path)
    assert record["summary"]["uts"]["ridge"]["r2"]["sd"] > 0


def test_committed_configs_are_valid_and_use_known_models():
    paths = sorted((PROJECT_ROOT / "configs/experiment").glob("*.toml"))
    assert paths
    for path in paths:
        assert set(load_config(path).models) <= set(MODELS)
