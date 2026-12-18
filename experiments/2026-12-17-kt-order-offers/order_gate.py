"""Prospective KT order features and calibration-only selection. No asset discovery."""
from dataclasses import replace
import math

import numpy as np

from fidetype.adapters.text_nbest import normalise_item
from fidetype.adapters.kt_semg import KEY_VOCAB
from fidetype.live.runner import nbest_of_frames
from fidetype.trust.dropin import ControlResult, offer_control

CONFIG = "tcfg-d8a73194fe539e72"
SEED = 3305
FEATURES = ("direction", "confidence_order")
RUNS = ("run14", "run15", "run16", "run19", "run22", "run23")


def features(nbest, lm):
    """Score rendered key order, never a reference. Missing evidence fails closed."""
    items = [normalise_item(x) for x in nbest]
    if not items:
        raise ValueError("empty n-best")
    best = max(items, key=lambda x: x["score"])
    text = best["text"]
    cc = best.get("char_confidences")
    if not cc or len(text) < 2:
        return {}
    # Compare the same characters in opposite orders under the fixed P5-33 LM.
    # Weight by acoustic confidence, not by the language model.
    forward = lm.score_sentence(text, eos=False)
    reverse = lm.score_sentence(text[::-1], eos=False)
    c = np.asarray(cc, dtype=float)
    direction = float((forward - reverse) * c.mean() / len(text))
    if not math.isfinite(direction):
        raise ValueError("nonfinite LM score")
    result = {"direction": direction}
    if len(c) >= 3:
        # Expected squared jump under random permutation minus adjacent jump.
        # The all-pairs expectation is twice the unbiased sample variance.
        result["confidence_order"] = float(2 * c.var(ddof=1) - np.mean(np.diff(c) ** 2))
    return result


def _keep(values, gates):
    if not isinstance(gates, (list, tuple)) or not gates or any(
            k not in FEATURES or type(t) not in (float, int) or not math.isfinite(t) for k, t in gates):
        raise ValueError("need a selected finite gate")
    return all(k in values and values[k] >= t for k, t in gates)


def preview(result, nbest, lm, gates):
    """Local final decision view. Preserve the exact original commit or withhold."""
    if result.action != "offer" or _keep(features(nbest, lm), gates):
        return result
    # Do not expose an old issued offer as part of a withheld preview.
    return replace(result, action="withhold", raw_action="ABSTAIN", choices=(), text=None,
                   reason="withhold: KT order gate", event={})


class Candidate:
    """Read-only adapter for the P5-31 quiet decision path, never a shipped guard."""

    def __init__(self, guard, lm, selection):
        if (selection["config_id"] != CONFIG or guard.config_id != CONFIG
                or guard.offer_gates or guard.sheet.config_id != CONFIG):
            raise ValueError("expected the original ungated KT guard")
        gates = selection["choice"]
        _keep({}, gates)  # validate even before the first offer
        self.gates = tuple((name, value) for name, value in gates)
        self.guard, self.sheet, self.lm = guard, guard.sheet, lm

    def _decide_quiet(self, x, input_scale=None):
        original = self.guard._decide_quiet(x, input_scale)
        return preview(original, x, self.lm, self.gates)


def retention(before, after):
    """Integer E3 comparison. An empty baseline cannot establish retention."""
    if type(before) is not int or type(after) is not int or not 0 <= after <= before:
        raise ValueError("inconsistent offer counts")
    required = (85 * before + 99) // 100
    return {"before": before, "after": after, "required": required,
            "met": before > 0 and after >= required}


