"""Generated S7 records. Exercise the pinned word helpers and real SDK gate, never fit a model."""
import hashlib
import json
import subprocess
import sys
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest
from fidetype.trust import update_hooks

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s7 as m

CMU = {"unit": ["AA"], "two": ["AE"]}
ROW = m.s.Session("fixture", (50, 10, 12), (), "", (tuple(range(1, 50)), tuple(range(10)), tuple(range(12))))
KEYS = m.s.items(7, ROW)


def matrix(i):
    x = np.zeros((5, 41), np.float32)
    x[:, i] = 4
    return x - np.logaddexp.reduce(x, axis=1, keepdims=True)


def stream():
    return tuple(m.Trial(k, 48, "unit two", (2, 1, 3), matrix(2 if j < 69 else 4))
                 for j, k in enumerate(KEYS))


class Guard(m.TrustGuard):
    input_kind = "logits"
    config_id = "fixture"
    audit_text = False

    def __init__(self, config, codec, sheet, decode, audit):
        self.config, self._codec, self.sheet, self._user_decode = config, codec, sheet, decode

    def _decide_quiet(self, lp, scale=None):
        text = self._user_decode(lp)[0]["text"]
        return NS(choices=[text], p_top1=0.99, guard_risk=0.0, action="offer" if scale else "commit")


def decode(lp):
    text = {2: "unit two", 3: "unit", 4: ""}.get(int(lp[0].argmax()), "unit")
    return [dict(text=t) for t in (text, text, "", "a", "b", "c", "d", "e")]


@pytest.fixture
def guard(monkeypatch):
    def calibrate(lps, words, **kw):
        assert len(words) == len(lps) == len(KEYS)
        assert kw["frame_period"] == .08 and kw["null_trials"] == 300 and kw["seed"] == 0
        assert kw["offer_control"] == "warn" and kw["input_scale"] == "log_probs"
        assert kw["stream_texts"] == [m.B.SYMBOL_VOCAB[2] + " " + m.B.SYMBOL_VOCAB[3]] * len(KEYS)
        codec = NS(input_scale="log_probs", vocab=kw["vocab"], to_dict=lambda: {})
        return Guard(NS(policy={"commit_p": .99}), codec, None, kw["decode_fn"], False)

    monkeypatch.setattr(m, "calibrate", calibrate)
    monkeypatch.setattr(m, "TrustGuard", Guard)
    monkeypatch.setattr(update_hooks, "swap_guard", lambda *a, **kw: None)


def test_live_grid_and_phase_isolation(guard):
    calls = []
    def fit(labels, *, lr, steps, seed):
        assert tuple(labels) == KEYS[:24] and set(labels.values()) == {(2, 1, 3)}
        assert steps == 100 and seed == (0, 7, 0, 1)
        visited = []
        calls.append(visited)
        def predict(k):
            visited.append(k)
            return matrix(2 if k in KEYS[24:69] or lr == .0003 else 3)
        return predict

    start, result = m.tune(ROW, stream(), CMU, decode, fit)
    assert calls == [list(KEYS[24:])]*2
    assert result["lr"] == .0003 and result["nightly_steps"] == 150
    assert [(c["edits"], c["words"], c["accepted"]) for c in result["by_lr"]] == [(2, 4, True), (0, 4, True)]
    out = m._reference().guard_out(start, start._user_decode, matrix(2), 5)
    assert out["offered"] == ["unit two", "a", "b", "c", "d"]


def test_broken_fit_falls_back_empty_hypothesis_and_tie(guard):
    _, result = m.tune(ROW, stream(), CMU, decode, lambda *a, **kw: None)
    assert result["lr"] == .0001
    assert all(c["broken"] and not c["accepted"] and c["edits"] == c["words"] == 4 for c in result["by_lr"])


def test_screen_and_no_fit_on_failure(guard, monkeypatch):
    loop = m.GuardedUpdateLoop(lam_init=.9)
    base = dict(action="commit", top1="unit", score=.9, risk=0.)
    assert m._screen(loop, base)
    for change in (dict(action="offer"), dict(top1=""), dict(score=.89), dict(score=np.inf), dict(risk=1.1)):
        assert not m._screen(loop, {**base, **change})
    original = Guard._decide_quiet
    left = iter([True]*44 + [False]*(len(KEYS)-44))
    def decide(self, lp):
        out = original(self, lp)
        out.action = "commit" if next(left) else "offer"
        return out
    monkeypatch.setattr(Guard, "_decide_quiet", decide)
    with pytest.raises(ValueError, match="insufficient calibration"):
        m.tune(ROW, stream(), CMU, decode, None)


