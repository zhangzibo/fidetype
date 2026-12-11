"""Tests for the Gaddy silent-speech EMG loader (synthetic fixtures only)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.adapters.b2t25 import SYMBOL_VOCAB
from fidetype.data import gaddy_emg as G

BOOK = "books/Book.txt"


def _rec(d: Path, i: int, si: int, text: str, n: int = 1200, seed: int = 0) -> None:
    d.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed + i)
    np.save(d / f"{i}_emg.npy", (rng.standard_normal((n, 8)) * 100 - 3000).astype(np.float64))
    info = {"book": BOOK if si >= 0 else "", "sentence_index": si, "text": text, "chunks": [[1, 2, 3]]}
    (d / f"{i}_info.json").write_text(json.dumps(info), encoding="utf-8")


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    e = tmp_path / "emg_data"
    _rec(e / "silent_parallel_data" / "5-4_silent", 0, 1, "The cat sat.")
    _rec(e / "silent_parallel_data" / "5-4_silent", 1, 2, "A dog’s day")
    _rec(e / "silent_parallel_data" / "5-4_silent", 2, 3, "zzqx cat")
    _rec(e / "silent_parallel_data" / "5-4_silent", 3, -1, "")
    _rec(e / "voiced_parallel_data" / "5-4", 0, 1, "The cat sat.")
    _rec(e / "voiced_parallel_data" / "5-4", 1, 2, "A dog’s day")
    _rec(e / "voiced_parallel_data" / "5-4", 2, 3, "zzqx cat")
    _rec(e / "nonparallel_data" / "4-21", 0, 9, "the dog")
    _rec(e / "closed_vocab" / "silent" / "5-19_silent", 0, 0, "monday june")
    (e / "nonparallel_data" / "4-21" / "notes.txt").write_text("ignored")
    np.save(e / "nonparallel_data" / "4-21" / "7_emg.npy", np.zeros((10, 8)))  # no info file -> ignored
    return tmp_path


def _split_bytes(dev, test) -> bytes:
    return json.dumps({"dev": [[BOOK, i] for i in dev], "test": [[BOOK, i] for i in test]}).encode()


def test_discover_groups_and_speech_flags(root: Path):
    utts = G.discover(root)
    assert len(utts) == 9
    assert {u.group for u in utts} == {"silent_parallel", "voiced_parallel", "nonparallel", "closed_silent"}
    s = [u for u in utts if u.group == "silent_parallel"]
    assert [u.index for u in s] == [0, 1, 2, 3] and not s[3].is_speech and s[0].is_speech
    assert s[0].session_day == "5-4" and s[0].mode == "silent" and s[0].key == (BOOK, 1)
    assert G.find_root(root) == G.find_root(root / "emg_data")


def test_split_assignment_keeps_dev_test_text_out_of_train(root: Path):
    utts = G.discover(root)
    a = G.assign_split(utts, G.parse_split(_split_bytes([2], [1])))
    assert [u.key for u in a["test"]] == [(BOOK, 1)] and a["test"][0].mode == "silent"
    assert [u.key for u in a["dev"]] == [(BOOK, 2)]
    assert sorted(u.key for u in a["held_out_voiced"]) == [(BOOK, 1), (BOOK, 2)]
    train_keys = {u.key for u in a["train"]}
    assert train_keys == {(BOOK, 3), (BOOK, 9)}  # closed vocab and non-speech are not assigned
    rep = G.inventory(utts, G.parse_split(_split_bytes([2], [1])))
    assert rep["split"]["train"] == 3 and rep["groups"]["silent_parallel"]["non_speech_recordings"] == 1


def test_parse_split_checks():
    with pytest.raises(ValueError):
        G.parse_split(_split_bytes([1], [1]))
    s = G.parse_split(_split_bytes([1], [1, 1]), strict=False)
    assert s.n_test_entries == 2 and len(s.test) == 1
    for bad in (b"[]", b'{"dev": []}', b'{"dev": [["a", "1"]], "test": []}', b'{"dev": [["a", true]], "test": []}'):
        with pytest.raises(ValueError):
            G.parse_split(bad)


def test_parse_info_rejects_bad_types():
    assert G.parse_info(b'{"book": "b", "sentence_index": 4, "text": "hi"}')["n_chunks"] == 0
    for bad in (b"[1]", b'{"sentence_index": "4"}', b'{"text": 5}', b'{"chunks": 5}'):
        with pytest.raises(ValueError):
            G.parse_info(bad)
    with pytest.raises(ValueError):
        G.parse_info(b" " * 1_000_001)


def test_load_emg_checks(tmp_path: Path):
    p = tmp_path / "x.npy"
    np.save(p, np.ones((50, 8)))
    assert G.load_emg(p).dtype == np.float32
    np.save(p, np.ones((50, 7)))
    with pytest.raises(ValueError):
        G.load_emg(p)
    bad = np.ones((50, 8))
    bad[3, 2] = np.nan
    np.save(p, bad)
    with pytest.raises(ValueError):
        G.load_emg(p)
    np.save(p, np.array([{"a": 1}], dtype=object))
    with pytest.raises(ValueError):
        G.load_emg(p)


def test_clean_removes_offset_and_mains():
    fs = 1000
    t = np.arange(4000) / fs
    sig = np.sin(2 * np.pi * 80 * t)
    x = np.stack([sig + 5000 + 50 * np.sin(2 * np.pi * 60 * t)] * 8, axis=1)
    y = G.clean_emg(x, fs)
    mid = slice(500, 3500)
    assert abs(y[mid].mean()) < 0.1
    spec = np.abs(np.fft.rfft(y[mid, 0]))
    f = np.fft.rfftfreq(3000, 1 / fs)
    assert spec[np.argmin(abs(f - 60))] < 0.05 * spec[np.argmin(abs(f - 80))]


def test_feature_shapes_and_values():
    fs = 1000
    t = np.arange(1000) / fs
    x = np.zeros((1000, 8), dtype=np.float32)
    x[:, 0] = np.sin(2 * np.pi * 300 * t)   # high frequency: mostly in x_high
    x[:, 1] = 1.0                            # constant: mostly in x_low
    n = G.frame_count(1000, 27, 10)
    td = G.td_features(x, fs)
    assert n == 98 and td.shape == (n, 40)
    td = td.reshape(n, 8, 5)
    mid = slice(5, -5)
    assert td[mid, 0, 4].mean() > 0.4          # ZCR of a 300 Hz tone is high
    assert td[mid, 0, 2].mean() > td[mid, 0, 0].mean()  # more high-band power
    assert np.allclose(td[mid, 1, 1], 1.0, atol=1e-3) and np.allclose(td[mid, 1, 2], 0.0, atol=1e-6)
    st = G.stft_features(x, fs)
    assert st.shape == (n, 72)
    full = G.emg_features(x + np.random.default_rng(0).standard_normal(x.shape).astype(np.float32), fs)
    assert full.shape == (n, 112) and np.isfinite(full).all()
    assert G.emg_features(x, fs, with_stft=False).shape == (n, 40)
    assert G.td_features(x[:10], fs).shape == (0, 40)


def test_triangular_kernel_cutoff():
    k = G.triangular_kernel(1000, 134)
    assert abs(k.sum() - 1) < 1e-9 and np.allclose(k, k[::-1])


def test_fit_norm():
    m, s = G.fit_norm([np.ones((3, 2)), np.zeros((1, 2)), np.zeros((0, 2))])
    assert np.allclose(m, 0.75) and (s > 0).all()


def test_text_and_phoneme_targets():
    assert G.normalize_sentence("“Only this morning——” it’s 'quoted'") == \
        "only this morning it's quoted"
    assert G.normalize_sentence("Café 1000 men") == "cafe 1000 men"
    prons = {"the": ["Fc"], "cat": ["Kbt"], "sat": ["sbt"], "dog's": ["DcGz"]}
    sym, oov = G.phoneme_target("The cat sat.", prons)
    assert sym == "Fc Kbt sbt" and oov == []
    ids = G.symbol_ids(sym)
    assert ids[2] == SYMBOL_VOCAB.index(" ") and (ids != 0).all()
    assert G.phoneme_target("the zzqx", prons) == (None, ["zzqx"])
    with pytest.raises(ValueError):
        G.symbol_ids("!")


def test_load_prons_from_cmudict_format(tmp_path: Path):
    p = tmp_path / "dict"
    p.write_text("cat K AE1 T\ncat(2) K AA1 T\nthe DH AH0 # comment\n3d TH R IY1 D IY1\n", encoding="utf-8")
    prons = G.load_prons(p)
    assert set(prons) == {"cat", "the"} and len(prons["cat"]) == 2
    sym, _ = G.phoneme_target("The cat", prons)
    assert sym is not None and len(sym) == len("xx xxx")


def test_ligatures_hyphens_and_dropped_letters():
    assert G.normalize_sentence("Cæsar’s œuvre") == "caesar's oeuvre"
    assert G.normalize_sentence("a well-known man——yes") == "a well known man yes"
    assert G.dropped_letters("Cæsar café") == []
    assert G.dropped_letters("the λόγος of α") == ["λ", "ο", "γ", "ς", "α"]
    prons = {"the": ["Fc"], "of": ["cv"]}
    assert G.phoneme_target("the of", prons) == ("Fc cv", [])
    sym, oov = G.phoneme_target("the α of", prons)
    assert sym is None and oov == ["<dropped:α>"]


def test_ctc_feasibility_helpers():
    assert G.ctc_min_frames([3, 3, 4]) == 4 and G.ctc_min_frames([]) == 0 and G.ctc_min_frames([5]) == 1
    assert G.count_ctc_infeasible([4, 2, 9], [4, 1, 10]) == 1


def test_json_size_and_depth_checks(tmp_path: Path):
    deep = b"[" * 100_000 + b"]" * 100_000
    with pytest.raises(ValueError):
        G.parse_info(deep[:900_000])  # malformed and deep: ValueError, not RecursionError
    with pytest.raises(ValueError):
        G.parse_split(b"[" * 50_000 + b"]" * 50_000)
    with pytest.raises(ValueError):
        G.parse_info(b'{"text": "\xff"}')
    big = tmp_path / "split.json"
    big.write_bytes(b" " * 1_000_001)
    with pytest.raises(ValueError, match="too large"):
        G.load_split(big)


def test_discover_rejects_oversized_info_before_reading(tmp_path: Path):
    d = tmp_path / "emg_data" / "nonparallel_data" / "4-21"
    _rec(d, 0, 1, "the dog")
    (d / "0_info.json").write_bytes(b" " * 1_000_001)
    with pytest.raises(ValueError, match="too large"):
        G.discover(tmp_path)
