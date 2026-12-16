import json
import math
import time
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from conftest import graded_records
from streamlit.testing.v1 import AppTest

from steelpipe.data.contract import PROJECT_ROOT, DataError
from steelpipe.data.groups import group_ids
from steelpipe.evaluation.experiment import ExperimentConfig, run_experiment
from steelpipe.evaluation.splits import build_manifest
from steelpipe.features.build import FeatureSpec, build_features
from steelpipe.models import bundle as bundles
from steelpipe.models.registry import make_model
from steelpipe.service import LABELS, PipeInputs, empty_workbook, load_service

APP = str(PROJECT_ROOT / "app" / "streamlit_app.py")


MODELS = {"uts": "lightgbm", "ys": "ridge"}


@pytest.fixture
def dataset(make_dataset):
    return make_dataset(graded_records())


@pytest.fixture
def folder(dataset, contract, tmp_path):
    """A bundle trained on synthetic records with non-default features."""
    groups = group_ids(dataset.frame, contract)
    manifest = build_manifest(groups, dataset.frame["grade"], dataset.sha256)
    config = ExperimentConfig(
        name="probe",
        purpose="test",
        scheme="grouped",
        models=("ridge", "lightgbm"),
        features={"carbon_equivalent": "iiw"},
    )
    run_experiment(config, dataset, contract, manifest, tmp_path)
    model = bundles.ModelConfig(status="reference", experiment="probe", models=MODELS)
    bundles.train_bundle(model, dataset, tmp_path / "bundle", tmp_path)
    return tmp_path / "bundle"


def expected_margin(tmp_path, dataset, target, grades):
    """Conformal 90% rank of out-of-sample errors, without the project's functions."""
    found = pd.read_parquet(tmp_path / "probe" / "predictions.parquet")
    found = found[(found["target"] == target) & (found["model"] == MODELS[target])]
    records = dataset.frame.iloc[found["position"]]
    error = np.abs(found["prediction"].to_numpy() - records[target].to_numpy())
    error = sorted(error[records["grade"].isin(grades).to_numpy()])
    return float(error[math.ceil(0.9 * (len(error) + 1)) - 1])


def test_margins_belong_to_the_right_target_and_grade(folder, dataset, tmp_path):
    service = load_service(folder)
    for target in ("uts", "ys"):
        main = getattr(service.predict(service.typical("MAIN")), target)
        rare = getattr(service.predict(service.typical("RARE1")), target)
        assert main.margin_is_grade_specific
        assert not rare.margin_is_grade_specific
        assert main.margin == pytest.approx(expected_margin(tmp_path, dataset, target, ["MAIN"]))
        assert rare.margin == pytest.approx(
            expected_margin(tmp_path, dataset, target, ["RARE1", "RARE2"])
        )


def test_service_uses_the_features_of_the_cited_experiment(folder, dataset):
    service = load_service(folder)
    spec = FeatureSpec(carbon_equivalent="iiw")
    direct = make_model("ridge", spec, seed=0).fit(
        build_features(dataset.frame, spec), dataset.frame["ys"]
    )
    inputs = service.typical("MAIN").model_copy(update={"si": 0.3})
    features = build_features(pd.DataFrame([inputs.model_dump()]), spec)
    assert service.predict(inputs).ys.value == pytest.approx(direct.predict(features)[0])


def test_explanation_adds_up_to_the_estimate(folder):
    service = load_service(folder)
    inputs = service.typical("RARE2")
    result, found = service.predict(inputs), service.explain(inputs)
    for target in ("uts", "ys"):
        total = found[target].base + sum(found[target].contributions.values())
        assert total == pytest.approx(getattr(result, target).value, abs=0.05)
        assert set(found[target].contributions) <= set(LABELS)


