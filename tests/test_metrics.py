import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from steelpipe.evaluation import metrics
from steelpipe.evaluation.metrics import (
    group_bootstrap,
    interval,
    pooled_metrics,
)
from steelpipe.evaluation.noise import noise_floor


def test_metrics_on_a_hand_calculated_example():
    truth = np.array([10.0, 20.0, 30.0])
    found = pooled_metrics(truth, np.array([[12.0, 20.0, 26.0]]))
    assert found["mae"] == pytest.approx(2.0)
    assert found["rmse"] == pytest.approx((20 / 3) ** 0.5)
    assert found["r2"] == pytest.approx(1 - 20 / 200)


def test_metrics_agree_with_sklearn_and_average_over_repeats():
    rng = np.random.default_rng(1)
    truth = rng.normal(600, 60, 50)
    predictions = truth + rng.normal(0, 20, (3, 50))
    found = pooled_metrics(truth, predictions)
    assert found["mae"] == pytest.approx(
        np.mean([mean_absolute_error(truth, row) for row in predictions])
    )
    assert found["rmse"] == pytest.approx(
        np.mean([mean_squared_error(truth, row) ** 0.5 for row in predictions])
    )
    assert found["r2"] == pytest.approx(np.mean([r2_score(truth, row) for row in predictions]))


def test_group_bootstrap_matches_direct_resampling():
    rng = np.random.default_rng(2)
    truth = rng.normal(600, 60, 30)
    predictions = truth + rng.normal(0, 20, (2, 30))
    groups = np.repeat(["b", "a", "c", "d", "e"], [10, 2, 8, 4, 6])
    draws = group_bootstrap(truth, predictions, groups, draws=20, seed=7)
    weights = np.random.default_rng(7).multinomial(5, np.full(5, 0.2), size=20)
    order = ["b", "a", "c", "d", "e"]
    for draw in range(20):
        rows = np.concatenate(
            [np.tile(np.flatnonzero(groups == g), weights[draw][i]) for i, g in enumerate(order)]
        ).astype(int)
        direct = pooled_metrics(truth[rows], predictions[:, rows])
        for name, value in direct.items():
            assert draws[name][draw] == pytest.approx(value)


def test_groups_widen_the_interval_when_errors_are_shared():
    rng = np.random.default_rng(3)
    groups = np.repeat(np.arange(20), 10)
    truth = rng.normal(600, 60, 200)
    predictions = truth + np.repeat(rng.gamma(1, 20, 20), 10)
    by_group = interval(group_bootstrap(truth, predictions, groups)["mae"])
    by_record = interval(group_bootstrap(truth, predictions, np.arange(200))["mae"])
    assert np.ptp(by_group) > 2 * np.ptp(by_record)


def test_noise_floor_on_a_hand_calculated_example():
    values = pd.Series([10.0, 14.0, 20.0, 20.0, 26.0, 99.0])
    noise = noise_floor(values, pd.Series([0, 0, 1, 1, 1, 2]))
    # within-set squares: 8 and 24, degrees of freedom: 1 and 2; the single record is ignored
    assert (noise.sets, noise.degrees_of_freedom) == (2, 3)
    assert noise.sd == pytest.approx((32 / 3) ** 0.5)
    assert noise.r2_ceiling == pytest.approx(1 - (32 / 3) / values.var())


def test_noise_floor_needs_repeats():
    with pytest.raises(ValueError, match="no repeated inputs"):
        noise_floor(pd.Series([1.0, 2.0]), pd.Series([0, 1]))


def test_interval_is_95_percent_by_default():
    assert interval(np.arange(1001)) == pytest.approx([25.0, 975.0])


def test_many_draws_are_processed_in_parts_without_changing_the_result(monkeypatch):
    rng = np.random.default_rng(4)
    truth, groups = rng.normal(600, 60, 60), np.repeat(np.arange(12), 5)
    predictions = truth + rng.normal(0, 30, (2, 60))
    whole = group_bootstrap(truth, predictions, groups, draws=250, seed=5)
    monkeypatch.setattr(metrics, "BOOTSTRAP_CHUNK", 100)
    parts = group_bootstrap(truth, predictions, groups, draws=250, seed=5)
    for name in metrics.METRICS:
        np.testing.assert_allclose(parts[name], whole[name])
