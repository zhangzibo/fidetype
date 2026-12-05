"""Word cap of prefix commits (``max_commit_words``; 1 = commit the first word only).

The cap lives inside the existing prefix commit path: ``COMMIT_UNITS`` does not change, and a capped commit
is an ordinary prefix commit for :mod:`fidetype.commits`. Synthetic data only (the guards of
tools/trust_core/make_vectors.py). Shared vectors: sdk/rust/tests/trust_core/*-cap1.json (Rust trust core)
and the ``cap1-*`` events of sdk/typescript/test/commit-extent-vectors.json (TypeScript ``commitExtent``).
"""

from __future__ import annotations

import importlib.util
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from fidetype.commits import commit_extent, describe_commit, is_prefix_commit
from fidetype.trust import TrustGuard, load
from fidetype.trust.commit_score import COMMIT_UNITS, check_max_commit_words, longest_prefix

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("trust_core_vectors_cap", ROOT / "tools" / "trust_core" / "make_vectors.py")
mv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mv)

RUST = ROOT / "sdk" / "rust" / "tests" / "trust_core"
TS_VECTORS = ROOT / "sdk" / "typescript" / "test" / "commit-extent-vectors.json"
EVENT_KEYS = ("type", "action", "is_final", "shown", "commit_unit", "max_commit_words", "n_words_committed",
              "n_words_top1", "complete")


@pytest.fixture(scope="module")
def guards():
    return dict(mv.guards())


@pytest.fixture()
def prefix_guard(guards):
    g = guards["learned-prefix"]
    g.max_commit_words = None
    g.audit_log.clear()
    yield g
    g.max_commit_words = None
    g.audit_log.clear()


def _inputs():
    rng = np.random.default_rng(7)
    return mv.edge_cases() + mv.cap_edge_cases() + [mv.random_nbest(rng) for _ in range(60)]


def _top_words(r) -> list[str]:
    return r.event["input"]["candidates"][0]["text"].split() if r.event.get("input", {}).get("candidates") else []


# --- helpers -------------------------------------------------------------------------------------------


def test_commit_units_unchanged():
    assert COMMIT_UNITS == ("sentence", "prefix")


def test_longest_prefix_cap():
    s = [0.95, 0.9, 0.85, 0.2]
    assert longest_prefix(s, 0.8) == 3
    assert longest_prefix(s, 0.8, None) == 3
    assert longest_prefix(s, 0.8, 1) == 1
    assert longest_prefix(s, 0.8, 2) == 2
    assert longest_prefix(s, 0.8, 99) == 3
    assert longest_prefix(s, 0.99, 1) == 0  # the cap never makes a commit: s_1 < threshold
    assert longest_prefix([], 0.5, 1) == 0
    assert longest_prefix([0.9], 0.9, 1) == 1  # >= threshold
    assert longest_prefix([float("nan")], 0.5, 1) == longest_prefix([float("nan")], 0.5)


@pytest.mark.parametrize("bad", [0, -1, True, False, 1.0, 1.5, "1", float("nan"), float("inf"), [1], {"n": 1}])
def test_invalid_cap_refused(bad):
    with pytest.raises(ValueError, match="max_commit_words"):
        check_max_commit_words(bad)
    with pytest.raises(ValueError, match="max_commit_words"):
        longest_prefix([0.9], 0.5, bad)


def test_valid_cap_values():
    assert check_max_commit_words(None) is None
    assert check_max_commit_words(1) == 1
    assert check_max_commit_words(np.int64(3)) == 3
    assert type(check_max_commit_words(np.int64(3))) is int


# --- the guard -----------------------------------------------------------------------------------------


def test_cap_off_is_unchanged(guards, prefix_guard):
    """Cap None (default) gives the decisions of the committed vector file, with no new event key."""
    data = json.loads((RUST / "learned-prefix.json").read_text(encoding="utf-8"))
    assert prefix_guard.max_commit_words is None
    for c in data["cases"]:
        r = prefix_guard.decide(c["nbest"])
        got = mv._expect(r)
        for k in ("action", "raw_action", "text", "choices", "n_words_committed", "complete"):
            assert got[k] == c["expect"][k], (c["id"], k)
        if c["expect"]["commit_score"] is not None:
            assert got["commit_score"] == pytest.approx(c["expect"]["commit_score"], abs=1e-12)
        assert "max_commit_words" not in r.event
        assert ", cap " not in r.reason


