"""Generated SDK identities and four-bin inputs. Only fitting is stubbed."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from itertools import islice, product
import json
from pathlib import Path
import string
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from fidetype.benchmark import tracks

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track import fit, pipeline, prepare, replay, word_guard, word_lm  # noqa: E402
from tools.handwriting_track.test_handwriting_cuts import roster  # noqa: E402,F401


@pytest.fixture(scope="module")
def words():
    tokens = islice(map("".join, product(string.ascii_lowercase, repeat=4)), 49_999)
    return word_lm.counts(["1\ten\ta " + " ".join(tokens)])


@pytest.fixture
def case(roster, words, monkeypatch, request):
    sessions, manifest, train = roster
    pins = dict(train=train, val={}, cal={}, test={})
    payloads, released, seen, rows = {}, [], [], []
    calls = Counter()
    short = set()
    truth = [dict(schema=replay.scorecard.TRUTH_SCHEMA, track="willett-hw")]
    for cut, entry in zip(manifest, prepare._entries(), strict=True):
        r = cut.trial
        name = sessions[r.session_index].name
        local = f"{name}|{cut.index}"
        intended = {"val": "a>#~", "cal": getattr(request, "param", "a")}.get(r.s, "a")
        text = intended.replace(">", " ").replace("~", ".")
        entry["fp"] = tracks.fingerprint("willett-hw", local, f"{text}|4")
        rows.append(replace(cut, trial=replace(r, fp=entry["fp"])))
        x = np.full((4, 192), r.session_index, np.uint8)
        if r.s != "train":
            pins[r.s][r.h] = sha256(x.tobytes()).hexdigest()
        if r.s == "test":
            payloads[r.h] = (r.h, x)
            truth.append(dict(unit=r.h, id=local, group=name, text=text, payload=f"{text}|4"))
        else:
            payloads[r.h] = (name, cut.index, x, intended)
    data = "\n".join(map(json.dumps, truth)).encode()
    monkeypatch.setattr(replay, "_TRUTH", sha256(data).hexdigest())

    def release(role):
        assert role == tuple(pins)[len(released)]
        released.append(role)
        return pins[role]

    def load(role, h):
        assert role == released[-1] and h in pins[role]
        seen.append(h)
        return payloads[h]

    def load_truth():
        assert calls["test"] == 762
        calls["truth"] += 1
        return data

    def infer(raw, session):
        calls[released[-1]] += 1
        assert raw.shape == (4, 192) and raw.dtype == np.uint8
        assert (raw == session).all() or (released[-1] == "test" and not raw.any())
        lp = np.full((4, 98), -12., np.float32)
        lp[:, word_lm.VOCAB.index("a")] = 0
        if released[-1] in short:
            lp = lp[:-1]
        return lp - np.log(np.exp(lp).sum(axis=1, keepdims=True))

    def stub(sessions, manifest, train_pins, load_train, *, run, proceed):
        calls["fit"] += 1
        assert released == ["train"] and proceed(0)
        for h in train_pins:
            load_train(h)
        return infer

    monkeypatch.setattr(fit, "fit", stub)
    kw = dict(sessions=sessions, manifest=tuple(rows), words=words, run=None, pins=release,
              load=load, load_truth=load_truth, proceed=lambda stage, step: True)
    return SimpleNamespace(kw=kw, pins=pins, short=short, payloads=payloads, seen=seen, calls=calls, released=released)


@pytest.mark.parametrize("case", ["a", "b"], indirect=True)
def test_real_guard_and_sealed_replay(case, monkeypatch):
    sdk = Mock(wraps=word_guard.trust.calibrate)
    monkeypatch.setattr(word_guard.trust, "calibrate", sdk)
    out = pipeline.pipeline(**case.kw)
    assert sdk.call_count == 1
    assert case.calls == dict(fit=1, val=62, cal=124, test=762, truth=1)
    assert case.seen == [h for role in ("train", "val", "cal", "test") for h in case.pins[role]]
    val = out["validation"]
    assert (val["n"], val["chars"], val["word_edits"], val["greedy_edits"]) == (62, 248, 186, 186)
    guard, result = out["guard"], out["replay"]
    assert guard["split"] == [31, 47, 46] and guard["ltt_wrong"] == 0
    assert guard["status"] == result["status"]
    assert all(c["n"] == 300 and c["allowed"] == 15 for c in guard["controls"].values())
    real = result["conditions"]["real"]
    assert real["exact"] == real["greedy_exact"] == 254
    if case.payloads[next(iter(case.pins["cal"]))][-1] == "a":
        assert guard["status"] == "refused" and guard["cause"] == "commit"
        assert guard["ltt_commits"] == 46 and guard["controls"]["shuffled"]["n_commit"] == 300
        assert real["commit"] is None and result["controls"]["null_commit"]["status"] == "unavailable"
    else:
        assert guard["status"] == "vacuous" and guard["threshold_infinite"]
        assert guard["threshold"] is None and real["commit"] == 0
    dump = json.dumps(out, allow_nan=False)
    assert not any(key in dump for key in case.seen) and "generated" not in dump


def test_bad_inventory_never_fits(case):
    with pytest.raises(ValueError, match="vocabulary"):
        pipeline.pipeline(**{**case.kw, "words": {"a": 1}})
    assert not case.released
    rows = case.kw["manifest"]
    last = replace(rows[-1], trial=replace(rows[-1].trial, sha256="a" * 64))
    with pytest.raises(ValueError, match="held_pin"):
        pipeline.pipeline(**{**case.kw, "manifest": rows[:-1] + (last,)})
    assert case.released == ["train"] and not case.seen and not case.calls


@pytest.mark.parametrize("role", ["val", "cal", "test"])
def test_truncated_pins_before_any_role_read(case, role):
    case.pins[role].popitem()
    with pytest.raises(ValueError, match="role pins"):
        pipeline.pipeline(**case.kw)
    assert case.released[-1] == role and case.calls[role] == case.calls["truth"] == 0
    assert not set(case.seen).intersection(case.pins[role])


@pytest.mark.parametrize("role,fault", [("val", "index"), ("val", "digest"), ("cal", "length"),
                                       ("cal", "text"), ("cal", "name")])
def test_reject_before_inference(case, role, fault):
    h = next(iter(case.pins[role]))
    name, i, x, text = case.payloads[h]
    case.payloads[h] = (name + "x" if fault == "name" else name, i + (fault == "index"),
                        x[:-1] if fault == "length" else x ^ int(fault == "digest"),
                        text + " " if fault == "text" else text)
    with pytest.raises(ValueError, match="identity|matrix|digest|target"):
        pipeline.pipeline(**case.kw)
    assert case.released[-1] == role and not case.calls[role]


@pytest.mark.parametrize("role,after", [("train", 0), ("val", 61), ("cal", 124), ("test", 761)])
def test_stop_no_later_release_or_partial_result(case, role, after):
    case.kw["proceed"] = lambda stage, step: stage != role or case.calls[role] < after
    with pytest.raises(InterruptedError):
        pipeline.pipeline(**case.kw)
    assert case.calls[role] == after and not case.calls["truth"]
    assert case.released == ([] if role == "train" else list(case.pins)[:list(case.pins).index(role)+1])


@pytest.mark.parametrize("role", ["val", "cal"])
def test_wrong_inference_length_blocks_next_release(case, role):
    case.short.add(role)
    with pytest.raises(ValueError, match="frame count"):
        pipeline.pipeline(**case.kw)
    assert case.released[-1] == role and case.calls[role] == 1


def test_missing_calibration_consumption_stops_before_test(case, monkeypatch):
    monkeypatch.setattr(word_guard, "freeze", lambda rows, load, words: None)
    with pytest.raises(ValueError, match="incomplete role"):
        pipeline.pipeline(**case.kw)
    assert case.released == ["train", "val", "cal"]


def test_authorization_expires_on_last_guard_readout(case, monkeypatch):
    freeze = word_guard.freeze

    def counted(*args):
        report, read = freeze(*args)

        def readout(lp):
            result = read(lp)
            case.calls["readout"] += 1
            return result

        return report, readout

    def proceed(stage, step):
        if stage == "truth":
            pytest.fail("truth authorization attempted after test expired")
        return stage != "test" or case.calls["readout"] < 762

    monkeypatch.setattr(word_guard, "freeze", counted)
    case.kw["proceed"] = proceed
    with pytest.raises(InterruptedError, match="pipeline stopped"):
        pipeline.pipeline(**case.kw)
    assert case.calls["test"] == case.calls["readout"] == 762
    assert case.calls["truth"] == 0
