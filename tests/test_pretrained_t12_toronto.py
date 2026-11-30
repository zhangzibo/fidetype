"""Pretrained registry: the T12 guard pieces and the Toronto sEMG key-press CNN (P14-31, P14-32).

- The pickle-free word trigram LM (``fidetype.pretrained._word3``) scores sentences exactly as
  the experiment's ``WordKN3``.
- The ``phoneme-words-v1+word3`` text decoder equals ``phoneme-words-v1`` at ``beta = 0``.
- The packaged T12 guard is the committed guard file, byte for byte.
- The ``key-cnn`` runtime equals a plain reference forward pass, and the Toronto reader plus the
  runtime give key streams at conformance level ``provenance`` on a synthetic session folder.

No real weights and no data files are used. The real-data checks are the experiment scripts
``experiments/2026-11-29-p14-31-t12-guard`` and ``experiments/2026-11-29-p14-32-toronto-cnn``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import random
import struct
from pathlib import Path

import numpy as np
import pytest

import fidetype.conformance as C
import fidetype.pretrained as ftp
from fidetype.pretrained import _cnn, _word3
from fidetype.pretrained import readers as R
from fidetype.pretrained.manifest import MANIFEST_SCHEMA, ManifestError

REPO = Path(__file__).resolve().parents[1]


def _wordlm():
    spec = importlib.util.spec_from_file_location(
        "wordlm_t12", REPO / "experiments/2026-11-13-confirmatory-t12-v2/wordlm.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _corpus(n: int = 300, seed: int = 0) -> list[str]:
    rng = random.Random(seed)
    words = "the a cat dog sat on mat i you we like to go home now it is good not very".split()
    return [" ".join(rng.choice(words) for _ in range(rng.randint(1, 8))) for _ in range(n)]


# --- word trigram LM -------------------------------------------------------------------------------


def test_word3_scores_equal_wordkn3_exactly(tmp_path):
    W = _wordlm()
    ref = W.WordKN3().fit(_corpus())
    p = _word3.save_word3(_word3.arrays_from_wordkn3(ref), tmp_path / "w3.npz")
    with np.load(p, allow_pickle=False) as z:  # no pickle needed
        assert set(z.files) == {"schema", "vocab", "tri", "count", "D", "unk_logp"}
    lm = _word3.WordTrigramLM.load(p)
    tests = _corpus(200, seed=1) + ["", "zebra", "the zebra sat", "cat cat cat cat", "unknown words only here"]
    for s in tests:
        assert lm.score_sentence(s) == ref.score_sentence(s), s  # bit-equal floats
    # counts from fit_counts equal the reference counts
    assert _word3.fit_counts(_corpus()) == dict(ref.c3)


def test_word3_rejects_bad_files(tmp_path):
    a = _word3.arrays_from_counts({("<s>", "<s>", "a"): 2, ("<s>", "a", "</s>"): 2}, 0.75, -18.0)
    lm = _word3.WordTrigramLM(a)
    assert math.isfinite(lm.score_sentence("a"))
    bad = dict(a, schema=np.array("other/1"))
    with pytest.raises(ValueError, match="word3"):
        _word3.WordTrigramLM(bad)
    bad = dict(a, count=np.zeros_like(a["count"]))
    with pytest.raises(ValueError, match="positive"):
        _word3.WordTrigramLM(bad)
    bad = dict(a, tri=a["tri"] + 100)
    with pytest.raises(ValueError, match="vocabulary"):
        _word3.WordTrigramLM(bad)


# --- the +word3 text decoder -----------------------------------------------------------------------

CMU = """hello HH AH0 L OW1
world W ER1 L D
how HH AW1
are AA1 R
you Y UW1
low L OW1
we W IY1
"""


def _text_files(tmp: Path) -> dict[str, Path]:
    from fidetype.lm import CharNgramLM

    sents = ["hello world", "how are you", "we are low", "hello you", "how low", "you are world"] * 5
    (tmp / "cmu.dict").write_text(CMU, encoding="utf-8")
    lm = CharNgramLM(order=3).train(sents)
    lm.save(tmp / "char.npz")
    (tmp / "wc.json").write_text(json.dumps({w: 10 for s in sents for w in s.split()}), encoding="utf-8")
    W = _wordlm()
    _word3.save_word3(_word3.arrays_from_wordkn3(W.WordKN3().fit(sents)), tmp / "w3.npz")
    return {"lexicon": tmp / "cmu.dict", "char_lm": tmp / "char.npz", "word_counts": tmp / "wc.json",
            "word_lm": tmp / "w3.npz"}


SETTINGS = {"phoneme_beam": {"search": "vector", "beam": 16, "n_best": 5, "prune_topk": None, "prune_logp": -8.0,
                             "space_rules": True},
            "word_decoder": {"unigram_weight": 1.0, "per_slot": 4, "per_hyp": 4, "n_best": 5, "drop_penalty": 15.0,
                             "oov_logp": -20.0, "lm_weight": 1.0, "edit_penalty": 12.0, "word_bonus": 3.0},
            "fallback_min_count": 1}


def test_word3_text_decoder_equals_plain_at_beta_zero(tmp_path):
    from fidetype.pretrained.textdec import make_phoneme_words_decode_fn

    files = _text_files(tmp_path)
    plain = make_phoneme_words_decode_fn({k: v for k, v in files.items() if k != "word_lm"}, SETTINGS)
    zero = make_phoneme_words_decode_fn(files, {**SETTINGS, "word_lm": {"beta": 0.0}})
    two = make_phoneme_words_decode_fn(files, {**SETTINGS, "word_lm": {"beta": 2.0}})
    rng = np.random.default_rng(0)
    differs = 0
    for _ in range(4):
        z = rng.standard_normal((24, 41)).astype(np.float32) * 3
        lp = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
        a, b, c = plain(lp), zero(lp), two(lp)
        assert a == b
        differs += a != c
    assert differs >= 1  # the word LM term changes the n-best
    with pytest.raises(ValueError, match="word_lm"):
        make_phoneme_words_decode_fn({k: v for k, v in files.items() if k != "word_lm"},
                                     {**SETTINGS, "word_lm": {"beta": 2.0}})


# --- the packaged T12 guard -----------------------------------------------------------------------


def test_packaged_t12_guard_is_the_committed_file():
    import fidetype.trust as ft

    pkg = Path(ftp.__file__).parent / "guards/t12-v2.guard.json"
    src = REPO / "experiments/2026-11-16-p14-03-replay-validation/results/guard-t12-a0.05.json"
    assert hashlib.sha256(pkg.read_bytes()).hexdigest() == hashlib.sha256(src.read_bytes()).hexdigest()
    g = ft.load(pkg, decode_fn=lambda x: [{"text": "a", "score": 0.0}])
    assert g.config_id == "tcfg-ca5af419ca3738f1"
    rec = json.loads((REPO / "experiments/2026-11-16-p14-03-replay-validation/results/results.json")
                     .read_text(encoding="utf-8"))["t12"]["alpha"]["0.05"]
    assert rec["config_id"] == g.config_id and rec["n_commit"] == 25 and rec["n_wrong_commit"] == 15
    m = ftp.info("t12-v2")
    if m.trust:  # once the trust block is written (experiment P14-31), it must point to this guard
        assert m.trust["config"] == "guards/t12-v2.guard.json" and m.trust["config_id"] == g.config_id
        assert m.trust["decode"] == "phoneme-words-v1+word3" and m.trust["decoder_settings"]["word_lm"]["beta"] == 2.0
        assert "word_lm" in m.trust["text_files"]


def test_word3_trust_block_must_be_consistent(tmp_path):
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, NumpyLookaheadGRU

    cfg = LookaheadGRUConfig(n_in=8, n_out=41, n_sessions=1, hidden=4, layers=1, patch=3, stride=2, smooth_sd=1.0,
                             la_max=0, la_proj=0)
    params = {k: v for k, v in NumpyLookaheadGRU.random(cfg, seed=0).params.items() if not k.startswith("la_")}
    w = tmp_path / "g.weights.npz"
    np.savez(w, **params)
    doc = {"schema": MANIFEST_SCHEMA, "name": "fake-t12", "version": "1", "title": "t", "status": "available",
           "task": "t", "modality": "intracortical", "runtime": "gru-ctc", "input": {"bin_s": 0.02},
           "output": {"frame_period_s": 0.04},
           "architecture": {"patch": 3, "stride": 2, "layers": 1, "hidden": 4, "smooth_sd": 1.0, "lookahead": None,
                            "sessions": ["t12.2022.04.28"]},
           "files": [{"role": "weights", "name": w.name, "sha256": hashlib.sha256(w.read_bytes()).hexdigest(),
                      "size": w.stat().st_size, "url": None}],
           "licence": {"data.licence": "CC0-1.0", "data.research_only": False},
           "trust": {"config": "guards/t12-v2.guard.json", "decode": "phoneme-words-v1+word3",
                     "text_files": {"lexicon": "a", "char_lm": "b", "word_counts": "c"},
                     "decoder_settings": {**SETTINGS, "word_lm": {"beta": 2.0}}}}
    p = tmp_path / "fake-t12.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    m = ftp.load(str(p), weights=tmp_path)
    with pytest.raises(ManifestError, match="word_lm"):
        m.guard()


# --- the Toronto key-press CNN --------------------------------------------------------------------


def cnn_params(seed: int = 0) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    p: dict[str, np.ndarray] = {}
    for i, (ci, co, k) in enumerate(zip(_cnn.CHANNELS[:-1], _cnn.CHANNELS[1:], _cnn.KERNELS)):
        p[f"body.{3 * i}.weight"] = (rng.standard_normal((co, ci, k)) / math.sqrt(ci * k)).astype(np.float32)
        p[f"body.{3 * i + 1}.weight"] = (1 + 0.1 * rng.standard_normal(co)).astype(np.float32)
        p[f"body.{3 * i + 1}.bias"] = (0.1 * rng.standard_normal(co)).astype(np.float32)
        p[f"body.{3 * i + 1}.running_mean"] = (0.1 * rng.standard_normal(co)).astype(np.float32)
        p[f"body.{3 * i + 1}.running_var"] = rng.uniform(0.5, 2.0, co).astype(np.float32)
        p[f"body.{3 * i + 1}.num_batches_tracked"] = np.array(10.0, np.float32)
    p["head.weight"] = (rng.standard_normal((27, 256)) / 16).astype(np.float32)
    p["head.bias"] = (0.1 * rng.standard_normal(27)).astype(np.float32)
    return p


def cnn_reference(p: dict, x: np.ndarray) -> np.ndarray:
    """A plain loop forward pass (float64), independent of the runtime's im2col code."""
    h = x.astype(np.float64)
    for i, k in enumerate(_cnn.KERNELS):
        w = p[f"body.{3 * i}.weight"].astype(np.float64)
        pad = k // 2
        hp = np.pad(h, ((0, 0), (0, 0), (pad, pad)))
        n_out = (h.shape[2] + 2 * pad - k) // 2 + 1
        y = np.zeros((h.shape[0], w.shape[0], n_out))
        for t in range(n_out):
            y[:, :, t] = np.einsum("bck,ock->bo", hp[:, :, 2 * t:2 * t + k], w)
        bn = f"body.{3 * i + 1}"
        y = (y - p[f"{bn}.running_mean"][None, :, None]) / np.sqrt(p[f"{bn}.running_var"][None, :, None] + 1e-5)
        y = y * p[f"{bn}.weight"][None, :, None] + p[f"{bn}.bias"][None, :, None]
        h = 0.5 * y * (1 + np.vectorize(math.erf)(y / math.sqrt(2)))
    pooled = np.concatenate([h.mean(axis=2), h.max(axis=2)], axis=1)
    return pooled @ p["head.weight"].T.astype(np.float64) + p["head.bias"]


