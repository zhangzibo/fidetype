"""Generated P11 evidence only. No recordings, checkpoints or persisted rows."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
with patch.object(sys, "path", [str(ROOT), str(ROOT / "src"), *sys.path]):
    from tools.decoder_usefulness import update as U

    fixture = runpy.run_path(str(ROOT / "experiments/2026-11-16-p15-06-halluc-bound/test_p11_bound.py"))
B = fixture["B"]


def logits(word):
    vocab = B.emg.key_ctc_vocab()
    x = np.full((23, len(vocab)), -10., dtype=np.float32)
    x[:, 0] = 0
    for i, c in enumerate(word):
        x[2 + 5*i, vocab.index(c)] = 8.
    return x - np.logaddexp.reduce(x, axis=1, keepdims=True)


@pytest.fixture(scope="module")
def generated():
    return _generated()


def _generated(unchanged=(), checks_per_user=12, distinct=False):
    original = fixture["packet"].__wrapped__()
    users = original["splits"]["test_users"]
    checks = {original["splits"]["personal"][u]["test"][0] for u in users[4:]}
    roster = {}
    streams = []
    for arm in ("old", "new"):
        weights = {u: sha256((arm + u).encode()).hexdigest() for u in users}
        if arm == "new":
            for i in unchanged:
                weights[users[i]] = streams[0].weights[users[i]]
        stream = U.Stream(weights, {}, {}, {}, {})
        for session, export in original["exports"].items():
            first, = export.prompts
            weight = weights[users[first["i"]]]
            held = first["split"] == "test"
            n = 1 if held else checks_per_user if session in checks else 6
            if distinct and held and first["i"] < 4:
                n = 2
            header = json.loads(export.jsonl.splitlines()[0])
            header["meta"]["decoder.weights_sha256"] = weight
            events, prompts = [header], []
            x = logits("b_a" if held else "a_b")
            if held and distinct:
                x = logits("c_a" if arm == "new" and first["i"] not in unchanged else "d_a")
            for i in range(n):
                unit = first["unit"].split("#")[0] + f"#{i}"
                row = dict(first, unit=unit, prompt_index=i, lo=23*i, hi=23*i+3, end=23*i+23)
                prompts.append(row)
                tick = 73*i
                events.extend(dict(type="frame", t=(tick+k)/100, log_probs=f.tolist())
                              for k, f in enumerate(x))
                events.append(dict(type="segment_end", unit="utterance", t=(tick+22)/100))
                if not held and (arm == "new" or session not in checks):
                    stream.shuffled[unit], stream.control_receipts[unit] = fixture["fixture_control"](row, weight)
            raw = "\n".join(map(json.dumps, [*events, dict(type="end")])).encode()
            stream.exports[session] = B.reader.Export(raw, tuple(prompts))
            stream.bindings[session] = dict(sha256=sha256(raw).hexdigest(), n_frames=23*n,
                                            units=[r["unit"] for r in prompts])
            roster.setdefault(session, deepcopy(tuple(prompts)))
        streams.append(stream)
    return dict(incumbent=streams[0], candidate=streams[1], roster=roster,
                splits=original["splits"], track_roles=original["track_roles"],
                session_owners=original["session_owners"], check_sessions=checks)


def test_real_sdk_transition(generated, monkeypatch):
    windows = B.reader._windows
    roles = []

    def observe(export, session, role, *args):
        roles.append(role)
        return windows(export, session, role, *args)

    propose = U.TrustGuardUpdater.propose

    def gate(*args, **kwargs):
        assert roles == ["val"]*16
        outcome = propose(*args, **kwargs)
        roles.append("decided")
        return outcome

    monkeypatch.setattr(B.reader, "_windows", observe)
    monkeypatch.setattr(U.TrustGuardUpdater, "propose", gate)
    out = U.replay(p11=B, **generated)
    assert roles[16:] == ["decided"] + ["test"]*16
    assert out["accepted"] and out["config_changed"]
    assert out["calibration_items"] == 24 and out["paired"]["n"] == 48
    for name, count in (("incumbent_controls", 24), ("candidate_controls", 24), ("check_controls", 48)):
        controls = out[name]
        assert controls["user"]["n"] == count and all(c["passed"] for c in controls.values())
        assert controls["uniform"]["n"] == controls["shuffled"]["n"] == 300
    for name in ("baseline", "post_update"):
        row = out[name]
        assert row["items"] == row["offer"] + row["withhold"] == 8
        assert row["zero_commits"] and row["precision"] is None
    payload = json.dumps(out, allow_nan=False)
    assert "a_b" not in payload and not any(s in payload for s in generated["roster"])
    assert not any(unit in payload for unit in generated["candidate"].shuffled)


@pytest.fixture(scope="module")
def guards():
    # Tiny real SDK configurations. Only the decision responses are scripted
    # below to force failure paths through the real hook, controls and loop.
    x = logits("a_b")[2:13:5]
    return [U._calibrate([x]*24, ["a_b"]*24, [np.full_like(x, -np.log(x.shape[1]))]*24,
                         [c*64]) for c in "ab"]


@pytest.mark.parametrize("failure", ["incorrect", "null", "calibration"])
def test_guard_preserved(generated, guards, monkeypatch, failure):
    from fidetype.trust.dropin import ControlResult

    original, proposed = guards

    def calibrate(xs, labels, nulls, weights):
        assert len(xs) == len(nulls) == 24 and labels == ["a_b"]*24
        if weights[0] in generated["incumbent"].weights.values():
            return original
        if failure == "calibration":
            controls = [*proposed.sheet.controls[:2], ControlResult("user", "", 24, 24, 1)]
            raise U.trust.NullControlError("generated", controls)
        return proposed

    def decision(self, x, scale=None):
        # All check outputs from the bad decoder are wrong, or all of its
        # null outputs commit. The incumbent is correct only on the check.
        text = "ba" if self is proposed and failure == "incorrect" else "a_b"
        return SimpleNamespace(action="commit", text=text, choices=(text,), p_top1=1., guard_risk=0.)

    monkeypatch.setattr(U, "_calibrate", calibrate)
    monkeypatch.setattr(U.TrustGuard, "_decide_quiet", decision)
    out = U.replay(p11=B, **generated)
    assert not out["accepted"] and not out["config_changed"]
    assert out["post_update"] == out["baseline"]
    assert out["baseline"]["wrong_commits"] == out["baseline"]["commit"] == 8
    assert out["baseline"]["precision"] == 0.
    assert out["coverage"]["applied_decoders"] == out["coverage"]["applied_held_items"] == 0
    if failure == "incorrect":
        assert out["paired"]["refused"] and out["paired"]["worse"] == 48
        assert out["paired"]["incumbent_wrong"] == 0
    elif failure == "null":
        assert not out["paired"]["refused"] and out["block_commits"] == 48
        assert not out["check_controls"]["user"]["passed"]
    else:
        assert out["paired"] is out["check_controls"] is None
        assert not out["candidate_controls"]["user"]["passed"]


@pytest.mark.parametrize("issue", ["role", "train", "held", "check_size", "position", "order",
                                    "reference", "weights", "stream", "missing", "control", "substitution"])
def test_reject_before_calibration(generated, monkeypatch, issue):
    args = deepcopy(generated)
    stream = args["candidate"]
    session = sorted(args["check_sessions"])[0]
    rows = stream.exports[session].prompts
    key = rows[0]["unit"]
    binding = stream.bindings[session]
    if issue == "role":
        args["track_roles"][session] = "test"
    elif issue == "train":
        args["splits"]["generic_train"].append(session)
    elif issue == "held":
        args["check_sessions"].add(next(s for s, r in args["track_roles"].items() if r == "test"))
    elif issue == "check_size":
        args["check_sessions"].remove(session)
    elif issue == "position":
        rows[1]["lo"] -= 1
    elif issue == "order":
        binding["units"].reverse()
    elif issue == "reference":
        rows[0]["codes"] = "KeyB Space KeyA"
    elif issue == "weights":
        stream.weights[args["splits"]["test_users"][rows[0]["i"]]] = "f"*64
    elif issue == "stream":
        binding["sha256"] = "f"*64
    elif issue == "missing":
        del stream.shuffled[key]
    elif issue == "control":
        stream.shuffled[key][:] = logits("a_b")
    else:
        stream.control_receipts[key] = stream.control_receipts[rows[1]["unit"]]
    monkeypatch.setattr(U, "_calibrate", lambda *a: pytest.fail("reached calibration"))
    with pytest.raises(ValueError):
        U.replay(p11=B, **args)


@pytest.mark.parametrize("unchanged,checks_per_user", [((), 12), ((0, 4), 16)])
def test_only_changed_checked_decoders_switch(guards, monkeypatch, unchanged, checks_per_user):
    args = _generated(unchanged, checks_per_user, distinct=True)
    configs = iter(guards)
    monkeypatch.setattr(U, "_calibrate", lambda *a: next(configs))
    vocab = B.emg.key_ctc_vocab()

    def decision(self, x, scale=None):
        # Only held streams carry these two markers. A crossed stream/guard
        # combination is invalid even if its aggregate score would match.
        marker = vocab[x[2].argmax()]
        if x[2].max() > -.01 and marker in ("c", "d"):
            assert (self.config_id != guards[0].config_id) == (marker == "c")
            if marker == "c":
                return SimpleNamespace(action="commit", text="b_a")
            return SimpleNamespace(action="offer", text=None)
        return SimpleNamespace(action="withhold", choices=(), p_top1=0., guard_risk=0.)

    monkeypatch.setattr(U.TrustGuard, "_decide_quiet", decision)
    out = U.replay(p11=B, **args)
    assert out["accepted"] and out["config_changed"]
    assert out["paired"]["n"] == out["check_controls"]["user"]["n"] == 48
    switched = 3 if unchanged else 4
    assert out["coverage"] == dict(changed_decoders=8-len(unchanged), paired_decoders=switched,
                                   applied_decoders=switched, paired_check_items=48, held_items=12,
                                   changed_held_items=9 if unchanged else 12,
                                   paired_held_items=switched, applied_held_items=switched)
    assert out["baseline"]["offer"] == 12 and out["baseline"]["zero_commits"]
    assert out["post_update"]["commit"] == switched and out["post_update"]["precision"] == 1.
    assert out["post_update"]["offer"] == 12 - switched


@pytest.mark.parametrize("unchanged,n,paired", [(range(4, 8), 12, 0), ((4,), 12, 3),
                                                 (range(8), 12, 0), ((), 11, 4)])
def test_no_padding_with_unchanged_checks(guards, monkeypatch, unchanged, n, paired):
    args = _generated(unchanged, n)
    monkeypatch.setattr(U, "_calibrate", lambda *a: guards[0])
    monkeypatch.setattr(U.TrustGuardUpdater, "propose", lambda *a, **kw: pytest.fail("short block"))
    out = U.replay(p11=B, **args)
    assert not out["accepted"] and not out["config_changed"]
    assert out["coverage"]["changed_decoders"] == 8 - len(unchanged)
    assert out["coverage"]["paired_decoders"] == paired
    assert out["insufficient_check"]
    assert out["coverage"]["paired_check_items"] == n * paired
    assert out["coverage"]["applied_decoders"] == out["coverage"]["applied_held_items"] == 0
    assert out["paired"] is out["check_controls"] is None
    assert out["post_update"] == out["baseline"]


@pytest.mark.parametrize("missing", [False, True])
def test_missing_or_empty_check_session(generated, monkeypatch, missing):
    args = deepcopy(generated)
    session = sorted(args["check_sessions"])[0]
    if missing:
        del args["candidate"].exports[session]
    else:
        args["roster"][session] = ()
    monkeypatch.setattr(U, "_calibrate", lambda *a: pytest.fail("incomplete evidence"))
    with pytest.raises(ValueError):
        U.replay(p11=B, **args)
