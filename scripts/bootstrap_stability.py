"""How many bootstrap draws give stable intervals? Evidence for docs/decisions/0008.

Uses only stored predictions of one grouped experiment; trains nothing, prints aggregates.
"""

import sys

import numpy as np

from steelpipe.data.contract import load_contract
from steelpipe.data.groups import group_ids
from steelpipe.data.loader import load_company
from steelpipe.evaluation.experiment import load_predictions, prediction_matrix
from steelpipe.evaluation.metrics import group_bootstrap, interval

PAIRS = (("ys", "grade_mean", "ridge"), ("ys", "ridge", "xgboost"), ("uts", "lightgbm", "xgboost"))
STUDIES = ((2_000, 100), (20_000, 50), (200_000, 10))  # draws, seeds
TOLERANCE = 0.01  # Monte Carlo SD of a bound as a share of the interval width


def main(experiment: str) -> None:
    contract = load_contract()
    dataset = load_company(contract)
    frame = dataset.frame
    groups = group_ids(frame, contract).to_numpy()
    found = load_predictions(experiment, dataset.sha256)
    models = list(dict.fromkeys(found["model"]))
    cells = found.groupby("model")[["repeat", "fold", "position", "target"]]
    tested = {name: set(map(tuple, part.to_numpy().tolist())) for name, part in cells}
    print(
        "all models tested on identical records:", len({frozenset(v) for v in tested.values()}) == 1
    )
    print("predictions per model:", {name: len(tested[name]) for name in models})
    print(
        f"{'pair':<30}{'metric':<6}{'draws':>8}{'low':>9}{'high':>8}{'SD low':>9}{'SD/width':>10}"
    )
    for target, first, second in PAIRS:
        truth = frame[target].to_numpy()
        pair = [prediction_matrix(found, target, name) for name in (first, second)]
        for draws, seeds in STUDIES:
            bounds = {"mae": [], "rmse": []}
            for seed in range(1000, 1000 + seeds):
                a, b = (group_bootstrap(truth, matrix, groups, draws, seed) for matrix in pair)
                for metric, values in bounds.items():
                    values.append(interval(a[metric] - b[metric]))
            for metric, values in bounds.items():
                low, high = np.mean(values, axis=0)
                spread = np.std(values, axis=0, ddof=1)
                share = spread.max() / (high - low)
                verdict = "stable" if share <= TOLERANCE else ""
                print(
                    f"{target + ' ' + first + ' - ' + second:<30}{metric:<6}{draws:>8}"
                    f"{low:>9.3f}{high:>8.3f}{spread[0]:>9.4f}{share:>10.2%} {verdict}"
                )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "0002-reference-grouped")
