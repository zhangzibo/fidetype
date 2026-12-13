"""Generated word-decoder and cache fixtures; no historical input or model I/O."""

import hashlib
import json

import numpy as np
import pytest

import decoder_v2 as dv
import guards_v2 as guards
from fluency_v2 import FrozenFluency
from fidetype.lm.phoneme_words import PronLexicon
from fidetype.trust.content import CommitGate
from fidetype.trust.dropin import GUARD_SCHEMA
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.types import Candidate, NBest


A0 = {"rescore": False, "rewrite": None, "ground": False}
B0 = dict(A0, rescore=True)
B1 = dict(B0, ground=True)


class Decoder:
    def __init__(self):
        self._wcache = {"stale": True}
        self.streams = []

    def words_fn(self, stream):
        assert not self._wcache
        self._wcache["rounded sum"] = 1
        self.streams.append(stream)
        return NBest([Candidate("left", -1., -2., float("nan"), (-0.1, 0.25, 0.75, 1.1)),
                      Candidate("right", -2., float("-inf"), -0.5)])


def signal():
    p = np.full((2, len(dv.SYMBOL_VOCAB)), 0.001)
    p[:, 2] = 0.96
    return np.log(p / p.sum(axis=1, keepdims=True)).astype("f4")


@pytest.fixture
def make(monkeypatch):
    decoder = Decoder()
    lex = PronLexicon({"left": [dv.SYMBOL_VOCAB[2]], "right": [dv.SYMBOL_VOCAB[3]]})
    fluency = FrozenFluency({"left": -10, "right": -1, "": 0}, model_path=None)
    paths = []

    def pinned(commit, path):
        assert commit == "ce15bfa5933ea1659dda9b4e46d256f2da91650b"
        paths.append(path)
        if path.endswith("config.json"):
            return {"arms": {"A0_ngram": A0, "B0_rescore": B0, "B1_rescore_G": B1},
                    "grounding": {"max_variants": 16, "demote_margin": 1.}}
        return {"ground_prep": {"tau": 0.1, "llm_weight": 0.5}}

    monkeypatch.setattr(dv, "_pinned", pinned)

    def build(set_name="t15", **kwargs):
        kwargs.setdefault("p5_cache", {})
        return dv.FrozenDecoderPipeline(set_name, lexicon=lex, decoder=decoder, scorer=fluency, **kwargs)

    return build, decoder, paths


@pytest.mark.parametrize(("key", "experiment", "suffix"), [
    ("t15", "2026-11-16-f2-e3-llm-grounding", "t15"),
    ("t12", "2026-11-16-f2-e3-llm-grounding", "t12"),
    ("m413", "2026-11-17-f2-m4-13", "t15"),
])
def test_registered_prep_and_arm_results(make, key, experiment, suffix):
    build, dec, paths = make
    pipe = build(key)
    assert paths == ["experiments/2026-11-16-f2-e3-llm-grounding/config.json",
                     f"experiments/{experiment}/results/results-{suffix}.json"]
    x = signal()
    base = pipe.run(A0, np.asfortranarray(x.astype("f8")))
    assert base == [{"text": "left", "score": -1., "logp_acoustic": -2., "char_confidences": [0., .25, .75, 1.]},
                    {"text": "right", "score": -2., "logp_lm": -0.5}]
    base[0]["char_confidences"].clear()
    boosted = pipe.run(B0, x)
    assert [(r["text"], r["score"], r["logp_llm_large"]) for r in boosted] == [
        ("right", -2.5, -1.), ("left", -6., -10.)]
    grounded = pipe.run(B1, x)
    assert [(r["text"], r["score"], r["grounded"]) for r in grounded] == [
        ("left", -6., True), ("right", -7., False)]
    assert grounded[0]["char_confidences"] == [0., .25, .75, 1.]
    commit = pipe.commit_grounding()
    assert commit.anchor_fn(x) == "left" and commit.word_sep_id == 1 and commit.blank == 0
    assert commit.name == "cmudict-phonemes (16 variants), anchor = base top-1 without LLM"
    assert commit.label_fn("left right") == [[2, 1, 3]]
    st, = dec.streams
    assert st.log_probs.dtype == np.float32 and st.log_probs.flags.c_contiguous
    np.testing.assert_array_equal(st.log_probs, x)
    np.testing.assert_array_equal(st.frame_times, [0., 0.08])
    assert st.vocab == list(dv.SYMBOL_VOCAB) and st.vocab_type == "phoneme" and st.blank_id == 0
    # Same sum, distinct hypothesis input. The decoder's coarse cache must be cleared.
    pipe.run(A0, x[:, ::-1])
    assert len(dec.streams) == 2


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_b1_grounds_in_incoming_layout(make, monkeypatch, dtype):
    build, dec, _ = make
    pipe = build()
    logits = np.random.default_rng(24).normal(size=(11, len(dv.SYMBOL_VOCAB)))
    x = np.asfortranarray(logits - np.log(np.exp(logits).sum(axis=1, keepdims=True)), dtype=dtype)
    incoming = np.asarray(x, dtype=np.float32)
    key = hashlib.sha1(np.ascontiguousarray(incoming).tobytes()).digest()
    check = pipe._grounding
    # The historical B1 applies grounding to the incoming float32 matrix after
    # rescoring, using the base top candidate as anchor. Probe just below its deficit.
    check.tau = np.nextafter(check.deficits(incoming, ["right"], "left")[0], -np.inf)
    rescored = pipe.run(B0, x)
    expected, _ = check.apply(rescored, incoming, "left")
    assert [r["text"] for r in expected] == ["left", "right"]
    stream, = dec.streams
    assert stream.log_probs.flags.c_contiguous
    np.testing.assert_array_equal(stream.log_probs, incoming)
    apply = check.apply

    def checked_apply(items, lp, anchor, **kwargs):
        assert lp.dtype == incoming.dtype and lp.strides == incoming.strides
        assert kwargs["key"] == key
        return apply(items, lp, anchor, **kwargs)

    monkeypatch.setattr(check, "apply", checked_apply)
    assert pipe.run(B1, x) == expected
    assert len(dec.streams) == 1


