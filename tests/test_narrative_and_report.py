import json
from datetime import date

import httpx
import pandas as pd
import pytest

from steelpipe.narrative import ollama_client
from steelpipe.narrative.ollama_client import accepted, reword
from steelpipe.narrative.template import describe
from steelpipe.recipe.search import SAFE, Target
from steelpipe.report import a4
from steelpipe.service import Estimate, Explanation, PipeInputs, Prediction

INPUTS = PipeInputs(
    grade="ÖRNEK-Ğİ", furnace="Fırın Ş", draw_machine="M1", c=0.1, mn=0.5, si=0.02, cr=0, mo=0,
    v=0, ni=0, cu=0, deformation=1.25, furnace_temp=930, furnace_speed=40,
)  # fmt: skip
PREDICTION = Prediction(Estimate(700.4, 30, True), Estimate(600.2, 50, True), ())
EXPLANATION = {
    "uts": Explanation(650, {"grade": 40.0, "c": 12.0, "mn": -1.6, "v": 0.1}),
    "ys": Explanation(600, {"grade": 0.2, "c": 0.0}),
}
INFO = {
    "status": "reference",
    "experiment": "probe",
    "records": 833,
    "data_sha256": "ab" * 32,
    "metrics": {"uts": {"mae": 14.0, "r2": 0.91}, "ys": {"mae": 26.3, "r2": 0.72}},
    "evaluated_as": {"uts": "m", "ys": "m"},
    "comparison": {
        "uts": {"models": {"m": {"mae_by_grade": {"6050": {"records": 86, "mae": 22.9}}}}},
        "ys": {"models": {"m": {"mae_by_grade": {"6050": {"records": 86, "mae": 43.7}}}}},
    },
}
REQUIRED = {"Çekme": "700", "Akma": "600"}


def test_template_states_results_direction_and_warnings():
    text = describe(INPUTS, PREDICTION, EXPLANATION)
    assert "Çekme dayanımı tahmini 700 MPa, beklenen aralık 670–730 MPa" in text
    assert "Sac kalite (+40 MPa), C (+12 MPa), Mn (−2 MPa)" in text
    assert "belirgin bir etki yok" in text
    assert "neden-sonuç kanıtı değildir" in text
    warned = Prediction(PREDICTION.uts, PREDICTION.ys, ("a", "b"))
    assert "2 uyarı var" in describe(INPUTS, warned, EXPLANATION)


SOURCE = "Çekme tahmini 700 MPa. Akma tahmini 600 MPa. 2 uyarı var."


@pytest.mark.parametrize(
    ("reply", "valid"),
    [
        ("Çekme 700 MPa, Akma 600 MPa bekleniyor; 2 uyarıya bakın.", True),
        ("Çekme 700 MPa, Akma 600 MPa, 2 uyarı yok.", False),  # denied warning
        ("Çekme 700 MPa, Akma 600 MPa, uyarı yok.", False),
        ("Çekme 705 MPa, Akma 600 MPa, uyarı var.", False),  # invented number
        ("Çekme 600 MPa, Akma 700 MPa, uyarı var.", False),  # swapped
        ("Çekme 700 MPa, uyarı var.", False),  # missing result
        ("Çekme 700 MPa, Akma 600 MPa.", False),  # hidden warning
        ("Çekme 700 MPa, Akma 600 MPa, uyarı var, sonuç garanti.", False),
        ("Çekme 700 MPa, Akma 600 MPa, uyarı 注意.", False),
        ("", False),
    ],
)
def test_model_replies_are_checked(reply, valid):
    assert accepted(reply, SOURCE, REQUIRED) is valid


@pytest.mark.parametrize(
    ("effects", "valid"),
    [
        ("C (+12 MPa), Mn (−3 MPa)", True),
        ("c (+12 MPa), mn (-3 MPa)", True),  # other dash and letter case
        ("C (−12 MPa), Mn (−3 MPa)", False),  # wrong sign
        ("Mn (+12 MPa), C (−3 MPa)", False),  # effects of other inputs
        ("C +12 MPa", False),  # not repeated whole
        ("C (+12 MPa) ve C (+12 MPa)", False),  # repeated for the other target
        ("C (+12 MPa) ile yükseldi", False),  # interpretation
    ],
)
def test_effects_must_stay_with_their_input_and_sign(effects, valid):
    source = f"{SOURCE} Etkiler: C (+12 MPa), Mn (−3 MPa)."
    reply = f"Çekme 700 MPa, akma 600 MPa, 2 uyarı var. Etkiler: {effects}."
    assert accepted(reply, source, REQUIRED) is valid


def test_the_caveat_about_causes_must_survive():
    source = f"{SOURCE} Etkiler ilişkidir, neden-sonuç kanıtı değildir."
    reply = "Çekme 700 MPa, Akma 600 MPa, 2 uyarı var."
    assert not accepted(reply, source, REQUIRED)
    assert accepted(f"{reply} Bunlar neden–sonuç kanıtı değildir.", source, REQUIRED)


