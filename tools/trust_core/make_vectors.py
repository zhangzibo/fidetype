"""Golden vectors for the Rust trust core (sdk/rust/src/trust_core.rs).

Each vector file holds one trust-core bundle (exported from a Python
``TrustGuard`` by :mod:`fidetype.trust.core_export`), synthetic n-best
lists with the decision of the Python reference (``TrustGuard.decide``),
and n-best lists that the Python reference refuses (key ``refused``; the
Rust core must refuse them too).
The Rust test ``sdk/rust/tests/trust_core.rs`` must give the same
decisions. All data is synthetic: random word lists, no recordings, no
participant data.

    python tools/trust_core/make_vectors.py           # write the vectors
    python tools/trust_core/make_vectors.py --check   # regenerate in memory, compare with the files

``--check`` compares actions, texts and word counts exactly and numbers
within 1e-12 (bundle numbers within a relative 1e-9): NumPy and the C
library give slightly different last bits on other platforms.

Run with the CPU only (no GPU needed). Licence: Apache-2.0.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "sdk" / "rust" / "tests" / "trust_core"
FLOAT_TOL = 1e-12
BUNDLE_RTOL = 1e-9

WORDS = ("the a cat dog sat on mat ran fast red blue big small house tree car went home today we you it "
         "is was call me now please yes no water help café naïve").split()
DECODER = {"name": "synthetic", "version": "0", "modality": "other"}


# --------------------------------------------------------------------------------------------------
# synthetic n-best lists
# --------------------------------------------------------------------------------------------------


def _conf(rng: np.random.Generator, n: int, mu: float) -> list[float]:
    return [float(v) for v in np.clip(rng.normal(mu, 0.2, n), 0.0, 1.0).round(3)]


def random_nbest(rng: np.random.Generator) -> list[dict[str, Any]]:
    """One random n-best list (dict items as a decoder would give them)."""
    truth = list(rng.choice(WORDS, size=int(rng.integers(1, 10))))
    k = int(rng.integers(1, 13))
    scale = float(rng.choice([0.2, 1.0, 3.0, 8.0]))
    with_cc = rng.random() < 0.75
    with_lp = rng.random() < 0.5
    good = rng.random() < 0.6
    items = []
    for j in range(k):
        w = list(truth)
        n_edit = 0 if (j == 0 and good) else int(rng.integers(1, 3))
        for _ in range(n_edit):
            op = rng.random()
            pos = int(rng.integers(len(w))) if w else 0
            if op < 0.6 and w:
                w[pos] = str(rng.choice(WORDS))
            elif op < 0.8 and len(w) > 1:
                del w[pos]
            else:
                w.insert(pos, str(rng.choice(WORDS)))
        text = " ".join(w)
        r = rng.random()
        if r < 0.04:
            text = "  " + text.replace(" ", "   ") + " "  # extra spaces (normalised by the core)
        elif r < 0.06:
            text = ""
        elif r < 0.07:
            text = "   "
        it: dict[str, Any] = {"text": text, "score": float(round(-j * scale * rng.uniform(0.1, 1.5)
                                                              - rng.uniform(0, 2), 4))}
        if rng.random() < 0.05 and items:
            it["text"] = items[-1]["text"]  # a duplicate text (merged, best score kept)
            text = it["text"]
        if with_cc:
            it["char_confidences"] = _conf(rng, len(text), 0.85 if (j == 0 and good) else 0.55)
        if with_lp:
            it["logp_acoustic"] = float(round(-rng.uniform(0.5, 40), 3))
            if rng.random() < 0.8:
                it["logp_lm"] = float(round(-rng.uniform(0.5, 25), 3))
        items.append(it)
    if rng.random() < 0.1:
        rng.shuffle(items)  # not sorted by score: the core sorts
    return items


def edge_cases() -> list[list[dict[str, Any]]]:
    long_text = "we call you now please help me today with water"
    return [
        [{"text": "hello world", "score": 0.0}],
        [{"text": "", "score": -1.0}],
        [{"text": "   ", "score": -1.0, "char_confidences": [0.9, 0.9, 0.9]}],
        [{"text": "yes", "score": 0.0}, {"text": "no", "score": 0.0}, {"text": "help", "score": 0.0}],
        [{"text": "help  me", "score": -0.5, "char_confidences": [0.9, 0.8, 0.95, 0.9, 0.2, 0.3, 0.99, 0.97]},
         {"text": "help me", "score": -0.2, "char_confidences": [0.4] * 7}],
        [{"text": "café naïve", "score": -0.1, "char_confidences": [0.9] * 10, "logp_acoustic": -3.0,
          "logp_lm": -9.5}, {"text": "cafe naive", "score": -2.0}],
        [{"text": f"w{i} the cat", "score": -0.1 * i} for i in range(12)],
        [{"text": long_text, "score": -0.3, "char_confidences": [round(0.5 + 0.01 * i, 3) for i in
                                                                 range(len(long_text))]},
         {"text": long_text.replace("water", "you"), "score": -0.9},
         {"text": "we call you now", "score": -1.4}],
        [{"text": "it is", "score": -0.01}, {"text": "it was", "score": -0.02}],
        [{"text": "a", "score": -50.0, "logp_acoustic": -0.0, "logp_lm": -0.0}],
    ]


def cap_edge_cases() -> list[list[dict[str, Any]]]:
    """Extra inputs for the word-cap files (``max_commit_words``): one-word texts, punctuation, other whitespace."""
    def it(text: str, score: float, conf: float) -> dict[str, Any]:
        return {"text": text, "score": score, "char_confidences": [conf] * len(text)}

    return [
        [it("yes", 0.0, 0.99)],
        [it("help!", 0.0, 0.98), it("help", -3.0, 0.5)],
        [it("hello, world.", 0.0, 0.97), it("hello world", -4.0, 0.5)],
        [it("we call you now", 0.0, 0.99), it("we call you", -5.0, 0.4)],
        [it("we\tcall\nyou  now", 0.0, 0.99), it("we call", -5.0, 0.4)],
        [it("  please   help me  ", 0.0, 0.99), it("please help", -6.0, 0.4)],
        [it("water", 0.0, 0.99), it("water please", -6.0, 0.3), it("water now", -7.0, 0.3)],
        [it("the cat sat on the mat", 0.0, 0.99), it("the cat sat", -8.0, 0.3)],
    ]


# --------------------------------------------------------------------------------------------------
# guards
# --------------------------------------------------------------------------------------------------


def _calibration_set(rng: np.random.Generator, n: int) -> tuple[list[Any], list[str], list[Any]]:
    xs, ys = [], []
    w = WORDS[:20]
    for _ in range(n):
        truth = " ".join(rng.choice(w, size=int(rng.integers(2, 6))))
        good = rng.random() < 0.7
        cands, words = [], truth.split()
        want, j = int(rng.integers(3, 7)), 0
        while len(cands) < want:
            ww = list(words)
            if j > 0 or not good:
                ww[int(rng.integers(len(ww)))] = str(rng.choice(w))
            if j > 6:
                ww.append(str(rng.choice(w)))
            t = " ".join(ww)
            r, j = len(cands), j + 1
            if any(c["text"] == t for c in cands):
                continue
            cands.append({"text": t, "score": float(round(-r * rng.uniform(0.2, 2.5) - rng.uniform(0, 1), 4)),
                          "char_confidences": _conf(rng, len(t), 0.85 if (r == 0 and good) else 0.6)})
        xs.append(cands)
        ys.append(truth)
    nulls = []
    for _ in range(150):
        c: list[dict[str, Any]] = []
        for _j in range(int(rng.integers(2, 7))):
            t = " ".join(rng.choice(w, size=int(rng.integers(1, 5))))
            if not any(x["text"] == t for x in c):
                c.append({"text": t, "score": float(round(-rng.uniform(0, 0.5), 4)),
                          "char_confidences": _conf(rng, len(t), 0.3)})
        nulls.append(c)
    return xs, ys, nulls


def _score(unit: str, rng: np.random.Generator, threshold: float) -> Any:
    from fidetype.trust.commit_score import FEATURES, PREFIX_FEATURES, PREFIX_SIGNS, SIGNS, LearnedCommitScore

    feats, signs = (FEATURES, SIGNS) if unit == "sentence" else (PREFIX_FEATURES, PREFIX_SIGNS)
    n = len(feats)
    coef = [round(float(s if s else rng.choice([-1, 1])) * float(rng.uniform(0.0, 1.2)), 6) for s in signs]
    coef[int(rng.integers(n))] = 0.0  # a dropped feature
    if unit == "prefix":
        coef[6], coef[7] = -1.0, -2.5  # prefix_share, complete (free signs): longer prefixes score lower
    mean = [round(float(rng.uniform(-0.5, 0.8)), 6) for _ in range(n)]
    scale = [round(float(rng.uniform(0.1, 1.5)), 6) for _ in range(n)]
    lo = [-math.inf if rng.random() < 0.3 else round(float(rng.uniform(-2.0, 0.1)), 6) for _ in range(n)]
    hi = [math.inf if rng.random() < 0.3 else round(float(rng.uniform(0.6, 3.0)), 6) for _ in range(n)]
    return LearnedCommitScore(features=feats, mean=tuple(mean), scale=tuple(scale), coef=tuple(coef),
                              intercept=round(float(rng.uniform(-0.5, 1.0)), 6), l2=1.0, lo=tuple(lo), hi=tuple(hi),
                              threshold=threshold, n_fit=100, n_fit_positive=60,
                              schema=("fidetype.commit-score/0.1" if unit == "sentence"
                                      else "fidetype.prefix-commit-score/0.1"), unit=unit)


def _guard(name: str, *, offer_gates: Any = None, score: Any = None, **cfg: Any) -> Any:
    from fidetype.trust.dropin import TrustGuard, _Codec
    from fidetype.trust.frozen import FrozenTrustConfig

    recipe = {"commit_score": score.to_dict()} if score is not None else {}
    frozen = FrozenTrustConfig(name=name, recipe=recipe, **cfg)
    return TrustGuard(frozen, _Codec("nbest", dict(DECODER)), offer_gate=offer_gates)


def guards() -> list[tuple[str, Any]]:
    from fidetype.trust.dropin import COMMIT_GATE, calibrate
    from fidetype.trust.offer_gate import OfferGate

    rng = np.random.default_rng(20261130)
    xs, ys, nulls = _calibration_set(rng, 400)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        cal = calibrate(xs, ys, input_kind="nbest", null_inputs=nulls, seed=0, audit_text=False)
    from fidetype.trust.dropin import TrustGuard

    # the same calibrated configuration with two offer gates (config_id unchanged, guard_id changes)
    gated = TrustGuard(cal.config, cal._codec, cal.sheet, audit_text=False,
                       offer_gate=[OfferGate("margin", 0.05), OfferGate("conf_mean", 0.62)])
    out = [("calibrated", cal), ("calibrated-offer-gates", gated)]
    out.append(("aps-marginal-mean", _guard(
        "aps-marginal-mean", sentence_temperature=1.7, char_temperature=0.6, conformal_q=0.85,
        conformal_score="aps", conformal_mode="marginal",
        guard={"low_conf_threshold": 0.45, "consistency_k": 3, "w_evidence": 0.5, "w_consistency": 0.5,
               "combine": "mean"},
        policy={"commit_p": 0.7, "commit_max_risk": 0.4, "commit_max_set": 2, "offer_max_k": 3,
                "abstain_risk": 0.8, "final_fallback": "abstain"},
        commit_gate={"min_chars": 3, "min_words": 2, "max_guard_risk": 0.9})))
    out.append(("lac-inf-no-guard", _guard(
        "lac-inf-no-guard", sentence_temperature=0.8, conformal_q=math.inf, conformal_mode="marginal",
        use_guard=False, policy={"commit_p": 0.6, "offer_max_k": 4, "final_fallback": "offer"},
        commit_gate=dict(COMMIT_GATE))))
    out.append(("no-conformal", _guard(
        "no-conformal", sentence_temperature=2.5, char_temperature=1.4, conformal_q=math.nan,
        guard={"low_conf_threshold": 0.6, "consistency_k": 8},
        policy={"commit_p": 0.55, "commit_max_risk": 0.7, "offer_max_k": 2, "abstain_risk": 0.95},
        commit_gate=dict(COMMIT_GATE))))
    out.append(("learned-sentence", _guard(
        "learned-sentence", sentence_temperature=1.2, char_temperature=0.9, conformal_q=0.7,
        policy={"commit_p": math.inf, "offer_max_k": 3}, commit_gate=dict(COMMIT_GATE),
        score=_score("sentence", rng, 0.55), offer_gates=[OfferGate("p_top1", 0.2), OfferGate("-safety", -0.9)])))
    out.append(("learned-prefix", _guard(
        "learned-prefix", sentence_temperature=1.0, conformal_q=0.6,
        policy={"commit_p": math.inf, "offer_max_k": 5}, commit_gate=dict(COMMIT_GATE),
        score=_score("prefix", rng, 0.8))))
    out.append(("learned-prefix-calibrated-chars", _guard(
        "learned-prefix-calibrated-chars", sentence_temperature=0.7, char_temperature=1.8, conformal_q=0.9,
        conformal_score="aps", policy={"commit_p": math.inf, "offer_max_k": 2, "final_fallback": "abstain"},
        commit_gate={"min_chars": 2, "min_words": 1, "max_guard_risk": 0.8},
        score=_score("prefix", rng, 0.45))))
    return out


# --------------------------------------------------------------------------------------------------
# refused inputs
# --------------------------------------------------------------------------------------------------


def refused_inputs(name: str = "") -> list[list[dict[str, Any]]]:
    """N-best lists that the Python guard refuses (``ValueError``). Non-finite numbers as ``"nan"``, ``"inf"``."""
    inputs = [
        [],
        [{"text": "a", "score": "nan"}],
        [{"text": "a", "score": "inf"}],
        [{"text": "a", "score": 0.0, "logp_acoustic": 0.5}],
        [{"text": "a", "score": 0.0, "logp_acoustic": "-inf"}],
        [{"text": "a", "score": 0.0, "logp_lm": "inf"}],
        [{"text": "abc", "score": 0.0, "char_confidences": [0.5, 0.5]}],
        [{"text": "a", "score": 0.0, "char_confidences": [1.5]}],
        [{"text": "a", "score": 0.0, "char_confidences": [-0.1]}],
        [{"text": "a", "score": 0.0, "char_confidences": ["nan"]}],
        [{"text": "ok", "score": 0.0}, {"text": "b", "score": "-inf"}],
    ]
    if name == "aps-marginal-mean":
        inputs.extend([
            [{"text": "e\u0301 猫", "score": 0.0, "char_confidences": [0.99] * 3}],  # grapheme count
            [{"text": "😀 猫", "score": 0.0, "char_confidences": [0.99] * 4}],  # UTF-16 units
            [{"text": "漢 字", "score": 0.0, "char_confidences": [0.99] * 7}],  # UTF-8 bytes
        ])
    return inputs


def _floats(x: Any) -> Any:
    """``"nan"``, ``"inf"``, ``"-inf"`` strings as floats (the JSON form of the refused inputs)."""
    if isinstance(x, dict):
        return {k: (v if k == "text" else _floats(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [_floats(v) for v in x]
    if x in ("nan", "inf", "-inf"):
        return float(x)
    return x


def _refused(g: Any, name: str) -> list[dict[str, Any]]:
    out = []
    for i, x in enumerate(refused_inputs(name)):
        try:
            g.decide(_floats(x))
        except ValueError as e:
            out.append({"id": f"{name}-refused-{i:02d}", "nbest": x, "python_error": str(e)})
        else:
            raise AssertionError(f"the Python guard accepted the refused input {x!r}")
    g.audit_log.clear()
    return out


# --------------------------------------------------------------------------------------------------
# vectors
# --------------------------------------------------------------------------------------------------


def _expect(r: Any) -> dict[str, Any]:
    return {"action": r.action, "raw_action": r.raw_action, "text": r.text, "choices": list(r.choices),
            "p_top1": float(r.p_top1), "guard_risk": float(r.guard_risk),
            "commit_score": None if r.commit_score is None else float(r.commit_score),
            "n_words_committed": r.n_words_committed, "complete": r.complete}


#: Word cap of the extra ``<name>-cap1`` vector files (prefix guards only): the first-word commit.
CAP_WORDS = 1


def build(n_random: int = 36) -> dict[str, dict[str, Any]]:
    from fidetype.trust.core_export import core_bundle

    files = {}
    capped = []
    for gi, (name, g) in enumerate(guards()):
        if g.commit_unit == "prefix":
            capped.append((gi, name, g))
        rng = np.random.default_rng(1000 + gi)
        inputs = edge_cases() + [random_nbest(rng) for _ in range(n_random)]
        cases = []
        for i, x in enumerate(inputs):
            r = g.decide(x)
            cases.append({"id": f"{name}-{i:03d}", "nbest": x, "expect": _expect(r)})
        if name == "aps-marginal-mean":
            # This guard requires two words and three non-whitespace code points.
            # Character confidences cover the original text, including whitespace.
            for label, text, count in [
                ("composed", "é 猫", 3),
                ("combining", "e\u0301 猫", 4),
                ("emoji", "😀 猫", 3),
                ("zwj", "👩\u200d🚀 星", 5),
                ("supplementary-cjk", "𠀀 字", 3),
                ("cjk", "漢\u3000文字", 4),
            ]:
                x = [{"text": text, "score": 0.0, "char_confidences": [0.99] * count}]
                cases.append({"id": f"unicode-{label}", "nbest": x, "expect": _expect(g.decide(x))})
        g.audit_log.clear()
        files[name] = {"schema": "fidetype.trust-core-vectors/0.1", "name": name,
                       "note": "synthetic data; expected values from fidetype.trust.TrustGuard.decide",
                       "core": core_bundle(g), "cases": cases, "refused": _refused(g, name)}
    # the same prefix guards with a word cap (TrustGuard.max_commit_words; the bundle has no cap: the Rust test
    # applies the file's "max_commit_words" with TrustCore::with_max_commit_words)
    for gi, name, g in capped:
        cname = f"{name}-cap{CAP_WORDS}"
        rng = np.random.default_rng(2000 + gi)
        inputs = edge_cases() + cap_edge_cases() + [random_nbest(rng) for _ in range(n_random)]
        g.max_commit_words = CAP_WORDS
        try:
            cases = [{"id": f"{cname}-{i:03d}", "nbest": x, "expect": _expect(g.decide(x))}
                     for i, x in enumerate(inputs)]
            g.audit_log.clear()
            refused = _refused(g, cname)
        finally:
            g.max_commit_words = None
        files[cname] = {"schema": "fidetype.trust-core-vectors/0.1", "name": cname,
                        "note": ("synthetic data; expected values from fidetype.trust.TrustGuard.decide with "
                                 f"max_commit_words={CAP_WORDS}"),
                        "max_commit_words": CAP_WORDS, "core": core_bundle(g), "cases": cases, "refused": refused}
    return files


def _dump(obj: Any) -> str:
    return json.dumps(obj, indent=None, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")) + "\n"


def _close(a: Any, b: Any, path: str, rtol: float, errs: list[str], atol: float = FLOAT_TOL) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            errs.append(f"{path}: keys {sorted(set(a) ^ set(b))}")
        for k in a:
            if k in b:
                _close(a[k], b[k], f"{path}.{k}", rtol, errs, atol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            errs.append(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{path}[{i}]", rtol, errs, atol)
    elif isinstance(a, float) and isinstance(b, float) and not isinstance(a, bool):
        if not abs(a - b) <= max(atol, rtol * max(abs(a), abs(b))):
            errs.append(f"{path}: {a!r} != {b!r}")
    elif a != b:
        errs.append(f"{path}: {a!r} != {b!r}")


#: Bundle keys that are content ids of the calibration (``tcfg-...``): a last-bit difference in a calibrated
#: number changes them, so they are not compared exactly (only their form and their offer-gate part).
_ID_KEYS = ("config_id", "guard_id")


def compare_file(name: str, old: dict[str, Any], new: dict[str, Any], errs: list[str], notes: list[str]) -> None:
    """Compare one committed vector file with a regenerated one (the documented tolerance).

    Decisions (actions, texts, choices, word counts, ``complete``) must be equal; numbers within 1e-12
    absolute (bundle numbers within a relative 1e-9). NumPy and the C library give other last bits on other
    platforms (seen on macOS): then the calibration and its content ids (``config_id``, ``guard_id``) can
    differ although every decision is equal. A different ``tcfg-`` id is a note, not an error; a different
    offer-gate part (``+ogate-...``) or a different id form is an error. Each error names the case id.
    """
    oc = {k: v for k, v in old["core"].items() if k not in _ID_KEYS}
    nc = {k: v for k, v in new["core"].items() if k not in _ID_KEYS}
    _close(oc, nc, f"{name}.core", BUNDLE_RTOL, errs)
    for k in _ID_KEYS:
        a, b = old["core"].get(k), new["core"].get(k)
        if a == b:
            continue
        if (isinstance(a, str) and isinstance(b, str) and a.startswith("tcfg-") and b.startswith("tcfg-")
                and a.partition("+")[2] == b.partition("+")[2]):
            exact: list[str] = []
            _close(oc, nc, "", 0.0, exact, atol=0.0)
            why = "the calibrated numbers differ in the last bits" if exact else "the calibration differs outside the bundle"
            notes.append(f"{name}.core.{k}: {a!r} != {b!r} ({why}; decisions and numbers are within the tolerance)")
            continue
        errs.append(f"{name}.core.{k}: {a!r} != {b!r}")
    old_cases = {c["id"]: c for c in old["cases"]}
    if [c["id"] for c in old["cases"]] != [c["id"] for c in new["cases"]]:
        errs.append(f"{name}.cases: the case ids differ")
    for c in new["cases"]:
        o = old_cases.get(c["id"])
        if o is None:
            continue
        case_errs: list[str] = []
        _close(o, c, c["id"], 0.0, case_errs)
        if case_errs:
            errs.append(f"case {c['id']} (input {json.dumps(c['nbest'], ensure_ascii=False)[:300]}): "
                        + "; ".join(case_errs))
    _close(old.get("refused"), new["refused"], f"{name}.refused", 0.0, errs)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the committed files; write nothing")
    a = ap.parse_args(argv)
    files = build()
    if a.check:
        errs: list[str] = []
        notes: list[str] = []
        names = sorted(p.stem for p in OUT.glob("*.json"))
        if names != sorted(files):
            errs.append(f"vector files {names} != {sorted(files)}")
        for name, new in files.items():
            p = OUT / f"{name}.json"
            if not p.exists():
                continue
            old = json.loads(p.read_text(encoding="utf-8"))
            compare_file(name, old, new, errs, notes)
        for n in notes:
            print(f"note: {n}")
        if errs:
            print(f"{len(errs)} differences:\n" + "\n".join(errs[:40]), file=sys.stderr)
            return 1
        print(f"OK: {sum(len(f['cases']) for f in files.values())} cases in {len(files)} files match the Python reference")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, f in files.items():
        (OUT / f"{name}.json").write_text(_dump(f), encoding="utf-8", newline="\n")
    n = sum(len(f["cases"]) for f in files.values())
    print(f"wrote {len(files)} files, {n} cases to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