def test_comparison_reports_changes_and_refuses_to_overstate_small_differences(folder):
    service = load_service(folder)
    first = service.typical("MAIN")
    same = service.compare(first, first)
    assert same.changed == {}
    assert same.difference == {"uts": 0, "ys": 0}
    assert same.clear == {"uts": False, "ys": False}
    found = service.compare(first, service.typical("RARE2"))
    assert found.changed["grade"] == ("MAIN", "RARE2")
    assert found.difference["uts"] == pytest.approx(-300, abs=30)
    assert found.clear["uts"]


def test_bundle_stores_no_order_or_stock_numbers(folder, dataset):
    bundle = load_service(folder)._bundle
    assert not {"order_id", "stock_id"} & {*bundle.settings.columns, *bundle.inputs.columns}
    content = (folder / "models.joblib").read_bytes() + (folder / "bundle.json").read_bytes()
    assert b"ORD-" not in content
    assert b"STK-" not in content


def test_yield_above_tensile_is_warned_about(folder):
    service = load_service(folder)
    models = service._bundle.models
    models["uts"], models["ys"] = models["ys"], models["uts"]
    warnings = service.predict(service.typical("MAIN")).warnings
    assert any("Bu sonucu kullanmayın" in warning for warning in warnings)


def test_bundle_refuses_random_experiment_or_other_data(dataset, contract, folder, tmp_path):
    groups = group_ids(dataset.frame, contract)
    manifest = build_manifest(groups, dataset.frame["grade"], dataset.sha256)
    config = ExperimentConfig(
        name="random", purpose="test", scheme="random", models=("ridge",), features={}
    )
    run_experiment(config, dataset, contract, manifest, tmp_path)
    ridge = {"uts": "ridge", "ys": "ridge"}
    other = replace(dataset, sha256="f" * 64)
    for name, data in (("random", dataset), ("probe", other)):
        model = bundles.ModelConfig(status="reference", experiment=name, models=ridge)
        with pytest.raises(DataError, match="grouped experiment on the same data"):
            bundles.train_bundle(model, data, tmp_path / "x", tmp_path)


def test_typical_recipe_is_predicted_close_to_its_grade(folder):
    service = load_service(folder)
    result = service.predict(service.typical("MAIN"))
    assert result.uts.value == pytest.approx(700, abs=10)
    assert result.ys.value == pytest.approx(600, abs=10)
    assert result.uts.low < result.uts.value < result.uts.high
    assert result.warnings == ()
    rare = service.predict(service.typical("RARE1"))
    assert "yalnız 40 kayıt" in rare.warnings[0]


@pytest.mark.parametrize(
    ("change", "text"),
    [
        ({"grade": "YENI"}, "Kalite referans kayıtlarda yok"),
        ({"furnace_temp": 950}, "950; gözlenen aralık 900–900"),
        ({"c": 0.25}, "0,25; gözlenen aralık"),
        ({"furnace": "F9"}, "hiç kaydedilmemiş. F9"),
    ],
)
def test_inputs_outside_the_records_are_warned_about(folder, change, text):
    service = load_service(folder)
    inputs = service.typical("MAIN").model_copy(update=change)
    assert any(text in warning for warning in service.predict(inputs).warnings)


@pytest.mark.parametrize("change", [{"c": 0}, {"cr": -1}, {"mn": float("nan")}, {"order_id": "x"}])
def test_impossible_inputs_are_refused(folder, change):
    typical = load_service(folder).typical("MAIN").model_dump()
    with pytest.raises(ValueError, match="validation error"):
        PipeInputs(**(typical | change))


def test_altered_model_or_other_library_version_is_refused(folder):
    info_path = folder / "bundle.json"
    info = json.loads(info_path.read_text(encoding="utf-8"))
    info_path.write_text(
        json.dumps(info | {"versions": info["versions"] | {"numpy": "0.0"}}), encoding="utf-8"
    )
    with pytest.raises(DataError, match="library versions"):
        load_service(folder)
    info_path.write_text(json.dumps(info), encoding="utf-8")
    with (folder / "models.joblib").open("ab") as file:
        file.write(b"x")
    with pytest.raises(DataError, match="does not match"):
        load_service(folder)


