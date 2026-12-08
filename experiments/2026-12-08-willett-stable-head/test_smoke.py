import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke


def test_initialization_and_shared_stem():
    torch, e1 = smoke.torch, smoke.e1
    cfg = e1.TrunkCfg(d=8, dilations=(1,))
    sources = {"E": e1.XBody(cfg, "text").state_dict(),
               "I": smoke.f3.i_model(cfg, 512, 41).state_dict()}
    bias = smoke.start_bias([15, 25], [[1, 2], [3, 4]])
    assert bias == round(math.log(97 * 9), 1)
    models = {arm: smoke.target_model(cfg, arm, 70, bias, sources) for arm in "ERI"}
    torch.manual_seed(70)
    original = e1.XBody(cfg, "willett").state_dict()
    for arm, model in models.items():
        for name, tensor in model.state_dict().items():
            if arm == "E" and name.startswith(e1.TRUNK_PREFIXES):
                expected = sources["E"][name]
            elif arm == "I" and name.startswith(("blocks.", "out_norm.")):
                expected = sources["I"][name]
            else:
                expected = original[name].clone()
                if arm in ("R", "I") and name == "head.bias":
                    expected[e1.BLANK] = bias
            assert torch.equal(tensor, expected), (arm, name)


def test_retries_use_train_window_only():
    st = smoke.STABILITY
    prior = 3.0
    ok = smoke.training_record([float("nan")] + [4.0] * 100, prior)
    bad = smoke.training_record([4.0] * 99 + [float("inf")], prior)
    short = smoke.training_record([3.0] * 99, prior)
    assert smoke.f3s.accept([ok], st)["trained"]
    assert smoke.f3s.accept([bad, short], st)["status"] == "need"
    assert smoke.f3s.accept([bad, short, ok], st)["attempt"] == 2
    exhausted = smoke.f3s.accept([short] * 3, st)
    assert not exhausted["trained"] and exhausted["attempt"] == 0
    assert [smoke.f3s.attempt_seed(70, i, st) for i in range(3)] == [70, 1070, 2070]
    with pytest.raises(ValueError):
        smoke.training_record([1.0] * 100, math.nan)


def test_generated_seven_seed_comparison():
    f3 = smoke.f3
    seeds = list(range(70, 77))
    rules = {"bootstrap_n": 10000, "bootstrap_seed": 0, "seed_ci_min_wins": 6,
             "c2_min_cer": 0.75, "c2_min_gap": 0.10, "c2_e_min_individual": 2}
    runs = {}
    for seed in seeds:
        for arm, edits in (("R", 4), ("E", 4 if seed == 70 else 2), ("I", 3)):
            runs[arm, seed] = {"test_edits_final": [edits] * 8, "test_ref": [10] * 8,
                               "test_cer_final": edits / 10}
    pair = f3.pair_rule("E", "R", runs, rules, seeds)
    assert pair["pass"] and pair["n_ci_above_0"] == 6
    runs["E", 71] = runs["R", 71]
    assert not f3.pair_rule("E", "R", runs, rules, seeds)["pass"]
    assert f3.pair_rule("I", "R", runs, rules, seeds)["pass"]
    assert not f3.c2_seed(0.4, [0.74, 0.74, 0.99], rules, 3)["pass"]
    assert f3.c2_seed(0.4, [0.75] * 3, rules, 3)["pass"]
