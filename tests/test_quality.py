import pytest

from steelpipe.data.loader import _is_finite_number
from steelpipe.data.quality import CHECKS, quality_flags


def codes(dataset, contract, severity="error"):
    flags = quality_flags(dataset, contract)
    flags = flags[flags["severity"] == severity]
    return set(zip(flags["row_id"], flags["code"], flags["column"], strict=True))


def test_clean_records_have_no_errors(make_dataset, contract, records):
    assert codes(make_dataset(records), contract) == set()


@pytest.mark.parametrize(
    ("column", "value", "code"),
    [
        ("grade", None, "missing_value"),
        ("order_id", "  ", "missing_value"),
        ("c", None, "missing_value"),
        ("uts", "n/a", "unreadable_number"),
        ("mn", True, "unreadable_number"),
        ("furnace_temp", 0, "not_positive"),
        ("furnace_speed", -1, "not_positive"),
        ("cr", -0.01, "negative_element"),
        ("ys", 900, "yield_not_below_tensile"),
        ("v", -1, "negative_element"),
        ("deformation", 0, "not_positive"),
    ],
)
def test_each_defect_is_flagged_once_and_record_is_kept(
    make_dataset, contract, records, column, value, code
):
    records[4][column] = value
    dataset = make_dataset(records)
    assert codes(dataset, contract) == {("r000007", code, column)}
    assert len(dataset.frame) == len(records)


def test_huge_integers_do_not_stop_the_file(make_dataset, records):
    records[4]["uts"] = 10**25  # larger than any numpy integer
    assert make_dataset(records).frame["uts"].iloc[4] == 1e25
    assert not _is_finite_number(10**400)


def test_equal_yield_and_tensile_is_an_error(make_dataset, contract, records):
    records[0]["ys"] = records[0]["uts"]
    assert ("r000003", "yield_not_below_tensile", "ys") in codes(make_dataset(records), contract)


def test_context_is_info_not_error(make_dataset, contract, records):
    records[1]["stock_id"] = records[0]["stock_id"]
    records[2]["cu"] = 0
    dataset = make_dataset(records)
    info = {code for _, code, _ in codes(dataset, contract, "info")}
    assert info == {"duplicate_stock_id", "zero_element", "repeat_inputs"}
    assert codes(dataset, contract) == set()


def test_every_check_has_a_message():
    assert all(check.message and check.severity in ("error", "info") for check in CHECKS.values())
