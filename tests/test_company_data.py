"""Acceptance on the real workbook. Asserts totals only and never shows records."""

import pytest

from steelpipe.data.contract import LOCAL_PATH
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import load_company
from steelpipe.data.quality import quality_flags
from steelpipe.evaluation.splits import build_manifest, load_manifest

pytestmark = [
    pytest.mark.company,
    pytest.mark.skipif(not LOCAL_PATH.is_file(), reason="company workbook is not configured"),
]


def test_totals_match_phase_0_and_splits_are_reproducible(contract):
    dataset = load_company(contract)
    groups = group_ids(dataset.frame, contract)
    totals = (
        len(dataset.frame),
        dataset.frame["order_id"].nunique(),
        dataset.frame["grade"].nunique(),
        groups.nunique(),
        int(groups.value_counts().max()),
    )
    assert totals == (833, 142, 25, 130, 52)
    errors = int((quality_flags(dataset, contract)["severity"] == "error").sum())
    assert errors == 0
    stored = load_manifest(groups, dataset.sha256)
    same = stored == build_manifest(groups, dataset.frame["grade"], dataset.sha256)
    assert same