def test_large_cap_equals_no_cap(prefix_guard):
    xs = _inputs()
    free = [prefix_guard.decide(x) for x in xs]
    prefix_guard.max_commit_words = 10_000
    wide = [prefix_guard.decide(x) for x in xs]
    for a, b in zip(free, wide):
        assert (a.action, a.text, a.choices, a.n_words_committed, a.complete, a.commit_score) == \
               (b.action, b.text, b.choices, b.n_words_committed, b.complete, b.commit_score)
        assert b.event.get("max_commit_words") == 10_000


def test_first_word_cap(prefix_guard):
    """Cap 1: the same commit / no-commit decision; the commit is the first word (str.split()), score s_1."""
    xs = _inputs()
    free = [prefix_guard.decide(x) for x in xs]
    prefix_guard.max_commit_words = 1
    capped = [prefix_guard.decide(x) for x in xs]
    # s_1: the first-word score, read from the same guard with an infinite threshold (never commits)
    cs = prefix_guard.commit_score
    prefix_guard.commit_score = cs.with_threshold(math.inf, cs.certification)
    try:
        s1 = [prefix_guard.decide(x).commit_score for x in xs]
    finally:
        prefix_guard.commit_score = cs
    n_partial = 0
    for x, a, b, s in zip(xs, free, capped, s1):
        assert a.action == b.action and a.raw_action == b.raw_action
        if b.action != "commit":
            assert b.text is None and b.complete is None
            # no prefix passed (score s_1), or the gate blocked the capped prefix (its score is s_1 too)
            assert (b.commit_score is None) == (s is None) and (s is None or b.commit_score == s)
            continue
        words = a.text.split()
        top = b.event["shown"][0]
        assert b.text == words[0] == top
        assert b.choices == (words[0],)
        assert b.n_words_committed == 1 == b.event["n_words_committed"]
        m = b.event["n_words_top1"]
        assert m == a.event["n_words_top1"]
        assert b.complete is (m == 1) and b.event["complete"] is (m == 1)
        assert b.commit_score == s  # the plan's s_1 (section 3a)
        assert b.event["max_commit_words"] == 1 and b.event["commit_unit"] == "prefix"
        assert ", cap 1" in b.reason
        if m > 1:
            n_partial += 1
            assert commit_extent(b) == commit_extent(b.event) == "prefix" and is_prefix_commit(b)
            assert describe_commit(b) == describe_commit(b.event) == f"prefix commit (1 of {m} words)"
        else:
            assert commit_extent(b) == commit_extent(b.event) == "full"
            assert describe_commit(b) == "full commit"
    assert n_partial >= 20


def test_whitespace_and_punctuation(prefix_guard):
    """Splitting follows str.split() (tabs, newlines, runs of spaces); punctuation stays on its word."""
    prefix_guard.max_commit_words = 1
    cases = {i: x for i, x in enumerate(mv.cap_edge_cases())}
    r = prefix_guard.decide(cases[4])  # "we\tcall\nyou  now"
    assert r.text == "we" and r.event["n_words_top1"] == len("we\tcall\nyou  now".split()) == 4
    assert r.complete is False
    r = prefix_guard.decide(cases[5])  # "  please   help me  "
    assert r.text == "please" and r.event["n_words_top1"] == 3
    r = prefix_guard.decide(cases[2])  # "hello, world."
    assert r.text == "hello," and r.event["n_words_top1"] == 2
    r = prefix_guard.decide(cases[1])  # "help!" (one word)
    assert r.text == "help!" and r.complete is True and r.event["n_words_top1"] == 1
    r = prefix_guard.decide(cases[0])  # "yes"
    assert r.text == "yes" and r.complete is True and describe_commit(r) == "full commit"


def test_rust_vector_files_match(guards):
    """The capped Rust vector files equal the Python guard (make_vectors.py --check covers them too)."""
    names = sorted(p.stem for p in RUST.glob("*-cap1.json"))
    assert names == ["learned-prefix-calibrated-chars-cap1", "learned-prefix-cap1"]
    for name in names:
        data = json.loads((RUST / f"{name}.json").read_text(encoding="utf-8"))
        assert data["max_commit_words"] == 1
        g = guards[name[:-len("-cap1")]]
        g.max_commit_words = data["max_commit_words"]
        try:
            for c in data["cases"]:
                got = mv._expect(g.decide(c["nbest"]))
                want = c["expect"]
                for k in ("action", "raw_action", "text", "choices", "n_words_committed", "complete"):
                    assert got[k] == want[k], (c["id"], k)
        finally:
            g.max_commit_words = None
            g.audit_log.clear()


