"""Command line entry point. Commands on company data print aggregates only."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path

import numpy as np

from steelpipe import __version__
from steelpipe.data.contract import DataError, load_contract
from steelpipe.data.groups import group_ids, identical_input_ids
from steelpipe.data.loader import load_company
from steelpipe.data.quality import quality_flags
from steelpipe.environment import runtime_versions
from steelpipe.evaluation.experiment import load_config, run_experiment
from steelpipe.evaluation.splits import (
    SPLITS_PATH,
    build_manifest,
    iter_splits,
    load_manifest,
    write_manifest,
)


def _env(_: argparse.Namespace) -> int:
    versions = runtime_versions()
    for name, found in versions.items():
        print(f"{name:<14}{found or 'MISSING'}")
    return 0 if all(versions.values()) else 1


def _data_check(_: argparse.Namespace) -> int:
    contract = load_contract()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    repeats = identical_input_ids(frame, contract).value_counts()
    print(f"records        {len(frame)}")
    print(f"orders         {frame['order_id'].nunique()}")
    print(f"grades         {frame['grade'].nunique()}")
    print(f"groups         {groups.nunique()} (largest {groups.value_counts().max()})")
    print(f"repeat inputs  {(repeats > 1).sum()} sets, {repeats[repeats > 1].sum()} records")
    flags = quality_flags(dataset, contract)
    counts = flags.groupby(["severity", "code"])["row_id"].nunique()
    print("flagged records:" if len(counts) else "flagged records: none")
    for (severity, code), count in counts.items():
        print(f"  {severity:<6}{code:<26}{count}")
    return 1 if (flags["severity"] == "error").any() else 0


def _data_splits(args: argparse.Namespace) -> int:
    contract = load_contract()
    dataset = load_company(contract)
    frame, groups = dataset.frame, group_ids(dataset.frame, contract)
    if args.create:
        write_manifest(build_manifest(groups, frame["grade"], dataset.sha256))
        print(
            f"created; freeze with SPLITS_SHA256 = {sha256(SPLITS_PATH.read_bytes()).hexdigest()}"
        )
        return 0
    manifest = load_manifest(groups, dataset.sha256)
    inputs = identical_input_ids(frame, contract).to_numpy()
    orders, grades = frame["order_id"].to_numpy(), frame["grade"].to_numpy()
    print(f"{SPLITS_PATH.name}: {manifest['records']} records, {manifest['groups']} groups")
    for scheme in ("grouped", "random"):
        splits = list(iter_splits(manifest, scheme))
        sizes = [len(split.test) for split in splits]
        print(f"{scheme}: {len(splits)} splits, test size {min(sizes)}-{max(sizes)}")
        for label, key in (("order", orders), ("inputs", inputs), ("grade", grades)):
            seen = [np.isin(key[split.test], key[split.train]).mean() for split in splits]
            print(f"  test records whose {label} is also in training: {np.mean(seen):.1%}")
    return 0


def _experiment(args: argparse.Namespace) -> int:
    contract = load_contract()
    config = load_config(args.config)
    dataset = load_company(contract)
    manifest = load_manifest(group_ids(dataset.frame, contract), dataset.sha256)
    record = run_experiment(config, dataset, contract, manifest)
    print(f"{config.name}: {record['seconds']} s")
    for target, result in record["summary"].items():
        print(f"\n{target}   {'MAE':>16}{'RMSE':>16}{'R2':>16}")
        for name, values in result["models"].items() if "models" in result else result.items():
            if "interval_95" in values:
                cells = [
                    f"{values[m]:.{d}f} [{values['interval_95'][m][0]:.{d}f},"
                    f"{values['interval_95'][m][1]:.{d}f}]"
                    for m, d in (("mae", 1), ("rmse", 1), ("r2", 2))
                ]
            else:
                cells = [
                    f"{values[m]['mean']:.{d}f} sd {values[m]['sd']:.{d}f}"
                    for m, d in (("mae", 2), ("rmse", 2), ("r2", 3))
                ]
            print(f"{name:<14}" + "".join(f"{cell:>20}" for cell in cells))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="steelpipe")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    env = commands.add_parser("env", help="show runtime versions, fail if a package is missing")
    env.set_defaults(handler=_env)
    check = commands.add_parser("data-check", help="verify the company workbook, print totals")
    check.set_defaults(handler=_data_check)
    splits = commands.add_parser("data-splits", help="verify the stored evaluation splits")
    splits.add_argument("--create", action="store_true", help="write them once, never replace")
    splits.set_defaults(handler=_data_splits)
    experiment = commands.add_parser("experiment", help="run a declared experiment once")
    experiment.add_argument("config", type=Path)
    experiment.set_defaults(handler=_experiment)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except (DataError, FileExistsError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