def test_cnn_runtime_equals_reference():
    p = cnn_params()
    x = np.random.default_rng(1).standard_normal((3, 16, 500)).astype(np.float32)
    got = _cnn.cnn_logits(p, x)
    ref = cnn_reference(p, x)
    assert got.shape == (3, 27)
    assert np.abs(got - ref).max() < 1e-4
    with pytest.raises(ValueError, match="channels"):
        _cnn.cnn_logits(p, x[:, :8])


def test_cnn_runtime_equals_torch_convnet():
    torch = pytest.importorskip("torch")
    nn = torch.nn

    class ConvNet(nn.Module):  # the architecture of experiments/2026-11-11-emg-toronto/train.py
        def __init__(self) -> None:
            super().__init__()
            chans, ks, layers = list(_cnn.CHANNELS), list(_cnn.KERNELS), []
            for i in range(4):
                layers += [nn.Conv1d(chans[i], chans[i + 1], ks[i], stride=2, padding=ks[i] // 2, bias=False),
                           nn.BatchNorm1d(chans[i + 1]), nn.GELU()]
            self.body = nn.Sequential(*layers)
            self.drop = nn.Dropout(0.3)
            self.head = nn.Linear(2 * chans[-1], 27)

        def forward(self, x):
            h = self.body(x)
            return self.head(self.drop(torch.cat([h.mean(dim=2), h.amax(dim=2)], dim=1)))

    p = cnn_params(2)
    net = ConvNet()
    net.load_state_dict({k: torch.from_numpy(v.astype(np.int64) if k.endswith("num_batches_tracked") else v)
                         for k, v in p.items()})
    net.eval()
    x = np.random.default_rng(3).standard_normal((4, 16, 500)).astype(np.float32)
    with torch.no_grad():
        ref = net(torch.from_numpy(x)).numpy()
    assert np.abs(_cnn.cnn_logits(p, x) - ref).max() < 1e-4


# synthetic Toronto session folder ------------------------------------------------------------------


def _qs(s: str) -> bytes:
    b = s.encode("utf-16-le")
    return struct.pack("<I", len(b)) + b


def write_rhd(path: Path, amp: np.ndarray, fs: float = 2000.0) -> None:
    """A minimal RHD 3.0 file with 16 amplifier channels (``amp`` (16, N) uint16 codes)."""
    from fidetype.adapters import toronto_semg as T

    c, n = amp.shape
    N = 128
    h = struct.pack("<I", T.RHD_MAGIC) + struct.pack("<hh", 3, 0) + struct.pack("<f", fs)
    h += struct.pack("<h", 0) + struct.pack("<ffffff", 1.0, 7.7, 500.0, 1.0, 7.7, 500.0)
    h += struct.pack("<h", 0) + struct.pack("<ff", 1000.0, 1000.0) + _qs("") + _qs("") + _qs("")
    h += struct.pack("<h", 0) + struct.pack("<h", 0) + _qs("n/a") + struct.pack("<h", 1)
    h += _qs("Port A") + _qs("A") + struct.pack("<hhh", 1, c, c)
    for i in range(c):
        h += _qs(f"A-{i:03d}") + _qs(f"A-{i:03d}") + struct.pack("<hhhh", i, i, 0, 1) + struct.pack("<hhhhhh", *[0] * 6)
        h += struct.pack("<ff", 0, 0)
    body = bytearray()
    for b in range(n // N):
        body += np.arange(b * N, (b + 1) * N, dtype="<i4").tobytes()
        body += amp[:, b * N:(b + 1) * N].astype("<u2").tobytes()
    path.write_bytes(h + bytes(body))


def toronto_session(root: Path) -> Path:
    s = root / "CleanData" / "P1" / "T2"
    (s / "Data").mkdir(parents=True)
    rng = np.random.default_rng(0)
    lines, lags = [], ["Filename,Lag,Error"]
    for letter, start, sec in (("A", "104337", 37), ("B", "104400", 0)):
        stem = f"{letter}_220902_{start}"
        amp = (32768 + rng.normal(0, 200, (16, 128 * 125))).clip(0, 65535).astype(np.uint16)  # 8 s at 2 kHz
        write_rhd(s / "Data" / f"{stem}.rhd", amp)
        lags.append(f"{stem},-0.1,0.01")
        minute = 43 if letter == "A" else 44
        for j, key in enumerate(["Key.space", "Key.space", f"'{letter.lower()}'", f"'{letter.lower()}'", "'q'"]):
            t = sec + 1 + j
            lines.append(f"2022-09-02 10:{minute:02d}:{t:02d},250 - {key}")
    (s / "Keylogs.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (s / "LAG_TIMINGS.csv").write_text("\n".join(lags) + "\n", encoding="utf-8")
    return s


def cnn_manifest(tmp: Path) -> Path:
    w = tmp / "fake-cnn.weights.npz"
    np.savez(w, **cnn_params())
    doc = {"schema": MANIFEST_SCHEMA, "name": "fake-cnn", "version": "1", "title": "tiny CNN", "status": "available",
           "task": "test", "modality": "emg", "runtime": "key-cnn",
           "input": {"file_format": "toronto-semg-rhd", "sample_rate_hz": 1000.0},
           "output": {"vocab_type": "key", "vocab_id": "key.w3c-code.az-space", "latency_s": None},
           "architecture": {"kernels": list(_cnn.KERNELS), "crop_s": 0.5},
           "files": [{"role": "weights", "name": w.name, "sha256": hashlib.sha256(w.read_bytes()).hexdigest(),
                      "size": w.stat().st_size, "url": None}],
           "licence": {"data.licence": "CC-BY-4.0", "data.research_only": False}, "trust": None}
    p = tmp / "fake-cnn.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def test_toronto_reader_and_cnn_model_end_to_end(tmp_path):
    pytest.importorskip("scipy")
    sess = toronto_session(tmp_path)
    items = R.read_toronto_session(sess)
    assert [it.key for it in items] == ["P1/T2/A_220902_104337", "P1/T2/B_220902_104400"]
    for it, letter in zip(items, "ab"):
        assert it.x.shape == (4, 16, 700) and it.x.dtype == np.float32
        assert it.truth == "  " + letter * 2  # the wrong key 'q' is not in the window list
        assert np.all(np.diff(it.extra["times"]) > 0)
        assert np.array_equal(it.x, it.x.astype(np.float16).astype(np.float32))  # float16 grid, as in training
    # one file reads the same windows (the per-session scale uses the whole folder)
    one = R.read_toronto_session(sess / "Data" / "B_220902_104400.rhd")
    assert len(one) == 1 and np.array_equal(one[0].x, items[1].x)
    assert R.count_items("toronto-semg-rhd", sess) == 2
    with pytest.raises(ValueError, match="session folder"):
        R.read_toronto_session(tmp_path)

    m = ftp.load(str(cnn_manifest(tmp_path)), weights=tmp_path)
    assert m.n_items(sess) == 2
    pairs = m.decode_file(sess, with_items=True)
    assert len(pairs) == 2
    for it, st in pairs:
        assert st.vocab_type == "key" and st.blank_id is None and st.log_probs.shape == (4, 27)
        assert np.allclose(st.frame_times, it.extra["times"])
        assert st.meta["decoder.causal"] is False and st.meta["decoder.weights_sha256"] == m.weights_sha256
        assert st.meta["data.licence"] == "CC-BY-4.0" and st.meta["data.research_only"] is False
        assert st.meta["adapter.name"] == "fidetype.pretrained"
        assert C.check(st).passes("provenance"), [f.check_id for f in C.check(st).failures()]
        assert len(m.text(st)) == 4
        assert not any(it.truth in str(v) for v in st.meta.values() if isinstance(v, str))
    lg = m.logits(pairs[0][0].x)
    ref = cnn_reference(cnn_params(), pairs[0][0].x[:, :, 100:600])
    assert np.abs(lg - ref).max() < 1e-4  # the centre 0.5 s crop
    st = m.decode(pairs[0][0].x, times=pairs[0][0].extra["times"])
    assert np.allclose(st.log_probs, pairs[0][1].log_probs)
    with pytest.raises(ValueError, match="times"):
        m.decode(pairs[0][0].x, times=[0.0])
    with pytest.raises(ValueError, match="samples"):
        m.decode(pairs[0][0].x[:, :, :100])
    with pytest.raises(ftp.NoTrustConfig):
        m.guard()


# --- result pages (P14-08) -----------------------------------------------------------------------


def test_every_manifest_links_its_result_section():
    import re

    from fidetype.pretrained.manifest import all_manifests

    page = (REPO / "docs/pretrained-results.md").read_text(encoding="utf-8")
    anchors = {re.sub(r"[^a-z0-9 -]", "", h.strip().lower()).replace(" ", "-")
               for h in re.findall(r"^#+ (.+)$", page, flags=re.M)}
    for m in all_manifests():
        link = m.raw.get("results")
        assert link == f"docs/pretrained-results.md#{m.name}", m.name
        assert m.name in anchors, m.name
        assert f"results:  {link}" in m.card()
    with pytest.raises(ManifestError, match="results"):
        from fidetype.pretrained.manifest import parse_manifest

        parse_manifest({**ftp.info("t15-m4-13").raw, "results": 3})


def test_toy_key_cnn(tmp_path):
    from fidetype.pretrained.toy import TOY_NAMES

    m = ftp.toy_model("key-cnn", folder=tmp_path)
    assert m.manifest.runtime == "key-cnn" and m.name == TOY_NAMES["key-cnn"] and m.sessions == ()
    x = np.random.default_rng(0).standard_normal((5, 16, 700)).astype(np.float32)
    st = m.decode(x, times=[0.5, 1.0, 1.5, 2.0, 2.5])
    assert st.log_probs.shape == (5, 27) and np.all(np.isfinite(st.log_probs))
    np.testing.assert_allclose(np.exp(st.log_probs).sum(axis=1), 1.0, atol=1e-4)
    assert C.check(st).passes("provenance") and len(m.text(st)) == 5
    with pytest.raises(ftp.NoTrustConfig):
        m.decide(st)
    with pytest.raises(ValueError, match="16"):
        ftp.toy_model("key-cnn", folder=tmp_path / "b", n_in=8)
