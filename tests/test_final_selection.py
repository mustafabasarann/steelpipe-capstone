import importlib.util

import numpy as np
import pytest

from steelpipe.data.contract import PROJECT_ROOT


@pytest.fixture(scope="module")
def selection():
    path = PROJECT_ROOT / "scripts" / "final_selection.py"
    spec = importlib.util.spec_from_file_location("final_selection", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("mae", "expected"),
    [
        # Third candidate is never far behind; the others lose 20% in one test.
        ([[10, 10, 10], [10, 12, 10.5], [12, 10, 10.5]], 2),
        # Best in the hard tests, but 6% worse on new orders: not admissible.
        ([[10.6, 10], [10, 14], [10, 14]], 1),
        # Within 0.02 the simpler candidate wins; beyond it the better one.
        ([[10.1, 10], [10, 10], [10, 10]], 0),
        ([[10.3, 10], [10, 10], [10, 10]], 1),
    ],
)
def test_rule_prefers_the_smallest_worst_case(selection, mae, expected):
    assert selection.choose(np.array(mae, dtype=float), selection.FinalSelection()) == expected
