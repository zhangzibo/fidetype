"""Opt-in generated CPU check. Run only in a masked single-thread torch process."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "experiments"
F3 = EXP / "2026-11-25-f3-small-data-falcon"


def _isolated(path, names, **env):
    # Compile only the unchanged frozen definitions, without trainer imports.
    tree = ast.parse(path.read_text(encoding="utf8"))
    tree.body = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    assert {n.name for n in tree.body} == set(names)
    ns = dict(env, __name__=__name__, dataclass=dataclass)
    exec(compile(tree, path.name, "exec"), ns)
    return SimpleNamespace(**{k: ns[k] for k in names})


def _pins(state):
    return {k: sha256(memoryview(t.detach().numpy()).cast("B")).hexdigest() for k, t in state.items()}


def main():
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise RuntimeError("CPU masks required")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1 or not __debug__):
        raise RuntimeError("use the isolated single-thread CPU check environment")
    sys.path.insert(0, str(ROOT))
    from tools.f3_outcomes.session_target import init_target

    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    ed = _isolated(EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py",
                   ("ModelCfg", "CRT", "CausalBlock", "RingEncoder"), N_EL=16, N_CH=32, N_BANDS=12, **deps)
    e1 = _isolated(EXP / "2026-11-19-p15-08-e1-cross-body/e1.py", ("TrunkCfg",))
    e1.BLANK = 0
    frozen = _isolated(F3 / "f3s.py", ("Net", "SessionLayers", "blank_bias", "init_target"), ED=ed, e1=e1, **deps)
    cfg = json.loads((F3 / "config.json").read_text(encoding="utf8"))
    cfg["sources"] = {}
    trunk = dict(cfg["trunk"], dilations=tuple(cfg["trunk"]["dilations"]))
    env = SimpleNamespace(cfg=cfg, trunk=e1.TrunkCfg(**trunk), device="cpu")
    assert env.trunk == e1.TrunkCfg()

    def scratch(env, arm, seed, n_sess):
        assert arm == "R" and n_sess == 5 and env.cfg["sources"] == {}
        return frozen.init_target(env, arm, seed, n_sess)

    f3 = SimpleNamespace(e1=e1, init_target=scratch)
    torch.manual_seed(0)
    state = ed.CRT(ed.ModelCfg(), torch.zeros(32, 12), torch.ones(32, 12)).state_dict()
    # Make even constant initializers distinguishable from the scratch model.
    for value in state.values():
        value.add_(0.125)
    pins = _pins(state)
    source_ptrs = {v.data_ptr() for v in state.values()}
    heads = set()
    for seed in range(60, 65):
        for attempt in range(3):
            expected = frozen.init_target(env, "R", seed + cfg["stability"]["reseed_offset"] * attempt, 5)
            fresh = _pins(expected.state_dict())
            del expected
            before = torch.get_rng_state()
            r = init_target("R", seed, attempt, f3=f3)
            assert type(r) is frozen.Net and _pins(r.state_dict()) == fresh
            assert r.head.bias[0] == 9.6 and r.adapters.h2.drop.p == 0.1
            assert torch.equal(r.adapters.h2.W, torch.eye(192).repeat(5, 1, 1))
            assert torch.equal(r.adapters.h2.b, torch.zeros(5, 192))
            assert r.p_in.h2.weight.shape == (512, 192) and len(r.blocks) == 8
            heads.add(fresh["head.weight"])
            for arm in ("E0", "E"):
                model = init_target(arm, seed, attempt, f3=f3, source=state, pins=pins)
                assert type(model) is frozen.Net and model.training
                assert all(p.requires_grad and p.grad is None for p in model.parameters())
                ptrs = {p.data_ptr() for p in model.parameters()}
                assert ptrs.isdisjoint(source_ptrs) and ptrs.isdisjoint(p.data_ptr() for p in r.parameters())
                copied = ("blocks.", "out_norm.") + (("head.",) if arm == "E" else ())
                assert _pins(model.state_dict()) == {k: pins[k] if k.startswith(copied) else v
                                                     for k, v in fresh.items()}
                if arm == "E0":
                    assert torch.equal(model.head.weight, r.head.weight) and torch.equal(model.head.bias, r.head.bias)
                else:
                    assert torch.equal(model.head.bias, state["head.bias"]) and model.head.bias[0] != 9.6
                with torch.no_grad():
                    model.head.bias.zero_()
                    model.blocks[0].norm.weight.zero_()
                del model
            assert torch.equal(before, torch.get_rng_state()) and _pins(r.state_dict()) == fresh
            del r
    assert len(heads) == 15 and _pins(state) == pins

    rejected = 0

    def refuse(arm, seed=60, attempt=0, **kw):
        nonlocal rejected
        try:
            init_target(arm, seed, attempt, f3=f3, **kw)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("invalid target accepted")

    for args in [("X-R",), ("R", 59), ("R", 65), ("R", 60.0), ("R", 60, True),
                 ("R", 60, -1), ("R", 60, 3), ("E",), ("E0",)]:
        refuse(*args)
    refuse("R", source=state)
    refuse("R", pins=pins)
    refuse("E", source=state, pins=dict(pins, extra="a" * 64))
    refuse("E0", source=state, pins={k: v for k, v in pins.items() if k != "head.bias"})
    refuse("E0", source=state, pins={**pins, "left.proj.bias": "b" * 64})
    refuse("E", source={**state, "out_norm.weight": torch.ones(512)}, pins=pins)
    for key, tensor in [("mean", torch.zeros(32, 12)), ("std", torch.zeros(1, 1, 32, 12).double()),
                        ("right.conv.bias", torch.full((32,), float("inf"))),
                        ("head.bias", torch.full((98,), float("nan"))),
                        ("blocks.0.norm.weight", torch.ones(511)), ("session.weight", torch.eye(32)),
                        ("optimizer", torch.ones(1)), ("head.weight", None)]:
        changed = dict(state)
        if tensor is None:
            del changed[key]
        else:
            changed[key] = tensor
        refuse("E0", source=changed, pins=_pins(changed))
    print(f"PASS: 45 targets, {len(heads)} distinct scratch heads, {len(state)} CRT tensors, {rejected} refusals")


if __name__ == "__main__":
    main()
