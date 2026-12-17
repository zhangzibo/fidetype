"""Synthetic tests of the preprint 1 audit adapters: generated models, LMs and signals only.

Repo environment: the T12, emg2qwerty and common tests. Torch environment: the SpanishBCBL tests
(they skip without torch). Run with the CPU masks:
``.venv\\Scripts\\python.exe -I -m pytest experiments/2026-12-13-preprint1-lm-share-audit/adapters -q``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common as C  # noqa: E402

C.cpu_only()

from fidetype.benchmark import no_brain as NB  # noqa: E402
from fidetype.lm import CharNgramLM  # noqa: E402


class FakeScorer:
    """A SentenceScorer that prefers texts containing ``word`` (and counts its calls)."""

    def __init__(self, word: str) -> None:
        self.word = word
        self.calls = 0

    def score(self, texts):
        self.calls += len(texts)
        return [0.0 if self.word in t else -50.0 for t in texts]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# common
# ---------------------------------------------------------------------------


def test_cache_runs_model_once_and_round_trips(tmp_path):
    calls = []

    def fn(x, ctx):
        calls.append(ctx)
        return x.sum(1, keepdims=True)

    cache = C.LogProbCache(fn)
    x = np.arange(6, dtype=np.float32).reshape(3, 2)
    a, b = cache(x, "s1"), cache(x.copy(), "s1")
    cache(x, "s2")
    assert calls == ["s1", "s2"] and np.array_equal(a, b)
    path = cache.save(tmp_path / "lp.npz", meta={"checkpoint_sha256": "abc", "seed": 0})
    other = C.LogProbCache(None).load(path, expect={"checkpoint_sha256": "abc", "seed": 0})
    assert np.array_equal(other(x, "s1"), a) and other.store[C.input_key(x, "s1")].dtype == np.float32
    with pytest.raises(KeyError):
        other(x + 1, "s1")
    with pytest.raises(ValueError):  # stale cache: another checkpoint
        C.LogProbCache(None).load(path, expect={"checkpoint_sha256": "def"})
    np.savez(tmp_path / "bare.npz", k=np.zeros(2))
    with pytest.raises(ValueError):  # no provenance
        C.LogProbCache(None).load(tmp_path / "bare.npz")


def test_cache_bound_keeps_recent_entries():
    cache = C.LogProbCache(lambda x, c: x * 2.0, max_entries=2)
    xs = [np.full((2, 2), float(i)) for i in range(3)]
    for x in xs:
        cache(x)
    assert len(cache.store) == 2 and C.input_key(xs[0]) not in cache.store
    cache(xs[0])
    assert cache.stats["run"] == 4


def test_check_sha256(tmp_path):
    f = tmp_path / "f.bin"
    f.write_bytes(b"frozen")
    good = C.sha256_file(f)
    assert C.check_sha256(f, good) == good
    with pytest.raises(ValueError):
        C.check_sha256(f, "0" * 64)


class StubAdapter(C.Adapter):
    """Fixed n-best: the LLM tier must reorder it."""

    name = "stub"
    TIERS = ("L0", "L1", "L3")
    default_llm_weight = 1.0

    def _log_probs(self, x, ctx):
        return np.asarray(x, np.float32)

    def _nbest(self, lp, tier):
        if tier == "L0":
            return [{"text": "red", "score": 0.0}]
        return [{"text": "red blue", "score": -1.0}, {"text": "green red", "score": -2.0}]


def test_l3_rescoring_changes_the_top_text():
    a = StubAdapter()
    x = np.zeros((3, 2), np.float32)
    assert a.decode(x, tier="L1") == "red blue"
    a.llm = FakeScorer("green")
    assert a.decode(x, tier="L3") == "green red"
    assert a.decode(x, tier="L3", llm_weight=0.0) == "red blue"
    assert a.llm.calls == 2  # the scorer is called once per n-best (weight 0 does not call it)


def test_merge_and_select_llm_weight():
    nb = [{"text": "a b", "score": -1.0}, {"text": "A  b", "score": -2.0}, {"text": "red", "score": -3.0}]
    merged = C.merge_nbest(nb, lambda t: " ".join(t.lower().split()))
    assert [m["text"] for m in merged] == ["a b", "red"] and merged[0]["score"] == -1.0
    w, grid = C.select_llm_weight([merged], ["red"], FakeScorer("red"), grid=(0.0, 1.0))
    assert w == 1.0 and grid["1.0"] == 0.0 and grid["0.0"] > 0


# ---------------------------------------------------------------------------
# T12
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def t12(tmp_path_factory):
    from fidetype import pretrained
    from fidetype.pretrained._word3 import arrays_from_counts, fit_counts, save_word3
    from fidetype.pretrained.toy import make_toy_manifest

    t12m = _load("t12")
    d = tmp_path_factory.mktemp("t12")
    sessions = ["day-a", "day-b"]
    path = make_toy_manifest(d, sessions=sessions, n_in=8, hidden=4, layers=1)
    (d / "words.dict").write_text("red R EH D\nblue B L UW\ngreen G R IY N\n")
    (d / "counts.json").write_text('{"red":10,"blue":10,"green":5}')
    sents = ["red blue", "blue red", "green red blue"]
    CharNgramLM(order=3).train(sents).save(d / "lm.npz")
    save_word3(arrays_from_counts(fit_counts(sents), 0.7, -20.0), d / "w3.npz")
    model = pretrained.load(str(path), weights=d)
    settings = pretrained.load_manifest("t12-v2").trust["decoder_settings"]
    files = {"lexicon": d / "words.dict", "word_counts": d / "counts.json", "char_lm": d / "lm.npz",
             "word_lm": d / "w3.npz"}
    return t12m, t12m.T12Adapter(model, files, settings)


def test_t12_tier_settings():
    from fidetype import pretrained

    t12m = _load("t12")
    s = pretrained.load_manifest("t12-v2").trust["decoder_settings"]
    assert t12m.tier_settings(s, "L2") == s
    l1 = t12m.tier_settings(s, "L1")
    assert "word_lm" not in l1 and l1["word_decoder"] == s["word_decoder"]
    l0 = t12m.tier_settings(s, "L0")
    assert l0["word_decoder"]["lm_weight"] == 0.0 and l0["word_decoder"]["unigram_weight"] == 0.0
    assert s["word_decoder"]["lm_weight"] == 1.0  # the packaged settings are not changed


def test_t12_tiers_share_one_model_pass(t12):
    _, a = t12
    rng = np.random.default_rng(0)
    x = rng.normal(size=(40, 8)).astype(np.float32)
    outs = {tier: a.decode(x, "day-a", tier=tier) for tier in ("L0", "L1", "L2")}
    assert a.cache.stats["run"] == 1 and a.cache.stats["cached"] == 2
    assert all(isinstance(t, str) for t in outs.values())
    for t in outs.values():
        assert set(t.split()) <= {"red", "blue", "green"}
    with pytest.raises(ValueError):
        a.decode(x, "day-a", tier="L3")  # no LLM scorer
    a.llm = FakeScorer("green")
    nb = a.nbest(a.log_probs(x, "day-a"), "L3")
    assert a.llm.calls > 0 and [d["text"] for d in nb] != []
    if any("green" in d["text"] for d in nb):
        assert "green" in nb[0]["text"]
    a.llm = None


def test_t12_l0_uses_no_corpus_statistic(t12, tmp_path):
    """L0 output must not change when every corpus file (counts, char LM, word LM) changes."""
    from fidetype.pretrained._word3 import arrays_from_counts, fit_counts, save_word3

    t12m, a = t12
    (tmp_path / "counts.json").write_text('{"red":1,"blue":1000,"green":1000000}')
    other = ["green green green", "blue green"]
    CharNgramLM(order=3).train(other).save(tmp_path / "lm.npz")
    save_word3(arrays_from_counts(fit_counts(other), 0.7, -20.0), tmp_path / "w3.npz")
    files = {**a.text_files, "word_counts": tmp_path / "counts.json", "char_lm": tmp_path / "lm.npz",
             "word_lm": tmp_path / "w3.npz"}
    b = t12m.T12Adapter(a.model, files, a.settings)
    rng = np.random.default_rng(5)
    for i in range(8):
        x = rng.normal(scale=1.0 + i, size=(30 + 5 * i, 8)).astype(np.float32)
        assert a.nbest(a.log_probs(x, "day-a"), "L0") == b.nbest(b.log_probs(x, "day-a"), "L0")
    s0 = t12m.tier_settings(a.settings, "L0")
    assert s0["fallback_min_count"] == 0 and "word_lm" not in s0


def test_t12_test_loader_refuses_tuning_sessions(tmp_path):
    t12m = _load("t12")
    with pytest.raises(ValueError):
        t12m.load_items(tmp_path, "test")  # no role
    with pytest.raises(ValueError):
        t12m.load_items(tmp_path, "test", sessions=["t12.2022.04.28"], role="test")  # a fit_a session
    with pytest.raises(ValueError):
        t12m.load_items(tmp_path, "test", role="test")  # P19-05 hold not acknowledged
    tests = t12m.role_sessions("test")
    assert len(tests) == 10 and set(t12m.P19_05_HOLD) <= set(tests)
    assert not set(tests) & set(t12m.role_sessions("fit_a") + t12m.role_sessions("calibration"))
    free = sorted(set(tests) - set(t12m.P19_05_HOLD))
    assert t12m.load_items(tmp_path, "test", sessions=free, role="test") == ([], [], [], [])  # no files here


def test_t12_audit_runs_every_condition(t12):
    _, a = t12
    rng = np.random.default_rng(1)
    xs = [rng.normal(size=(30 + 4 * i, 8)).astype(np.float32) for i in range(6)]
    refs = ["red blue", "blue red", "green", "red", "blue", "green red"]
    ctx = ["day-a", "day-b"] * 3
    rep = C.audit(a, xs, refs, ctx, "L1", n_boot=20)
    assert rep["tier"] == "L1" and set(rep["conditions"]) >= set(NB.DEFAULT_CONDITIONS)
    assert "lm_share" in rep and rep["n_items"] == 6


# ---------------------------------------------------------------------------
# emg2qwerty
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def e2q(tmp_path_factory):
    from fidetype import pretrained

    e2qm = _load("e2q")
    d = tmp_path_factory.mktemp("e2q")
    model = pretrained.toy_model("crt-ctc", d)
    lm = CharNgramLM(order=3).train(["the cat", "a dog", "the dog sat"])
    return e2qm, e2qm.Emg2QwertyAdapter(model, lm)


def test_intended_text():
    e2qm = _load("e2q")
    assert e2qm.intended_text("hx\x08i  there\r") == "hi there"
    assert e2qm.intended_text("⌫ab⌫⌫c⏎") == "c"
    assert e2qm.intended_text("Hi, Bob") == "Hi, Bob"


def test_e2q_loader_refuses_closed_sessions(tmp_path):
    e2qm = _load("e2q")
    splits = {"generic_train": ["tr"], "generic_val": ["va"], "generic_test": ["te"], "personal": {}}
    for bad in (["tr"], ["va", "unknown"]):
        with pytest.raises(ValueError, match="refused"):
            e2qm.load_items(tmp_path, bad, splits=splits, allow_test=True)
    with pytest.raises(ValueError, match="allow_test"):
        e2qm.load_items(tmp_path, ["va", "te"], splits=splits)
    e2qm.check_sessions(["va"], splits)
    e2qm.check_sessions(["va", "te"], splits, allow_test=True)


def test_sb_loader_refuses_test_split():
    sbm = _load("sb_meg")
    with pytest.raises(ValueError, match="allow_test"):
        sbm.load_items("test", subject_map={})
    with pytest.raises(ValueError, match="split must be"):
        sbm.load_items("Test", subject_map={}, allow_test=True)


def test_e2q_tiers(e2q):
    _, a = e2q
    rng = np.random.default_rng(2)
    x = rng.normal(scale=20.0, size=(2000, 32)).astype(np.float32)
    l0, l1 = a.decode(x, tier="L0"), a.decode(x, tier="L1")
    assert isinstance(l0, str) and isinstance(l1, str)
    assert a.cache.stats["run"] == 1
    assert "⌫" not in l1 and "\x08" not in l1
    with pytest.raises(ValueError):
        a.decode(x, tier="L2")
    with pytest.raises(ValueError):
        a.make_decode("L3")  # no default weight
    a.llm = FakeScorer("the")
    assert isinstance(a.decode(x, tier="L3", llm_weight=1.0), str)
    a.llm = None


def test_nulls_never_reuse_a_real_cache_entry(e2q):
    """In a full run_audit, only ``shuffled`` may hit the cache (it is another item's real input)."""
    e2qm, base = e2q
    a = e2qm.Emg2QwertyAdapter(base.model, base.readout.lm)
    seen: dict[str, list[str]] = {}
    calls = []
    inner = a.cache.fn
    a.cache.fn = lambda x, c: (calls.append(C.input_key(x, c)), inner(x, c))[1]
    rng = np.random.default_rng(6)
    n = 5
    xs = [rng.normal(scale=20.0, size=(400 + 60 * i, 32)).astype(np.float32) for i in range(n)]
    refs = ["the cat", "a dog", "the dog", "cat", "dog sat"]
    rows: list[dict] = []
    C.audit(a, xs, refs, None, "L0", n_boot=10, rows=rows)
    fresh = ("real", "zeroed", "noise", "phase", "lengthswap")
    assert a.cache.stats["run"] == len(fresh) * n and len(set(calls)) == len(calls)
    assert a.cache.stats["cached"] == n  # the shuffled inputs, and nothing else
    real = {C.input_key(x, None) for x in xs}
    assert len(real & set(calls[n:])) == 0  # no null input is byte-equal to a real one


def test_e2q_audit_without_context(e2q):
    _, a = e2q
    rng = np.random.default_rng(3)
    xs = [rng.normal(scale=20.0, size=(400 + 60 * i, 32)).astype(np.float32) for i in range(5)]
    refs = ["the cat", "a dog", "the dog", "cat", "dog sat"]
    rep = C.audit(a, xs, refs, None, "L0", n_boot=20)
    assert rep["n_items"] == 5 and "contextswap" not in rep["conditions"]


# ---------------------------------------------------------------------------
# SpanishBCBL (torch environment)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sb(tmp_path_factory):
    torch = pytest.importorskip("torch")
    from fidetype.decoders.sentence_context import SentenceContextDecoder, SentenceModelConfig

    sbm = _load("sb_meg")
    torch.manual_seed(0)
    cfg = SentenceModelConfig(n_channels=306, window_samples=50, n_subjects=2, spatial_dim=8, conv_dim=16,
                              conv_blocks=1, conv_kernel=3, time_bins=5, key_dim=16, trans_layers=1,
                              trans_heads=2, trans_ffn=32, dropout=0.0, input_dropout=0.0)
    model = SentenceContextDecoder(cfg).eval()
    d = tmp_path_factory.mktemp("sb")
    CharNgramLM(order=3).train(["la casa", "el perro", "la mesa"]).save(d / "lm.npz")
    lm = CharNgramLM.load(str(d / "lm.npz"))
    return sbm, sbm.SpanishSyncAdapter(model, {"synth-0": 0, "synth-1": 1}, lm), d


def test_sb_tiers_and_lookup_only(sb, tmp_path):
    sbm, a, d = sb
    rng = np.random.default_rng(4)
    x = rng.normal(size=(7, 306, 50)).astype(np.float32)
    l0 = a.decode(x, "synth-0", tier="L0")
    l1 = a.decode(x, "synth-0", tier="L1")
    assert len(l0.replace(" ", "")) <= 7 and isinstance(l1, str)
    assert a.cache.stats["run"] == 1
    assert a.decode(x, "synth-1", tier="L0") is not None and a.cache.stats["run"] == 2
    with pytest.raises(ValueError):
        a.decode(x, "synth-0", tier="L2")
    a.cache.meta = {"checkpoint_sha256": "toy", "model": a.name}
    path = a.cache.save(tmp_path / "lp.npz")
    with pytest.raises(ValueError):  # the cache was not made with the frozen checkpoint
        sbm.SpanishSyncAdapter.lookup_only(path, lm_path=d / "lm.npz", verify=False)
    with pytest.raises(ValueError):  # the toy LM is not the frozen Spanish LM
        sbm.SpanishSyncAdapter.lookup_only(path, lm_path=d / "lm.npz", checkpoint_sha256="toy")
    b = sbm.SpanishSyncAdapter.lookup_only(path, lm_path=d / "lm.npz", verify=False, checkpoint_sha256="toy")
    assert b.decode(x, "synth-0", tier="L1") == l1
    b.llm = FakeScorer("la")
    assert isinstance(b.decode(x, "synth-0", tier="L3", llm_weight=0.5), str)
    with pytest.raises(KeyError):
        b.decode(x + 1, "synth-0", tier="L0")


def test_sb_load_checks_hashes_before_loading(tmp_path):
    sbm = _load("sb_meg")
    (tmp_path / "best.pt").write_bytes(b"not a pickle")  # a load attempt would fail differently
    (tmp_path / "lm.npz").write_bytes(b"x")
    with pytest.raises(ValueError, match="SHA-256"):
        sbm.SpanishSyncAdapter.load(tmp_path, tmp_path / "lm.npz")


def test_sb_two_step_audit_from_cache(sb, tmp_path):
    """The real two-environment path: audit with the model, save, audit again from the cache only."""
    sbm, a0, d = sb
    a = sbm.SpanishSyncAdapter(a0.model, a0.subject_map, a0.lm)
    rng = np.random.default_rng(7)
    xs = [rng.normal(size=(5 + i, 306, 50)).astype(np.float32) for i in range(5)]
    refs = ["la casa", "el perro", "la mesa", "casa", "perro la"]
    ctx = ["synth-0", "synth-1"] * 2 + ["synth-0"]
    r1 = C.audit(a, xs, refs, ctx, "L1", n_boot=20)
    a.cache.meta = {"checkpoint_sha256": "toy", "model": a.name}
    path = a.cache.save(tmp_path / "lp.npz", meta={"seed": 0})
    b = sbm.SpanishSyncAdapter.lookup_only(path, lm_path=d / "lm.npz", verify=False, checkpoint_sha256="toy",
                                           expect={"seed": 0})
    r2 = C.audit(b, xs, refs, ctx, "L1", n_boot=20)
    assert r1["per_condition"] == r2["per_condition"] and r1["lm_share"] == r2["lm_share"]
    with pytest.raises(ValueError):
        sbm.SpanishSyncAdapter.lookup_only(path, lm_path=d / "lm.npz", verify=False, checkpoint_sha256="toy",
                                           expect={"seed": 1})


def test_sb_items_audit_and_timing_only(sb, tmp_path):
    pytest.importorskip("torch")
    from fidetype.decoders.synthetic import write_synthetic_cache

    sbm, a, _ = sb
    root = write_synthetic_cache(tmp_path / "v1", n_subjects=2, blocks_per_subject=1, trials_per_block=8, seed=1)
    smap = {"synth-0": 0, "synth-1": 1}
    xs, refs, ctx, keys = sbm.load_items("train", cache_root=root, subject_map=smap, limit=6)
    assert len(xs) == 6 and all(x.shape[1:] == (306, 50) for x in xs) and set(ctx) <= set(smap)
    rep = C.audit(a, xs, refs, ctx, "L0", n_boot=20)
    assert rep["n_items"] == 6
    rows = sbm.roster(root, expect=2)
    assert [r["noise_ordinal"] for r in rows] == [0, 1]
    with pytest.raises(ValueError):
        sbm.roster(root, expect=80)
    T = sbm.TimingOnlySentences
    txs, trefs, tctx, tkeys = sbm.load_items("train", cache_root=root, subject_map=smap, limit=6,
                                             dataset_cls=T, expect_blocks=2)
    assert tkeys == keys and trefs == refs and [x.shape for x in txs] == [x.shape for x in xs]
    assert not any(np.allclose(t, r) for t, r in zip(txs, xs))
    # the substituted block is the registered noise recording of its ordinal
    from fidetype.benchmark.timing_only import noise_samples
    from fidetype.decoders.sentence_context import cut_windows

    ds = T(str(root), ("train",), None, smap, None, max_segments=1, expect_blocks=2)
    seg = ds.segments[0]
    ordinal = {r["npz"]: r["noise_ordinal"] for r in rows}[seg.npz]
    n_ch, n_t = np.load(root / seg.npz)["data"].shape
    block = noise_samples(ordinal, 0, n_t, n_ch).T
    want = cut_windows(block, np.asarray(seg.key_abs), -20, 50)
    np.testing.assert_array_equal(ds[0]["x"].numpy(), want)


# ---------------------------------------------------------------------------
# D-HW
# ---------------------------------------------------------------------------


class _FakeHwModel:
    """Frames of one-hot columns -> sharp log-probs over a small vocabulary; the context shifts nothing."""

    weights_sha256 = "0" * 64

    def log_probs(self, x, session):
        assert session is not None
        lp = np.full(x.shape, -12.0)
        lp[np.arange(len(x)), x.argmax(1)] = -0.01
        return lp


def _hw_adapter():
    from fidetype.pretrained.lmreadout import LmReadout

    HW = _load("hw")
    vocab = ["", "a", "b", " "]
    return HW, HW.WillettAdapter(_FakeHwModel(), LmReadout(vocab, None, {"beam": 4, "n_best": 4}, gate=None))


def test_hw_tiers():
    _, a = _hw_adapter()
    x = np.eye(4)[[1, 1, 0, 2, 0, 3, 3, 0, 1]]
    assert a.decode(x, "s", tier="L0") == a.decode(x, "s", tier="L1") == "ab a"
    with pytest.raises(ValueError):
        a.decode(x, "s", tier="L2")
    with pytest.raises(ValueError, match="weight"):
        a.decode(x, "s", tier="L3")
    a.llm = FakeScorer("zzz")
    assert a.decode(x, "s", tier="L3", llm_weight=0.5) == "ab a"


def test_hw_refuses_a_gated_readout():
    HW, a = _hw_adapter()
    a.readout.gate = object()
    with pytest.raises(ValueError, match="before any guard"):
        HW.WillettAdapter(a.model, a.readout)


def test_hw_loader_refuses_test_blocks_before_any_read(tmp_path):
    HW, _ = _hw_adapter()
    sp = {"val_blocks": {"0": 3, "1": 5}, "test_blocks": {"0": 9, "1": 5}}
    with pytest.raises(ValueError, match="after the freeze"):
        HW.load_items(["t5.2019.05.08"], "test", root=tmp_path, splits=sp)
    with pytest.raises(ValueError, match="equals the test block"):
        HW.load_items(["t5.2019.05.08", "t5.2019.11.25"], "val", root=tmp_path, splits=sp)
    assert HW.block_of("val", 0, sp) == 3 and HW.block_of("test", 0, sp, allow_test=True) == 9


# ---------------------------------------------------------------------------
# D-GE
# ---------------------------------------------------------------------------


def test_ge_loader_refuses_the_test_split():
    GE = _load("ge")
    rows = [{"split": s, "group": "g", "session": "1", "text": t} for s, t in
            (("dev", "a"), ("dev", " "), ("dev", "b"), ("dev", "c"), ("test", "d"))]
    assert [r["text"] for r in GE.select_rows(rows, limit_per_session=2)] == ["a", "b"]
    with pytest.raises(ValueError, match="after the freeze"):
        GE.select_rows(rows, "test")
    with pytest.raises(ValueError, match="after the freeze"):
        GE.load_items("test")
    assert len(GE.select_rows(rows, "test", allow_test=True)) == 1


def test_ge_l0_has_no_corpus_statistic():
    GE = _load("ge")
    s = {"word_decoder": {"lm_weight": 2.0, "unigram_weight": 1.0, "word_bonus": 0.0}, "fallback_min_count": 5}
    l0 = GE.tier_settings(s, "L0")
    assert l0["word_decoder"]["lm_weight"] == l0["word_decoder"]["unigram_weight"] == 0 == l0["fallback_min_count"]
    assert GE.tier_settings(s, "L1") == s


# ---------------------------------------------------------------------------
# D-T15 and the D-T12 dev pool
# ---------------------------------------------------------------------------


def test_t15_loader_reads_only_the_even_trials(tmp_path, monkeypatch):
    pytest.importorskip("h5py")
    import h5py

    from fidetype.pretrained import readers as R

    T15 = _load("t15")
    lex = tmp_path / "cmudict.dict"
    lex.write_text("red R EH1 D\nred(2) R IY1 D\nblue B L UW1 # note\n", encoding="utf-8")
    d = tmp_path / "x" / "t15.2023.08.13"
    d.mkdir(parents=True)
    labels = ["Red.", "blue", "red zzz", "red", "Blue red", "red red"]  # index 2: not in the lexicon
    with h5py.File(d / "data_val.hdf5", "w") as f:
        for i, t in enumerate(labels):
            g = f.create_group(f"trial_{i:04d}")
            g["input_features"] = np.full((20, 4), i, np.float32)
            g.attrs["sentence_label"] = t
    seen, real = [], R.read_b2t25_hdf5
    monkeypatch.setattr(R, "read_b2t25_hdf5", lambda p, limit=None, indices=None:
                        seen.extend(indices) or real(p, limit, indices))
    s = ["t15.2023.08.11", "t15.2023.08.13"]  # the first one has no validation file
    with pytest.raises(ValueError, match="after the freeze"):
        T15.load_items(s, lex, "val_eval", root=tmp_path)
    assert seen == []
    xs, refs, ctx, _ = T15.load_items(s, lex, root=tmp_path)
    assert refs == ["red", "blue red"] and seen == [0, 2, 4] and ctx == [s[1]] * 2
    assert [int(x[0, 0]) for x in xs] == [0, 4]
    assert T15.load_items(s, lex, root=tmp_path, limit_per_session=1)[1] == ["red"]
    assert T15.part_indices("val_eval", 6, allow_test=True) == [1, 3, 5]


def test_t15_needs_an_llm_weight(t12):
    _, a = t12
    b = _load("t15").T15Adapter(a.model, a.text_files, a.settings)
    assert b.TIERS == ("L0", "L1", "L2", "L3") and b.l3_base == "L2"
    with pytest.raises(ValueError, match="weight"):
        b.make_decode("L3")


def test_t12_pool_never_opens_an_audit_session(tmp_path):
    T12 = _load("t12")
    audit = T12.role_sessions("test")
    with pytest.raises(ValueError, match="pool"):
        T12.load_items(tmp_path, "pool", [audit[0]])
    with pytest.raises(ValueError, match="pool"):
        T12.load_items(tmp_path, "pool", role="test")
    assert not set(audit) & set(T12.role_sessions("fit_a") + T12.role_sessions("calibration"))
