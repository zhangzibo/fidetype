"""P19-17 word-level commit on the Gaddy path (prereg.md). Torch environment, CPU, 1 thread.

    C:\\venvs\\fidetype-rocm\\Scripts\\python.exe -I run.py selftest
    C:\\venvs\\fidetype-rocm\\Scripts\\python.exe -I run.py run        # needs a matching freeze.json
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ADAPTERS = REPO / "experiments/2026-12-13-preprint1-lm-share-audit/adapters"
OUT = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")) / "derived/p19-17-word-commit"
TAUS = [round(0.5 + 0.05 * i, 2) for i in range(10)] + [0.99]
TIER = "L1"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def code_hashes() -> dict[str, str]:
    return {p.name: _sha(p) for p in (HERE / "prereg.md", HERE / "run.py")}


def check_freeze() -> None:
    f = HERE / "freeze.json"
    if not f.is_file() or json.loads(f.read_text(encoding="utf-8"))["sha256"] != code_hashes():
        raise SystemExit("not frozen or changed since the freeze")


def norm(t: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]", " ", t.lower()).split()


def align(a: list[str], b: list[str]) -> list[int | None]:
    """For each position of ``a``: the index in ``b`` it is aligned to (min edits, most matches on ties), or None."""
    n, m = len(a), len(b)
    cost = np.zeros((n + 1, m + 1), dtype=np.int64)
    cost[:, 0] = np.arange(n + 1) * 1000
    cost[0, :] = np.arange(m + 1) * 1000
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sub = cost[i - 1, j - 1] + (0 if a[i - 1] == b[j - 1] else 999)  # a match costs 0, a substitution 999
            cost[i, j] = min(sub, cost[i - 1, j] + 1000, cost[i, j - 1] + 1000)
    out: list[int | None] = [None] * n
    i, j = n, m
    while i > 0 and j > 0:
        if cost[i, j] == cost[i - 1, j - 1] + (0 if a[i - 1] == b[j - 1] else 999):
            out[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif cost[i, j] == cost[i - 1, j] + 1000:
            i -= 1
        else:
            j -= 1
    return out


def word_conf(nbest: list[dict]) -> tuple[list[str], np.ndarray]:
    if not nbest:
        return [], np.zeros(0)
    s = np.array([float(d.get("score", -np.inf)) for d in nbest])  # amendment A1
    if not np.isfinite(s).any():
        s = np.zeros(len(nbest))
    w = np.exp(s - s.max())
    w /= w.sum()
    top = norm(nbest[0]["text"])
    conf = np.zeros(len(top))
    for wi, d in zip(w, nbest):
        h = norm(d["text"])
        for k, j in enumerate(align(top, h)):
            if j is not None and h[j] == top[k]:
                conf[k] += wi
    return top, conf


def word_conf_char(nbest: list[dict]) -> tuple[list[str], np.ndarray]:
    """Primary rule: per word of the top hypothesis, the mean of the decoder's character confidences."""
    if not nbest:
        return [], np.zeros(0)
    text = nbest[0]["text"]
    # amendment A1: a fallback hypothesis without character confidences commits no word
    cc = np.asarray(nbest[0].get("char_confidences") or np.zeros(len(text)), dtype=float)
    words, conf, pos = [], [], 0
    for raw in text.split(" "):
        span = cc[pos:pos + len(raw)]
        pos += len(raw) + 1
        for w in norm(raw):
            words.append(w)
            conf.append(float(span.mean()) if len(span) else 0.0)
    return words, np.array(conf)


def correct_flags(top: list[str], ref: str) -> np.ndarray:
    r = norm(ref)
    return np.array([j is not None and r[j] == top[k] for k, j in enumerate(align(top, r))], dtype=bool)


def tally(items: list[dict], tau: float) -> dict:
    c = sum(int((it["conf"] >= tau).sum()) for it in items)
    k = sum(int(((it["conf"] >= tau) & it["ok"]).sum()) for it in items)
    ref = sum(it["n_ref"] for it in items)
    return {"committed": c, "correct": k, "precision": (k / c) if c else None, "coverage": c / ref if ref else 0.0}


def pick(items: list[dict], target: float) -> float:
    for t in TAUS:
        r = tally(items, t)
        if r["committed"] >= 20 and r["precision"] is not None and r["precision"] >= target:
            return t
    return 0.99


