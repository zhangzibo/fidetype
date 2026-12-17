"""Generated fixtures only. No local data or benchmark submissions."""
from collections import Counter
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

M = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("run.py"))))


def example(text):
    p = np.full((len(text), 31), 1e-6)
    for i, ch in enumerate(text):
        p[i, M.W.VOCAB.index(ch)] = .55
        if ch == "b":
            p[i, 0] = .44
    return M.W.char_stream(p, np.arange(len(text)) * .1)


def test_tokens():
    assert M.counts(["1\ten\tB a b.", "2\ten\tc!", "3\ten\ta b."], 2) == {"a": 2, "b.": 2}


def test_fixed_slots_and_unknowns():
    decode = M.decoder({"aa": 200, "ab": 1})
    rows = M.frames(example("  ab  z "))
    nb = decode(rows)
    assert [w for w, _ in nb] == ["aa z", "ab z"]
    assert nb[0][1] - nb[1][1] == pytest.approx(np.log(.44/.55) + .4*np.log(201/2))
    rows[1::2] = 0
    assert decode(rows) == nb
    assert decode(M.frames(example(" "))) == []
    assert decode(M.frames(example("bb")))[0][0] == "bb"


def test_controls():
    st = example("abcdef")
    a = M.condition(st, "shuffled", "key")
    b = M.condition(st, "zeros", "key")
    expected = np.random.default_rng(0x2c70e12b).permutation(6)
    np.testing.assert_allclose(a.log_probs, st.log_probs[expected], atol=1e-6)
    np.testing.assert_allclose(b.log_probs, -np.log(31))
    np.testing.assert_array_equal(a.frame_times, st.frame_times)
    assert M.W.greedy_text(st) == "abcdef"


def test_changes_and_actual_commit():
    c = Counter()
    M.add(c, "ab", "aa", "ab", SimpleNamespace(action="withhold"))
    assert M.summarize(c)["error_among_commits"] is None
    M.add(c, "aa", "aa", "ab", SimpleNamespace(action="commit", text="aa"))
    M.add(c, "aa", "bb", "aa", SimpleNamespace(action="commit", text="ab"))
    s = M.summarize(c)
    assert (s["gains"], s["losses"], s["wrong"], s["chars"]) == (2, 1, 1, 6)
    assert s["error_among_commits"] == .5


@pytest.mark.parametrize("refuse", [True, False])
def test_generated_guard(monkeypatch, refuse):
    original = M.trust.calibrate
    monkeypatch.setattr(M.trust, "calibrate", lambda *a, **kw: original(*a, null_trials=3, **kw))
    x = M.frames(example("ab" if refuse else "aa"))
    decode = M.decoder({"aa": 200})
    texts = ["aa", "ab", "aa"]*65 if refuse else ["bb"]*195
    guard, report = M.freeze([x]*195, texts, decode)
    assert report["split"] == [49, 73, 73]
    top, decision = M.entry(guard, x, decode)
    assert top == "aa"
    if refuse:
        assert report["status"] == "refused" and report["cause"] == "commit"
        assert any(c["commits"] > c["allowed"] for c in report["controls"])
        assert guard is decision is None
        c = Counter()
        M.add(c, "aa", "ab", top, decision)
        row = M.summarize(c)
        assert row["gains"] == 1
        assert all(row[k] is None for k in ("wrong", "commit", "coverage", "wrong_rate",
                                            "offer", "withhold", "error_among_commits"))
    else:
        assert report["status"] == "vacuous"
        assert decision.action == guard.decide(x).action