@pytest.mark.parametrize("passes", [False, True])
def test_private_screen_before_floor(guard, monkeypatch, passes):
    # Spread 44 commits across partitions. The final item decides the floor.
    flags = (True, False, True) * 22 + (False,) * 4 + (passes,)
    trials = tuple(replace(t, lp=matrix(2 if flag else 4))
                   for t, flag in zip(stream(), flags, strict=True))
    receipts, decoded = [], []
    before = m.s.pre_replay

    def counted(lp):
        decoded.append(int(lp[0].argmax()))
        return decode(lp)

    def check(decisions, count):
        receipt, = receipts
        assert vars(receipt) == dict(keys=KEYS, flags=flags)
        assert receipt.flags is decisions and len(receipt.keys) == count
        assert decoded == [2 if flag else 4 for flag in flags]
        before(decisions, count)

    def fit(*args, **kwargs):
        assert passes and len(receipts) == 1
        return None

    with monkeypatch.context() as patch:
        patch.setattr(m.s, "pre_replay", check)
        with nullcontext() if passes else pytest.raises(ValueError, match="insufficient calibration commits"):
            _, result = m.tune(ROW, trials, CMU, counted, fit, screen_sink=receipts.append)
    assert len(receipts) == 1
    if passes:
        trace = decoded.copy()
        decoded.clear()
        _, baseline = m.tune(ROW, trials, CMU, counted, fit)
        assert decoded == trace and result == baseline and result["start_commits"] == 45
    else:
        assert len(decoded) == len(KEYS)


def test_screen_sink_failure_stops_before_fit(guard):
    def fail(receipt):
        assert sum(receipt.flags) >= m.s.MIN_COMMITS
        raise RuntimeError("receipt failed")

    with pytest.raises(RuntimeError, match="receipt failed"):
        m.tune(ROW, stream(), CMU, decode, lambda *a, **kw: pytest.fail("unexpected fit"), screen_sink=fail)


def test_calibration_refusal_has_no_screen(guard, monkeypatch):
    def refuse(*args, **kwargs):
        raise ValueError("calibration refused")

    monkeypatch.setattr(m, "calibrate", refuse)
    receipts = []
    with pytest.raises(ValueError, match="calibration refused"):
        m.tune(ROW, stream(), CMU, decode, None, screen_sink=receipts.append)
    assert not receipts


def test_rejected_before_calibration(monkeypatch):
    trials = stream()
    monkeypatch.setattr(m, "calibrate", lambda *a, **kw: pytest.fail("unexpected calibration"))
    for bad in (dict(key=(8, "train", 1)), dict(bins=31), dict(lp=matrix(2)[:-1]),
                dict(lp=matrix(2)+1), dict(lp=matrix(2)*np.nan), dict(phones=(3,))):
        with pytest.raises(ValueError):
            m.tune(ROW, (replace(trials[0], **bad), *trials[1:]), CMU, decode, None)


def test_native_crop():
    lp = np.stack([matrix(2), matrix(3)])
    model = lambda x, days: NS(log_softmax=lambda dim: NS(cpu=lambda: NS(numpy=lambda: lp)))
    model.training = False
    a, b = m.native_batch(model, np.zeros((2, 48, 512)), [7, 7], (35, 48), NS(inference_mode=nullcontext))
    assert a.shape == (1, 41) and b.shape == (5, 41) and not np.shares_memory(b, lp)


def test_fresh_day_copied_without_aliasing():
    base = {"day_W": np.broadcast_to(np.arange(7, dtype="f")[:, None, None], (7, 512, 512)),
            "day_b": np.broadcast_to(np.arange(7, dtype="f")[:, None], (7, 512))}
    extended = m.tuning_state(base, NS(cat=np.concatenate))
    for name, value in extended.items():
        assert len(value) == 8 and not np.shares_memory(value, base[name])
        np.testing.assert_array_equal(value[:7], base[name])
        np.testing.assert_array_equal(value[7], value[6])
        value[7] = 0
        assert np.all(value[6] == 6)
    with pytest.raises(ValueError):
        m.tuning_state(extended, NS(cat=np.concatenate))


def test_no_eligible_day_labels_skips_fit(guard):
    trials = tuple(replace(t, bins=40, lp=t.lp[:3]) for t in stream())
    _, result = m.tune(ROW, trials, CMU, decode, None)
    assert all(c["labels"] == 0 and not c["broken"] and c["edits"] == 4 for c in result["by_lr"])


