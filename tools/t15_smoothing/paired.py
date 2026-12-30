"""P14-27 paired endpoints, in memory only. Centered smoothing is offline.

Caller must independently authenticate the ordered val_eval roster, native
20 ms lengths, normalized word and phoneme references, training recipe and
checkpoint selection, raw T=1 edits and sorted guard-input decisions. Supply
frozen evidence from separate original sentence-guard calibrations, including
the seed-0 val_select split and SDK safe-wpm/0.1 replay_block per arm. Check
provenance and authorization upstream. Agreement here cannot establish them.
"""
from dataclasses import dataclass
import math
import re

from fidetype.adapters.b2t25 import BIN_S, PATCH_SIZE, PATCH_STRIDE
from fidetype.benchmark.safe_wpm import controls_from_sheet, guarantee_from_sheet, safe_wpm
from fidetype.trust.policy import DEFAULT_GRID
from fidetype.trust.risk_control import DEFAULT_LTT_GRID, binomial_pvalue

from .comparison import TIMING, require, target


@dataclass(frozen=True, repr=False)
class Trial:
    unit: str  # opaque SHA256 of original identity
    reference: str  # SHA256 binding both normalized references
    phones: int
    words: int
    chars: int
    bins: int


@dataclass(frozen=True, repr=False)
class Row:
    trial: Trial
    phone_edits: int
    word_edits: int  # raw T=1, zero iff canonical sentence exact
    raw_exact: bool
    sorted_exact: bool
    commit: str  # none, correct, wrong (whole sorted top choice)


@dataclass(frozen=True, repr=False)
class Arm:
    smoothing: str
    lookahead_bins: int  # explicit branch only
    word_recipe: tuple  # temperature, LM weight, edit penalty, bonus
    checkpoint_sha256: str
    calibrated_checkpoint_sha256: str
    split: tuple  # three ordered tuples of opaque unit hashes, fit/grid/LTT
    sheet: dict  # original guard.sheet.to_dict()
    result: dict  # P14-05 replay_block including config_id
    rows: tuple[Row, ...]


def _is_digest(s):
    return type(s) is str and re.fullmatch("[0-9a-f]{64}", s)


def _integer(n):
    return type(n) is int and n >= 0


def _roster(trials, split):
    require(type(trials) is tuple and len(trials) == 701)
    for t in trials:
        require(type(t) is Trial and _is_digest(t.unit) and _is_digest(t.reference))
        require(all(map(_integer, (t.phones, t.words, t.chars, t.bins))))
        require(t.phones and t.words and t.chars >= 2 * t.words - 1 and t.bins >= PATCH_SIZE)
    # M4-13 eval.json and P14-05 safe-wpm.json (20 ms bins, gaze 20 chars/min).
    require(tuple(sum(getattr(t, k) for t in trials) for k in ("phones", "words", "chars", "bins"))
            == (19765, 4675, 23286, 654859))
    require(type(split) is tuple and len(split) == 3)
    for part, size in zip(split, (180, 271, 271)):
        require(type(part) is tuple and len(part) == size and all(map(_is_digest, part)))
    require(len({t.unit for t in trials} | set().union(*split)) == 701 + 722)


def _guard(arm):
    s = arm.sheet
    require(type(s) is dict and type(arm.result) is dict)
    require(_is_digest(arm.checkpoint_sha256) and arm.checkpoint_sha256 == arm.calibrated_checkpoint_sha256)
    require(type(s["config_id"]) is str and s["config_id"] and s["config_id"] == arm.result["config_id"])
    counts = (s["seed"], s["n_items"], s["n_fit"], s["n_policy"], s["n_ltt"])
    require(all(map(_integer, counts)) and counts == (0, 722, 180, 271, 271))
    require(s["input_kind"] == "logits" and s["method"] == (
        "Learn then Test, exact binomial p-values, fixed-sequence grid 1.00 -> 0.00 step 0.01, "
        "combined with the policy-grid threshold by max"))
    require(s["feasible"] is True and type(s["alpha"]) is type(s["delta"]) is float
            and s["alpha"] == .05 and s["delta"] == .1
            and s["null_max_commit_rate"] == .05 and s.get("confidence") is None)
    gate = s["commit_gate"]
    require(gate == dict(min_chars=1, min_words=0, max_guard_risk=1.0)
            and _integer(gate["min_chars"]) and _integer(gate["min_words"])
            and type(gate["max_guard_risk"]) in (int, float))
    # Paper 1 v4 combines the two thresholds by max. The 1.01 policy
    # sentinel never commits, so cannot support a certified speed result.
    lam, threshold = s["lambda_hat"], s["commit_threshold"]
    require(type(lam) in (int, float) and type(threshold) in (int, float)
            and lam in DEFAULT_LTT_GRID and threshold <= 1
            and any(threshold == max(lam, p) for p in DEFAULT_GRID["commit_p"]))
    wrong, commits, blocked = s["ltt_wrong_commits"], s["ltt_commits"], s["ltt_gate_blocked"]
    require(all(map(_integer, (wrong, commits, blocked, s["n_ltt_min"]))) and s["n_ltt_min"] == 45
            and wrong <= commits <= 271 - blocked and binomial_pvalue(wrong / 271, 271, .05) <= .1)
    nulls = {}
    require(type(s["controls"]) is list and len(s["controls"]) == 2)
    for c in s["controls"]:
        require(type(c) is dict and c["name"] in ("uniform", "shuffled"))
        n, allowed, k = c["n"], c["allowed"], c["n_commit"]
        require(all(map(_integer, (n, allowed, k))) and n == 300 and allowed == 15
                and k <= allowed and c["passed"] is True)
        if c.get("n_offer") is not None:
            require(_integer(c["n_offer"]) and k + c["n_offer"] <= n)
        nulls[c["name"]] = k
    require(len(nulls) == 2)
    return nulls


