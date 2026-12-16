from hashlib import sha256
from io import BytesIO

import pytest
from openpyxl import load_workbook

from steelpipe.data.contract import DataError, company_workbook_path
from steelpipe.data.loader import load_company, parse_workbook


def pinned(contract, content, rows):
    return contract.model_copy(
        update={"sha256": sha256(content).hexdigest(), "expected_rows": rows}
    )


def test_identifiers_are_not_model_inputs(contract):
    assert len(contract.inputs) == 14
    assert not {"order_id", "stock_id", "straightener", "uts", "ys"} & set(contract.inputs)


def test_headers_map_to_the_right_meaning(contract):
    expected = {
        "Sipariş": "order_id", "Stok no": "stock_id", "Sac kalite": "grade",
        "C": "c", "Mn": "mn", "Si": "si", "Cr": "cr", "Mo": "mo", "V": "v", "Ni": "ni", "Cu": "cu",
        "Sç.Def": "deformation", "Tav Fırını": "furnace", "Fırın Sıc.": "furnace_temp",
        "Fırın Hız": "furnace_speed", "Soğuk Çek. Mak.": "draw_machine",
        "Doğrultma Mak.": "straightener", "Çekme (Mpa)": "uts", "Akma (Mpa)": "ys",
    }  # fmt: skip
    assert {column.source: column.name for column in contract.columns} == expected


def test_loads_pinned_workbook_without_changing_it(tmp_path, contract, make_workbook, records):
    content = make_workbook(records)
    path = tmp_path / "book.xlsx"
    path.write_bytes(content)
    dataset = load_company(pinned(contract, content, len(records)), path)
    assert path.read_bytes() == content
    assert dataset.frame.index[0] == "r000003"  # title and header occupy Excel rows 1-2
    assert dataset.frame["furnace_temp"].dtype == float
    assert dataset.frame["uts"].iloc[5] == pytest.approx(records[5]["uts"])


def test_rejects_changed_content(tmp_path, contract, make_workbook, records):
    path = tmp_path / "book.xlsx"
    path.write_bytes(make_workbook(records))
    with pytest.raises(DataError, match="SHA-256"):
        load_company(contract, path)


def test_rejects_wrong_record_count(tmp_path, contract, make_workbook, records):
    content = make_workbook(records)
    path = tmp_path / "book.xlsx"
    path.write_bytes(content)
    with pytest.raises(DataError, match="expected 41 records, found 40"):
        load_company(pinned(contract, content, 41), path)


def test_rejects_renamed_reordered_or_missing_headers(contract, make_workbook, records):
    headers = contract.headers
    for wrong in (headers[::-1], ["X", *headers[1:]], headers[:-1]):
        with pytest.raises(DataError, match="headers"):
            parse_workbook(make_workbook(records, wrong), contract)


@pytest.mark.parametrize("content", [b"", b"not a workbook"])
def test_rejects_unreadable_file(contract, content):
    with pytest.raises(DataError, match="readable XLSX"):
        parse_workbook(content, contract)


def test_rejects_second_sheet_with_data(contract, make_workbook, records):
    book = load_workbook(BytesIO(make_workbook(records)))
    book.create_sheet("Empty")
    buffer = BytesIO()
    book.save(buffer)
    assert len(parse_workbook(buffer.getvalue(), contract).frame) == len(records)
    book["Empty"].append(["more data"])
    buffer = BytesIO()
    book.save(buffer)
    with pytest.raises(DataError, match="single worksheet"):
        parse_workbook(buffer.getvalue(), contract)


def test_rejects_workbook_without_records(contract, make_workbook):
    with pytest.raises(DataError, match="no records"):
        parse_workbook(make_workbook([]), contract)


def test_blank_line_is_skipped_and_row_numbers_stay_true(make_dataset, records):
    blank = dict.fromkeys(records[0])
    dataset = make_dataset([records[0], blank, records[1]])
    assert dataset.frame.index.tolist() == ["r000003", "r000005"]


def test_missing_local_configuration_is_explained(tmp_path):
    path = tmp_path / "data.local.toml"
    with pytest.raises(DataError, match="configs/data.toml"):
        company_workbook_path(path)
    path.write_text('workbook = "C:\\Users\\x.xlsx"', encoding="utf-8")
    with pytest.raises(DataError, match="single quotes"):
        company_workbook_path(path)
