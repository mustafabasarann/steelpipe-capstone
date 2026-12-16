import importlib.util

import numpy as np
import pandas as pd
import pytest

from steelpipe.data.contract import PROJECT_ROOT
from steelpipe.external import PROCESSES, DrawingLaw, fit_law, load_tubes, published_law

_SPEC = importlib.util.spec_from_file_location(
    "external_data", PROJECT_ROOT / "scripts" / "external_data.py"
)
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def tubes() -> pd.DataFrame:
    return load_tubes().dropna()


def test_published_tests_are_physically_possible():
    frame = load_tubes()
    assert (frame["ys"] < frame["uts"]).all()
    assert frame["deformation"].ge(1).all()
    assert (len(frame), frame["steel"].nunique()) == (48, 6)


def test_law_recovers_known_constants_and_rises_with_drawing():
    known = DrawingLaw(200, 800, 400, 0.5)
    frame = tubes()
    found = fit_law(frame.assign(uts=known.predict(frame)), "uts")
    assert vars(found) == pytest.approx(vars(known), rel=0.01)
    for target in ("uts", "ys"):
        law = published_law(target)
        more = frame.assign(deformation=frame["deformation"] * 1.1)
        assert (law.predict(more) > law.predict(frame)).all()


@pytest.mark.parametrize("variant", script.VARIANTS)
def test_estimates_do_not_depend_on_the_test_strengths(make_dataset, records, variant):
    frame = make_dataset(records).frame
    train, test = frame.iloc[:32], frame.iloc[32:]
    rows = tubes().drop(columns=["steel", "deformation"])
    outside = {
        "law": {t: published_law(t) for t in ("uts", "ys")},
        "tubes": tubes(),
        "catalogue": rows.assign(**dict.fromkeys(PROCESSES, 0.0)),
        "members": rows,
    }
    for target in ("uts", "ys"):
        first = script.predict_variant(variant, target, 0, train, test, outside)
        changed = script.predict_variant(
            variant, target, 0, train, test.assign(uts=1.0, ys=1.0), outside
        )
        assert np.isfinite(first).all()
        assert np.array_equal(first, changed)


def part(mae, upper, rmse=30.0):
    return {"mae": mae, "rmse": rmse, "mae_minus_base_corrected": [-9.0, upper]}


def test_rule_needs_a_clear_gain_and_no_notable_loss():
    def judge(*scores):
        names = ("new_orders", "unseen_melts", "forward_in_time")
        tests = {
            name: {"variants": {"base": part(20, 0), "x": score}}
            for name, score in zip(names, scores, strict=True)
        }
        return script.verdict(tests, "x", script.ExternalData())["better"]

    assert judge(part(18, -0.1), part(20, 1), part(20.3, 1))
    assert not judge(part(18, 0.1), part(18, 0.1), part(18, 0.1))  # never clear
    assert not judge(part(18, -0.1), part(20.5, 1), part(20, 1))  # 2.5% worse in one test
    assert not judge(part(18, -0.1, rmse=31), part(20, 1), part(20, 1))  # larger RMSE
