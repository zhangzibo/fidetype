"""Synthetic text assets only. The production settings and Git pins stay in use."""

import inspect
import json

import numpy as np
import pytest

import word_decoder_v2 as wd
from decoder_v2 import FrozenDecoderPipeline
from fidetype.adapters.b2t25 import SYMBOL_VOCAB, phonemes_to_symbols
from fidetype.pretrained._word3 import arrays_from_counts, save_word3
from fidetype.pretrained.textdec import make_phoneme_words_decode_fn
from study_v2 import run_study


@pytest.fixture
def assets(tmp_path, monkeypatch):
    files = {role: tmp_path / name for role, name in {
        "lexicon": "lex.dict", "word_counts": "counts.json", "char_lm": "char.npz", "word_lm": "word.npz"
    }.items()}
    files["lexicon"].write_text("a AA0\na(2) AH1\nb B\nbad1 B\n", encoding="utf8")
    files["word_counts"].write_text(json.dumps({"a": 5, "b": 4}), encoding="utf8")
    wd.CharNgramLM().train(["a b", "a a", "b a"]).save(files["char_lm"])
    save_word3(arrays_from_counts({("<s>", "<s>", "a"): 4, ("<s>", "a", "</s>"): 4}, .75, -20),
               files["word_lm"])
    pins = {role: (path.stat().st_size, wd.sha256_file(path)) for role, path in files.items()}
    original = wd._pinned

    def pinned(commit, path):
        result = original(commit, path)
        if commit == wd.ASSET_RELEASE:
            for role, name in result["trust"]["text_files"].items():
                row = next(row for row in result["files"] if row["name"] == name)
                row["size"], row["sha256"] = pins[role]
        return result

    monkeypatch.setattr(wd, "_pinned", pinned)
    return files


@pytest.mark.parametrize("name", ["t15", "m413", "t12"])
def test_registered_route_and_replay(name, assets, monkeypatch):
    files = dict(assets)
    if name != "t12":
        del files["word_lm"]
    before = {role: wd.sha256_file(path) for role, path in files.items()}
    char = wd.CharNgramLM.load(files["char_lm"])
    monkeypatch.setattr(wd.CharNgramLM, "load", lambda path: char)
    setup = wd.build_word_decoder(name, files=files)
    inspect.signature(run_study).bind_partial(name, **setup)
    lex, decoder = setup["lexicon"], setup["decoder"]
    assert lex is decoder.wdec.lexicon and set(lex.words) == {"a", "b"}
    assert lex.prons["a"] == [phonemes_to_symbols([p]) for p in ("AA", "AH")]
    assert lex._fallback[1] == lex.prons["a"]
    text = "a"
    expected = char.score_sentence(text)
    if name == "t12":
        expected += 2 * wd.WordTrigramLM.load(files["word_lm"]).score_sentence(text)
    assert decoder.wdec.sentence_lm(text) == expected
    assert (decoder.wdec._cand_cache.maxsize, decoder.wdec._lm_cache.maxsize, char._cache.maxsize) == (
        (1000, 10000, 50000) if name == "t12" else (5000, 50000, 200000))

    pipe = FrozenDecoderPipeline(name, scorer=None, p5_cache={}, **setup)
    manifest = "t12-v2" if name == "t12" else "t15-m4-13"
    settings = wd._pinned(wd.ASSET_RELEASE, f"src/fidetype/pretrained/manifests/{manifest}.json")["trust"]
    reference = make_phoneme_words_decode_fn(files, settings["decoder_settings"])
    p = np.full((3, len(SYMBOL_VOCAB)), .001)
    p[:, SYMBOL_VOCAB.index(lex.prons["a"][0])] = .95
    lp = np.log(p / p.sum(axis=1, keepdims=True)).astype("f4")
    result = pipe.run({"rescore": False, "rewrite": None, "ground": False}, lp)
    assert result and result == reference(lp)
    assert before == {role: wd.sha256_file(path) for role, path in files.items()}


def test_rejects_wrong_roles_and_same_size_drift_before_load(assets, monkeypatch):
    with pytest.raises(ValueError, match="roles"):
        wd.build_word_decoder("t15", files=assets)
    with pytest.raises(ValueError, match="roles"):
        wd.build_word_decoder("t12", files={k: v for k, v in assets.items() if k != "word_lm"})
    path = assets["word_lm"]
    contents = path.read_bytes()
    path.write_bytes(contents[:-1] + bytes([contents[-1] ^ 1]))
    monkeypatch.setattr(wd, "_assemble", lambda *args: pytest.fail("opened mismatched assets"))
    with pytest.raises(ValueError, match="asset identity"):
        wd.build_word_decoder("t12", files=assets)