def _compare(batches, gates):
    counts = {}
    for name, rows in batches.items():
        counts[name] = sum(action == "offer" and _keep(values, gates) for action, values in rows)
    controls = []
    for name in ("uniform", "shuffled"):
        rows = batches[name]
        controls.append(ControlResult(name, "", len(rows), sum(a == "commit" for a, _ in rows),
                                      len(rows) // 20, counts[name]))
    check = offer_control(len(batches["real"]), counts["real"], controls, rate=0.05)
    kept = retention(sum(a == "offer" for a, _ in batches["real"]), counts["real"])
    return {"gates": gates, "retention": kept, "nulls": check["controls"],
            "nulls_pass": check["passed"], "eligible": check["passed"] and kept["met"],
            "worst_null_rate": max(c["offer_rate"] for c in check["controls"])}


def _select(batches):
    offers = [v for a, v in batches["real"] if a == "offer"]

    def threshold(name, divisor):
        values = sorted(v.get(name, -math.inf) for v in offers)
        return values[len(values) // divisor] if values else -math.inf

    singles = []
    for name in FEATURES:
        t = threshold(name, 20)
        if math.isfinite(t):
            singles.append(_compare(batches, [(name, t)]))
    # Stable ordering breaks ties by feature declaration order.
    ranked = sorted(singles, key=lambda r: r["worst_null_rate"])
    winner = next((r for r in ranked if r["eligible"]), None)
    pair = None
    if winner is None and len(ranked) >= 2:
        names = [r["gates"][0][0] for r in ranked[:2]]
        gates = [(name, threshold(name, 40)) for name in names]
        if all(math.isfinite(t) for _, t in gates):
            pair = _compare(batches, gates)
            if pair["eligible"]:
                winner = pair
    return {"scope": "selection only", "config_id": CONFIG, "seed": SEED,
            "n_selection": len(batches["real"]), "n_offers": len(offers),
            "baseline_commits": {name: sum(a == "commit" for a, _ in rows)
                                 for name, rows in batches.items()},
            "tier1": singles, "tier2": pair, "choice": winner["gates"] if winner else None}


def select(guard, lm, nbests, lengths, nulls_for):
    """Use the P5-33 kt_data() inputs in original guard calibration order.

    nulls_for(lengths, seed) samples the P5-31 calibration key-window pool
    with replacement and decodes the sampled rows via nbest_of_frames.
    Do not supply evaluation controls or test records.
    """
    sh = guard.sheet
    if (sh is None or guard.config_id != CONFIG or sh.config_id != CONFIG or sh.input_kind != "nbest"
            or sh.null_max_commit_rate != 0.05
            or guard.offer_gates or sh.seed != 0 or sh.n_items != 173 or sh.n_ltt != 65
            or sh.n_fit + sh.n_policy != 108 or len(nbests) != 173 or len(lengths) != 173):
        raise ValueError("expected the ungated P5-33 KT calibration split")
    ids = np.random.default_rng(sh.seed).permutation(sh.n_items)[:sh.n_fit + sh.n_policy]
    real = [nbests[int(i)] for i in ids]
    sizes = [lengths[int(i)] for i in ids]
    if any(type(n) is not int or n < 0 for n in sizes):
        raise ValueError("invalid selection length")
    user = list(nulls_for(sizes, SEED))
    if len(user) != len(real):
        raise ValueError("need one user null per selection item")

    def decide(x):
        action = guard._decide_quiet(x).action
        if action not in ("commit", "offer", "withhold"):
            raise ValueError("unknown guard action")
        return action, features(x, lm) if action == "offer" else {}

    def uniform(x):
        return [{"text": normalise_item(item)["text"], "score": 0.0} for item in x]

    picks = np.random.default_rng(SEED).integers(0, len(real), size=300)
    return _select({"real": [decide(x) for x in real],
                    "uniform": [decide(uniform(real[i])) for i in picks],
                    "shuffled": [decide(x) for x in user]})


def select_from_runs(guard, lm, runs):
    """P5-31 calibration outputs by run: (n-best lists, lengths, key log posteriors)."""
    if set(runs) != set(RUNS):
        raise ValueError("expected exactly the six KT guard calibration runs")
    nbests, lengths, pools = [], [], []
    for name in RUNS:
        rows, sizes, frames = runs[name]
        lp = np.asarray(frames, dtype=float)
        if (len(rows) != len(sizes) or lp.ndim != 2 or lp.shape[1] != len(KEY_VOCAB)
                or not np.isfinite(lp).all()
                or not np.allclose(np.logaddexp.reduce(lp, axis=1), 0, atol=1e-5)):
            raise ValueError("inconsistent KT calibration inputs")
        nbests.extend(rows)
        lengths.extend(sizes)
        pools.append(lp)
    pool = np.concatenate(pools)
    if not len(pool):
        raise ValueError("empty key-window pool")

    def nulls_for(sizes, seed):
        rng = np.random.default_rng(seed)
        for length in sizes:
            k = max(1, length)
            ids = rng.integers(0, len(pool), size=k)
            yield nbest_of_frames(pool[ids], np.arange(k) * 0.25)

    return select(guard, lm, nbests, lengths, nulls_for)