def test_cache_precedence_and_empty_hits(make):
    build, dec, _ = make
    x = signal()
    matrices = [np.roll(x, i, axis=1) for i in range(4)]
    keys = [hashlib.sha1(lp.tobytes()).digest() for lp in matrices]
    def entry(text):
        return [{"text": text, "score": -1.}]
    p5 = {keys[0]: entry("p5"), keys[1]: entry("only-p5")}
    p6 = {keys[0]: entry("p6"), keys[3]: []}
    previous = {k: entry("prior") for k in keys}
    pipe = build(p5_cache=p5, p6_cache=p6, previous=previous)
    assert [pipe.run(A0, lp) for lp in matrices] == [entry("p6"), entry("only-p5"), entry("prior"), []]
    assert pipe.commit_grounding().anchor_fn(matrices[-1]) == ""
    with pytest.raises(ValueError, match="vocabulary"):
        pipe.run(A0, x.reshape(1, -1))
    assert not dec.streams


def test_failed_miss_can_retry_and_empty_anchor_withholds(make, monkeypatch):
    build, dec, _ = make
    x = signal()
    pipe = build()
    calls = []

    def decode(stream):
        calls.append(stream)
        if len(calls) == 1:
            raise RuntimeError("generated decoder failure")
        return NBest([Candidate("", 0.)])

    monkeypatch.setattr(dec, "words_fn", decode)
    with pytest.raises(RuntimeError, match="generated decoder failure"):
        pipe.run(A0, x)
    assert pipe.run(A0, x)[0]["text"] == ""
    assert pipe.commit_grounding().anchor_fn(x) == ""
    assert pipe.run(B1, x) == []
    assert len(calls) == 2


def test_unknown_arm_rejected_before_miss(make):
    build, dec, _ = make
    with pytest.raises(ValueError, match="unregistered"):
        build().run(dict(B0, rewrite="new"), signal())
    assert not dec.streams


def test_guard_factory_callback(make, tmp_path, monkeypatch):
    build, dec, _ = make
    pipe = build()
    gate = {"tau_commit": 2.5, "tau_word": "inf"}
    config = FrozenTrustConfig(name="generated", frame_temperature=2.,
                               recipe={"halluc_bound": {"grounding": dv.GROUNDING_NAME, "selected": gate}},
                               commit_gate=CommitGate().to_dict())
    system = "p15-06-B1_rescore_G"
    path = tmp_path / "p15-06-halluc-bound/guard-B1_rescore_G.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"schema": GUARD_SCHEMA, "config": config.to_dict(), "decode_fn": "fixture",
                                "input": {"kind": "logits", "vocab": list(dv.SYMBOL_VOCAB), "blank_id": 0,
                                          "frame_period": 0.08, "vocab_type": "char",
                                          "decoder": {"modality": "intracortical",
                                                      "name": "f2-e3-t15-B1_rescore_G", "version": "0"},
                                          "input_scale": "log_probs"}, "halluc_gate": gate}), encoding="utf-8")
    dataset, name, n = guards.SETS["t15"]
    summary = {"t15": {"dataset": dataset, "decoder": name, "n": n, "systems": {
        s: {"guard_config_id": config.config_id, "status": "ok"}
        for s in (system, "p14-03-guard", "p15-05-B0_rescore")}}}
    monkeypatch.setattr(guards, "_pinned", lambda *_: summary)
    loaded, failures = guards.build_guards("t15", pipe, repo_root=tmp_path, derived_root=tmp_path)
    assert set(failures) == {"p14-03-guard", "p15-05-B0_rescore"}
    guard = loaded[system]
    result = guard.decide(signal(), utterance_id="p15-07")
    assert result.config_id == config.config_id
    st, = dec.streams
    expected = signal() / 2.
    expected -= np.log(np.exp(expected).sum(axis=1, keepdims=True))
    np.testing.assert_allclose(st.log_probs, expected, atol=1e-6)
    assert guard.grounding.anchor_fn(st.log_probs) == "left"