def cp_lower(k: int, n: int, alpha: float = 0.05) -> float:
    from scipy.stats import beta

    return 0.0 if k == 0 else float(beta.ppf(alpha, k, n - k + 1))


def cluster_ci(items: list[dict], tau: float, seed: int = 0) -> list[float]:
    groups: dict[str, list[int]] = {}
    for i, it in enumerate(items):
        groups.setdefault(it["session"], []).append(i)
    keys = sorted(groups)
    rng = np.random.default_rng(seed)
    per = {g: (sum(int((items[i]["conf"] >= tau).sum()) for i in groups[g]),
               sum(int(((items[i]["conf"] >= tau) & items[i]["ok"]).sum()) for i in groups[g])) for g in keys}
    vals = []
    for _ in range(10000):
        pick_ = rng.integers(0, len(keys), len(keys))
        c = sum(per[keys[j]][0] for j in pick_)
        k = sum(per[keys[j]][1] for j in pick_)
        if c:
            vals.append(k / c)
    return np.percentile(vals, [2.5, 97.5]).tolist() if vals else [None, None]


def decode(ad, xs, refs, sess, zero: bool = False) -> tuple[list[dict], list[dict]]:
    """Items under the primary (character) rule and the secondary (n-best agreement) rule."""
    a, b = [], []
    for x, r, s in zip(xs, refs, sess):
        nb = ad.nbest(ad.log_probs(np.zeros_like(x) if zero else x, s), TIER)
        for rule, out in ((word_conf_char, a), (word_conf, b)):
            top, conf = rule(nb)
            out.append({"session": s, "conf": conf, "ok": correct_flags(top, r), "n_ref": len(norm(r))})
    return a, b


def run() -> dict:
    check_freeze()
    sys.path[:0] = [str(ADAPTERS), str(REPO / "src")]
    import common as C  # noqa: F401
    import ge as GE

    ad = GE.GaddyAdapter.load()
    dx, dr, ds, _ = GE.load_items("dev")
    tx, tr, ts, _ = GE.load_items("test", allow_test=True)
    dev, test, zero = decode(ad, dx, dr, ds), decode(ad, tx, tr, ts), decode(ad, tx, tr, ts, zero=True)
    res = {"tier": TIER, "dev_items": len(dx), "test_items": len(tx)}
    for ri, rule in enumerate(("char", "nbest")):
        t90, t80 = pick(dev[ri], 0.90), pick(dev[ri], 0.80)
        rr = {"tau90": t90, "tau80": t80, "dev_curve": {str(t): tally(dev[ri], t) for t in TAUS},
              "test_curve": {str(t): tally(test[ri], t) for t in TAUS}}
        for name, t in (("tau90", t90), ("tau80", t80)):
            r = tally(test[ri], t)
            r["cp_lower95"] = cp_lower(r["correct"], r["committed"]) if r["committed"] else None
            r["cluster_ci95"] = cluster_ci(test[ri], t)
            r["zeroed_committed"] = tally(zero[ri], t)["committed"]
            rr[f"test_{name}"] = r
        res[rule] = rr
    test = test[0]
    res["test_reference_words"] = sum(it["n_ref"] for it in test)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def selftest() -> None:
    assert align(["a", "b", "c"], ["a", "c"]) == [0, None, 1]
    assert correct_flags(["the", "cat", "sat"], "the bat sat").tolist() == [True, False, True]
    top, conf = word_conf([{"text": "the cat sat", "score": 0.0}, {"text": "the bat sat", "score": 0.0}])
    assert top == ["the", "cat", "sat"] and np.allclose(conf, [1.0, 0.5, 1.0])
    items = [{"session": "a", "conf": np.array([1.0, 0.5, 1.0]), "ok": np.array([True, False, True]), "n_ref": 3}] * 10
    assert pick(items, 0.9) == 0.55 and tally(items, 0.55)["precision"] == 1.0
    assert tally(items, 0.5)["precision"] == 2 / 3
    w, c = word_conf_char([{"text": "Hi, you", "char_confidences": [0.2, 0.4, 0.6, 0.0, 1.0, 1.0, 1.0]}])
    assert w == ["hi", "you"] and np.allclose(c, [0.4, 1.0])
    print("selftest OK")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "selftest":
        selftest()
    elif cmd == "run":
        print(json.dumps(run(), indent=1, default=str))
    else:
        raise SystemExit(__doc__)
