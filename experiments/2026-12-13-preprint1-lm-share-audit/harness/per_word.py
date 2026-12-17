r"""Per-word attribution (prereg.md S6 and S7, section 5b): which reference words come out right with no signal?

Per reference word and tier: ``hit_real``, ``hit_null`` (right in the null output of the same item; mean over the K
seeds; ``noise`` and ``lengthswap`` apart) and ``hit_floor`` (right when the output is another reference; mean over
the derangements of the floor: the chance level of common words). Items: the primary set of ``harness.item_sets``.

| Measure | Definition |
|---|---|
| LM-only word rate | mean ``hit_null`` (noise) |
| excess over chance | mean ``hit_null - hit_floor`` |
| signal-dependent hit rate | mean ``hit_real * (1 - hit_null)`` |
| phantom agreement | mean ``hit_Lk * (1 - hit_L0)`` on the real signal |
| prior overturn | mean ``hit_L0 * (1 - hit_Lk)`` on the real signal |
| surprisal curve | LM-only word rate and ``hit_floor`` per quintile of word surprisal |
| surprisal slope | (rate - hit_floor) in quintile 1 (predictable) minus the same in quintile 5 |

Surprisal: bits of the word given the words before it, from the L3 LLM (Qwen2.5-1.5B). The plan named GPT-2 small; it
has no Spanish, so one model for both languages is used. Quintile edges: the word surprisals of the same dataset.

Stages: ``surprisal <ds>`` (LLM, repo environment) then ``score <ds>``. Private: ``<ds>-surprisal.jsonl`` (numbers
only). Output: ``<ds>-words.json`` (aggregates, no text).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("adapters", "pilot", "harness"):
    sys.path.insert(0, str(HERE.parent / _p))

import common as C  # noqa: E402

C.cpu_only()

import harness as H  # noqa: E402
import stats as S  # noqa: E402
from pilot_llm_weight import read_jsonl  # noqa: E402

Q = 5


def word_hits(ref: Sequence[str], hyp: Sequence[str]) -> np.ndarray:
    """1 per reference word that a minimum-edit alignment matches to an equal word.

    Among the minimum-edit alignments, one with the most matches is taken. The trace back prefers the diagonal.
    """
    n, m = len(ref), len(hyp)
    cost = np.zeros((n + 1, m + 1, 2), dtype=np.int64)  # (edits, -matches), compared in this order
    cost[:, 0, 0], cost[0, :, 0] = np.arange(n + 1), np.arange(m + 1)
    back = np.zeros((n + 1, m + 1), dtype=np.int8)  # 0 diagonal, 1 deletion, 2 insertion
    back[1:, 0], back[0, 1:] = 1, 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            eq = ref[i - 1] == hyp[j - 1]
            d, u, le = cost[i - 1, j - 1], cost[i - 1, j], cost[i, j - 1]
            opts = ((d[0] + (not eq), d[1] - eq, 0), (u[0] + 1, u[1], 1), (le[0] + 1, le[1], 2))
            best = min(opts)
            cost[i, j], back[i, j] = best[:2], best[2]
    hit = np.zeros(n)
    i, j = n, m
    while i or j:
        b = back[i, j]
        if b == 0:
            i, j = i - 1, j - 1
            hit[i] = ref[i] == hyp[j]
        elif b == 1:
            i -= 1
        else:
            j -= 1
    return hit


def word_surprisal(scorer: Any, text: str) -> list[float]:
    """Bits per word of ``text``. A token belongs to the word that holds its last character."""
    llm, prefix = scorer._llm, scorer._prefix
    toks = llm.tokenize(text.encode("utf-8"), add_bos=False, special=False)
    if not scorer._prefix_ready:
        scorer._eval_prefix()
    llm.n_tokens = len(prefix)
    llm.eval(toks)
    sc = np.asarray(llm.scores[len(prefix) - 1: len(prefix) - 1 + len(toks)], dtype=np.float64)
    top = sc.max(axis=1, keepdims=True)
    lse = top[:, 0] + np.log(np.exp(sc - top).sum(axis=1))
    words = text.split(" ")
    ends = np.cumsum([len(w.encode("utf-8")) + 1 for w in words]) - 1  # byte offset of the space after each word
    out, pos = [0.0] * len(words), 0
    for k, t in enumerate(toks):
        pos += len(llm.detokenize([t], special=False)) if k else len(llm.detokenize([t]))
        out[min(int(np.searchsorted(ends, pos - 1)), len(words) - 1)] += float(lse[k] - sc[k, t]) / math.log(2)
    if pos != len(text.encode("utf-8")):
        raise ValueError("token bytes do not add up to the text")
    return out


def quintiles(x: np.ndarray) -> np.ndarray:
    """Quintile 0 (low surprisal) to 4 of each value."""
    return np.searchsorted(np.quantile(x, np.arange(1, Q) / Q), x, side="left")


def ratio_ci(num: np.ndarray, den: np.ndarray, w: np.ndarray) -> dict[str, Any]:
    """Ratio of item sums with the cluster-bootstrap weights ``w``."""
    b = (w @ num) / np.maximum(w @ den, 1e-12)
    return {"rate": float(num.sum() / max(den.sum(), 1e-12)),
            "ci95": [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]}


def analyse(rows: list[dict], llm: list[dict], refs: list[str], clusters: Sequence[str], surprisal: list[list[float]],
            weight: float, k: int, tiers: tuple[str, ...], n_boot: int = 10_000,
            second: Sequence[str] | None = None) -> dict[str, Any]:
    from fidetype.benchmark.no_brain import _norm, derangement

    n = len(refs)
    words = [_norm(r).split(" ") for r in refs]
    if [len(v) for v in surprisal] != [len(v) for v in words]:
        raise ValueError("surprisal does not match the reference words")
    flat = np.concatenate([np.asarray(v) for v in surprisal])
    at = np.cumsum([0, *map(len, words)])
    q = quintiles(flat)
    item = np.repeat(np.arange(n), [len(v) for v in words])

    def by_item(v: np.ndarray, keep: np.ndarray | None = None) -> np.ndarray:
        return np.bincount(item, weights=v if keep is None else v * keep, minlength=n)

    logp = {(r["c"], r["seed"], r["item"]): r["logp"] for r in llm}
    hit = {t: {c: np.zeros(len(flat)) for c in ("real", "noise", "lengthswap")} for t in tiers}
    count = {c: np.zeros(n) for c in ("real", "noise", "lengthswap")}
    for r in rows:
        c, j = r["c"], r["item"]
        if c not in count:
            continue
        count[c][j] += 1
        nb = r["nbest"]
        top = C.collapse(nb[0]["text"]) if nb else ""
        hyp = {"L0": r["L0"], "L1": r.get("L1", top), "L2": top, "L3": H.l3_text(nb, logp[c, r["seed"], j], weight)}
        for t in tiers:
            hit[t][c][at[j]:at[j + 1]] += word_hits(words[j], _norm(hyp[t]).split()) / (k if c in H.SEEDED else 1)
    if any(np.any(v != (k if c in H.SEEDED else 1)) for c, v in count.items()):
        raise SystemExit("missing cells: run the decode and llm stages to the end first")
    texts = [_norm(r) for r in refs]
    fl = np.mean([np.concatenate([word_hits(words[j], words[q]) for j, q in enumerate(derangement(texts, s))])
                  for s in range(H.FLOOR_SEEDS)], axis=0)
    w, one = S.cluster_draws(clusters, n_boot, second=second), np.ones(len(flat))
    w = w[w.sum(1) > 0]
    edges = [float(v) for v in np.quantile(flat, np.arange(1, Q) / Q)]
    out: dict[str, Any] = {"words": len(flat), "surprisal_edges_bits": edges,
                           "hit_floor": ratio_ci(by_item(fl), by_item(one), w), "tiers": {}}
    for t in tiers:
        h, d = hit[t], by_item(one)
        null = h["noise"]
        curve, parts = [], {}
        for b in range(Q):
            m = (q == b).astype(float)
            den = by_item(one, m)
            curve.append({"words": int(m.sum()), "lm_only": ratio_ci(by_item(null, m), den, w),
                          "floor": ratio_ci(by_item(fl, m), den, w)["rate"],
                          "real": ratio_ci(by_item(h["real"], m), den, w)["rate"]})
            parts[b] = (by_item(null - fl, m), den)
        lo, hi = parts[0], parts[Q - 1]
        boot = (w @ lo[0]) / np.maximum(w @ lo[1], 1e-12) - (w @ hi[0]) / np.maximum(w @ hi[1], 1e-12)
        out["tiers"][t] = {
            "real_word_rate": ratio_ci(by_item(h["real"]), d, w), "lm_only_word_rate": ratio_ci(by_item(null), d, w),
            "excess_over_chance": ratio_ci(by_item(null - fl), d, w),
            "lm_only_word_rate_lengthswap": ratio_ci(by_item(h["lengthswap"]), d, w),
            "signal_dependent_hit_rate": ratio_ci(by_item(h["real"] * (1 - null)), d, w),
            "phantom_agreement": ratio_ci(by_item(h["real"] * (1 - hit["L0"]["real"])), d, w),
            "prior_overturn": ratio_ci(by_item(hit["L0"]["real"] * (1 - h["real"])), d, w),
            "curve": curve,
            "slope_q1_minus_q5": {"value": float(lo[0].sum() / lo[1].sum() - hi[0].sum() / hi[1].sum()),
                                  "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]}}
    return out


def stage_surprisal(ds: str, out: Path) -> None:
    from fidetype.benchmark.no_brain import _norm

    refs = json.loads((out / f"{ds}-items.json").read_text(encoding="utf-8"))["refs"]
    scorer = C.load_qwen(H.LANG[ds]).inner
    tmp = out / f"{ds}-surprisal.jsonl.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in refs:
            f.write(json.dumps(word_surprisal(scorer, _norm(r))) + "\n")
    tmp.replace(out / f"{ds}-surprisal.jsonl")


def subset(keep: np.ndarray, rows: list[dict], *lists: list) -> tuple:
    """The items of ``keep``, renumbered from 0."""
    new = {int(j): i for i, j in enumerate(np.flatnonzero(keep))}
    return ([{**r, "item": new[r["item"]]} for r in rows if r["item"] in new],
            *([v for v, m in zip(x, keep) if m] for x in lists))


def stage_score(ds: str, out: Path, part: str = "dev") -> None:
    meta = json.loads((out / f"{ds}-items.json").read_text(encoding="utf-8"))
    keep = H.item_sets(ds, out, len(meta["refs"]), part == "audit")["primary"]
    rows, refs, cl, sur = subset(keep, read_jsonl(out / f"{ds}-decode.jsonl"), meta["refs"], meta["clusters"],
                                 read_jsonl(out / f"{ds}-surprisal.jsonl"))
    llm = subset(keep, read_jsonl(out / f"{ds}-llm.jsonl"))[0]
    doc = {"dataset": ds, "items": len(refs), "llm_weight": H.WEIGHT[ds],
           **analyse(rows, llm, refs, cl, sur, H.WEIGHT[ds], meta["k"], H.tiers_of(ds),
                     second=refs if ds == "sb" else None)}
    (out / f"{ds}-words.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("stage", choices=["surprisal", "score"])
    p.add_argument("ds", choices=sorted(H.LANG))
    p.add_argument("--part", choices=["dev", "audit"], default="dev")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    out = a.out or H.default_out(a.part)
    if a.stage == "surprisal":
        stage_surprisal(a.ds, out)
    else:
        stage_score(a.ds, out, a.part)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
