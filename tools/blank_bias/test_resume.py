"""Generated validation-only F3 continuation with a two-parameter CPU model."""
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import time
from types import SimpleNamespace as NS

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.blank_bias import capture, evidence, resume  # noqa: E402
from tools.blank_bias.test_capture import case, controls, definitions, export, tmp_path  # noqa: E402,F401
from tools.blank_bias.test_evidence import complete  # noqa: E402,F401

IDENTITY = resume.Identity("1" * 64, "2" * 64, "3" * 64)


@dataclass
class Tiny:
    width: int = 3


class Head(torch.nn.Linear):
    def forward(self, x, ds, sess):
        return super().forward(x).log_softmax(-1)


@pytest.fixture
def worker(case):
    c = case
    c.env.trunk = Tiny()
    c.receipts, c.draws, c.skips = [], [], {1, 101, 137, 499}
    c.dest = c.env.out / c.slot["dir"]
    base = controls.BASE.parent / "2026-11-19-p15-08-e1-cross-body"
    r8 = definitions(base / "run.py", {"atomic_save", "make_optim", "Paused"}, torch=torch, Path=Path)
    e1 = definitions(base / "e1.py", {"lr_at", "save_json"}, math=math, Path=Path, json=json)
    e1.BLANK, e1.decode, e1.pooled_cer = 0, c.f3.e1.decode, c.f3.e1.pooled_cer

    def init(env, arm, seed, n, bias):
        torch.manual_seed(seed)
        return Head(1, env.trunk.width)

    def collate(rows):
        n = len(rows)
        return dict(sess=np.zeros(n, np.int64), x=np.ones((n, 4, 1), np.float32),
                    lengths=np.full(n, 4), targets=np.ones((n, 1), np.int64), target_lengths=np.ones(n, np.int64))

    def pack(pool, lengths, maximum, rng):
        c.draws.append((torch.initial_seed(), int(rng.integers(2**32))))
        return pool[:1]

    def loss(*args, **kw):
        c.calls += 1
        if c.calls in c.skips:
            return None
        return torch.nn.functional.ctc_loss(*args, **kw)

    e1.pack_batch, e1.collate = pack, collate
    e1.augment_w = lambda x, lengths, aug, gen: x + torch.rand(x.shape, generator=gen)
    ed = definitions(base.parent / "2026-11-16-p11-01-emg-decoder/emgdec.py",
                     {"greedy", "levenshtein"}, Sequence=Sequence, np=np, BLANK=0)

    def greedy(lp):
        c.greedy += 1
        return ed.greedy(lp)

    c.f3 = definitions(
        controls.BASE / "f3s.py",
        {"target_run", "train_loop", "evaluate", "attempt_seed", "attempt_dir", "trained_rule",
         "blank_bias", "licence"},
        Env=object, Net=Head, Path=Path, nn=torch.nn, torch=torch, time=time, math=math, np=np,
        e1=e1, ED=NS(greedy=greedy, levenshtein=ed.levenshtein), F=NS(ctc_loss=loss), R8=r8, init_target=init,
        norm_stats=lambda *_: (np.zeros(1), np.ones(1)), prior_loss=lambda *_: 1.,
        aug_cfg=lambda cfg: None, normalise=lambda x, *_: x)

    def run(pins=None, stop=None, identity=IDENTITY):
        c.env.stop_requested = lambda: c.calls == stop
        return capture.capture(c.env, c.slot, f3=c.f3, controls=controls, identity=identity,
                               publish=c.receipts.append, resume_from=pins)

    c.run = run
    return c


@pytest.fixture
def paused(worker):
    with pytest.raises(worker.f3.R8.Paused):
        worker.run(stop=137)
    assert worker.calls == 137 and worker.receipts[0].step == 137 and not worker.greedy
    return worker


