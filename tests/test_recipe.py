import numpy as np
import pandas as pd
import pytest
from conftest import graded_records

from steelpipe.data.contract import load_contract
from steelpipe.data.groups import group_ids
from steelpipe.evaluation.experiment import ExperimentConfig, run_experiment
from steelpipe.evaluation.splits import build_manifest
from steelpipe.models import bundle as bundles
from steelpipe.recipe.search import SETTING, Target, rank, recorded_settings
from steelpipe.service import load_service

OPEN = Target()


def test_room_counts_error_margins_to_the_nearest_limit():
    values = np.array([500.0, 530.0, 560.0, 590.0])
    assert Target(510, 600).room(values, 30).tolist() == pytest.approx(
        [-1 / 3, 2 / 3, 4 / 3, 1 / 3]
    )
    assert Target(low=560).room(values, 30).tolist() == [-2, -1, 0, 1]
    assert np.isinf(OPEN.room(values, 30)).all()
    with pytest.raises(ValueError, match="alt sınırı"):
        Target(600, 600)


def test_rank_uses_the_weaker_target_and_then_the_number_of_orders():
    candidates = pd.DataFrame(
        {"uts": [700, 650, 650], "ys": [500, 600, 600], "orders": [9, 1, 4], "name": list("abc")}
    )
    targets = {"uts": Target(low=640), "ys": Target(low=550)}
    ranked = rank(candidates, targets, {"uts": 10, "ys": 50})
    assert ranked["name"].tolist() == ["c", "b", "a"]
    assert ranked["room"].tolist() == [1, 1, -1]
    with pytest.raises(ValueError, match="En az bir hedef"):
        rank(candidates, {"uts": OPEN, "ys": OPEN}, {"uts": 10, "ys": 50})


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    """A bundle whose strength depends on the furnace speed."""
    from io import BytesIO

    from openpyxl import Workbook

    from steelpipe.data.loader import parse_workbook

    contract, folder = load_contract(), tmp_path_factory.mktemp("recipe")
    records = graded_records()
    for number, record in enumerate(records):
        record["furnace_speed"] = 20 + 5 * (number // 4 % 5)
        record["uts"] += 4 * record["furnace_speed"]
    book = Workbook()
    book.active.append(["Synthetic report"])
    book.active.append(contract.headers)
    for record in records:
        book.active.append([record[column.name] for column in contract.columns])
    buffer = BytesIO()
    book.save(buffer)
    dataset = parse_workbook(buffer.getvalue(), contract)
    manifest = build_manifest(
        group_ids(dataset.frame, contract), dataset.frame["grade"], dataset.sha256
    )
    config = ExperimentConfig(
        name="probe", purpose="test", scheme="grouped", models=("ridge",), features={}
    )
    run_experiment(config, dataset, contract, manifest, folder)
    model = bundles.ModelConfig(
        status="reference", experiment="probe", models={"uts": "ridge", "ys": "ridge"}
    )
    bundles.train_bundle(model, dataset, folder / "bundle", folder)
    return load_service(folder / "bundle"), dataset.frame


def test_suggestions_are_recorded_settings_of_the_same_grade(trained):
    service, frame = trained
    found = service.find_settings(service.typical("MAIN"), Target(low=600), OPEN)
    known = set(
        frame.loc[frame["grade"] == "MAIN", list(SETTING)].itertuples(index=False, name=None)
    )
    assert len(found) == len(known) == 5
    assert set(found[list(SETTING)].itertuples(index=False, name=None)) == known
    assert found["records"].sum() == 80


def test_best_setting_moves_with_the_target(trained):
    service, _ = trained
    inputs = service.typical("MAIN")
    high = service.find_settings(inputs, Target(low=850), OPEN)
    low = service.find_settings(inputs, Target(high=800), OPEN)
    assert high.loc[0, "furnace_speed"] == 40
    assert low.loc[0, "furnace_speed"] == 20
    chosen = inputs.model_copy(update=high.loc[0, list(SETTING)].to_dict())
    assert service.predict(chosen).uts.value == pytest.approx(high.loc[0, "uts"])


def test_impossible_target_and_unknown_grade_are_not_hidden(trained):
    service, _ = trained
    inputs = service.typical("MAIN")
    assert (service.find_settings(inputs, Target(low=5000), OPEN)["room"] < 0).all()
    unknown = inputs.model_copy(update={"grade": "YENI"})
    assert service.find_settings(unknown, Target(low=600), OPEN).empty


def test_foreign_chemistry_is_marked(trained):
    service, _ = trained
    inputs = service.typical("MAIN")
    assert not service.find_settings(inputs, Target(low=600), OPEN)["unseen"].any()
    foreign = inputs.model_copy(update={"c": 0.9})
    assert service.find_settings(foreign, Target(low=600), OPEN)["unseen"].all()


def test_recorded_settings_summarise_measurements(trained):
    _, frame = trained
    settings = recorded_settings(frame)
    assert settings["records"].sum() == len(frame)
    row = settings.iloc[0]
    part = frame[
        (frame["grade"] == row["grade"]) & (frame["furnace_speed"] == row["furnace_speed"])
    ]
    assert row["measured_uts"] == pytest.approx(part["uts"].mean())
    assert row["orders"] == part["order_id"].nunique()