def _score(arm, name, roster):
    require(arm.smoothing == name and _integer(arm.lookahead_bins) and arm.lookahead_bins == 0)
    require(type(arm.word_recipe) is tuple and arm.word_recipe == (1, 1, 12, 3)
            and all(type(v) in (int, float) for v in arm.word_recipe))
    nulls = _guard(arm)
    rows = arm.rows
    require(type(rows) is tuple and len(rows) == len(roster))
    for r, t in zip(rows, roster):
        require(type(r) is Row and type(r.trial) is Trial and r.trial == t)
        require(all(map(_integer, (r.trial.phones, r.trial.words, r.trial.chars, r.trial.bins,
                                   r.phone_edits, r.word_edits))))
        frames = 1 + (t.bins - PATCH_SIZE) // PATCH_STRIDE
        require(r.phone_edits <= max(t.phones, frames) and r.word_edits <= max(t.words, frames))
        require(r.raw_exact is (r.word_edits == 0) and type(r.sorted_exact) is bool)
        require(r.commit in ("none", "correct" if r.sorted_exact else "wrong"))
    raw = sum(r.raw_exact for r in rows)
    exact = sum(r.sorted_exact for r in rows)
    pe, we = sum(r.phone_edits for r in rows), sum(r.word_edits for r in rows)
    # Independently reconstruct credit and rewrite cost from paired trial rows.
    block = safe_wpm([r.commit != "none" for r in rows], [r.commit == "correct" for r in rows],
                     [t.words for t in roster], [t.chars for t in roster], [t.bins * BIN_S for t in roster],
                     guarantee=guarantee_from_sheet(arm.sheet), controls=controls_from_sheet(arm.sheet),
                     timing=TIMING, metric_version="0.1")
    # Check every SDK field. Ignore producer annotations and never publish them.
    for key, expected in block.items():
        observed = arm.result[key]
        if isinstance(expected, float):  # SDK no_bci_wpm may be a NumPy float64 before JSON
            require(isinstance(observed, float))
            if expected and key in ("minutes_neural", "minutes_correction", "value",
                                    "unguarded_wpm", "wpm_no_penalty"):
                require(math.isclose(observed, expected, abs_tol=1e-12, rel_tol=0))
            else:
                require(observed == expected)
        else:
            require(type(observed) is type(expected) and observed == expected)
    require(arm.result["controls"]["passed"] is True and arm.result["status"] == "certified")
    if name == "causal":
        # Frozen M4-13 T=1, P14-23 sorted choice, P14-05 original replay.
        require((pe, we, raw, exact) == (2392, 879, 256, 257))
        require((block["n_correct_commits"], block["n_wrong_commits"], block["committed_correct_words"])
                == (87, 17, 504) and not any(nulls.values()))
        require(math.isclose(block["value"], 2.2253170716630644, rel_tol=0, abs_tol=1e-12))
    return dict(future_ms=80 if name == "centered" else 0, phone_edits=pe, word_edits=we,
                raw_exact=raw, sorted_exact=exact, per=pe / 19765, wer=we / 4675,
                raw_fraction=raw / 701, exact_fraction=exact / 701, safe_wpm=block["value"],
                guard=block, null_commits=nulls, target_4_02=target(block, exact))


def compare(causal, centered, *, roster):
    """Return aggregates only. Any failed control, uncertified arm or mismatch stops both."""
    try:
        require(type(causal) is Arm and type(centered) is Arm)
        _roster(roster, causal.split)
        require(type(centered.split) is tuple and causal.split == centered.split
                and causal.checkpoint_sha256 != centered.checkpoint_sha256
                and causal.sheet["config_id"] != centered.sheet["config_id"])
        a = _score(causal, "causal", roster)
        b = _score(centered, "centered", roster)
        delta = {k: b[k] - a[k] for k in ("per", "wer", "raw_fraction", "exact_fraction", "safe_wpm")}
        return dict(n_trials=701, causal=a, centered_offline=b, centered_minus_causal=delta)
    except (KeyError, TypeError, ValueError, ArithmeticError, IndexError, AttributeError):
        pass
    raise ValueError("incompatible paired smoothing evidence")
