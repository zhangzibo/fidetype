r"""Export the T12 word trigram LM as a pickle-free release file. Our own code (Apache-2.0).

The ``t12-v2`` guard needs the word trigram LM of the T12 experiments (``WordKN3`` of
``experiments/2026-11-13-confirmatory-t12-v2/wordlm.py``). That LM is a local pickle
(``<bci-data>/lm/eng_tatoeba_word3_kn.pkl``; Tatoeba English, CC BY 2.0 FR). This tool:

1. loads the pickle with a restricted unpickler (only ``WordKN3`` and ``collections.Counter``);
2. writes ``<out>/text/eng_tatoeba_word3_kn.npz`` (format ``fidetype.word3-kn/1``,
   :mod:`fidetype.pretrained._word3`);
3. checks that the new file gives the **same** sentence scores as the pickle (exact float
   equality) on ``--n-check`` sentences made from the model's own trigrams, plus sentences with
   unknown words;
4. prints the SHA-256 and the size for the ``t12-v2`` manifest (role ``text``).

Nothing here uploads or publishes a file. The output stays in the local cache.

Usage (repo root, CPU; needs about 3 GB of free memory for the pickle)::

    .venv\Scripts\python.exe -I tools/pretrained/export_word3.py [--pickle PATH] [--out DIR]
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pickle
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "experiments/2026-11-13-confirmatory-t12-v2"))

import wordlm  # noqa: E402  (our own experiment code: the reference WordKN3)

from fidetype.pretrained._word3 import WordTrigramLM, arrays_from_wordkn3, save_word3  # noqa: E402

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA") or "~/bci-data")
DEFAULT_PICKLE = DATA / "lm/eng_tatoeba_word3_kn.pkl"
DEFAULT_OUT = DATA / "pretrained"
FILE_NAME = "eng_tatoeba_word3_kn.npz"


class _Restricted(pickle.Unpickler):
    """Only the two classes of a WordKN3 pickle may load."""

    ALLOWED = {("wordlm", "WordKN3"): wordlm.WordKN3, ("__main__", "WordKN3"): wordlm.WordKN3,
               ("collections", "Counter"): collections.Counter}

    def find_class(self, module: str, name: str):  # noqa: ANN201
        try:
            return self.ALLOWED[(module, name)]
        except KeyError:
            raise pickle.UnpicklingError(f"blocked class {module}.{name}") from None


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def check_sentences(model: wordlm.WordKN3, n: int, seed: int = 0) -> list[str]:
    """Sentences for the equality check: chains of seen trigrams, random words, unknown words."""
    rng = random.Random(seed)
    keys = list(model.c3.keys())
    words = sorted({w for k in keys for w in k} - {wordlm.BOS, wordlm.EOS})
    out = []
    for _ in range(n):
        a, b, c = keys[rng.randrange(len(keys))]
        s = [w for w in (a, b, c) if w not in (wordlm.BOS, wordlm.EOS)]
        for _ in range(rng.randrange(0, 6)):
            s.append(words[rng.randrange(len(words))])
        if rng.random() < 0.2:
            s.insert(rng.randrange(len(s) + 1), "zzqxunknownword")
        out.append(" ".join(s))
    return out + ["", "zzqxunknownword"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pickle", default=str(DEFAULT_PICKLE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--n-check", type=int, default=20000)
    a = ap.parse_args(argv)
    src = Path(a.pickle).expanduser()
    with open(src, "rb") as f:
        model = _Restricted(f).load()
    if not isinstance(model, wordlm.WordKN3):
        raise SystemExit(f"{src}: not a WordKN3 pickle")
    dst = Path(a.out).expanduser() / "text" / FILE_NAME
    dst.parent.mkdir(parents=True, exist_ok=True)
    save_word3(arrays_from_wordkn3(model), dst)
    new = WordTrigramLM.load(dst)
    sents = check_sentences(model, a.n_check)
    bad = [s for s in sents if model.score_sentence(s) != new.score_sentence(s)]
    res = {"source": str(src), "source_sha256": sha256_file(src), "out": str(dst), "role": "text", "name": FILE_NAME,
           "sha256": sha256_file(dst), "size": dst.stat().st_size, "n_trigrams": len(model.c3),
           "n_words": len(new.vocab), "D": model.D, "unk_logp": model.unk_logp, "n_checked": len(sents),
           "n_score_mismatch": len(bad), "mismatch_examples": bad[:3]}
    print(json.dumps(res, indent=1))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