def test_model_must_cite_an_experiment_that_exists(dataset, tmp_path):
    config = bundles.ModelConfig(
        status="reference", experiment="missing", models={"uts": "ridge", "ys": "ridge"}
    )
    with pytest.raises(DataError, match="has not been run"):
        bundles.train_bundle(config, dataset, tmp_path / "bundle", tmp_path)


def test_app_predicts_within_five_seconds(folder, monkeypatch):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert not app.metric
    app.number_input(key="MAIN-furnace_temp").set_value(950.0)
    started = time.perf_counter()
    app.button[0].click().run()
    assert time.perf_counter() - started < 5
    assert not app.exception
    service = load_service(folder)
    inputs = service.typical("MAIN").model_copy(update={"furnace_temp": 950.0})
    result = service.predict(inputs)
    assert [(metric.label, metric.value) for metric in app.metric] == [
        ("Çekme dayanımı", f"{result.uts.value:.0f} MPa"),
        ("Akma dayanımı", f"{result.ys.value:.0f} MPa"),
    ]
    assert any("950" in warning.value for warning in app.warning)
    assert any("geçerli olmayabilir" in text.value for text in app.markdown)


def test_app_explains_a_zero_value_and_a_missing_model(folder, monkeypatch, tmp_path):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.button[0].click().run()
    assert any("doğru olduğunu göstermez" in box.value for box in app.info)
    assert any("çift çekim bilgisi modelde yok" in caption.value for caption in app.caption)
    assert any("firma onaylı değildir" in box.value for box in app.info)
    app.number_input(key="MAIN-c").set_value(0.0)
    app.button[0].click().run()
    assert "sıfırdan büyük" in app.error[0].value
    monkeypatch.setattr(bundles, "BUNDLE_DIR", tmp_path / "none")
    from streamlit import cache_resource

    cache_resource.clear()
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "steelpipe train" in app.error[0].value


def test_new_workbook_is_checked_without_changing_it(folder, make_workbook):
    service = load_service(folder)
    records = graded_records()[:4]
    records[0]["ys"] = records[0]["uts"] + 1
    records[1]["order_id"] = "-"
    records[2]["c"] = "bozuk"
    records[3] |= {"uts": 71, "ys": 61}  # kg/mm2 typed instead of MPa
    check = service.check_workbook(make_workbook(records))
    assert check.records == 4
    found = {
        (row["Excel satırı"], row["Önem"], row["Alan"]) for _, row in check.findings.iterrows()
    }
    assert {(3, "Hata", "Akma"), (4, "Uyarı", "Sipariş"), (5, "Hata", "C")} <= found
    assert (6, "Uyarı", "Çekme") in found
    assert check.findings["Önem"].iloc[0] == "Hata"
    assert check.estimates["Çekme tahmini"].isna().tolist() == [False, False, True, False]
    assert check.estimates["Çekme tahmini"].iloc[0] == pytest.approx(700, abs=15)


def test_empty_template_has_the_expected_headers(folder):
    with pytest.raises(DataError, match="no records"):
        load_service(folder).check_workbook(empty_workbook())


def open_screen(name):
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.radio(key="screen").set_value(name).run()
    assert not app.exception
    return app


def test_search_screen_ranks_recorded_settings_or_says_none_fits(folder, monkeypatch):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    app = open_screen("Hedefe göre ayar ara")
    app.button[0].click().run()
    assert "En az bir hedef" in app.error[0].value
    app.number_input(key="search-uts-en az").set_value(600.0)
    app.button[0].click().run()
    assert not app.exception
    assert "Hata payıyla birlikte hedefte" in app.dataframe[0].value["Durum"].tolist()
    assert any("onaylı üretim sınırı değildir" in caption.value for caption in app.caption)
    app.number_input(key="search-uts-en az").set_value(3000.0)
    app.button[0].click().run()
    assert "Hiçbirinde tahmin hedefe girmiyor" in app.error[0].value
    app.number_input(key="search-uts-en az").set_value(699.0)
    app.number_input(key="search-uts-en çok").set_value(701.0)
    app.button[0].click().run()
    assert "çok dar" in app.warning[0].value


