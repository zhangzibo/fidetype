import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_resume import compare, run


def test_plan_b_resume(tmp_path):
    result = run(tmp_path / "comparison", "cpu")
    assert result["max_abs_difference"] == {"controls": 0.0, "resumed": 0.0}
    assert result["steps"] == len(result["losses"]) == 4
    assert result["pause_step"] == 1 and result["optimizer_slots"] > 1


def test_comparison_checks_bits_and_each_leaf():
    with pytest.raises(ValueError, match="checkpoint.opt"):
        compare({"opt": torch.tensor(0.)}, {"opt": torch.tensor(0.)}, {"opt": torch.tensor(-0.)}, exact=True)
    a = {"weights": torch.tensor([1., 2.]), "losses": [3.0]}
    b = {"weights": torch.tensor([1., 2.5]), "losses": [3.0]}
    compare(a, b, a, exact=False)
    with pytest.raises(ValueError, match="losses"):
        compare(a, b, {**a, "losses": [3.1]}, exact=False)