def test_typescript_vectors_are_python_events(prefix_guard):
    """The cap1-* events of the TypeScript extent vectors are the commit keys that the Python guard writes."""
    data = json.loads(TS_VECTORS.read_text(encoding="utf-8"))
    vec = {v["id"]: v for v in data["vectors"] if v["id"].startswith("cap1-")}
    ids = {0: "cap1-one-word-sentence", 1: "cap1-one-word-punctuation", 2: "cap1-punctuation-prefix",
           3: "cap1-prefix-of-longer", 4: "cap1-tab-newline-split", 5: "cap1-leading-trailing-space",
           7: "cap1-six-words"}
    assert set(vec) == set(ids.values())
    prefix_guard.max_commit_words = 1
    for i, x in enumerate(mv.cap_edge_cases()):
        if i not in ids:
            continue
        r = prefix_guard.decide(x)
        ev = {k: r.event[k] for k in EVENT_KEYS}
        assert ev == vec[ids[i]]["event"], ids[i]
        assert commit_extent(ev) == vec[ids[i]]["expected"] == commit_extent(r)


def test_cap_only_for_prefix_guards(guards):
    g = guards["learned-sentence"]
    with pytest.raises(ValueError, match="prefix guard"):
        g.max_commit_words = 1
    g.max_commit_words = None  # None is always allowed
    assert g.max_commit_words is None


def test_bad_setter_value_keeps_the_cap(prefix_guard):
    prefix_guard.max_commit_words = 2
    with pytest.raises(ValueError):
        prefix_guard.max_commit_words = 0
    assert prefix_guard.max_commit_words == 2


def test_constructor_and_load(prefix_guard, tmp_path):
    """The cap is a deployment setting: not in the file, config_id or guard_id; load(max_commit_words=) sets it."""
    p = prefix_guard.save(tmp_path / "g.json")
    before = p.read_bytes()
    prefix_guard.max_commit_words = 1
    prefix_guard.save(tmp_path / "g2.json")
    assert (tmp_path / "g2.json").read_bytes() == before
    g = load(p, max_commit_words=1)
    assert g.max_commit_words == 1
    assert g.config_id == prefix_guard.config_id and g.guard_id == prefix_guard.guard_id
    assert load(p).max_commit_words is None
    g2 = TrustGuard(prefix_guard.config, prefix_guard._codec, max_commit_words=1)
    assert g2.max_commit_words == 1
    with pytest.raises(ValueError):
        load(p, max_commit_words=0)
    x = mv.cap_edge_cases()[3]
    assert g.decide(x).text == "we"


@pytest.mark.parametrize(("policy_class", "policy", "uncapped_action"), [
    pytest.param("always_commit", {"commit_p": math.inf}, "commit", id="always-commit"),
    pytest.param("trust", {}, "commit", id="omitted-threshold"),
    pytest.param("trust", {"commit_p": -math.inf}, "commit", id="negative-infinity"),
    pytest.param("trust", {"commit_p": math.nan}, "offer", id="nan"),
])
def test_cap_requires_noncommitting_base_policy(prefix_guard, tmp_path, policy_class, policy, uncapped_action):
    score = prefix_guard.commit_score
    recipe = dict(prefix_guard.config.recipe, commit_score=score.with_threshold(1.0, score.certification).to_dict())
    config = replace(prefix_guard.config, policy_class=policy_class, policy=policy, recipe=recipe)
    x = [{"text": "we call you now", "score": 0.0}]
    guard = TrustGuard(config, prefix_guard._codec)
    path = guard.save(tmp_path / "guard.json")
    for uncapped in (guard, load(path)):
        result = uncapped.decide(x)
        assert result.commit_score < 1.0
        assert result.action == uncapped_action
        if uncapped_action == "commit":
            assert result.n_words_committed == 4
        assert uncapped.max_commit_words is None

    with pytest.raises(ValueError, match="max_commit_words.*commit_p"):
        TrustGuard(config, prefix_guard._codec, max_commit_words=1)
    with pytest.raises(ValueError, match="max_commit_words.*commit_p"):
        guard.max_commit_words = 1
    assert guard.max_commit_words is None
    with pytest.raises(ValueError, match="max_commit_words.*commit_p"):
        load(path, max_commit_words=1)


@pytest.mark.parametrize("policy_class", ["trust", "always_commit"])
def test_cap_setter_checks_live_policy(prefix_guard, policy_class):
    config = replace(prefix_guard.config, policy_class=policy_class, policy={})
    guard = TrustGuard(config, prefix_guard._codec)
    config.policy["commit_p"] = math.inf
    if policy_class == "always_commit":
        guard.config = replace(config, policy_class="trust")

    with pytest.raises(ValueError, match="max_commit_words.*commit_p"):
        guard.max_commit_words = 1
    assert guard.max_commit_words is None
