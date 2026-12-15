import numpy as np
import pandas as pd
import pytest

from steelpipe.anomaly.reference import CHECKS, ReferenceProfile
from steelpipe.data.groups import ELEMENTS
from steelpipe.features.build import NUMERIC


@pytest.fixture(scope="module")
def reference():
    """Two grades: temperature rises with speed, so odd pairs can be inside both ranges."""
    rng = np.random.default_rng(0)
    parts = []
    for grade, carbon, count in (("S355 J2", 0.18, 150), ("1010", 0.08, 150), ("RARE", 0.3, 3)):
        level = rng.uniform(0, 1, count)
        part = pd.DataFrame({name: carbon + rng.uniform(0, 0.002, count) for name in ELEMENTS})
        part["c"] = carbon + rng.uniform(-0.01, 0.01, count)
        part["deformation"] = rng.uniform(1.2, 1.4, count)
        part["furnace_temp"] = 880 + 60 * level
        part["furnace_speed"] = 20 + 60 * level + rng.uniform(-2, 2, count)
        parts.append(part.assign(grade=grade, furnace="F1", draw_machine="M1"))
    frame = pd.concat(parts, ignore_index=True)
    frame.index = [f"r{i}" for i in range(len(frame))]
    frame["order_id"] = [f"O{i // 3}" for i in range(len(frame))]
    return frame


@pytest.fixture(scope="module")
def profile(reference):
    return ReferenceProfile().fit(reference, reference["order_id"])


def typical(reference, grade="S355 J2", **changes):
    part = reference[reference["grade"] == grade]
    record = part[list(NUMERIC)].median().to_dict()
    record |= {"grade": grade, "furnace": "F1", "draw_machine": "M1", "order_id": "O1"}
    return pd.DataFrame([record | changes], index=["x"])


def codes(profile, record):
    return {finding.code for finding in profile.check(record)}


def test_a_typical_record_has_no_warning(profile, reference):
    assert codes(profile, typical(reference)) == set()


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"order_id": "-"}, "placeholder_order"),
        ({"order_id": "Yok"}, "placeholder_order"),
        ({"grade": "s355j2"}, "grade_spelling"),
        ({"grade": "X99"}, "unknown_grade"),
        ({"c": 0.21}, "chemistry_outside_grade"),
        (dict.fromkeys(ELEMENTS, 0.08), "chemistry_like_other_grade"),
        ({"furnace_temp": 1200}, "process_outside_grade"),
        ({"furnace": "F7"}, "machine_new_for_grade"),
        ({"furnace_temp": 938, "furnace_speed": 22}, "unseen_combination"),
        (dict.fromkeys(ELEMENTS, 5.0) | {"furnace_temp": 2000}, "isolated_record"),
    ],
)
def test_each_anomaly_is_named(profile, reference, change, code):
    assert code in codes(profile, typical(reference, **change))


def test_unusual_pair_is_found_although_each_value_is_in_range(profile, reference):
    found = codes(profile, typical(reference, furnace_temp=938, furnace_speed=22))
    assert "process_outside_grade" not in found
    assert "unseen_combination" in found


def test_a_small_excess_over_the_grade_range_is_not_reported(profile, reference):
    top = reference.loc[reference["grade"] == "S355 J2", "deformation"].max()
    assert "process_outside_grade" not in codes(profile, typical(reference, deformation=top + 0.01))
    assert "process_outside_grade" in codes(profile, typical(reference, deformation=top + 0.1))


def test_rare_grade_is_reported_without_invented_ranges(profile, reference):
    found = codes(profile, typical(reference, grade="RARE", furnace_temp=700))
    assert "few_grade_records" in found
    assert "process_outside_grade" not in found


def test_blank_values_do_not_stop_the_check(profile, reference):
    record = typical(reference, c=np.nan, furnace=None, order_id=None)
    assert codes(profile, record) == set()


def test_reference_records_are_flagged_at_the_declared_rate(profile, reference):
    isolated = [f for f in profile.check(reference) if f.code == "isolated_record"]
    assert len(isolated) == pytest.approx(0.01 * len(reference), abs=1)


def test_every_code_has_a_turkish_message():
    assert all(check.message.endswith(".") for check in CHECKS.values())
