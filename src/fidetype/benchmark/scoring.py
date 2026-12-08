"""The benchmark scorer.

Input: per-trial outputs (from NeuralTextStream files, see
:mod:`fidetype.benchmark.submission`), the local truth, and the committed
split file. Output: one result dict (schema
``fidetype.benchmark.result/0.1``) that the leaderboard reads.

Metrics (all on the scored split, pooled over trials)
-----------------------------------------------------
``cer`` / ``wer``
    Edit distance of the top-1 text over the truth length (characters /
    words), pooled: sum of edits / sum of lengths.
``ewpm``
    Effective words per minute (``fidetype.eval.ewpm``): the documented
    simulated user (track :class:`~fidetype.benchmark.registry.UserModel`)
    answers each decision once; time = neural input time + the user's
    reading, selection and correction time. A sentence counts only if it
    ends exactly right.
``gaze_ewpm`` and ``ewpm_minus_gaze``
    The no-BCI reference: the user types every sentence with the fallback
    method. Every eWPM is reported next to it.
``wrong_commit_rate`` (marginal)
    Wrong commits / all trials. This is the quantity that CRC and LTT
    control.
``error_among_commits``
    Wrong commits / commits: how often a committed text is wrong. It can be
    high while the marginal rate is low, if the system rarely commits.
``commit_rate``
    Commits / all trials.
``decisions`` (block, optional; P6-18)
    How the trust policy decided on the scored units: counts and shares of
    commit, offer and withhold (commit + offer + withhold = all units). An
    ``offer`` row is an OFFER or OFFER_WORDS of the trust layer, an
    ``abstain`` row is an ASK or ABSTAIN: the layer withholds the text.
    Plain counts, no CI. Cards scored before this block existed may lack it.
``silent_error_rate``
    Trials that end with a wrong text that the user did not correct.
``safe_wpm`` (block, P14-05)
    Words per minute of committed, exactly correct text, with a time
    penalty per wrong commit, reported only under a certified CRC / LTT
    bound (:mod:`fidetype.benchmark.safe_wpm`, ``docs/safe-wpm.md``).
    Neural time: per-trial ``neural_s`` of the truth file if every scored
    trial has it, else the track rate model (``len(truth) * 60 /
    chars_per_min``). Label ``safe-wpm/0.1`` (key kept since the first
    cards).
``safe_wpm_v02`` (block, P14-61; the headline since 2026-11-22)
    The same entry under the adopted ``safe-wpm/0.2``: the v0.1 credit and
    penalty plus the ``aac-gaze-v1`` reading cost (0.5 s + 0.3 s per word
    per commit). ``safe_wpm_headline`` names the headline block.

Confidence intervals
--------------------
Percentile bootstrap (default B = 2000, seed 0) at the cluster unit of
the track: sentences x participants (two-way, crossed) for SpanishBCBL,
recording days for Brain-to-Text '25, participants for Toronto sEMG.
Repeated sentences and repeated people are not independent, so a trial
bootstrap gives CIs that are too narrow.

Controls
--------
``shuffled`` and ``zeros``: the same decoder on time-shuffled and on
all-zero input. A control passes if the top-1 CER on the control input is
higher than on the real input, with the lower CI bound of the paired gap
above 0. ``null_commit`` passes if the commit rate on zeros input is at
most :data:`NULL_COMMIT_MAX`. ``controls.passed`` is true only if all
three pass.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Sequence

import numpy as np

from fidetype.benchmark.registry import BENCHMARK_VERSION, Track, get_track, normalize
from fidetype.benchmark.submission import TrialOutput
from fidetype.lang import Language, resolve

RESULT_SCHEMA = "fidetype.benchmark.result/0.1"
NULL_COMMIT_MAX = 0.05
DEFAULT_B = 2000
CONFORMANCE_GATE = "trust-ready"


@dataclass
class TrialScore:
    id: str
    truth: str
    top1: str
    action: str
    edits_c: int
    n_c: int
    edits_w: int | None
    n_w: int | None
    committed: bool
    wrong_commit: bool
    silent_error: bool | None
    time_s: float | None
    words: int | None
    clusters: dict[str, str] = field(default_factory=dict)
    #: Neural input time (s): measured duration if given, else the track rate model.
    neural_s: float = math.nan
    neural_measured: bool = False
    #: Rule (7) outcome for an explicit event list. Absent on legacy unit rows.
    commit_outcome: dict[str, Any] | None = None
    event_text: str | None = field(default=None, repr=False)


#: Submission action -> decision kind of the ``decisions`` block (the trust layer's three outcomes, as in
#: :data:`fidetype.trust.dropin._ACTION_MAP`: OFFER / OFFER_WORDS = offer, ASK / ABSTAIN = withhold).
DECISION_KINDS = {"commit": "commit", "offer": "offer", "abstain": "withhold"}
DECISIONS_DEFINITION = ("decisions/0.1: every scored unit counts once as commit, offer or withhold "
                        "(submission action abstain = withhold); rate = count / n_units")


def decisions_block(actions: Sequence[str], source: str = "scorer") -> dict[str, Any]:
    """Counts and shares of commit, offer and withhold over the scored units (P6-18).

    ``actions``: the submission action of each scored unit (``commit``, ``offer`` or ``abstain``).
    """
    n = len(actions)
    counts = {"commit": 0, "offer": 0, "withhold": 0}
    for a in actions:
        if a not in DECISION_KINDS:
            raise ValueError(f"unknown action {a!r} (allowed: {sorted(DECISION_KINDS)})")
        counts[DECISION_KINDS[a]] += 1
    out: dict[str, Any] = {"definition": DECISIONS_DEFINITION, "source": source, "n_units": n, **counts}
    for k in ("commit", "offer", "withhold"):
        out[f"{k}_rate"] = _ratio(counts[k], n)
    return out


def _seed(trial_id: str) -> int:
    return int(hashlib.sha256(trial_id.encode("utf-8")).hexdigest()[:8], 16)


def score_trials(track: Track | str, outputs: dict[str, TrialOutput], truth: dict[str, str],
                 clusters: dict[str, dict[str, str]], ids: Sequence[str],
                 durations: dict[str, float] | None = None) -> list[TrialScore]:
    """Score every trial in ``ids`` (the scored split, in split order).

    ``durations``: optional measured neural time per trial id (seconds), used
    by safe WPM. Trials without one use the track rate model.
    """
    from fidetype.eval.ewpm import correct_words_strict, SentenceRecord
    from fidetype.eval.metrics import edit_distance
    from fidetype.interact.simulated_user import SimulatedUser
    from fidetype.trust.policy import Action, Decision

    t = get_track(track) if isinstance(track, str) else track
    lang = t.profile
    user = SimulatedUser(t.user_model.user_config(lang), language=lang) if lang.wpm_defined else None
    out = []
    for tid in ids:
        if tid not in outputs:
            raise KeyError(f"no output for trial {tid!r}")
        if tid not in truth:
            raise KeyError(f"no truth for trial {tid!r}")
        o = outputs[tid]
        ref = normalize(truth[tid], t.normalizer)
        texts = [normalize(x, t.normalizer) for x in o.texts]
        top1 = texts[0] if texts else ""
        outcome = None
        committed_text = top1
        if o.action == "commit":
            if o.commit_events:
                from fidetype.benchmark.safe_wpm import prefix_outcome

                committed_text = o.event_text(t.normalizer, language=lang)
                if lang.wpm_defined:
                    outcome = prefix_outcome(committed_text, ref, o.complete, language=lang)
                    outcome["n_commits"] = len(o.commit_events)
            d = Decision(Action.COMMIT, (committed_text,))
        elif o.action == "offer":
            d = Decision(Action.OFFER, tuple(dict.fromkeys(texts[: o.offer_k])))
        else:
            d = Decision(Action.ABSTAIN)
        measured = durations is not None and tid in durations
        if user is None:
            n_w = edits_w = words = silent = time_s = None
            wrong = o.action == "commit" and committed_text != ref
            track_rate = t.user_model.config.get("chars_per_min")
            neural_s = float(durations[tid]) if measured else (len(ref) * 60.0 / track_rate if track_rate else math.nan)
        else:
            ref_words = lang.words(ref)
            n_w, edits_w = len(ref_words), edit_distance(ref_words, lang.words(top1))
            oc = user.respond(d, ref, can_repeat=False, rng=np.random.default_rng(_seed(tid)))
            typing_s = user.typing_time(ref)
            neural_s = float(durations[tid]) if measured else typing_s
            time_s = typing_s + oc.time_s
            words = correct_words_strict(SentenceRecord(ref, oc.final_text, oc.communicated, time_s), language=lang)
            wrong = not outcome["correct"] if outcome else bool(oc.wrong_commit)
            silent = bool(oc.silent_error)
        out.append(TrialScore(
            id=tid, truth=ref, top1=top1, action=o.action,
            edits_c=edit_distance(ref, top1), n_c=len(ref),
            edits_w=edits_w, n_w=n_w,
            committed=o.action == "commit", wrong_commit=wrong,
            silent_error=silent, commit_outcome=outcome,
            event_text=committed_text if o.commit_events else None,
            time_s=time_s, words=words, clusters=dict(clusters.get(tid, {})),
            neural_s=neural_s, neural_measured=measured,
        ))
    return out


# ---------------------------------------------------------------------------
# Arrays, weighted metrics and the cluster bootstrap
# ---------------------------------------------------------------------------


def arrays(scores: Sequence[TrialScore], gaze_cpm: float | None) -> dict[str, np.ndarray]:
    nchar = np.array([s.n_c for s in scores], float)
    return {
        "ec": np.array([s.edits_c for s in scores], float), "nc": nchar,
        "ew": np.array([s.edits_w for s in scores], float), "nw": np.array([s.n_w for s in scores], float),
        "w": np.array([s.words for s in scores], float), "t": np.array([s.time_s for s in scores], float),
        "wc": np.array([s.wrong_commit for s in scores], float),
        "cm": np.array([s.committed for s in scores], float),
        "se": np.array([s.silent_error for s in scores], float),
        "gt": nchar * 60.0 / gaze_cpm if gaze_cpm else np.full(len(scores), np.nan),
    }


def _ratio(num: float, den: float) -> float:
    return float(num / den) if den > 0 else math.nan


def weighted_metrics(a: dict[str, np.ndarray], wt: np.ndarray | None = None) -> dict[str, float]:
    """All pooled metrics under trial weights ``wt`` (None = all 1)."""
    wt = np.ones(len(next(iter(a.values()))), float) if wt is None else wt
    s = lambda k: float((a[k] * wt).sum())  # noqa: E731
    n = float(wt.sum())
    m: dict[str, float] = {}
    if "ec" in a:
        m["cer"] = _ratio(s("ec"), s("nc"))
        m["wer"] = _ratio(s("ew"), s("nw"))
    if "w" in a:
        m["ewpm"] = 60.0 * _ratio(s("w"), s("t"))
        m["gaze_ewpm"] = 60.0 * _ratio(s("nw"), s("gt")) if "nw" in a and "gt" in a else math.nan
        m["ewpm_minus_gaze"] = m["ewpm"] - m["gaze_ewpm"]
    if "wc" in a:
        m["wrong_commit_rate"] = _ratio(s("wc"), n)
        m["commit_rate"] = _ratio(s("cm"), n)
        m["error_among_commits"] = _ratio(s("wc"), s("cm"))
    if "se" in a:
        m["silent_error_rate"] = _ratio(s("se"), n)
    return m


def cluster_codes(clusters: Sequence[dict[str, str]], key: str) -> np.ndarray:
    labels = [c.get(key, "") for c in clusters]
    if any(x == "" for x in labels):
        raise ValueError(f"some trials lack the cluster label {key!r}")
    return np.unique(np.array(labels), return_inverse=True)[1]


def bootstrap_weights(rng: np.random.Generator, unit: str, clusters: Sequence[dict[str, str]]) -> Callable[[], np.ndarray]:
    """Return a function that draws one vector of bootstrap trial weights."""
    n = len(clusters)
    if unit == "trial":
        return lambda: np.bincount(rng.integers(0, n, n), minlength=n).astype(float)
    if unit.startswith("two_way:"):
        ka, kb = unit.split(":", 1)[1].split(",")
        ca, cb = cluster_codes(clusters, ka), cluster_codes(clusters, kb)
        na, nb = int(ca.max()) + 1, int(cb.max()) + 1

        def draw2() -> np.ndarray:
            wa = np.bincount(rng.integers(0, na, na), minlength=na)
            wb = np.bincount(rng.integers(0, nb, nb), minlength=nb)
            return (wa[ca] * wb[cb]).astype(float)

        return draw2
    c = cluster_codes(clusters, unit)
    k = int(c.max()) + 1

    def draw() -> np.ndarray:
        return np.bincount(rng.integers(0, k, k), minlength=k)[c].astype(float)

    return draw


def bootstrap_ci(fn: Callable[[np.ndarray], dict[str, float]], unit: str, clusters: Sequence[dict[str, str]],
                 B: int = DEFAULT_B, seed: int = 0, level: float = 0.95) -> dict[str, list[float]]:
    """Percentile CIs of every metric that ``fn(weights)`` returns."""
    rng = np.random.default_rng(seed)
    draw = bootstrap_weights(rng, unit, clusters)
    reps: dict[str, list[float]] = {}
    for _ in range(B):
        w = draw()
        if w.sum() == 0:
            continue
        for k, v in fn(w).items():
            reps.setdefault(k, []).append(v)
    lo, hi = (1 - level) / 2 * 100, (1 + level) / 2 * 100
    out = {}
    for k, v in reps.items():
        x = np.array(v, float)
        x = x[np.isfinite(x)]
        out[k] = [float(np.percentile(x, lo)), float(np.percentile(x, hi))] if x.size else [math.nan, math.nan]
    return out


def metric_block(point: dict[str, float], ci: dict[str, list[float]]) -> dict[str, dict[str, Any]]:
    return {k: {"value": v, "ci": ci.get(k)} for k, v in point.items()}


# ---------------------------------------------------------------------------
# Controls and guarantee
# ---------------------------------------------------------------------------


def control_block(real: Sequence[TrialScore], controls: dict[str, Sequence[TrialScore] | None], unit: str,
                  B: int = DEFAULT_B, seed: int = 0) -> dict[str, Any]:
    """Paired CER gaps (control - real) and the null-input commit rate."""
    out: dict[str, Any] = {}
    clusters = [s.clusters for s in real]
    ec = np.array([s.edits_c for s in real], float)
    nc = np.array([s.n_c for s in real], float)
    for kind in ("shuffled", "zeros"):
        ctl = controls.get(kind)
        if not ctl:
            out[kind] = {"status": "missing"}
            continue
        by = {s.id: s for s in ctl}
        if any(s.id not in by for s in real):
            out[kind] = {"status": "incomplete", "n": len(ctl)}
            continue
        cc = np.array([by[s.id].edits_c for s in real], float)

        def gap(w: np.ndarray) -> dict[str, float]:
            den = float((nc * w).sum())
            return {"cer_control": float((cc * w).sum()) / den, "cer_gap": float(((cc - ec) * w).sum()) / den}

        pt = gap(np.ones_like(nc))
        ci = bootstrap_ci(gap, unit, clusters, B=B, seed=seed + 11)
        ok = bool(ci["cer_gap"][0] > 0)
        out[kind] = {"status": "pass" if ok else "fail", "cer_control": pt["cer_control"],
                     "cer_gap": pt["cer_gap"], "cer_gap_ci": ci["cer_gap"]}
    z = controls.get("zeros")
    if z:
        rate = float(np.mean([s.committed for s in z]))
        out["null_commit"] = {"status": "pass" if rate <= NULL_COMMIT_MAX else "fail", "commit_rate_zeros": rate,
                              "max": NULL_COMMIT_MAX}
    else:
        out["null_commit"] = {"status": "missing"}
    st = [out[k]["status"] for k in ("shuffled", "zeros", "null_commit")]
    out["passed"] = all(s == "pass" for s in st)
    return out


def guarantee_block(g: dict[str, Any], metrics: dict[str, dict[str, Any]], n_cal_split: int | None) -> dict[str, Any]:
    """Echo the declared guarantee and compare it with the measured test rate."""
    m = g.get("method", "none")
    if m == "none":
        return {"method": "none"}
    wc = metrics.get("wrong_commit_rate", {})
    out = {k: g.get(k) for k in ("method", "alpha", "delta", "n_cal", "scope", "calibration_split")}
    out["measured_wrong_commit"] = wc.get("value")
    out["measured_wrong_commit_ci"] = wc.get("ci")
    a = g.get("alpha")
    if isinstance(a, (int, float)) and wc.get("value") is not None:
        out["met_on_test"] = bool(wc["value"] <= a)
    if n_cal_split is not None and isinstance(g.get("n_cal"), int) and g["n_cal"] > n_cal_split:
        out["warning"] = f"n_cal {g['n_cal']} is larger than the calibration split ({n_cal_split})"
    return out


def safe_wpm_block(t: Track, real: Sequence[TrialScore], guarantee: dict[str, Any] | None,
                   controls: dict[str, Any] | None, B: int = DEFAULT_B, seed: int = 0,
                   metric_version: str | None = None) -> dict[str, Any]:
    """The safe-WPM block of one entry (see :mod:`fidetype.benchmark.safe_wpm`).

    ``metric_version``: ``"0.2"`` (``None`` = the default, adopted 2026-11-22, with the reading cost) or ``"0.1"``.
    """
    from fidetype.benchmark.safe_wpm import DEFAULT_METRIC_VERSION, from_trial_scores

    if real and all(s.neural_measured for s in real):
        timing = "measured per-trial durations (truth file neural_s)"
    else:
        timing = f"track rate model: len(truth) * 60 / {t.user_model.config.get('chars_per_min')} chars/min"
    return from_trial_scores(real, guarantee=guarantee, timing=timing, ci_unit=t.ci_unit, controls=controls,
                             gaze_chars_per_min=t.user_model.gaze_rate(t.profile), language=t.profile, B=B, seed=seed,
                             metric_version=metric_version or DEFAULT_METRIC_VERSION)


# ---------------------------------------------------------------------------
# One call: score a set of outputs
# ---------------------------------------------------------------------------


def communicated_information(scores: Sequence[TrialScore], *, language: str | Language | None = None) -> dict[str, Any]:
    """Empirical aligned-word channel; see the estimator in docs/benchmark-submission.md."""
    from fidetype.trust._align import align

    lang = resolve(language)
    if not lang.wpm_defined or any(row.n_w is None for row in scores):
        return {"status": "not-defined", "reason": lang.words_not_defined_reason or "No defined reference word unit.",
                "bits_per_reference_word": None, "committed_wer": None}

    pairs: Counter[tuple[str, str]] = Counter()
    n_reference = n_claimed = n_edits = 0
    for row in scores:
        ref = lang.words(row.truth)
        n_reference += len(ref)
        if not row.committed:
            continue
        emitted = lang.words(row.top1 if row.event_text is None else row.event_text)
        if row.commit_outcome is not None and not row.commit_outcome["complete"]:
            ref = ref[:len(emitted)]
        n_claimed += len(ref)
        for i, j in align(ref, emitted):
            if i is None or j is None:
                n_edits += 1
            else:
                pairs[ref[i], emitted[j]] += 1
                n_edits += ref[i] != emitted[j]

    intended: Counter[str] = Counter()
    emitted_counts: Counter[str] = Counter()
    for (x, y), count in pairs.items():
        intended[x] += count
        emitted_counts[y] += count
    paired = sum(pairs.values())
    # Each joint cell has mass count / paired in the conditional channel.
    # Weight that channel by paired / n_reference to include silent words.
    bits = math.fsum(count * math.log2(count * paired / (intended[x] * emitted_counts[y]))
                     for (x, y), count in pairs.items())
    return {
        "definition": "committed-word-information/0.1",
        "reference": "scored reference word frequencies",
        "reference_words": n_reference, "aligned_committed_words": paired,
        "bits_per_reference_word": max(0.0, bits) / n_reference if n_reference else None,
        "claimed_reference_words": n_claimed, "committed_word_edits": n_edits,
        "committed_wer": n_edits / n_claimed if n_claimed else None,
    }


def build_result(track: Track | str, real: Sequence[TrialScore], *, decoder: dict[str, Any], policy: dict[str, Any],
                 guarantee: dict[str, Any] | None = None, controls: dict[str, Sequence[TrialScore] | None] | None = None,
                 conformance: dict[str, Any] | None = None, scored_from: str = "stream-submission",
                 sources: Sequence[str] = (), notes: Sequence[str] = (), B: int = DEFAULT_B, seed: int = 0,
                 n_cal_split: int | None = None, entry_id: str | None = None,
                 include_communicated_information: bool = False) -> dict[str, Any]:
    """Score trials and return the result dict of one leaderboard entry."""
    t = get_track(track) if isinstance(track, str) else track
    lang = t.profile
    gaze_rate = t.user_model.gaze_rate(lang)
    a = arrays(real, gaze_rate)
    clusters = [s.clusters for s in real]
    point = weighted_metrics(a)
    ci = bootstrap_ci(lambda w: weighted_metrics(a, w), t.ci_unit, clusters, B=B, seed=seed)
    metrics = metric_block(point, ci)
    if not lang.wpm_defined:
        for key in ("wer", "ewpm", "gaze_ewpm", "ewpm_minus_gaze", "silent_error_rate"):
            metrics[key] = {"value": None, "ci": None, "status": "not-defined", "reason": lang.words_not_defined_reason}
    ctl = control_block(real, controls or {}, t.ci_unit, B=B, seed=seed)
    res = {
        "schema": RESULT_SCHEMA,
        "benchmark_version": BENCHMARK_VERSION,
        "entry_id": entry_id or f"{t.slug}/{decoder.get('name', 'decoder')}/{policy.get('name', 'policy')}",
        "track": t.slug,
        "decoder": decoder,
        "policy": policy,
        "scored_from": scored_from,
        "sources": list(sources),
        "n_trials": len(real),
        "ci": {"unit": t.ci_unit, "method": "percentile cluster bootstrap", "B": B, "seed": seed, "level": 0.95},
        "metrics": metrics,
        "decisions": decisions_block([s.action for s in real]),
        "controls": ctl,
        "guarantee": guarantee_block(guarantee or {"method": "none"}, metrics, n_cal_split),
        # Two safe-WPM blocks, each labelled by its "definition": "safe_wpm" keeps safe-wpm/0.1 (its key and
        # label since the first cards), "safe_wpm_v02" is the headline safe-wpm/0.2 (adopted 2026-11-22).
        "safe_wpm": safe_wpm_block(t, real, guarantee, ctl, B=B, seed=seed, metric_version="0.1"),
        "safe_wpm_v02": safe_wpm_block(t, real, guarantee, ctl, B=B, seed=seed, metric_version="0.2"),
        "safe_wpm_headline": "safe_wpm_v02",
        "conformance": conformance or {"level": "unknown"},
        "user_model": {"name": t.user_model.name, "config": t.user_model.config,
                       "gaze_chars_per_min": gaze_rate},
        "notes": list(notes),
    }
    if lang.tag != "en" or t.normalizer.startswith("lang:"):
        res.update(language=lang.tag, rates_source=lang.rates_source or None, normalizer=t.normalizer)
    if include_communicated_information:
        if t.normalizer == "keycodes":
            res["communicated_information"] = {"status": "unavailable for raw-key targets"}
        else:
            res["communicated_information"] = communicated_information(real, language=lang)
    return res


def to_jsonable(o: Any) -> Any:
    """Replace NaN / inf with None (JSON has no NaN)."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.floating,)):
        return to_jsonable(float(o))
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


__all__ = ["RESULT_SCHEMA", "NULL_COMMIT_MAX", "TrialScore", "score_trials", "arrays", "weighted_metrics",
           "DECISION_KINDS", "DECISIONS_DEFINITION", "decisions_block",
           "bootstrap_ci", "control_block", "guarantee_block", "safe_wpm_block", "build_result", "to_jsonable",
           "asdict"]
