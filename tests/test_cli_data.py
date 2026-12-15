"""The data commands must signal defects and never print identifiers."""

from hashlib import sha256

import pytest

from steelpipe import cli
from steelpipe.data.groups import group_ids
from steelpipe.evaluation import splits


@pytest.fixture
def use_dataset(monkeypatch, make_dataset):
    def use(records):
        dataset = make_dataset(records)
        monkeypatch.setattr(cli, "load_company", lambda contract: dataset)
        return dataset

    return use


def assert_private(output):
    assert "ORD-" not in output
    assert "STK-" not in output
    assert "r0000" not in output


def test_data_check_passes_clean_data_and_fails_on_defects(use_dataset, records, capsys):
    use_dataset(records)
    assert cli.main(["data-check"]) == 0
    records[0]["ys"] = 900
    use_dataset(records)
    assert cli.main(["data-check"]) == 1
    output = capsys.readouterr().out
    assert "yield_not_below_tensile" in output
    assert_private(output)


def test_data_splits_reports_overlap_without_identifiers(
    use_dataset, records, contract, monkeypatch, capsys, tmp_path
):
    dataset = use_dataset(records)
    groups = group_ids(dataset.frame, contract)
    path = tmp_path / "splits.json"
    splits.write_manifest(
        splits.build_manifest(groups, dataset.frame["grade"], dataset.sha256), path
    )
    pinned = sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(
        cli, "load_manifest", lambda g, sha: splits.load_manifest(g, sha, path, pinned)
    )
    assert cli.main(["data-splits"]) == 0
    output = capsys.readouterr().out
    grouped = output.split("grouped:")[1].split("random:")[0]
    assert "order is also in training: 0.0%" in grouped
    assert_private(output)