def test_trust_and_data_screens_open(folder, monkeypatch):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    app = open_screen("Model güveni")
    info = load_service(folder).info
    shown = [metric.value for metric in app.metric]
    assert f"{info['metrics']['uts']['mae']:.1f} MPa".replace(".", ",") == shown[0]
    assert len(shown) == 8
    assert not open_screen("Dosya kontrolü").error


def test_saved_recipe_is_compared_with_the_next_one(folder, monkeypatch):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.button[0].click().run()
    next(b for b in app.button if b.label == "Karşılaştırma için sakla").click().run()
    app.number_input(key="MAIN-c").set_value(0.11)
    app.button[0].click().run()
    assert not app.exception
    assert any("Saklanan girdilere göre fark" in item.value for item in app.subheader)
    assert any("güvenilir bir fark sayılmaz" in item.value for item in app.markdown)


def test_uploaded_file_is_shown_with_its_findings(folder, monkeypatch, make_workbook):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    records = graded_records()[:3]
    records[0]["ys"] = records[0]["uts"] + 1
    app = open_screen("Dosya kontrolü")
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    app.file_uploader[0].upload("yeni.xlsx", make_workbook(records), mime).run()
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["3", "1", "1"]
    assert set(app.dataframe[0].value["Excel satırı"]) == {3}
    app.file_uploader[0].upload("bozuk.xlsx", b"not a workbook", mime).run()
    assert "Dosya okunamadı" in app.error[0].value


OUTSIDE = (
    "Zugfestigkeit;Yield strength (MPa);C (%);Mn (%);Not\n"
    "600;520;0.12;0.8;a\n610;530;0.14;0.9;b\n500;510;0.15;0.9;c\n"
)


def upload_dataset(text=OUTSIDE, name="dis.csv"):
    app = open_screen("Yeni veri seti")
    app.file_uploader[0].upload(name, text.encode(), "text/csv").run()
    assert not app.exception
    return app


def test_new_dataset_is_compared_only_after_confirmation(folder, monkeypatch):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    app = upload_dataset()
    assert not app.metric
    app.checkbox[0].check().run()
    assert not app.exception
    assert [metric.value for metric in app.metric][:2] == ["3", "3"]
    text = " ".join(element.value for element in app.markdown)
    assert "Çekme dayanımı yok" in text  # its header is unknown to the rules
    assert "Proses bilgisi eksik" in text
    # another file must be confirmed again
    app.file_uploader[0].upload("b.csv", OUTSIDE.encode(), "text/csv").run()
    assert not app.metric
    app.file_uploader[0].upload("bozuk.csv", b"tek", "text/csv").run()
    assert "Dosya okunamadı" in app.error[0].value


def test_model_proposal_is_shown_as_unconfirmed(folder, monkeypatch):
    monkeypatch.setattr(bundles, "BUNDLE_DIR", folder)
    answers = [{"Zugfestigkeit": "uts"}, None]
    monkeypatch.setattr("steelpipe.narrative.column_mapper.propose", lambda *args: answers.pop(0))
    app = upload_dataset()
    app.button[0].click().run()
    assert not app.exception
    assert not app.metric
    table = app.dataframe[0].value.set_index("Sütun")
    assert table.loc["Zugfestigkeit", "Kaynak"] == "Dil modeli önerisi, doğrulayın"
    app.checkbox[0].check().run()
    text = " ".join(element.value for element in app.markdown)
    assert "Çekme dayanımı yok" not in text
    assert "1 kayıtta dayanım pozitif değil veya Akma" in text
    assert app.metric[1].value == "2"
    app.button[0].click().run()  # no local model any more
    assert "yanıt vermedi" in app.warning[0].value
