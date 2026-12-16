import json
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from steelpipe.data.contract import DataError
from steelpipe.data.groups import chemistry_group_ids, group_ids, identical_input_ids
from steelpipe.evaluation.splits import (
    SPLITS_PATH,
    SPLITS_SHA256,
    build_manifest,
    grouped_folds,
    iter_splits,
    load_manifest,
    write_manifest,
)

SHA = "0" * 64


def test_shared_order_or_inputs_connect_records_in_a_chain(make_dataset, contract, records):
    # order 0 -- same inputs -- order 1 -- same inputs -- order 2: one group of 12 records
    for left, right in ((3, 4), (7, 8)):
        for name in contract.inputs:
            records[right][name] = records[left][name]
    groups = group_ids(make_dataset(records).frame, contract)
    assert len(set(groups.iloc[:12])) == 1
    assert groups.nunique() == 8
    assert groups.iloc[0] == "gr000003"


def test_chemistry_groups_also_join_the_same_melt(make_dataset, contract, records):
    for name in ("grade", "c"):
        records[8][name] = records[0][name]  # same chemistry as record 0, other process and order
    records[8]["furnace_temp"] = 880
    frame = make_dataset(records).frame
    assert group_ids(frame, contract).iloc[0] != group_ids(frame, contract).iloc[8]
    larger = chemistry_group_ids(frame, contract)
    assert larger.iloc[0] == larger.iloc[8]


def test_missing_order_does_not_connect_unrelated_records(make_dataset, contract, records):
    for number in (0, 1, 8, 9):
        records[number]["order_id"] = None
    groups = group_ids(make_dataset(records).frame, contract)
    assert groups.iloc[0] == groups.iloc[1]  # still identical inputs
    assert groups.iloc[0] != groups.iloc[8]


def test_blank_inputs_compare_equal(make_dataset, contract, records):
    records[0]["si"] = records[1]["si"] = None
    ids = identical_input_ids(make_dataset(records).frame, contract)
    assert ids.iloc[0] == ids.iloc[1]


def make_groups(sizes):
    labels = np.repeat([f"g{number}" for number in range(len(sizes))], sizes)
    return pd.Series(labels, index=[f"r{number}" for number in range(len(labels))])


def make_grades(groups):
    """Grade A for even-numbered groups, B for odd ones."""
    return groups.map(lambda name: "AB"[int(name[1:]) % 2])


def test_folds_keep_groups_whole_balance_grades_and_are_reproducible():
    groups = make_groups([20, 11, 7, *[3] * 30, *[1] * 12])
    grades = make_grades(groups)
    folds = grouped_folds(groups, grades, 5, seed=3)
    assert pd.Series(folds, index=groups.index).groupby(groups).nunique().eq(1).all()
    share = (grades == "A").groupby(folds).mean()
    assert len(share) == 5
    # A typical group of 3 is about a tenth of a 28-record fold.
    assert (share - (grades == "A").mean()).abs().max() < 0.1
    assert (folds == grouped_folds(groups, grades, 5, seed=3)).all()
    assert (folds != grouped_folds(groups, grades, 5, seed=4)).any()


def test_too_few_groups_is_an_error():
    with pytest.raises(DataError, match="at least 5 groups"):
        grouped_folds(make_groups([5, 5]), make_grades(make_groups([5, 5])), 5, seed=0)


@pytest.fixture
def stored(tmp_path):
    groups = make_groups([4] * 30)
    path = tmp_path / "splits.json"
    write_manifest(build_manifest(groups, make_grades(groups), SHA), path)
    return groups, path


def test_stored_splits_partition_the_data(stored):
    groups, path = stored
    manifest = load_manifest(groups, SHA, path, pinned=None)
    grouped = list(iter_splits(manifest, "grouped"))
    assert len(grouped) == 50
    assert len(set(manifest["grouped"])) == 10
    values = groups.to_numpy()
    for split in grouped:
        assert not set(values[split.train]) & set(values[split.test])
        assert len(split.train) + len(split.test) == len(groups)
    for repeat in range(10):
        tested = np.concatenate([s.test for s in grouped if s.repeat == repeat])
        assert sorted(tested) == list(range(len(groups)))


def test_random_splits_reproduce_the_historical_experiment(stored):
    groups, path = stored
    splits = list(iter_splits(load_manifest(groups, SHA, path, pinned=None), "random"))
    assert len(splits) == 100
    for seed in (0, 1, 99):
        train, test = train_test_split(np.arange(120), test_size=0.2, random_state=seed)
        assert splits[seed].test.tolist() == sorted(test)
        assert splits[seed].train.tolist() == sorted(train)


def test_any_edit_of_the_frozen_file_is_rejected(stored):
    groups, path = stored
    with pytest.raises(DataError, match="frozen protocol"):
        load_manifest(groups, SHA, path, pinned="f" * 64)


def test_committed_protocol_file_is_frozen():
    assert sha256(SPLITS_PATH.read_bytes()).hexdigest() == SPLITS_SHA256


def test_stored_splits_are_never_overwritten(stored):
    groups, path = stored
    with pytest.raises(FileExistsError):
        write_manifest(build_manifest(groups, make_grades(groups), SHA), path)


def test_splits_for_other_data_or_groups_are_rejected(stored):
    groups, path = stored
    with pytest.raises(DataError, match="different data"):
        load_manifest(groups, "1" * 64, path, pinned=None)
    with pytest.raises(DataError, match="different data"):
        load_manifest(groups.replace("g0", "g1"), SHA, path, pinned=None)


def test_tampered_split_that_divides_a_group_is_rejected(stored):
    groups, path = stored
    manifest = json.loads(path.read_text(encoding="utf-8"))
    first = manifest["grouped"][0]
    manifest["grouped"][0] = str((int(first[0]) + 1) % 5) + first[1:]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(DataError, match="divides a group"):
        load_manifest(groups, SHA, path, pinned=None)