def test_exact_continuation(paused, complete):
    c = paused
    first, = c.receipts
    original = (c.dest / "steps-137.json").read_bytes()
    with pytest.raises(c.f3.R8.Paused):
        c.run(first, stop=200)
    second = c.receipts[-1]
    with pytest.raises(ValueError):
        c.run(first)
    assert c.calls == 200
    assert (c.dest / "spent-137").read_bytes() == first.evidence.encode()
    assert (c.dest / "steps-137.json").read_bytes() == original
    actual = c.run(second)
    assert c.calls == 500 and c.greedy == 30 and actual.result["skipped"] == 4
    with pytest.raises(ValueError):
        c.run(second)
    draws, c.draws, c.calls, c.greedy = c.draws, [], 0, 0
    c.env.out = c.env.out / "baseline"
    c.env.out.mkdir()
    expected = capture.capture(c.env, c.slot, f3=c.f3, controls=controls)
    assert (c.dest / "steps-137.json").read_bytes() == original
    assert (c.dest / "spent-200").read_bytes() == second.evidence.encode()
    assert sha256((c.dest / "steps-200.json").read_bytes()).hexdigest() == second.evidence
    assert draws == c.draws and len(draws) == 500
    assert actual == expected

    def weights(root):
        return torch.load(root / "final.pt", weights_only=True)["model"]
    a, b = weights(c.dest), weights(c.env.out / c.slot["dir"])
    assert all(torch.equal(a[k], b[k]) for k in a)
    grid, _ = complete

    def project(item):
        return evidence.project((item, *grid[1:]), c.env.h2, controls=controls, f3=c.f3)
    assert project(actual) == project(expected)


def test_missing_or_changed_authority(paused):
    c = paused
    pins, = c.receipts
    with pytest.raises(ValueError, match="already exists"):
        c.run()
    for name in ("inputs", "environment", "trainer"):
        with pytest.raises(ValueError):
            c.run(pins, identity=replace(IDENTITY, **{name: "4" * 64}))
    for name in ("binding", "checkpoint", "evidence"):
        with pytest.raises(ValueError):
            c.run(replace(pins, **{name: "4" * 64}))
    for step in (False, 0, 136, 500):
        with pytest.raises(ValueError):
            c.run(replace(pins, step=step))
    c.env.roles["test_last"] = 9
    with pytest.raises(ValueError):
        c.run(pins)
    c.env.roles["test_last"] = 10
    c.env.cfg["target"]["clip"] = 2
    with pytest.raises(ValueError):
        c.run(pins)
    c.env.cfg["target"]["clip"] = 1.
    c.env.h2.x20[0] = c.env.h2.x20[0] + 1
    with pytest.raises(ValueError):
        c.run(pins)
    assert c.calls == 137 and not c.greedy


def test_forbidden_files_and_changes(paused):
    c = paused
    pins, = c.receipts
    for name in ("DONE.json", "result.json", "final.pt", "unknown"):
        p = c.dest / name
        p.touch()
        with pytest.raises(ValueError):
            c.run(pins)
        p.unlink()
    for name in ("steps-137.json", "latest.pt", "licence.json"):
        p = c.dest / name
        raw = p.read_bytes()
        p.write_bytes(b"{}")
        with pytest.raises(ValueError):
            c.run(pins)
        p.write_bytes(raw)
    assert c.calls == 137 and not c.greedy


def test_inconsistent_pinned_state(paused):
    c = paused
    pins, = c.receipts
    path, evidence_path = c.dest / "latest.pt", c.dest / "steps-137.json"
    original = torch.load(path, weights_only=True)
    history = json.loads(evidence_path.read_bytes())
    for field in ("recent", "block", "curve", "skipped", "step", "model", "moment", "updates", "lr"):
        ck = deepcopy(original)
        state = ck["opt"]["state"][0]
        if field in ("recent", "block", "curve"):
            ck[field].pop()
        elif field in ("step", "skipped"):
            ck[field] -= 1
        elif field == "model":
            ck["model"]["weight"].fill_(math.nan)
        elif field == "moment":
            state["exp_avg_sq"].fill_(-1.)
        elif field == "updates":
            state["step"] -= 1
        else:
            ck["opt"]["param_groups"][0]["lr"] = 1.
        torch.save(ck, path)
        history[1] = sha256(path.read_bytes()).hexdigest()
        evidence_path.write_bytes(resume._json(history))
        changed = replace(pins, checkpoint=history[1], evidence=sha256(evidence_path.read_bytes()).hexdigest())
        with pytest.raises(ValueError):
            c.run(changed)
        assert c.calls == 137 and not c.greedy


