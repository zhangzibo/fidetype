"""Generated inputs only. Exercise the public personal guard and gated updater."""

from dataclasses import replace
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.trust.update_hooks import TrustGuardUpdater


spec = importlib.util.spec_from_file_location("m413_personal", Path(__file__).with_name("m413_personal.py"))
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


def partition(split, n, seed):
    rng = np.random.default_rng(seed)
    matrices, words, phones, keys = [], [], [], []
    for i in range(n):
        symbol = 2 + i % 3
        x = rng.normal(size=(4, len(adapter.SYMBOL_VOCAB))).astype(np.float32)
        x[:, symbol] += 4
        x -= np.logaddexp.reduce(x, axis=1, keepdims=True)
        matrices.append(x)
        words.append(("red", "green", "blue")[i % 3])
        phones.append(adapter.SYMBOL_VOCAB[symbol])
        keys.append(f"day{i // 50}|{split}|{i % 50}|L0")
    return adapter.Partition("T15", "a" * 64, tuple(matrices), tuple(words), tuple(phones), tuple(keys))


def readout(x):
    scores = x[:, 2:5].mean(axis=0)
    return [{"text": ("red", "green", "blue")[i], "score": float(scores[i])}
            for i in np.argsort(-scores)]


def settings(select, held):
    return dict(session_order=("day0", "day1"), select_keys=select.keys, held_keys=held.keys,
                checkpoint_sha256="a" * 64, decode_fn=readout, initial_count=24, n_recal=20, seed=7)


def test_real_controller_uses_only_earlier_select_labels(monkeypatch):
    select = partition("val_select", 93, 1)
    held = partition("val_eval", 4, 2)
    constructor = adapter.PersonalTrust.from_calibration.__func__
    propose = TrustGuardUpdater.propose_calibration
    blocks = []

    def scheduled(cls, *args, **kwargs):
        # A scheduled SDK proposal exercises the gate deterministically in this fixture.
        return constructor(cls, *args, **kwargs, recalibrate_every=1)

    def inspect_block(self, cal_inputs, cal_texts, check_inputs, check_texts, **kw):
        assert list(map(id, cal_inputs)) == list(map(id, select.matrices[24:44]))
        assert list(map(id, check_inputs)) == list(map(id, select.matrices[44:92]))
        assert list(cal_texts) == list(select.words[24:44])
        assert list(check_texts) == list(select.words[44:92])
        assert kw["stream_texts"] == list(select.phones[24:44])
        blocks.append(kw["session"])
        return propose(self, cal_inputs, cal_texts, check_inputs, check_texts, **kw)

    monkeypatch.setattr(adapter.PersonalTrust, "from_calibration", classmethod(scheduled))
    monkeypatch.setattr(TrustGuardUpdater, "propose_calibration", inspect_block)
    result = adapter.replay(select, held, arm="drift", **settings(select, held))
    assert blocks == [1]
    assert result["proposals"][0]["after_select_position"] == 91
    assert result["accepted"] + result["rejected"] == 1
    assert result["check_labels_spent"] == 48 and result["recal_fit_labels_spent"] == 20
    assert result["selection_replay"]["items"] == 69
    assert result["participant"] == "T15" and result["held_by_session_rank"][0] == result["held"]
    assert result["held"]["items"] == 4
    assert sum(result["held"][k] for k in ("commits", "offers", "withholds")) == 4


def test_abstentions_and_zero_commit_denominators():
    c = adapter.Counts()
    for action in ("offer", "withhold"):
        c.observe(SimpleNamespace(action=action), "key")
    assert c.report()["precision"] is None
    for text in (" KEY ", "other"):
        c.observe(SimpleNamespace(action="commit", text=text), "key")
    r = c.report()
    assert (r["wrong_commit_rate"], r["precision"], r["coverage"]) == (0.25, 0.5, 0.5)
    assert r["cp95"] == adapter.clopper_pearson(1, 4)


@pytest.mark.parametrize("arm", ["static", "drift_guard_risk"])
def test_held_decisions_never_supply_feedback(monkeypatch, arm):
    select, held = partition("val_select", 25, 1), partition("val_eval", 3, 2)
    # Canonical SIL between two phone symbols is a valid frame-fit reference.
    select = replace(select, phones=("a b", *select.phones[1:]))
    feedback = adapter.PersonalTrust.feedback
    labels = []

    def record_feedback(controller, decision, truth):
        labels.append(truth)
        return feedback(controller, decision, truth)

    monkeypatch.setattr(adapter.PersonalTrust, "feedback", record_feedback)
    result = adapter.replay(select, held, arm=arm, **settings(select, held))
    assert labels == ([] if arm == "static" else [select.words[-1]])
    assert result["held"]["items"] == 3 and result["proposals"] == []


@pytest.mark.parametrize("decode_fn", [None, "decoder-name"])
def test_word_decoder_required_before_fit(monkeypatch, decode_fn):
    select, held = partition("val_select", 25, 1), partition("val_eval", 3, 2)
    kw = settings(select, held)
    kw["decode_fn"] = decode_fn
    monkeypatch.setattr(adapter.PersonalTrust, "from_calibration", lambda *a, **kw: pytest.fail("early fit"))
    with pytest.raises(ValueError, match="callable M4-13 word decoder"):
        adapter.replay(select, held, arm="static", **kw)


@pytest.mark.parametrize("split", ["select", "held"])
@pytest.mark.parametrize("phones", ["", "   ", "a?", "a<blank>b", " a", "a ", "a  b", "a\tb"])
def test_reject_noncanonical_phone_reference_before_fit(monkeypatch, split, phones):
    select, held = partition("val_select", 25, 1), partition("val_eval", 3, 2)
    if split == "select":
        select = replace(select, phones=(*select.phones[:-1], phones))
    else:
        held = replace(held, phones=(*held.phones[:-1], phones))
    monkeypatch.setattr(adapter.PersonalTrust, "from_calibration", lambda *a, **kw: pytest.fail("early fit"))
    with pytest.raises(ValueError, match="invalid phoneme-symbol reference"):
        adapter.replay(select, held, arm="drift", **settings(select, held))


@pytest.mark.parametrize("defect", ["checkpoint", "user", "split", "order", "duplicate", "missing", "truth"])
def test_reject_before_fit(defect, monkeypatch):
    select, held = partition("val_select", 25, 1), partition("val_eval", 3, 2)
    kw = settings(select, held)
    if defect == "checkpoint":
        held = replace(held, checkpoint_sha256="b" * 64)
    elif defect == "user":
        held = replace(held, participant="day0")
    elif defect in ("split", "order", "duplicate"):
        keys = {"split": select.keys[:3], "order": held.keys[::-1],
                "duplicate": (held.keys[0], held.keys[0], held.keys[2])}[defect]
        held = replace(held, keys=keys)
        kw["held_keys"] = keys
    elif defect == "missing":
        held = replace(held, keys=held.keys[:-1])
    else:
        held = replace(held, words=(*held.words[:-1], None))
    monkeypatch.setattr(adapter.PersonalTrust, "from_calibration", lambda *a, **kw: pytest.fail("early fit"))
    with pytest.raises(ValueError):
        adapter.replay(select, held, arm="drift", **kw)
