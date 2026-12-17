r"""Text overlap of the scored sentences with (a) the corpus of the n-gram LMs and (b) the decoder's training text.

Prereg.md section 6a. Comparison form: ``normalize_text`` (a-z and space). A sentence is ``seen`` in a text set when

- ``exact``: it equals a sentence of the set, or
- ``run``: it shares a run of 8 words with one (a sentence of 4 to 7 words: the whole sentence as a run).

(a) uses the **whole** Tatoeba export of the language. Every n-gram LM of the study was trained on a part of it, so
"not seen" is safe for each LM; "seen" means "possibly seen" (several LMs had such sentences removed).
(b) reads training text only. The references come from ``<ds>-items.json`` of the decode stage, so an audit
sentence is compared only after the audit run has started, which is after the freeze.

    .venv\Scripts\python.exe -I harness\overlap.py <ds> [--part audit]     (sb: torch environment)

Output: ``<ds>-overlap.json`` (counts only) and ``<ds>-overlap.npz`` (flags per item, no text), in the private folder.
"""

from __future__ import annotations

import argparse
import bz2
import json
import sys
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("adapters", "harness"):
    sys.path.insert(0, str(HERE.parent / _p))

import common as C  # noqa: E402

RUN = 8
MIN_RUN = 4


def _grams(words: Sequence[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def seen_flags(refs: Sequence[str], texts: Iterable[str]) -> tuple[np.ndarray, np.ndarray]:
    """``(exact, run)`` flags per reference. ``texts`` is streamed once. Both sides are normalised here."""
    from fidetype.streams.vocab import normalize_text

    R = [normalize_text(r) for r in refs]
    exact, run = np.zeros(len(R), bool), np.zeros(len(R), bool)
    by_text: dict[str, list[int]] = {}
    by_gram: dict[int, dict[tuple[str, ...], list[int]]] = {}
    for i, r in enumerate(R):
        if not r:
            continue
        by_text.setdefault(r, []).append(i)
        w = r.split()
        if len(w) >= MIN_RUN:
            n = min(RUN, len(w))
            for g in _grams(w, n):
                by_gram.setdefault(n, {}).setdefault(g, []).append(i)
    for t in texts:
        s = normalize_text(t)
        exact[by_text.get(s, [])] = True
        w = s.split()
        for n, table in by_gram.items():
            for k in range(len(w) - n + 1):
                hit = table.get(tuple(w[k:k + n]))
                if hit:
                    run[hit] = True
    return exact, run


def tatoeba(lang: str) -> Iterable[str]:
    name = {"en": "eng", "es": "spa"}[lang]
    with bz2.open(C.data_root() / f"corpora/tatoeba/{name}_sentences.tsv.bz2", "rt", encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3:
                yield p[2]


def train_texts(ds: str) -> list[str]:
    """The sentences that the signal decoder of ``ds`` was trained on. No validation or test text."""
    root = C.data_root()
    if ds == "t15":
        import h5py
        import t15 as T15

        out = []
        for p in sorted((root / T15.RAW).rglob("data_train.hdf5")):
            with h5py.File(p, "r") as f:
                for k in f.keys():
                    v = f[k].attrs.get("sentence_label", "")
                    out.append(v.decode("utf-8") if isinstance(v, bytes) else str(v))
        return out
    if ds == "t12":
        import scipy.io

        out = []
        for p in sorted((root / "raw/b2t24/extracted/competitionData/train").glob("*.mat")):
            m = scipy.io.loadmat(str(p), variable_names=["sentenceText"])["sentenceText"]
            out += [str(m[i]).rstrip() for i in range(m.shape[0])]
        return out
    if ds == "hw":
        import hw as W
        from fidetype import pretrained
        from fidetype.pretrained.readers import read_willett_session

        sp = json.loads((root / W.SPLITS_FILE).read_text(encoding="utf-8"))
        out = []
        for i, s in enumerate(pretrained.load_manifest(W.MODEL).architecture["sessions"]):
            closed = {int(sp["val_blocks"][str(i)]), int(sp["test_blocks"][str(i)])}
            out += [it.truth for it in read_willett_session(root / W.RAW / s, blocks=[b for b in range(500) if b not in closed])]
        return out
    if ds == "ge":
        import ge as GE

        rows = [json.loads(line) for line in open(root / GE.TARGETS[0], encoding="utf-8")]
        return [r["text"] for r in rows if r["split"] == "train" and r["text"].strip()]
    if ds == "e2q":
        import e2q as E
        from fidetype.adapters import emg2qwerty as e2q

        sp = json.loads((root / E.SPLITS_FILE).read_text(encoding="utf-8"))
        out = []
        for stem in sp["generic_train"]:
            s = e2q.Session(root / f"raw/emg2qwerty/extracted/emg2qwerty-data-2021-08/{stem}.hdf5")
            try:
                out += [p.text for p in s.prompts]
            finally:
                s.close()
        return out
    if ds == "sb":
        import sb_meg as M

        ad = M.SpanishSyncAdapter.load()
        return M.load_items("train", subject_map=ad.subject_map)[1]
    raise ValueError(ds)


def report(refs: Sequence[str], clusters: Sequence[str], flags: dict[str, np.ndarray]) -> dict:
    n = len(refs)
    out = {"items": n, "distinct_sentences": len(set(refs))}
    for k, v in flags.items():
        out[k] = {"items": int(v.sum()), "share": float(v.mean())}
    seen = flags["corpus_exact"] | flags["corpus_run"] | flags["train_exact"] | flags["train_run"]
    out["seen_any"] = {"items": int(seen.sum()), "share": float(seen.mean())}
    out["clean"] = {"items": int((~seen).sum()), "clusters": len({c for c, s in zip(clusters, seen) if not s})}
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("ds", choices=["e2q", "sb", "hw", "ge", "t12", "t15"])
    p.add_argument("--part", choices=["dev", "audit"], default="dev")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    a.out = a.out or C.data_root() / "derived" / ("preprint1-audit" if a.part == "audit" else "preprint1-e3b")
    meta = json.loads((a.out / f"{a.ds}-items.json").read_text(encoding="utf-8"))  # written by the decode stage
    refs = meta["refs"]
    ce, cr = seen_flags(refs, tatoeba("es" if a.ds == "sb" else "en"))
    tr = train_texts(a.ds)
    te, trn = seen_flags(refs, tr)
    flags = {"corpus_exact": ce, "corpus_run": cr, "train_exact": te, "train_run": trn}
    np.savez(a.out / f"{a.ds}-overlap.npz", **flags)
    doc = {"dataset": a.ds, "train_sentences": len(tr), **report(refs, meta["clusters"], flags)}
    (a.out / f"{a.ds}-overlap.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
