import json

import httpx
import numpy as np
import pandas as pd
import pytest

from steelpipe.data import intake
from steelpipe.data.contract import DataError
from steelpipe.narrative.column_mapper import propose
from steelpipe.narrative.dataset_report import CAVEAT, describe_dataset, issues

STRENGTH = {"uts": (500.0, 700.0), "ys": (400.0, 650.0)}


def reference() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    frame = pd.DataFrame({name: rng.uniform(0.01, 0.02, 60) for name in intake.ELEMENTS})
    return frame.assign(
        c=rng.uniform(0.08, 0.2, 60), mn=rng.uniform(0.4, 1.2, 60), deformation=1.3,
        furnace_temp=920.0, furnace_speed=30.0, grade="GA", furnace="F1", draw_machine="M1",
    )  # fmt: skip


def canonical(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.assign(uts=600.0, ys=520.0)


def read(text: str, name="t.csv", encoding="utf-8") -> intake.RawTable:
    return intake.read_table(text.encode(encoding), name)


def recognised(table: intake.RawTable) -> dict:
    return intake.recognise(intake.profile(table.frame))


def test_semicolon_table_with_decimal_commas_and_turkish_headers_is_read():
    table = read(
        "Sac kalite;C;Çekme (Mpa);Akma (Mpa)\nGA;0,12;600,5;520\nGB;0,15;610;530\n",
        "x.csv",
        "cp1254",
    )
    matches = recognised(table)
    assert {m.field for m in matches.values()} == {"grade", "c", "uts", "ys"}
    frame = intake.convert(table.frame, matches)
    assert frame["c"].tolist() == [0.12, 0.15]
    assert frame["uts"].tolist() == [600.5, 610]


def test_decimal_points_are_not_mixed_with_decimal_commas():
    # "1,200" beside "0.5" is a thousands separator or an error: it must not become 1.2
    assert intake.to_numbers(pd.Series(["1,200", "0.5"])).isna().tolist() == [True, False]


def test_title_rows_above_the_header_are_skipped(make_workbook, records):
    table = intake.read_table(make_workbook(records), "company.xlsx")
    assert table.frame.shape[0] == len(records)
    assert {m.field for m in recognised(table).values()} >= {"c", "mn", "uts", "ys", "furnace_temp"}


@pytest.mark.parametrize(
    ("header", "value", "unit", "expected"),
    [
        ("Tensile strength (ksi)", 87.0, "ksi", 599.8),
        ("Tensile strength (kgf/mm2)", 61.0, "kgf/mm²", 598.2),
        ("Tensile strength", 600.0, "MPa", 600.0),
    ],
)
def test_strength_units_are_converted(header, value, unit, expected):
    table = read(f"{header};C\n{value};0.1\n{value};0.2\n")
    matches = recognised(table)
    assert matches[header].unit == unit
    assert intake.convert(table.frame, matches)["uts"].iloc[0] == pytest.approx(expected, abs=0.1)


def test_fahrenheit_is_converted():
    table = read("Annealing temperature (°F);C\n1700;0.1\n1650;0.2\n")
    values = intake.convert(table.frame, recognised(table))["furnace_temp"]
    assert values.iloc[0] == pytest.approx(926.7, abs=0.1)


def test_ambiguous_unit_stays_open_and_is_not_used():
    table = read("UTS;C\n60;0.1\n61;0.2\n")  # ksi or kgf/mm²
    matches = recognised(table)
    assert matches["UTS"].unit == ""
    assert intake.convert(table.frame, matches)["uts"].isna().all()


def test_two_columns_for_one_field_are_left_to_the_user():
    table = read("UTS (MPa);Tensile strength (MPa);C\n600;601;0.1\n610;611;0.2\n")
    assert "uts" not in {m.field for m in recognised(table).values()}


@pytest.mark.parametrize("content", [b"", b"only one cell", b"\x00\x01\x02"])
def test_unreadable_files_are_refused(content):
    for name in ("x.xlsx", "x.csv"):
        with pytest.raises(DataError):
            intake.read_table(content, name)


def test_the_company_table_itself_is_direct():
    result = intake.compare(canonical(reference()), reference(), STRENGTH)
    assert (result.level, result.near_share, result.missing) == ("direct", 1.0, ())
    assert result.shared_chemistries == 60


def test_missing_process_allows_at_most_transfer_learning():
    frame = canonical(reference())
    frame[["deformation", "furnace_temp", "furnace_speed"]] = np.nan
    assert intake.compare(frame, reference(), STRENGTH).level == "transfer"


def test_other_chemistry_is_only_a_reference():
    frame = canonical(reference()).assign(c=0.9, cr=12.0)
    result = intake.compare(frame, reference(), STRENGTH)
    assert (result.level, result.near_share) == ("reference", 0.0)


def test_table_without_strength_is_unsuitable_and_impossible_rows_are_counted():
    frame = canonical(reference())
    assert intake.compare(frame.assign(uts=np.nan, ys=np.nan), reference(), STRENGTH).level == (
        "unsuitable"
    )
    frame.loc[frame.index[:3], "ys"] = 650.0
    result = intake.compare(frame, reference(), STRENGTH)
    assert (result.impossible, result.usable) == (3, 57)


def test_summary_names_the_problems_and_the_limits():
    frame = canonical(reference()).assign(furnace_speed=np.nan)
    result = intake.compare(frame, reference(), STRENGTH)
    matches = {"X": intake.Match("uts", "", "rule")}
    text = " ".join(issues(result, matches))
    assert "Fırın hızı" in text
    assert "X" in text
    assert describe_dataset(result, matches).endswith(CAVEAT)


def ask(answer, headers=("Zugfestigkeit", "Streckgrenze", "Bruchdehnung"), sent=None):
    def respond(request):
        if sent is not None:
            sent.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": json.dumps(answer)}})

    frame = pd.DataFrame({header: [600.0, 610.0] for header in headers})
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        return propose(intake.profile(frame), {"c"}, client)


def test_model_proposals_are_limited_to_fields_that_fit():
    assert ask({"column_1": "uts", "column_2": "ys"}) == {
        "Zugfestigkeit": "uts",
        "Streckgrenze": "ys",
    }
    assert ask({"column_1": "uts", "column_2": "uts"}) == {}  # claimed twice
    assert ask({"column_1": "c", "column_2": "delete everything"}) == {}  # taken, unknown
    assert ask({"column_1": "furnace"}) == {}  # a machine name cannot be a number
    assert ask(["nonsense"]) == {}


def test_model_sees_headers_and_ranges_but_no_cells_or_known_other_properties():
    sent = []
    ask({}, ("Zugfestigkeit",), sent)
    assert sent[0]["format"]["properties"]["column_1"]["enum"][-1] == "none"
    sent.clear()
    frame = pd.DataFrame({"Lot": ["SECRET-1", "SECRET-2"], "Elongation": [10.0, 12.0]})

    def respond(request):
        sent.append(request.content.decode())
        return httpx.Response(200, json={"message": {"content": "{}"}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        propose(intake.profile(frame), set(), client)
    assert "SECRET" not in sent[0]
    assert "Elongation" not in sent[0]


def test_no_local_model_gives_none():
    def refuse(request):
        raise httpx.ConnectError("closed", request=request)

    frame = pd.DataFrame({"X": [1.0, 2.0]})
    with httpx.Client(transport=httpx.MockTransport(refuse)) as client:
        assert propose(intake.profile(frame), set(), client) is None


@pytest.mark.parametrize(
    ("header", "value", "expected"),
    [
        ("Cold reduction (%)", 25.0, 1.3333),
        ("Cold reduction", 25.0, 1.3333),
        ("Sç.Def", 1.33, 1.33),
        ("Cold reduction", 0.3, np.nan),  # a strain or a fraction: the user decides
    ],
)
def test_drawing_is_converted_to_the_company_area_ratio(header, value, expected):
    table = read(f"{header};C\n{value};0.1\n{value};0.2\n")
    result = intake.convert(table.frame, recognised(table))["deformation"].iloc[0]
    assert result == pytest.approx(expected, abs=1e-4, nan_ok=True)


def test_strain_becomes_an_area_ratio_and_impossible_reduction_is_dropped():
    frame = pd.DataFrame({"x": [0.2877, 0.0]})
    strain = {"x": intake.Match("deformation", "ln gerinim", "user")}
    assert intake.convert(frame, strain)["deformation"].round(3).tolist() == [1.333, 1.0]
    full = {"x": intake.Match("deformation", intake.REDUCTION, "user")}
    assert intake.unreadable(pd.DataFrame({"x": [20.0, 100.0]}), full) == {"x": 1}


@pytest.mark.parametrize(
    ("header", "values", "expected"),
    [("V_wt_ppm", (30, 50), 0.003), ("V (ppm)", (1200, 1500), 0.12), ("V wt%", (0.03, 0.05), 0.03)],
)
def test_ppm_is_not_read_as_percent(header, values, expected):
    table = read(f"{header};C\n{values[0]};0.1\n{values[1]};0.2\n")
    assert intake.convert(table.frame, recognised(table))["v"].iloc[0] == pytest.approx(expected)


def test_unreadable_cells_are_counted():
    table = read("UTS (MPa);C\n610 MPa;0.1\n600;0.2\n620;<0.1\n")
    assert intake.unreadable(table.frame, recognised(table)) == {"UTS (MPa)": 1, "C": 1}


@pytest.mark.parametrize(
    "change",
    [
        {"ys": np.nan},
        {"deformation": 25.0, "furnace_temp": 200.0},
        {"uts": 2000.0, "ys": 1500.0},
        {"furnace_temp": [920.0] + [np.nan] * 59},
    ],
)
def test_incomplete_or_unlike_tables_are_not_direct(change):
    frame = canonical(reference()).assign(**change)
    assert intake.compare(frame, reference(), STRENGTH).level != "direct"
