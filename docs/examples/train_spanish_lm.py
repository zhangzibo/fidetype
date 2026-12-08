"""Train a small private character LM from two local Spanish Tatoeba exports."""

import argparse
import bz2
import hashlib
import json
from itertools import islice
from pathlib import Path

import numpy as np

from fidetype.lang import get
from fidetype.lm import CharNgramLM, ctc_prefix_beam_search


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def train(sentences, detailed, output):
    language = get("es")
    candidates = {}
    with bz2.open(sentences, "rt", encoding="utf-8") as rows:
        for row in islice(rows, 8192):
            sid, tag, text = row.rstrip("\r\n").split("\t")
            if tag == "spa" and sid.isdecimal() and "@" not in text and len(text) <= 512:
                candidates[sid] = text

    # Match both ID and original wording. Changes between weekly exports can
    # invalidate the attribution. Skip anonymous or unmatched sentences.
    credits = []
    training = []
    seen = set()
    with bz2.open(detailed, "rt", encoding="utf-8") as rows:
        for row in rows:
            sid, tag, text, owner, _, _ = row.rstrip("\r\n").split("\t")
            if tag != "spa" or candidates.get(sid) != text or owner in ("", "\\N") or "@" in owner:
                continue
            normalized = language.normalize(text)
            if normalized and normalized not in seen:
                seen.add(normalized)
                training.append(normalized)
                credits.append({"sentence": f"https://tatoeba.org/en/sentences/show/{sid}", "author": owner})
                if len(training) == 4096:
                    break
    if not training:
        raise ValueError("no Spanish sentences with matching contributor records")
    if output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("choose a new private output directory outside the checkout")
    model = CharNgramLM(order=4, language=language).train(training, normalize=False)
    model.meta.update(source="Tatoeba Spanish sentences, by the contributors in credits.json",
                      license="CC BY 2.0 FR", license_url="https://creativecommons.org/licenses/by/2.0/fr/",
                      sentences_sha256=sha256(sentences), attribution_export_sha256=sha256(detailed))
    output.mkdir(exist_ok=False)
    (output / "credits.json").write_text(json.dumps(credits, ensure_ascii=True), encoding="utf-8")
    path = output / "spanish-char.npz"
    model.save(path)
    restored = CharNgramLM.load(path)
    target = "año"
    frames = np.full((2 * len(target), len(restored.vocab)), -25.)
    frames[::2, 0] = 0.
    for index, char in enumerate(target):
        frames[2 * index + 1, restored.vocab.index(char)] = 0.
    frames -= np.logaddexp.reduce(frames, axis=1, keepdims=True)
    result = ctc_prefix_beam_search(frames, lm=restored)[0]
    if result.text != target or not np.isfinite(result.logp_lm):
        raise ValueError("restored model failed the generated Spanish decoding check")
    return {"sentences": len(training), "characters": model.meta["n_chars"],
            "vocabulary": len(restored.vocab), "model_sha256": sha256(path),
            "generated_decode": "pass", "sentences_sha256": model.meta["sentences_sha256"],
            "attribution_export_sha256": model.meta["attribution_export_sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sentences", "detailed", "output"):
        parser.add_argument(name, type=Path)
    print(json.dumps(train(**vars(parser.parse_args()))))
