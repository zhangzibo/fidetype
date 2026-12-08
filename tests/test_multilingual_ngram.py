import bz2
import json
import runpy
from pathlib import Path

import numpy as np
import pytest

from fidetype import lang
from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
from fidetype.streams.spec import NeuralTextStream


@pytest.mark.parametrize("search", ["loop", "vector"])
def test_spanish_train_restore_and_decode(tmp_path, search):
    es = lang.get("es")
    model = CharNgramLM(3, language="es-MX").train(["¿Qué año?", "Un pingüino", "¡Sí!"])
    path = tmp_path / "spanish.npz"
    model.save(path)
    lm = CharNgramLM.load(path)
    assert lm.vocab == es.vocab
    assert lm.score_sentence("AÑO") == lm.score_sentence("an\u0303o")
    assert np.exp(lm.logprobs_vocab("ñ")).sum() == pytest.approx(1)
    target = "año"
    row_ids = [i for c in target for i in (0, es.vocab.index(c))]
    frames = np.full((len(row_ids), len(es.vocab)), -28.)
    frames[np.arange(len(frames)), row_ids] = 0.
    frames -= np.logaddexp.reduce(frames, axis=1, keepdims=True)
    stream = NeuralTextStream(frames, np.arange(len(frames)) * .02, list(es.vocab))
    for source in (stream, frames):
        top = ctc_prefix_beam_search(source, lm=lm, search=search)[0]
        assert top.text == target
        assert top.logp_lm == pytest.approx(lm.score_sentence(target))
        assert top.ids == tuple(es.encode(target))
    wrong_order = list(es.vocab)
    wrong_order[1:3] = reversed(wrong_order[1:3])
    with pytest.raises(ValueError, match="vocabulary"):
        ctc_prefix_beam_search(NeuralTextStream(frames, stream.frame_times, wrong_order), lm=lm)
    with pytest.raises(ValueError, match="width"):
        ctc_prefix_beam_search(frames[:, :-1], lm=lm)


def test_english_default_and_spanish_header(tmp_path):
    old, explicit, spanish = (tmp_path / name for name in ("en.npz", "explicit.npz", "es.npz"))
    inputs = ["hello world", "this is english", "hello there"]
    CharNgramLM(3).train(inputs).save(old)
    CharNgramLM(3, language="en-US").train(inputs).save(explicit)
    assert old.read_bytes() == explicit.read_bytes()
    with np.load(old, allow_pickle=False) as archive:
        header = json.loads(str(archive["header_json"]))
        assert header["format_version"] == 1 and "language" not in header and "vocab" not in header
    assert CharNgramLM.load(old).language == lang.get("en")
    CharNgramLM(3, language="es").train(["mañana"]).save(spanish)
    with np.load(spanish, allow_pickle=False) as archive:
        arrays = dict(archive)
    header = json.loads(str(arrays["header_json"]))
    assert header["format_version"] == 2 and header["language"] == "es"
    header["vocab"][1:3] = reversed(header["vocab"][1:3])
    arrays["header_json"] = np.array(json.dumps(header))
    np.savez_compressed(spanish, **arrays)
    with pytest.raises(ValueError, match="vocabulary"):
        CharNgramLM.load(spanish)


def test_resource_descriptors_and_unsupported_scripts():
    en, es, zh = (lang.get(tag).to_dict() for tag in ("en", "es", "zh"))
    assert en["lexicon"] == "cmudict" and en["letter_freq"] == "lewand-en"
    assert es["keyboard"] == "iso-es-qwerty" and es["llm_prompt_name"] == "Spanish"
    assert es["letter_freq"] is None and es["g2p"] is None and zh["keyboard"] is None
    with pytest.raises(NotImplementedError):
        CharNgramLM(3, language="zh")


def test_training_recipe_matches_credit_by_id_and_text(tmp_path):
    recipe = Path(__file__).resolve().parents[1] / "docs/examples/train_spanish_lm.py"
    simple = tmp_path / "sentences.bz2"
    detailed = tmp_path / "detailed.bz2"
    simple.write_bytes(bz2.compress("1\tspa\tUn año\n2\tspa\tsí\n3\tspa\ttal vez\n".encode()))
    rows = ["1\tspa\tUn año\tsynthetic\tdate\tdate", "2\tspa\tya\tsynthetic\tdate\tdate",
            "3\tspa\ttal vez\t\\N\tdate\tdate"]
    detailed.write_bytes(bz2.compress("\n".join(rows).encode()))
    out = tmp_path / "private"
    report = runpy.run_path(str(recipe))["train"](simple, detailed, out)
    assert report["sentences"] == 1 and report["generated_decode"] == "pass"
    assert json.loads((out / "credits.json").read_bytes()) == [
        {"sentence": "https://tatoeba.org/en/sentences/show/1", "author": "synthetic"}]