def test_rejected_challenger_never_scores_c(guard, monkeypatch):
    # An infeasible candidate block raises the synthetic guard's threshold.
    monkeypatch.setattr(m.TrustGuardUpdater, "_raised", lambda self, candidate, lam: candidate)
    seen = []
    def predict(key):
        seen.append(key)
        return matrix(3)
    _, result = m.tune(ROW, stream(), CMU, decode, lambda *a, **kw: predict)
    assert seen == list(KEYS[24:69]) * 2
    assert all(not c["accepted"] and not c["broken"] and c["edits"] == 4 for c in result["by_lr"])


def test_pinned_word_route_rejects_setting_drift(monkeypatch):
    settings = dict(lm_weight=1, edit_penalty=12, word_bonus=3)
    monkeypatch.setattr(m, "_word_decoder", lambda assets: NS(wkw=settings, call=decode))
    monkeypatch.setattr(m, "_blob", lambda p: b"def make_decode_fn(dec): return lambda lp: dec.call(lp)")
    before = sys.path[:]
    assert m.word_route({})(matrix(2)) == decode(matrix(2))
    settings["edit_penalty"] = 11
    with pytest.raises(ValueError, match="word route"):
        m.word_route({})
    assert before == sys.path


def test_registered_collate_tensor_lengths():
    class Tensor(np.ndarray):
        def to(self, dev):
            assert dev == "cpu"
            return self

    torch = NS(from_numpy=lambda a: a.view(Tensor), tensor=lambda a, device: np.asarray(a).view(Tensor),
               cat=lambda a: np.concatenate(a).view(Tensor), inference_mode=nullcontext)
    adapter, _ = m.s.sources()
    collate = m._definitions(adapter.frozen_source(), {"collate"}, torch=torch, np=np, DC={"n_in": 512}).collate
    batch = [(7, np.zeros((n, 512), np.float16), np.array([2])) for n in (32, 35, 36, 48)]
    x, sessions, lengths, _, _ = collate(batch, "cpu", False, None)
    assert isinstance(lengths[0], np.integer)
    logits = np.stack([matrix(i) for i in range(len(batch))])

    def model(inputs, days):
        assert inputs is x and days is sessions
        return NS(log_softmax=lambda dim: NS(cpu=lambda: NS(numpy=lambda: logits)))

    model.training = False
    outputs = m.native_batch(model, x, sessions, lengths, torch)
    for i, n in enumerate((1, 1, 2, 5)):
        np.testing.assert_array_equal(outputs[i], logits[i, :n])
    for bad in (lengths.astype(float), lengths.astype(bool), lengths[:, None], lengths - 1, lengths + 1):
        with pytest.raises(ValueError, match="v2 batch"):
            m.native_batch(model, x, sessions, bad, torch)


def generated_resources():
    assets = {"cmudict.dict": b"unit AA\nother AE\n", "eng_tatoeba_word_counts.json": b'{"unit":7,"other":8}',
              "eng_tatoeba_6gram_mkn.npz": b"generated"}
    files = [dict(role="text", name=k, sha256=hashlib.sha256(v).hexdigest()) for k, v in assets.items()]
    return assets, json.dumps(dict(files=files)).encode()


def test_modified_or_missing_resource_stops_before_decode(monkeypatch):
    assets, release = generated_resources()
    monkeypatch.setattr(m, "_blob", lambda p: release)
    for key in assets:
        missing = assets.copy()
        missing.pop(key)
        for bad in (missing, {**assets, key: b"changed"}):
            with pytest.raises(ValueError, match="word resource"):
                m.word_route(bad)


def test_word_route_is_read_only():
    # Keep the irreversible audit hook in a short-lived generated-only interpreter.
    script = """
import sys, os
sys.path.insert(0, sys.argv[1])
from test_s7 import generated_resources, m, NS, np
assets, release = generated_resources()
blob = m._blob
m._blob = lambda p: release if p.endswith('t15-m4-13.json') else blob(p)
def load(file):
    assert file.read() == assets['eng_tatoeba_6gram_mkn.npz']
    return NS(score_sentence=lambda text: -1.)
m.CharNgramLM = NS(load=load)
def deny(event, args):
    if event == 'open' and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_TRUNC | os.O_CREAT):
        raise AssertionError('unexpected write')
    if event in ('os.mkdir', 'os.rename', 'os.remove', 'os.putenv', 'os.unsetenv', 'socket.connect'):
        raise AssertionError(event)
before = dict(os.environ), sys.path[:]
sys.addaudithook(deny)
lp = np.full((5, 41), -20., np.float32)
lp[:, 2] = 0.
assert m.word_route(assets)(lp)[0]['text'] == 'unit'
assert (dict(os.environ), sys.path) == before and 'common' not in sys.modules
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", script, str(Path(__file__).resolve().parent)],
                   cwd=m.s.ROOT, check=True, timeout=20)