def test_spent_after_aborted_continuation(paused):
    c = paused
    pins, = c.receipts
    original = (c.dest / "steps-137.json").read_bytes()

    def fail(*args, **kwargs):
        raise InterruptedError

    c.f3.F.ctc_loss = fail
    with pytest.raises(InterruptedError):
        c.run(pins)
    assert (c.dest / "spent-137").read_bytes() == pins.evidence.encode()
    assert (c.dest / "steps-137.json").read_bytes() == original
    with pytest.raises(ValueError, match="spent"):
        c.run(pins)
    assert c.calls == 137 and len(c.receipts) == 1


def test_last_step_pause_is_not_a_resume(worker):
    with pytest.raises(worker.f3.R8.Paused):
        worker.run(stop=500)
    assert worker.calls == 500 and worker.greedy == 0 and not worker.receipts
    with pytest.raises(ValueError, match="already exists"):
        worker.run()


def test_all_skipped_block(worker):
    c = worker
    c.skips = set(range(1, 101))
    with pytest.raises(c.f3.R8.Paused):
        c.run(stop=100)
    item = c.run(c.receipts[0])
    assert item.result["skipped"] == 100 and math.isnan(item.result["loss_curve"][0][1])
    assert len(item.steps) == 500 and c.calls == 500 and c.greedy == 30


def test_late_replacement_before_first_step(paused):
    c = paused

    def changed(_):
        (c.dest / "latest.pt").write_bytes(b"changed")

    c.env.log = changed
    with pytest.raises(ValueError, match="changed checkpoint"):
        c.run(c.receipts[0])
    assert c.calls == 137 and not c.greedy


@pytest.mark.parametrize("continuing", [False, True])
def test_checkpoint_swapped_during_pause_log(worker, continuing):
    c = worker
    first = c.slot
    c.slot = list(controls.schedule("bias"))[4]
    assert c.slot["seed"] != first["seed"]
    with pytest.raises(c.f3.R8.Paused):
        c.run(stop=12)
    other = (c.env.out / c.slot["dir"] / "latest.pt").read_bytes()
    c.slot, c.calls = first, 0
    prior = None
    if continuing:
        with pytest.raises(c.f3.R8.Paused):
            c.run(stop=7)
        prior = c.receipts[-1]
    before = c.receipts.copy()
    original = c.f3.R8.atomic_save
    globals_before = c.f3.train_loop.__globals__.copy()

    def swap(line):
        if "pause/stop file:" in line:
            assert c.f3.train_loop.__globals__ == globals_before and c.f3.R8.atomic_save is original
            path = c.dest / "latest.pt"
            assert path.read_bytes() != other
            path.write_bytes(other)

    c.env.log = swap
    with pytest.raises(ValueError, match="changed checkpoint"):
        c.run(prior, stop=12)
    assert c.receipts == before and not (c.dest / "steps-12.json").exists()
    assert c.calls == 12 and c.greedy == 0


def test_bfloat16_counter_cannot_resume_at_256(worker):
    c = worker
    c.skips.clear()
    with pytest.raises(c.f3.R8.Paused):
        c.run(stop=256)
    path, evidence_path = c.dest / "latest.pt", c.dest / "steps-256.json"
    ck = torch.load(path, weights_only=True)
    for state in ck["opt"]["state"].values():
        assert state["step"].dtype == torch.float32 and state["step"].item() == 256
        state["step"] = state["step"].bfloat16()
    torch.save(ck, path)
    history = json.loads(evidence_path.read_bytes())
    history[1] = sha256(path.read_bytes()).hexdigest()
    evidence_path.write_bytes(resume._json(history))
    pins = replace(c.receipts[0], checkpoint=history[1], evidence=sha256(evidence_path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="wrong AdamW step"):
        c.run(pins)
    assert c.calls == 256 and not c.greedy and not (c.dest / "spent-256").exists()