def test_reword_falls_back_when_the_model_is_missing_or_wrong():
    def client(handler):
        return httpx.Client(transport=httpx.MockTransport(handler))

    good = "Çekme 700 MPa, Akma 600 MPa, 2 uyarı."
    replies = {
        good: httpx.Response(200, json={"message": {"content": good}}),
        "bad": httpx.Response(200, json={"message": {"content": "Çekme 999 MPa"}}),
        "empty": httpx.Response(200, json={}),
        "list": httpx.Response(200, json=[]),
        "missing": httpx.Response(404),
    }
    for name, response in replies.items():
        found = reword(SOURCE, REQUIRED, client(lambda _, r=response: r))
        assert found == (good if name == good else None)

    def offline(request):
        raise httpx.ConnectError("offline")

    assert reword(SOURCE, REQUIRED, client(offline)) is None


def test_smaller_model_is_used_when_the_first_is_not_installed():
    asked = []

    def answer(request):
        asked.append(json.loads(request.content)["model"])
        if len(asked) == 1:
            return httpx.Response(404)
        return httpx.Response(200, json={"message": {"content": SOURCE}})

    assert reword(SOURCE, REQUIRED, httpx.Client(transport=httpx.MockTransport(answer))) == SOURCE
    assert asked == list(ollama_client.MODELS)


def test_recipes_are_only_sent_to_this_computer():
    assert httpx.URL(ollama_client.URL).host == "127.0.0.1"


@pytest.fixture
def written(monkeypatch, caplog):
    """Build a report and return its text and number of pages."""
    pages = []

    class Recorder(a4._Page):
        def __init__(self, **options):
            super().__init__(**options)
            self.texts = []
            pages.append(self)

        def cell(self, *args, **options):
            self.texts.append(str(options.get("text", args[2] if len(args) > 2 else "")))
            return super().cell(*args, **options)

        def multi_cell(self, *args, **options):
            self.texts.append(str(options.get("text", args[2] if len(args) > 2 else "")))
            return super().multi_cell(*args, **options)

    monkeypatch.setattr(a4, "_Page", Recorder)

    def build(*args):
        content = a4.build_report(*args)
        assert content.startswith(b"%PDF")
        assert "missing" not in caplog.text  # fpdf2 logs letters that the font lacks
        return "\n".join(pages[-1].texts), pages[-1].pages_count

    return build


def test_report_fits_one_page_and_keeps_turkish_letters(written):
    alternatives = pd.DataFrame(
        {
            "furnace": ["F1"] * 3, "draw_machine": ["M1"] * 3, "furnace_temp": [930.0] * 3,
            "furnace_speed": [40.0] * 3, "deformation": [1.25] * 3, "uts": [701.0] * 3,
            "ys": [601.0] * 3, "orders": [2] * 3, "status": [SAFE] * 3,
        }
    )  # fmt: skip
    warned = Prediction(PREDICTION.uts, PREDICTION.ys, ("Şüpheli değer: 0,9.",) * 3)
    comment = describe(INPUTS, warned, EXPLANATION)
    targets = {"uts": Target(low=690), "ys": Target(580, 620)}
    text, pages = written(
        INPUTS, warned, EXPLANATION, comment, INFO, alternatives, targets, date(2027, 1, 2)
    )
    assert pages == 1
    for part in ("02.01.2027", "ÖRNEK-Ğİ", "Fırın Ş", "700 MPa", "550–650", "Şüpheli", "GEÇİCİ"):
        assert part in text
    for part in ("Çekme en az 690 MPa; Akma 580–620 MPa", SAFE, "ayrı bir hata ölçümü için"):
        assert part in text
    for part in ("onaylı üretim sınırı", "firma onaylı değildir", "çift çekim bilgisi modelde yok"):
        assert part in text


def test_report_states_the_error_of_the_grade(written):
    main = INPUTS.model_copy(update={"grade": "6050"})
    text, _ = written(main, PREDICTION, EXPLANATION, "Yorum.", INFO)
    assert "6050 kalitesinde ortalama mutlak hata Çekme için 22,9 MPa ve Akma için 43,7" in text


def test_long_report_continues_on_a_second_page(written):
    warned = Prediction(PREDICTION.uts, PREDICTION.ys, ("Uzun uyarı metni " * 8,) * 25)
    text, pages = written(INPUTS, warned, EXPLANATION, "Yorum.", INFO | {"status": "final"})
    assert pages == 2
    assert "GEÇİCİ" not in text


def test_dataset_verdict_must_survive_the_rewording():
    verdict = "Yalnızca karşılaştırma ve literatür desteği için uygun"
    source = f"Dosyada 5 kayıt var. Ön eleme sonucu: {verdict}."
    kept = f"Dosyadaki 5 kayıt {verdict.lower()}dur."
    assert accepted(kept, source, {}, keep=(verdict,))
    assert not accepted("Dosyada 5 kayıt var.", source, {}, keep=(verdict,))
    assert not accepted(f"{kept} Eğitim için uygundur.", source, {}, keep=(verdict,))
