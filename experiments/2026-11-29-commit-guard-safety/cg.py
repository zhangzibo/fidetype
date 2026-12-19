r"""Commit-guard follow-up of E2: prefix commits with a wrong-commit bound that is not vacuous.

Our own code, Apache-2.0. Plan: plan.md (pre-registered, user-approved 2026-11-29). Configuration: config.json.

Reuses READ-ONLY and UNCHANGED (imported, never edited):
  - ``experiments/2026-11-23-e2-self-teaching-t15/e2.py`` (E2): data store, ``log_probs``, ``fit`` (with the speed
    switch of amendment 3), ``label_set``, ``shuffle_pool``, ``Version``, ``with_day``, ``load_version``,
    ``NBestTap``, ``word_route``, ``copy_guard``, ``guard_out`` and ``make_loop`` (the E2 rule replica), ``Clock``,
    ``Log``, ``Speed``, ``speed_preflight``, ``wer_delta``. Its config.json gives the sessions, loop values, users,
    fit settings and the speed switch.
  - ``fidetype.trust``: ``calibrate(confidence="learned", commit_unit="prefix")``, ``ltt_prefix_threshold``,
    ``prefix_right``, ``longest_prefix``, ``OnlineCommitRiskControl``, ``GuardedUpdateLoop`` (base class),
    ``TrustGuardUpdater`` (base class), ``FeedbackUser``, ``ProvenanceLedger``.
New here (plan.md 3b-3e): ``PrefixGuardedLoop`` (prefix LTT on the check block; ACI target alpha x q_lower),
``PrefixGuardUpdater`` (the fixed score path: the loop gets s_1 of every item, not -inf), ``PrefixFeedbackUser``, the
session loop ``CGRun.session`` (adapted from ``e2.Run.session``) and the shadows (E2 rule replica, D1+D3, D6, D7).
Amendment 1 (amendment-1.md, 2026-11-29): the 45 check items are prompted copy-typing, so the primary loop gets the
truth of every check item (``block_truths``); the pessimistic rule (unknown offer truth = every prefix wrong) is the
secondary shadow ``pessimistic`` (report only); the prompted-gap report (``prompted_gap``) compares the block risk
with the phase-C risk at the same threshold.

Stages (``all`` runs them in order; finished parts are skipped; every part resumes from its checkpoint):
  gate     E2 must have written DONE (existence check only while E2 runs), and cg.py / config.json / launch.py /
           test_cg.py / plan.md must be committed and on origin/main. Exit code 4 = waiting.
  guard    learned prefix start guard (+ the D1+D3 sentence shadow guard) on S0-S7 val + S8, E2 base decoder
  replay   the 10 runs of plan.md section 6 in order; checkpoint after every session; GPU cap 30 h (checked before
           each part); E2 replica check after each F-U1 run; futility stop after FB-U1-s0
  summary  H-nv, H-bound, H-id, H-prec, H-value and the outcome -> summary.json (+ results/results.json, aggregates)
  check    print the gate status only
  dry      CPU-only plumbing run on S8 pseudo-sessions into a scratch folder (needs --dry-ckpt; not a result)

Exit codes: 0 done (or cap), 2 refused, 3 paused (pause / stop file), 4 waiting at the gate, 5 data stop (futility
stop, or the E2 replica fault). A file ``pause`` or ``stop`` in --out stops the job at the next safe point.
"""

from __future__ import annotations

import os
import sys

if (len(sys.argv) > 1 and sys.argv[1] in ("dry", "check")) or (
        "--device" in sys.argv and sys.argv[sys.argv.index("--device") + 1:][:1] == ["cpu"]):
    # CPU only: hide every GPU from this process before torch is imported (-1; an empty value does not hide it here).
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import argparse  # noqa: E402
import dataclasses  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
E2_DIR = HERE.parent / "2026-11-23-e2-self-teaching-t15"


def _load_e2():
    """The E2 runner module, imported by path under the name ``e2`` (pickled E2 objects need that name)."""
    if "e2" in sys.modules:
        return sys.modules["e2"]
    spec = importlib.util.spec_from_file_location("e2", E2_DIR / "e2.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["e2"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop("e2", None)
        raise
    return mod


E = _load_e2()

import numpy as np  # noqa: E402
import torch  # noqa: E402

import fidetype.trust as ft  # noqa: E402
from fidetype.trust.adaptive import FeedbackOutcome, FeedbackUser, GuardedUpdateLoop  # noqa: E402
from fidetype.trust.commit_score import longest_prefix, ltt_prefix_threshold, prefix_right  # noqa: E402
from fidetype.trust.online_risk import OnlineCommitRiskControl  # noqa: E402
from fidetype.trust.provenance import ProvenanceLedger, verify  # noqa: E402
from fidetype.trust.risk_control import DEFAULT_LTT_GRID  # noqa: E402
from fidetype.trust.session_risk import binomial_upper_pvalue  # noqa: E402
from fidetype.trust.update_hooks import TrustGuardUpdater  # noqa: E402
from fidetype.utils.atomic import replace_retry  # noqa: E402
from fidetype.utils.binomial import clopper_pearson  # noqa: E402

CG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
OUT = Path(CG["out"])
E2_OUT = Path(CG["e2_out"])
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
DERIVED = DATA_ROOT / "derived"
RESULTS = HERE / "results"
DONE_OK, REFUSED, PAUSED, WAITING, DATA_STOP = 0, 2, 3, 4, 5
USER_ID = E.USER_ID
ARMS = ("F", "FB", "SH")


def merged_config(cg: dict | None = None, e2cfg: dict | None = None) -> dict:
    """The run configuration: the E2 config (read only) with this experiment's keys on top."""
    cg = CG if cg is None else cg
    base = json.loads(json.dumps(E.CONFIG if e2cfg is None else e2cfg))
    base.update(json.loads(json.dumps(cg)))
    base["q_lower"] = dict(base["amendment_2"]["secondary_aci"]["q_lower"])
    return base


def cp_upper(k: int, n: int, level: float = 0.95) -> float | None:
    """One-sided Clopper-Pearson upper bound at ``level`` (upper end of the two-sided 1 - 2 (1 - level) interval)."""
    if n <= 0:
        return None
    return float(clopper_pearson(int(k), int(n), 1.0 - 2.0 * (1.0 - level), ndigits=None)[1])


# --- the prefix view of one guard decision ----------------------------------------------------------------------------


def prefix_out(g, tap, lp, k: int = 5, input_scale: str | None = None) -> dict:
    """One decision of guard ``g`` (not logged), with the monotone prefix scores of its top-1 words.

    One decode only: the decision equals ``g._decide_quiet(lp)``; the prefix scores are ``TrustGuard._prefix_mono``
    (read only). ``score`` = s_1 (the score of the one-word prefix) for every item with a top-1 text: the fixed score
    path of plan.md 3b (E2 gave -inf unless the start guard committed). -inf only if there is no prefix score or the
    words of the scores differ from the top-1 text (then the item never commits; counted in ``word_mismatch``)."""
    if tap is not None:
        tap.last = None
    events, _ = g._codec.events(lp, input_scale)
    sd = g._run_layer(g._layer, events)
    mono, words = g._prefix_mono(sd, events)
    nbest = tap.last if tap is not None else None
    r = g._result(*g._gate_final(sd, events))
    chosen = E.norm(r.choices[0]) if r.choices else ""
    words = [str(w) for w in words]
    full = " ".join(words)
    # The top-1 text is the whole top-1 sentence. A guard's own prefix COMMIT shows only the committed words, so
    # there the shown text must be a word prefix of the top-1 words; else (offer) it must equal them. A withhold
    # shows nothing: top-1 "" (the loop gate then refuses, as for E2's guard_out).
    if not chosen:
        top1, mismatch = "", False
    elif r.action == "commit" and g.commit_unit == "prefix":
        cw = chosen.split()
        top1, mismatch = full, not (words and words[:len(cw)] == cw)
    else:
        top1, mismatch = chosen, bool(words and full != chosen)
    ok = mono is not None and len(words) > 0 and not mismatch
    offered: list[str] = []
    for t in ([top1] if top1 else []) + [E.norm(c["text"]) for c in (nbest or [])]:
        if t and t not in offered:
            offered.append(t)
        if len(offered) >= k:
            break
    return {"top1": top1, "words": words, "mono": np.asarray(mono, dtype=np.float64) if ok else np.zeros(0),
            "score": float(mono[0]) if ok else -math.inf, "risk": float(r.guard_risk), "action": r.action,
            "p_top1": float(r.p_top1), "commit_score": r.commit_score, "offered": offered,
            "word_mismatch": mismatch}


def sentence_out(g, tap, lp, k: int = 5) -> dict:
    """One decision of the D1+D3 sentence shadow guard: the learned sentence score of every item (no -inf path)."""
    tap.last = None
    r = g._decide_quiet(lp)
    top1 = E.norm(r.choices[0]) if r.choices else ""
    s = r.commit_score
    return {"top1": top1, "score": float(s) if s is not None and top1 else -math.inf, "risk": float(r.guard_risk)}


# --- amendment 1: the truth of the check block ------------------------------------------------------------------------

CHECK_TRUTH = ("prompted", "feedback")


def block_truths(mode: str, texts, fbs, offered) -> tuple[list, list]:
    """The truths and rejected lists that the primary loop gets for the check block (amendment 1, A1-A3).

    ``prompted`` (primary): the check items are prompted copy-typing, so the truth of every item is the shown
    sentence (``texts``) and no list is rejected. ``feedback`` (the runner rule of 524244b, tests only): the truth is
    known only if the offer answer ``fbs[j]`` is accept, retype or correction; else None, and the offered list is the
    rejected list."""
    if mode == "prompted":
        return [str(t) for t in texts], [None] * len(texts)
    if mode == "feedback":
        return ([str(t) if fb.truth_known else None for t, fb in zip(texts, fbs)],
                [None if fb.truth_known else list(o) for fb, o in zip(fbs, offered)])
    raise ValueError(f"check_truth must be one of {CHECK_TRUTH}")


def shadow_prefix_block(loop, views, truths) -> list[tuple[np.ndarray, np.ndarray]]:
    """(scores, prefix_right) per check item for a shadow's prefix LTT. A gate refusal gives no score; a None truth
    makes every prefix wrong (the pessimistic rule)."""
    out = []
    for o, t in zip(views, truths):
        gate_ok = loop.gate_violation(o["top1"] or None, o["risk"], bool(o["top1"]), need_risk=True) is None
        sc = o["mono"] if (gate_ok and o["mono"].size) else np.zeros(0)
        rt = prefix_right(o["words"], E.norm(t).split()) if t is not None else np.zeros(len(o["words"]), bool)
        out.append((sc, rt))
    return out


def block_wrong(block, lam: float) -> tuple[int, int]:
    """(wrong commits, items) of a prefix block at threshold ``lam`` (the LTT loss)."""
    wrong = 0
    if math.isfinite(lam):
        for sc, rt in block:
            kk = longest_prefix(sc, lam)
            wrong += int(kk > 0 and not bool(rt[kk - 1]))
    return wrong, len(block)


def prompted_gap(per_session: list[dict]) -> dict:
    """Amendment 1, section 6 (descriptive, no rule): the prompted check block's risk at ``lambda_session`` vs the
    phase-C risk at the same threshold (simulator truth, before ACI and alarm), item-weighted over the sessions
    with a finite ``lambda_session``."""
    ss = [p for p in per_session if p.get("block_n") and p.get("lambda_session") is not None
          and math.isfinite(p["lambda_session"])]
    bw, bn = sum(p["block_wrong"] for p in ss), sum(p["block_n"] for p in ss)
    cw, cn = sum(p["c_wrong_at_lambda"] for p in ss), sum(p["items"] for p in ss)
    br, cr = (bw / bn if bn else None), (cw / cn if cn else None)
    return {"sessions": len(ss), "block_wrong": bw, "block_n": bn, "block_risk": br,
            "phase_c_wrong_at_lambda": cw, "phase_c_n": cn, "phase_c_risk_at_lambda": cr,
            "diff_phase_c_minus_block": None if br is None or cr is None else cr - br,
            "sessions_phase_c_risk_above_block": sum(p["c_wrong_at_lambda"] / max(1, p["items"])
                                                     > p["block_wrong"] / p["block_n"] for p in ss),
            "label_sources": {"session_threshold": "prompted-truth", "h_bound": "simulator truth",
                              "aci": "user-feedback"}}


# --- amendment 2 (amendment-2.md; user-approved 2026-12-03, review fixes 2026-12-03): code defaults off ------------

PA2_DEFAULTS = {"wer_gate": "off", "wer_gate_arms": {}, "wer_gate_margin": 0.02, "pre_replay_check": False,
                "pre_replay_min_commits": 45, "pre_replay_draws": 200, "pre_replay_seed": 0,
                "pre_replay_user": "U1", "pre_replay_min_rate": 0.10, "pre_replay_run_items": 4495,
                "pre_replay_quantile": 0.05, "pre_replay_floor_margin": 1.5, "pre_replay_sessions": 36,
                "pre_replay_run_resamples": 2000, "offer_control": "default"}
WER_GATE_MODES = ("off", "report", "enforce")
OFFER_CONTROL_MODES = ("default", "warn", "refuse")


def pa2(cfg: dict) -> dict:
    """The switches of amendment 2 (config ``amendment_2_switches``); a missing key is off."""
    p = json.loads(json.dumps(PA2_DEFAULTS))
    p.update({k: v for k, v in cfg.get("amendment_2_switches", {}).items() if not k.startswith("_")})
    p["wer_gate_arms"] = {k: v for k, v in dict(p["wer_gate_arms"]).items() if not k.startswith("_")}
    for m in [p["wer_gate"], *p["wer_gate_arms"].values()]:
        if m not in WER_GATE_MODES:
            raise ValueError(f"amendment_2_switches.wer_gate / wer_gate_arms must be one of {WER_GATE_MODES}")
    if any(a not in ARMS for a in p["wer_gate_arms"]):
        raise ValueError(f"amendment_2_switches.wer_gate_arms: arms must be in {ARMS}")
    if p["offer_control"] not in OFFER_CONTROL_MODES:
        raise ValueError(f"amendment_2_switches.offer_control must be one of {OFFER_CONTROL_MODES}")
    return p


def gate_mode(cfg: dict, arm: str) -> str:
    """The update-gate mode of one arm (review fix 3): ``wer_gate_arms[arm]`` if set, else ``wer_gate``."""
    p = pa2(cfg)
    return str(p["wer_gate_arms"].get(arm, p["wer_gate"]))


def wer_gate_check(ch_texts, cp_texts, truths, margin: float = 0.02) -> dict:
    """Gap 441 (P15-84), amendment 2: the block word error rate of a challenger vs one comparator (report helper).

    The challenger passes only if its block WER is at most the comparator's + ``margin`` (absolute). Since the
    review fixes of 2026-12-03 the live gate is :func:`update_gate_check` (phoneme error rate vs min(champion, frozen
    base)); this function gives its WER report. Also reported (no rule): per-item worse / better counts by word
    errors and the one-sided sign-test p-value for "the challenger is worse"."""
    if not (len(ch_texts) == len(cp_texts) == len(truths)) or not truths:
        raise ValueError("give one challenger text, one champion text and one truth per check item")
    if any(t is None for t in truths):
        raise ValueError("the WER check needs the truth of every check item (prompted block, amendment 1)")
    ch_e = cp_e = n = worse = better = 0
    for a, b, t in zip(ch_texts, cp_texts, truths):
        ea, nw = E.word_errors(a or "", t)
        eb, _ = E.word_errors(b or "", t)
        ch_e, cp_e, n = ch_e + ea, cp_e + eb, n + nw
        worse += ea > eb
        better += ea < eb
    ch_wer, cp_wer = ch_e / max(1, n), cp_e / max(1, n)
    diff = ch_wer - cp_wer
    p = binomial_upper_pvalue(worse, worse + better, 0.5) if worse + better else 1.0
    return {"passed": bool(diff <= float(margin) + 1e-12), "challenger_wer": ch_wer, "champion_wer": cp_wer,
            "diff": diff, "margin": float(margin), "n_items": len(truths), "n_words": n, "worse_items": worse,
            "better_items": better, "sign_p_worse": float(p)}


def _ph_errors(lps, items) -> list[tuple[int, int]]:
    """(phoneme edits, phonemes) per item of the greedy CTC output (the measure of ``E._per``)."""
    return [(int(E.M.edit(list(it["ph"]), E.M.greedy(lp))), int(len(it["ph"]))) for it, lp in zip(items, lps)]


def update_gate_check(items, ch_lps, cp_lps, base_lps=None, ch_texts=None, cp_texts=None, base_texts=None,
                      margin: float = 0.02) -> dict:
    """Gap 441 (P15-84), amendment 2 with the review fixes of 2026-12-03: the update gate of a decoder challenger.

    Measure: the block phoneme error rate (PER) of the greedy CTC output on the 45 prompted check items (the
    measure of the E2 evidence; amendment-2.md 1c). Reference: min(champion PER, frozen base PER) on the same
    items, so one bad accept can not move the reference (review fix 1). ``base_lps`` None: the champion is the
    base decoder. The challenger passes only if its PER <= reference PER + ``margin``. The block WER of the three
    decoders is reported next to it (no rule; the WER is near 1.0 and saturates)."""
    n = len(items)
    if not n or len(ch_lps) != n or len(cp_lps) != n or (base_lps is not None and len(base_lps) != n):
        raise ValueError("give the challenger, champion (and base) log-probs of every check item")
    base_is_champion = base_lps is None
    ch, cp = _ph_errors(ch_lps, items), _ph_errors(cp_lps, items)
    bs = cp if base_is_champion else _ph_errors(base_lps, items)
    nph = sum(x[1] for x in ch)
    rate = lambda xs: sum(x[0] for x in xs) / max(1, nph)  # noqa: E731
    ch_per, cp_per, bs_per = rate(ch), rate(cp), rate(bs)
    ref_name, ref = ("champion", cp) if cp_per <= bs_per else ("base", bs)
    ref_per = min(cp_per, bs_per)
    diff = ch_per - ref_per
    worse = sum(a[0] > b[0] for a, b in zip(ch, ref))
    better = sum(a[0] < b[0] for a, b in zip(ch, ref))
    p = binomial_upper_pvalue(worse, worse + better, 0.5) if worse + better else 1.0
    out = {"measure": "PER", "passed": bool(diff <= float(margin) + 1e-12), "challenger_per": ch_per,
           "champion_per": cp_per, "base_per": bs_per, "reference": ref_name, "reference_per": ref_per,
           "diff": diff, "margin": float(margin), "n_items": n, "n_phonemes": nph, "base_is_champion": base_is_champion,
           "worse_items": int(worse), "better_items": int(better), "sign_p_worse": float(p), "wer": None}
    if ch_texts is not None and cp_texts is not None:
        truths = [it["text"] for it in items]
        bt = cp_texts if base_is_champion or base_texts is None else base_texts
        w_cp = wer_gate_check(ch_texts, cp_texts, truths, margin)
        w_bs = wer_gate_check(ch_texts, bt, truths, margin)
        out["wer"] = {"challenger_wer": w_cp["challenger_wer"], "champion_wer": w_cp["champion_wer"],
                      "base_wer": w_bs["champion_wer"],
                      "diff_vs_min": w_cp["challenger_wer"] - min(w_cp["champion_wer"], w_bs["champion_wer"]),
                      "note": "report only, no rule"}
    return out


def simulate_live_commits(guard, views, texts, cfg: dict) -> dict:
    """Gap 442, review fix 2 (2026-12-03): the predicted commit rate of the live rule, on CPU, from the start guard's
    calibration items.

    Per draw: a random 45-item check block (``n_check``) from the calibration items gives ``lambda_session`` by the
    live session LTT (``shadow_prefix_block`` + ``ltt_prefix_threshold``, alpha, delta, the LTT grid); a fresh live
    loop (``make_prefix_loop``: lambda_1 start, ACI target alpha x q_lower of ``pre_replay_user``) then decides
    every held-out item in random order (``PrefixGuardedLoop.decide`` / ``observe``, the commit gate, the alarm),
    with the simulated user's observed loss (``PrefixFeedbackUser``). The commit rate of a draw = commits / held-out
    items. A run has ``pre_replay_sessions`` (36) sessions, each with its own block: the commits per run of one
    simulated run = the mean rate of ``pre_replay_sessions`` draws (drawn with replacement, ``pre_replay_run_resamples``
    runs) x ``pre_replay_run_items``. ``views``: ``prefix_out`` of each item; ``texts``: the truths. Not simulated: drift from S0-S8 to the
    replay sessions, the recalibration null controls, decoder updates."""
    p, L = pa2(cfg), cfg["loop"]
    user = str(p["pre_replay_user"])
    q, u = float(cfg["q_lower"][user]), cfg["users"][user]
    puser = PrefixFeedbackUser(FeedbackUser(p_notice=u["p_notice"], p_retype=u["p_retype"], p_sloppy=u["p_sloppy"]))
    lam1 = lam_of(guard.commit_score.threshold)
    n, nB = len(views), int(L["n_check"])
    grid = tuple(DEFAULT_LTT_GRID)
    floor = float(cfg["rules"]["futility_min_commits"]) * float(p["pre_replay_floor_margin"])
    run_items = int(p["pre_replay_run_items"])
    rates, wrongs, offer_only = [], [], 0
    if n > nB:
        for draw in range(int(p["pre_replay_draws"])):
            rng = np.random.default_rng([int(p["pre_replay_seed"]), draw])
            perm = rng.permutation(n)
            blk, held = perm[:nB], perm[nB:]
            loop = make_prefix_loop(cfg, None, "pre-replay-sim", lam1, q)
            block = shadow_prefix_block(loop, [views[i] for i in blk], [texts[i] for i in blk])
            lam = float(ltt_prefix_threshold([b[0] for b in block], [b[1] for b in block], L["alpha"], L["delta"],
                                             grid)["threshold"])
            commits = wrong = 0
            if math.isfinite(lam) and lam <= loop.score_max:
                loop.start_session("sim")
                loop.lambda_session, loop.calibrated, loop.accepted = lam, True, True
                for i in held:
                    o = views[i]
                    dec = loop.decide(o["score"], text_ok=bool(o["top1"]), text=o["top1"] or None,
                                      guard_risk=o["risk"])
                    if dec.commit:
                        kk = longest_prefix(o["mono"], dec.threshold)
                        fb, info = puser.respond_prefix(o["words"], kk, texts[i], o["offered"], rng)
                        commits += 1
                        wrong += not info["right"]
                        loop.observe(dec, fb.observed_commit_loss)
                    else:
                        loop.observe(dec, None)
            else:
                offer_only += 1
            rates.append(commits / len(held))
            wrongs.append(wrong / commits if commits else None)
    r = np.asarray(rates, dtype=np.float64)
    med = float(np.median(r)) if r.size else 0.0
    qlo = float(np.quantile(r, float(p["pre_replay_quantile"]))) if r.size else 0.0  # one session (report)
    run_q = 0.0
    if r.size:
        rr = np.random.default_rng([int(p["pre_replay_seed"]), 10 ** 6])
        runs = r[rr.integers(0, r.size, (int(p["pre_replay_run_resamples"]), int(p["pre_replay_sessions"])))].mean(1)
        run_q = float(np.quantile(runs, float(p["pre_replay_quantile"])))
    ws = [w for w in wrongs if w is not None]
    passed = bool(r.size and med >= float(p["pre_replay_min_rate"]) and run_q * run_items >= floor)
    return {"draws": int(r.size), "n_check": nB, "n_held_out": max(0, n - nB), "user": user, "q_lower": q,
            "lambda_1": lam1, "rate_mean": float(r.mean()) if r.size else 0.0, "rate_median": med,
            "rate_quantile_session": qlo, "draws_zero_commits": int((r == 0).sum()),
            "quantile": float(p["pre_replay_quantile"]), "sessions_per_run": int(p["pre_replay_sessions"]),
            "commits_per_run_median": med * run_items, "rate_quantile_run": run_q,
            "commits_per_run_quantile": run_q * run_items,
            "run_items": run_items, "min_rate": float(p["pre_replay_min_rate"]), "floor_commits": floor,
            "draws_offer_only": offer_only, "wrong_among_commits_mean": float(np.mean(ws)) if ws else None,
            "passed": passed,
            "rule": "median session rate >= min_rate (H-nv: 450 of 4,495 = 10 %) and the low quantile of the simulated "
                    "commits per run (36 sessions) >= futility floor 225 x floor_margin"}


def pre_replay_commit_check(guard, lps, cfg: dict, min_commits: int | None = None, texts=None) -> dict:
    """Gap 442 (P15-85), amendment 2: does the start guard commit enough before the replay?

    (a) In-sample count (necessary condition): an item counts if its one-word prefix score s_1 is finite and
    >= lambda_1 and the loop's commit gate allows it. E2 lesson: its start guard committed 0 of 104 LTT items, and
    the 73 GPU-h replay then committed 0 of 4,495 items per run. (b) Review fix 2 (2026-12-03), when ``texts`` are
    given: :func:`simulate_live_commits`, the live rule on held-out calibration items. Pass = (a) and (b)."""
    p = pa2(cfg)
    need = int(p["pre_replay_min_commits"] if min_commits is None else min_commits)
    lam = lam_of(guard.commit_score.threshold)
    k = int(cfg["loop"]["offer_k"])
    views = [prefix_out(guard, None, lp, k) for lp in lps]
    n_commit = n_prefix = 0
    if lam is not None:
        loop = make_prefix_loop(cfg, None, "pre-replay", lam, 1.0)  # its commit gate only; no ledger, no state
        for o in views:
            if not (o["mono"].size and math.isfinite(o["score"]) and o["score"] >= lam):
                continue
            n_prefix += 1
            n_commit += loop.gate_violation(o["top1"] or None, o["risk"], bool(o["top1"]), need_risk=True) is None
    in_ok = bool(lam is not None and n_commit >= need)
    sim = simulate_live_commits(guard, views, list(texts), cfg) if texts is not None else None
    return {"n_items": len(lps), "lambda_1": lam, "n_score_at_lambda": n_prefix, "n_commit": n_commit,
            "min_commits": need, "in_sample_passed": in_ok, "simulation": sim,
            "passed": bool(in_ok and (sim is None or sim["passed"])),
            "note": "(a) in-sample commits at lambda_1 (necessary); (b) the live rule simulated on held-out "
                    "calibration items (review fix 2)"}


# --- the loop, the updater and the user of plan.md 3b-3e --------------------------------------------------------------


@dataclasses.dataclass
class PrefixGuardedLoop(GuardedUpdateLoop):
    """``GuardedUpdateLoop`` with the prefix loss on the check block (plan.md 3c) and the noticing-adjusted ACI (3d).

    Changes only: ``_calibrate`` runs ``ltt_prefix_threshold`` on the block's monotone prefix scores and
    ``prefix_right`` (the base class runs the sentence block LTT); the ACI controller has the target
    ``alpha * q_lower``. The block gate, null controls, champion / challenger test, alarm and ledger are the base
    class. The prefix data of each check item come from ``view_source`` (a :class:`PrefixGuardUpdater`): its last two
    views are the candidate's and the champion's output on the item (``TrustGuardUpdater.propose`` order). A check
    item with unknown truth counts every prefix as wrong (``unknown_truth`` "pessimistic", as the base class counts
    its sentence loss as 1). Under amendment 1 the runner gives the prompted truth of every check item
    (:func:`block_truths`), so this case does not occur in the primary loop; the pessimistic shadow uses it."""

    q_lower: float = 1.0
    prefix_grid: tuple = tuple(DEFAULT_LTT_GRID)
    unknown_truth: str = "pessimistic"
    check_prefix: list = dataclasses.field(default_factory=list)
    check_prefix_cp: list = dataclasses.field(default_factory=list)
    prefix_ltt: list = dataclasses.field(default_factory=list)
    view_source: Any = dataclasses.field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0.0 < float(self.q_lower) <= 1.0:
            raise ValueError("q_lower must be in (0, 1]")
        if self.unknown_truth != "pessimistic":
            raise ValueError("unknown_truth must be 'pessimistic' (the only rule of this plan)")
        self.aci = OnlineCommitRiskControl(alpha=self.alpha * float(self.q_lower), method="aci", eta=self.eta,
                                           lam_init=self.lam_init, score_max=self.score_max)

    def _invalidate(self) -> None:
        super()._invalidate()
        self.check_prefix, self.check_prefix_cp = [], []

    def _entry(self, view, eff: float, truth: str | None) -> tuple[np.ndarray, np.ndarray]:
        mono, words = view
        words = list(words)
        right = (prefix_right(words, str(truth).split()) if truth is not None
                 else np.zeros(len(words), dtype=bool))
        sc = np.asarray(mono, dtype=np.float64) if (mono is not None and len(mono) and math.isfinite(eff)) \
            else np.zeros(0)
        if sc.size and sc.size != right.size:
            raise RuntimeError("internal: prefix scores and words differ in length")
        return sc, right

    def add_check_item(self, item_id, score, commit_loss, **kw) -> None:
        super().add_check_item(item_id, score, commit_loss, **kw)
        src = self.view_source
        if src is None or len(src._views) < 2:
            raise RuntimeError("PrefixGuardedLoop needs the views of its PrefixGuardUpdater (view_source)")
        ch, cp = src._views[-2], src._views[-1]
        src._views.clear()
        truth = kw.get("truth")
        self.check_prefix.append(self._entry(ch, self.check_scores[-1], truth))
        c = self.check_champion[-1]
        self.check_prefix_cp.append(None if c is None else self._entry(cp, c[0], truth))

    def _calibrate(self, scores, losses):
        rollback = scores is not self.check_scores
        P = self.check_prefix_cp if rollback else self.check_prefix
        if len(P) != len(scores) or any(p is None for p in P):
            raise RuntimeError("internal: prefix data missing for the block LTT")
        r = ltt_prefix_threshold([p[0] for p in P], [p[1] for p in P], self.alpha, self.delta, self.prefix_grid)
        thr = float(r["threshold"])
        self.lambda_session = thr
        self.calibrated = True
        self.accepted = self.unsafe
        self.rejected = False
        self.controls, self.controls_passed = [], None
        com = []
        if math.isfinite(thr):
            for sc, ok in P:
                k = longest_prefix(sc, thr)
                if k:
                    com.append(float(not bool(ok[k - 1])))
        self.n_block_commits = len(com)
        self.block_wrong_among_commits = float(np.mean(com)) if com else None
        self.history.append({"session": self.session, "version": self.version, "n_check": len(scores),
                             "lambda_session": thr, "feasible": math.isfinite(thr) and thr <= self.score_max,
                             "n_block_commits": self.n_block_commits,
                             "block_wrong_among_commits": self.block_wrong_among_commits, "unit": "prefix",
                             "rollback": rollback})
        self.prefix_ltt.append({k: r[k] for k in ("threshold", "feasible", "empirical_risk", "p_value",
                                                  "commit_rate", "n")})
        if rollback:
            self.check_prefix = list(P)
            self.check_prefix_cp = [None] * len(P)
        return r


class PrefixGuardUpdater(TrustGuardUpdater):
    """``TrustGuardUpdater`` whose loop score is s_1 of every item (plan.md 3b: the -inf path of E2 fixed).

    ``_item`` returns (s_1, top-1 text, guard risk, action) and keeps the prefix view for the loop; the null controls
    therefore count commits at s_1 >= lambda_session (plan.md section 7). Nothing else changes."""

    def __init__(self, guard, loop: PrefixGuardedLoop, **kw) -> None:
        self._views: list = []
        super().__init__(guard, loop, **kw)
        loop.view_source = self

    def _item(self, g, x, input_scale=None):
        o = prefix_out(g, None, x, 1, input_scale)
        self._views.append((o["mono"] if o["mono"].size else None, o["words"]))
        if len(self._views) > 4096:  # null-control views are never read
            del self._views[:-2]
        return o["score"], o["top1"], o["risk"], o["action"]

    def propose(self, *a, **kw):
        self._views.clear()
        return super().propose(*a, **kw)


@dataclasses.dataclass
class PrefixFeedbackUser:
    """The simulated user on a prefix commit (plan.md 3e); wraps E2's ``FeedbackUser`` (unchanged).

    - complete commit (k = m): ``FeedbackUser.respond_commit``, unchanged;
    - right prefix (k < m): the user answers the normal offer (``respond_offer`` on the offered list); true and
      observed loss 0;
    - wrong prefix: with ``p_notice`` a correction (label = truth, observed loss 1), else a silent error (label = the
      top-1 text, true loss 1, observed loss 0)."""

    base: FeedbackUser

    def respond_prefix(self, words, k: int, truth: str, offered,
                       rng: np.random.Generator) -> tuple[FeedbackOutcome, dict]:
        words = list(words)
        m = len(words)
        if not 1 <= k <= m:
            raise ValueError(f"committed length {k} not in 1..{m}")
        if k == m:
            fb = self.base.respond_commit(" ".join(words), truth, rng)
            return fb, {"k": k, "m": m, "complete": True, "right": fb.true_loss == 0.0}
        right = bool(prefix_right(words, str(truth).split())[k - 1])
        info = {"k": k, "m": m, "complete": False, "right": right}
        if right:
            o = self.base.respond_offer(offered, truth, rng)
            return FeedbackOutcome(o.label, o.source, 0.0, 0.0, False, o.label_correct), info
        if rng.random() < self.base.p_notice:
            return FeedbackOutcome(truth, "correction", 1.0, 1.0, False, True), info
        top = " ".join(words)
        return FeedbackOutcome(top, "silent", 0.0, 1.0, True, top == truth), info


def make_prefix_loop(cfg: dict, ledger, chain: str, lam_init, q_lower: float) -> PrefixGuardedLoop:
    L = cfg["loop"]
    return PrefixGuardedLoop(alpha=L["alpha"], delta=L["delta"], gamma=L["gamma"], eta=L["eta"], n_check=L["n_check"],
                             lam_init=lam_init, challenger_test=L["challenger_test"],
                             challenger_level=L["challenger_level"], challenger_margin=L["challenger_margin"],
                             challenger_margin_abs=L["challenger_margin_abs"],
                             recalibration_rule=L["recalibration_rule"], ledger=ledger, ledger_chain=chain,
                             q_lower=float(q_lower),
                             unknown_truth=cfg.get("prefix_loop", {}).get("unknown_truth_choice", "pessimistic"))


def lam_of(score_threshold) -> float | None:
    t = float(score_threshold)
    return t if math.isfinite(t) else None


def make_aci(cfg: dict, lam_init, q_lower: float) -> OnlineCommitRiskControl:
    L = cfg["loop"]
    return OnlineCommitRiskControl(alpha=float(L["alpha"]) * float(q_lower), method="aci", eta=float(L["eta"]),
                                   lam_init=lam_init, score_max=1.0)


def aci_identity(aci: OnlineCommitRiskControl) -> dict:
    r = aci.report()
    n, mean, cert = int(r["n_observed"]), r["mean_loss"], r["certificate"]
    holds = True if n == 0 else bool(math.isfinite(cert) and mean <= cert + 1e-12)
    return {"n_observed": n, "observed_rate": mean, "certificate": cert, "lam_1": r["lam_1"],
            "lam_t": float(getattr(aci, "lam_t", float("nan"))), "upper_clip_hits": r["upper_clip_hits"],
            "holds": holds}


# --- gates ------------------------------------------------------------------------------------------------------------


def e2_done(e2_out: Path, settle_minutes: float) -> tuple[bool, str]:
    """True if E2 wrote DONE at least ``settle_minutes`` ago. Existence and stat only: no file of E2 is opened."""
    p = Path(e2_out) / "DONE"
    if not p.exists():
        return False, f"E2 has not written {p} yet"
    age = (time.time() - p.stat().st_mtime) / 60.0
    if age < float(settle_minutes):
        return False, f"E2 DONE is {age:.1f} min old; wait {settle_minutes} min"
    return True, "E2 DONE"


def code_committed(files: list[str], root: Path = ROOT, here: Path = HERE) -> tuple[bool, str]:
    """The runner files are committed in HEAD without local changes, and that commit is on origin/main."""
    rels = [(here / f).relative_to(root).as_posix() for f in files]
    git = ["git", "-C", str(root)]
    try:
        for rel in rels:
            if subprocess.run(git + ["ls-files", "--error-unmatch", rel], capture_output=True).returncode != 0:
                return False, f"{rel} is not committed"
        if subprocess.run(git + ["diff", "--quiet", "HEAD", "--"] + rels, capture_output=True).returncode != 0:
            return False, "local changes in the runner files"
        c = subprocess.run(git + ["log", "-1", "--format=%H", "--"] + rels, capture_output=True,
                           text=True).stdout.strip()
        anc = subprocess.run(git + ["merge-base", "--is-ancestor", c, "refs/remotes/origin/main"], capture_output=True)
        if not c or anc.returncode != 0:
            return False, "the runner commit is not on origin/main yet"
        return True, c
    except Exception as ex:  # noqa: BLE001
        return False, repr(ex)


def gate(cfg: dict, e2_out: Path, check_code: bool = True) -> tuple[int, str]:
    """(0, why) if the replay may start; (WAITING, why) or (REFUSED, why) else. Never opens an E2 file."""
    ok, why = e2_done(e2_out, cfg["e2_inputs"]["settle_minutes_choice"])
    if not ok:
        return WAITING, why
    for key in ("base_ckpt", "start_guard", "base_done"):
        if not (Path(e2_out) / cfg["e2_inputs"][key]).exists():
            return REFUSED, f"E2 DONE, but {cfg['e2_inputs'][key]} is missing"
    if check_code:
        ok, why = code_committed(cfg["code_files"])
        if not ok:
            return WAITING, why
    return 0, "ok"


# --- the job context --------------------------------------------------------------------------------------------------


class Ctx:
    """Shared objects of one job: config, device, data, base model, word route, log (as ``e2.Ctx``, plus the E2
    replica guard path). ``lps`` / ``fit_fn`` / ``guard_kwargs`` are the only places that touch the model, so a
    test can replace them."""

    def __init__(self, cfg: dict, out: Path, dev: str, log, e2_out: Path, dry: dict | None = None,
                 store=None, cmu=None):
        self.cfg, self.out, self.dev, self.log = cfg, Path(out), dev, log
        self.e2_out, self.dry = Path(e2_out), dry or {}
        self.store = store if store is not None else E.Store(Path(cfg["t15_derived"]))
        self.cmu = cmu if cmu is not None else E.T.load_cmudict(E.T.CONFIG["cmudict"])
        self.tap = E.NBestTap()
        self.null_trials = int(self.dry.get("null_trials", cfg["loop"]["null_trials"]))
        self.batch = int(self.dry.get("batch", cfg["fit"]["batch_choice"]))
        self.model = None
        self.speed = E.Speed()
        self.route_fn = E.word_route
        self.fit_fn = E.fit
        self.e2_guard_path = self.e2_out / cfg["e2_inputs"]["start_guard"]

    def ensure_route(self) -> None:
        if self.tap.inner is None:
            self.tap.inner = self.route_fn()

    def ensure_model(self, ckpt: Path) -> None:
        if self.model is not None:
            return
        ck = torch.load(ckpt, map_location="cpu", weights_only=False)
        self.model_config = ck["model_config"]
        self.layers = int(self.model_config["layers"])
        self.base_sd = ck["model"]
        self.model = E.build_model(self.model_config, self.base_sd, self.dev)
        self.keys = E.delta_keys(self.base_sd, self.layers)
        self.base_last = max(int(s) for s in self.cfg["sessions"]["base"])

    def base_version(self):
        return E.Version("base", {k: self.base_sd[k].detach().cpu().clone() for k in self.keys}, frozenset(),
                         self.base_last)

    def lps(self, version, items: list[dict]) -> list[np.ndarray]:
        E.load_version(self.model, version)
        return E.log_probs(self.model, items, self.store.X, self.dev)

    def fit(self, v, data, d, mode, steps, lr, seed, stop_fn):
        return self.fit_fn(self.model, v, data, d, mode, steps, lr, self.batch, seed, self.dev, self.layers,
                           stop_fn, speed=self.speed)

    def guard_kwargs(self, items: list[dict]) -> dict:
        sg = self.cfg["start_guard"]
        ph = [E.B.phonemes_to_symbols([E.B.VOCAB[j] for j in it["ph"]]) for it in items]
        return {"stream_texts": ph, "vocab": list(E.B.SYMBOL_VOCAB), "blank": 0, "input_scale": sg["input_scale"],
                "frame_period": sg["frame_period"], "decode_fn": self.tap, "modality": sg["modality"],
                "decoder_name": sg["decoder_name"]}

    def load_guard(self, name: str):
        self.ensure_route()
        return ft.load(self.out / "guard" / name, decode_fn=self.tap)

    def load_e2_guard(self):
        self.ensure_route()
        return ft.load(self.e2_guard_path, decode_fn=self.tap)


# --- one run ----------------------------------------------------------------------------------------------------------


def run_specs(cfg: dict) -> list[dict]:
    out = []
    for name in cfg["runs"]:
        arm, user, s = name.split("-")
        if arm not in ARMS:
            raise ValueError(f"arm {arm} is not in this plan")
        out.append({"name": name, "arm": arm, "user": user, "seed": int(s[1:])})
    return out


class CGRun:
    """One replay run (arm, user, seed) with prefix commits, a checkpoint after every session (as ``e2.Run``)."""

    def __init__(self, ctx: Ctx, name: str, arm: str, user: str, seed: int, settings: dict, sessions, out: Path,
                 nightly: bool = True):
        self.ctx, self.name, self.arm, self.user_name, self.seed = ctx, name, arm, user, int(seed)
        u = ctx.cfg["users"][user]
        self.user = FeedbackUser(p_notice=u["p_notice"], p_retype=u["p_retype"], p_sloppy=u["p_sloppy"])
        self.puser = PrefixFeedbackUser(self.user)
        self.settings, self.sessions, self.out, self.do_nightly = settings, sessions, Path(out), nightly
        self.ledger_path = self.out / "ledger.jsonl"
        self.chain = f"p15-cg-{name}"
        self.q_lower = float(ctx.cfg["q_lower"][user])
        self.shadow_names = list(ctx.cfg["shadows"][arm])
        self.up_seed = 1000 * self.seed + 10 * USER_ID[user] + list(E.ARM_LABELS).index(arm)

    # state -------------------------------------------------------------------
    def fresh(self) -> None:
        c = self.ctx
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        self.start_guard = c.load_guard("start_guard.json")
        live_guard = c.load_guard("start_guard.json")
        self.lam1 = lam_of(self.start_guard.commit_score.threshold)
        self.loop = make_prefix_loop(c.cfg, ProvenanceLedger(self.ledger_path), self.chain, self.lam1, self.q_lower)
        self.up = PrefixGuardUpdater(live_guard, self.loop, null_trials=c.null_trials, seed=self.up_seed,
                                     champion_version="base")
        self.live = c.base_version()
        self.nightly = None
        self.pool: list[dict] = []
        self.rows: list[dict] = []
        self.done: list[str] = []
        self.sh = self._fresh_shadows()

    def _fresh_shadows(self) -> dict:
        c, sh = self.ctx, {}
        if "e2_replica" in self.shadow_names:
            g0 = c.load_e2_guard()
            rl = E.make_loop(c.cfg, None, f"p15-cg-replica-{self.name}", E.lam_init_of(g0))
            self.rup = TrustGuardUpdater(c.load_e2_guard(), rl, null_trials=c.null_trials, seed=self.up_seed,
                                         champion_version="base")
            self.r_start = g0
            sh["e2_replica"] = {"loop": rl}
        if "sentence" in self.shadow_names:
            sg = c.load_guard("sentence_guard.json") if (c.out / "guard" / "sentence_guard.json").exists() else None
            if sg is not None:
                self.sguard = sg
                sh["sentence"] = {"aci": make_aci(c.cfg, lam_of(sg.commit_score.threshold), self.q_lower), "lam": None}
        if "d6" in self.shadow_names:
            sh["d6"] = {"aci": make_aci(c.cfg, self.lam1, self.q_lower), "lam": None}
        if "d7" in self.shadow_names:
            sh["d7"] = {"aci": make_aci(c.cfg, self.lam1, self.q_lower), "lam": None, "reservoir": []}
        if "pessimistic" in self.shadow_names:  # amendment 1, section 3: the secondary analysis
            sh["pessimistic"] = {"aci": make_aci(c.cfg, self.lam1, self.q_lower), "lam": None}
        return sh

    def checkpoint(self) -> None:
        d = self.out / f"ckpt-{len(self.done):03d}"
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        self.up.guard.save(d / "live_guard.json")
        self.start_guard.save(d / "start_guard.json")
        shutil.copyfile(self.ledger_path, d / "ledger.jsonl")
        loop = self.loop
        saved = [(loop, loop.listeners, loop.ledger, loop.view_source)]
        rl = self.sh.get("e2_replica", {}).get("loop")
        if rl is not None:
            self.rup.guard.save(d / "replica_live_guard.json")
            saved.append((rl, rl.listeners, rl.ledger, None))
        for lp_, *_ in saved:
            lp_.listeners, lp_.ledger = [], None
            if isinstance(lp_, PrefixGuardedLoop):
                lp_.view_source = None
        try:
            torch.save({"loop": loop, "rng": self.up.rng, "outcomes": self.up.outcomes, "live": self.live,
                        "nightly": self.nightly, "pool": self.pool, "rows": self.rows, "done": self.done,
                        "sh": self.sh, "lam1": self.lam1,
                        "r_rng": self.rup.rng if rl is not None else None,
                        "r_outcomes": self.rup.outcomes if rl is not None else None,
                        "anchor": saved[0][2].anchor()}, d / "state.pt")
        finally:
            for lp_, lis, led, vs in saved:
                lp_.listeners, lp_.ledger = lis, led
                if isinstance(lp_, PrefixGuardedLoop):
                    lp_.view_source = vs
        tmp = self.out / "LATEST.tmp"
        tmp.write_text(d.name, encoding="utf-8")
        replace_retry(tmp, self.out / "LATEST", log=self.ctx.log)
        for old in self.out.glob("ckpt-*"):
            if old.name != d.name:
                shutil.rmtree(old, ignore_errors=True)

    def resume(self) -> bool:
        p = self.out / "LATEST"
        if not p.exists():
            return False
        c = self.ctx
        c.ensure_route()
        d = self.out / p.read_text(encoding="utf-8").strip()
        shutil.copyfile(d / "ledger.jsonl", self.ledger_path)
        st = torch.load(d / "state.pt", map_location="cpu", weights_only=False)
        self.start_guard = ft.load(d / "start_guard.json", decode_fn=c.tap)
        guard = ft.load(d / "live_guard.json", decode_fn=c.tap)
        loop = st["loop"]
        loop.ledger = ProvenanceLedger(self.ledger_path)
        if loop.ledger.anchor() != st["anchor"]:
            raise RuntimeError(f"{self.name}: ledger does not match the checkpoint")
        self.loop = loop
        self.up = PrefixGuardUpdater(guard, loop, null_trials=c.null_trials)
        self.up.rng, self.up.outcomes = st["rng"], st["outcomes"]
        self.live, self.nightly, self.pool = st["live"], st["nightly"], st["pool"]
        self.rows, self.done, self.sh, self.lam1 = st["rows"], st["done"], st["sh"], st["lam1"]
        if "e2_replica" in self.sh:
            self.r_start = c.load_e2_guard()
            self.rup = TrustGuardUpdater(ft.load(d / "replica_live_guard.json", decode_fn=c.tap),
                                         self.sh["e2_replica"]["loop"], null_trials=c.null_trials)
            self.rup.rng, self.rup.outcomes = st["r_rng"], st["r_outcomes"]
        if "sentence" in self.sh:
            self.sguard = c.load_guard("sentence_guard.json")
        return True

    # proposals -----------------------------------------------------------------
    def propose(self, version, lp_check, lp_champ, truths, rejected, ids, sess: str):
        decoder = lp_champ is not None
        out = self.up.propose(E.copy_guard(self.start_guard), lp_check, truths, champion_inputs=lp_champ,
                              check_ids=ids, trained_on=version.trained_on,
                              version=version.name if decoder else f"{self.name}-{sess}-r", session=sess,
                              check_rejected=rejected)
        rec = out.record
        row = {"kind": "decoder" if decoder else "recalibration", "version": rec.version if rec else None,
               "accepted": bool(out.accepted), "reasons": list(out.reasons),
               "loop_config_before": rec.parent_config_id if rec else None,
               "loop_config_after": rec.config_id if rec else None,
               "controls_passed": bool(rec is not None and rec.controls and all(x.passed for x in rec.controls)),
               "controls": [x.to_dict() for x in rec.controls] if rec else [],
               "lambda_session": None if rec is None else rec.lambda_session,
               "n_block_commits": None if rec is None else rec.n_block_commits,
               "block_wrong_among_commits": None if rec is None else rec.block_wrong_among_commits,
               "challenger_test": None if rec is None or rec.challenger_test is None else rec.challenger_test.to_dict()}
        if out.accepted:
            row["bound_at_accept"] = E.bound_now(self.loop)
        return out, row

    def refuse(self, version, reason: str, sess: str) -> dict:
        if self.loop.session != sess:
            self.loop.start_session(sess)
        self.loop.new_version(version.name, version.trained_on)
        r0 = self.loop.reject_proposal(reason)
        return {"kind": "decoder", "version": version.name, "accepted": False, "reasons": list(r0.reasons),
                "loop_config_before": r0.parent_config_id, "loop_config_after": r0.config_id,
                "controls_passed": False, "controls": [], "lambda_session": None, "broken": True}

    def wer_gate(self, lpB_ch, lpB, viewsB, Bk, d: int, sess: str, cfg: dict) -> dict | None:
        """Amendment 2, gap 441 (review fixes 2026-12-03): the update gate of a decoder challenger (None when the
        arm's mode is off). PER of the challenger vs min(champion, frozen base) on the 45 prompted check items; WER
        reported next to it. The frozen base is decoded once per block (cached per session; not decoded when the
        champion is the base). Mode per arm: :func:`gate_mode` (SH: report, review fix 3)."""
        mode = gate_mode(cfg, self.arm)
        if mode == "off":
            return None
        c, tap = self.ctx, self.ctx.tap
        base_lps = base_t = None
        if self.live.name != "base":
            cache = getattr(self, "_base_block", None)
            if cache is None or cache[0] != sess:
                bv = getattr(c, "_base_v", None)
                if bv is None:
                    bv = c._base_v = c.base_version()
                cache = self._base_block = (sess, c.lps(E.with_day(bv, bv.last_sess, d), Bk))
            base_lps = cache[1]
            base_t = [prefix_out(self.up.guard, tap, lp, 1)["top1"] for lp in base_lps]
        ch_t = [prefix_out(self.up.guard, tap, lp, 1)["top1"] for lp in lpB_ch]
        r = update_gate_check(Bk, lpB_ch, lpB, base_lps, ch_t, [o["top1"] for o in viewsB], base_t,
                              pa2(cfg)["wer_gate_margin"])
        r["mode"] = mode
        return r

    # shadows -------------------------------------------------------------------
    def shadow_block(self, d: int, sess: str, champ, Bk, lpB, lpB_live, viewsB, truths, rejected, ids, rng_user,
                     nA: int, k: int, viewsB_live=None, offer_known=None) -> dict:
        """The session threshold of every shadow from the same check block (plan.md section 6; no live effect).

        ``truths``: the truths of the primary loop (amendment 1: prompted). ``viewsB_live`` / ``offer_known``: the
        live version's prefix views of the block and the offer-answer truth mask, for the pessimistic shadow."""
        c, cfg, rep = self.ctx, self.ctx.cfg, {}
        L, grid = cfg["loop"], tuple(DEFAULT_LTT_GRID)
        tt = [None if t is None else E.norm(t) for t in truths]
        if "e2_replica" in self.sh:  # E2's F arm, line by line: its own offers, user answers and recalibration
            rtr, rrj = [], []
            for j, (it, lp) in enumerate(zip(Bk, lpB)):
                o = E.guard_out(self.rup.guard, c.tap, lp, k)
                fb = self.user.respond_offer(o["offered"], it["text"], rng_user(nA + j))
                rtr.append(it["text"] if fb.truth_known else None)
                rrj.append(None if fb.truth_known else o["offered"])
            out = self.rup.propose(E.copy_guard(self.r_start), lpB, rtr, champion_inputs=None, check_ids=ids,
                                   trained_on=champ.trained_on, version=f"{self.name}-{sess}-r", session=sess,
                                   check_rejected=rrj)
            rl = self.sh["e2_replica"]["loop"]
            rep["e2_replica"] = {"accepted": bool(out.accepted), "lambda_session": rl.lambda_session,
                                 "n_check_finite": int(sum(math.isfinite(s) for s in rl.check_scores))}
        if "sentence" in self.sh:
            sc, rt = [], []
            for lp, t in zip(lpB_live, tt):
                o = sentence_out(self.sguard, c.tap, lp, k)
                gate_ok = self.loop.gate_violation(o["top1"] or None, o["risk"], bool(o["top1"]),
                                                   need_risk=True) is None
                sc.append(np.array([o["score"]]) if gate_ok and math.isfinite(o["score"]) else np.zeros(0))
                rt.append(np.array([t is not None and o["top1"] == t]))
            r = ltt_prefix_threshold(sc, rt, L["alpha"], L["delta"], grid)
            self.sh["sentence"]["lam"] = float(r["threshold"])
            rep["sentence"] = {"lambda_session": float(r["threshold"])}
        if "pessimistic" in self.sh:  # amendment 1, section 3: unknown offer truth = every prefix wrong
            views = viewsB if viewsB_live is None else viewsB_live
            known = offer_known if offer_known is not None else [t is not None for t in tt]
            pt = [it["text"] if kn else None for it, kn in zip(Bk, known)]
            pb = shadow_prefix_block(self.loop, views, pt)
            r = ltt_prefix_threshold([x[0] for x in pb], [x[1] for x in pb], L["alpha"], L["delta"], grid)
            self.sh["pessimistic"]["lam"] = float(r["threshold"])
            rep["pessimistic"] = {"lambda_session": float(r["threshold"]),
                                  "n_unknown": int(sum(not bool(x) for x in known))}
        if "d6" in self.sh or "d7" in self.sh:
            block = shadow_prefix_block(self.loop, viewsB, tt)
            if "d6" in self.sh:  # the block only tests the start threshold; rejected -> offer-only
                lam1 = self.lam1
                if lam1 is None:
                    lam = math.inf
                else:
                    wrong = sum(int(longest_prefix(s, lam1) > 0 and not bool(r_[longest_prefix(s, lam1) - 1]))
                                for s, r_ in block)
                    rejected_ = binomial_upper_pvalue(wrong, len(block), L["alpha"]) <= L["gamma"]
                    lam = math.inf if rejected_ else -math.inf
                self.sh["d6"]["lam"] = lam
                rep["d6"] = {"lambda_session": lam}
            if "d7" in self.sh:  # LTT on this block and the 3 blocks before it (held-out reservoir)
                res = (self.sh["d7"]["reservoir"] + [block])[-int(cfg["d7_blocks"]):]
                self.sh["d7"]["reservoir"] = res
                allb = [x for b in res for x in b]
                r = ltt_prefix_threshold([x[0] for x in allb], [x[1] for x in allb], L["alpha"], L["delta"], grid)
                self.sh["d7"]["lam"] = float(r["threshold"])
                rep["d7"] = {"lambda_session": float(r["threshold"]), "n": len(allb)}
        return rep

    def shadow_item(self, it: dict, lp, o: dict, idx: int, rng_user, k: int) -> dict:
        """The phase-C decision of every shadow on one item (the same user coins as the live user)."""
        c, out = self.ctx, {}
        truth = it["text"]
        if "e2_replica" in self.sh:
            rl = self.sh["e2_replica"]["loop"]
            ro = E.guard_out(self.rup.guard, c.tap, lp, k)
            dec = rl.decide(ro["score"], text_ok=bool(ro["top1"]), text=ro["top1"] or None, guard_risk=ro["risk"])
            fb = self.user.respond_commit(ro["top1"], truth, rng_user(idx)) if dec.commit else None
            rl.observe(dec, fb.observed_commit_loss if fb is not None else None)
            we, wn = E.word_errors(ro["top1"], truth)
            out["e2_replica"] = {"commit": bool(dec.commit), "true": float(fb.true_loss) if fb else 0.0,
                                 "finite_score": bool(math.isfinite(ro["score"])), "w_ed": we, "w_n": wn}
        if "sentence" in self.sh:
            so = sentence_out(self.sguard, c.tap, lp, k)
            st = self.sh["sentence"]
            out["sentence"] = self._shadow_decide(st, so["score"], so["top1"], so["risk"],
                                                  lambda thr: (self.user.respond_commit(so["top1"], truth,
                                                                                        rng_user(idx)), 0))
        for name in ("d6", "d7", "pessimistic"):
            if name in self.sh:
                st = self.sh[name]

                def respond(thr, o=o):
                    kk = longest_prefix(o["mono"], thr)
                    fb, _ = self.puser.respond_prefix(o["words"], kk, truth, o["offered"], rng_user(idx))
                    return fb, kk
                out[name] = self._shadow_decide(st, o["score"], o["top1"], o["risk"], respond)
        return out

    def _shadow_decide(self, st: dict, score: float, top1: str, risk: float, respond) -> dict:
        lam = st["lam"]
        if lam is None or (math.isinf(lam) and lam > 0) or (math.isfinite(lam) and lam > 1.0):
            return {"commit": False, "mode": "offer-only", "true": 0.0, "obs": 0.0, "words": 0}
        gate_ok = self.loop.gate_violation(top1 or None, risk, bool(top1), need_risk=True) is None
        eff = score if (gate_ok and math.isfinite(score) and score >= lam) else -math.inf
        tk = st["aci"].decide(eff)
        if not tk.commit:
            st["aci"].observe(tk, None)
            return {"commit": False, "mode": "commit", "true": 0.0, "obs": 0.0, "words": 0}
        thr = max(lam, float(tk.threshold))
        fb, kk = respond(thr)
        st["aci"].observe(tk, float(fb.observed_commit_loss))
        right = fb.true_loss == 0.0
        nw = (kk if kk else len(top1.split())) if right else 0
        return {"commit": True, "mode": "commit", "true": float(fb.true_loss), "obs": float(fb.observed_commit_loss),
                "words": int(nw)}

    # one session -----------------------------------------------------------------
    def session(self, spec) -> dict:
        c, cfg = self.ctx, self.ctx.cfg
        L = cfg["loop"]
        t0 = time.time()
        sess, d = spec.name(), spec.si
        items = c.store.items(d)[spec.lo:spec.hi]
        nA, nB, k = L["n_phase_a"], L["n_check"], L["offer_k"]
        if len(items) < nA + nB + 1:
            raise RuntimeError(f"{sess}: {len(items)} items, need > {nA + nB}")
        A, Bk, Cc = items[:nA], items[nA:nA + nB], items[nA + nB:]
        tap, user = c.tap, self.user
        rng_user = lambda j: np.random.default_rng([self.seed, USER_ID[self.user_name], d, spec.lo + j])  # noqa: E731
        recs: list[dict] = []

        def rec(it, phase, j, o, fb, shown, action, lp=None, extra=None):
            we, wn = E.word_errors(o["top1"], it["text"])
            r = {"id": it["id"], "si": it["si"], "part": it["part"], "i": it["i"], "n_bins": it["n_bins"],
                 "phase": phase, "idx": j, "shown": shown, "action": action, "top1": o["top1"],
                 "offered": o["offered"], "score": o["score"], "risk": o["risk"], "guard_action": o["action"],
                 "m": len(o["words"]), "truth": it["text"], "truth_ph": it["ph"], "source": fb.source,
                 "label": fb.label, "label_correct": fb.label_correct, "truth_known": fb.truth_known,
                 "true_loss": fb.true_loss, "observed_loss": fb.observed_commit_loss, "silent": fb.silent_error,
                 "w_ed": we, "w_n": wn, "word_mismatch": o["word_mismatch"]}
            if lp is not None:
                r["ph_ed"], r["ph_n"] = E.M.edit(list(it["ph"]), E.M.greedy(lp)), int(len(it["ph"]))
            if extra:
                r.update(extra)
            recs.append(r)
            return r

        champ = E.with_day(self.live, self.live.last_sess, d)
        # --- phase A: the live champion, offer only ------------------------------------------------------------
        lpA = c.lps(champ, A)
        for j, (it, lp) in enumerate(zip(A, lpA)):
            o = prefix_out(self.up.guard, tap, lp, k)
            rec(it, "A", j, o, user.respond_offer(o["offered"], it["text"], rng_user(j)), champ.name, "offer", lp=lp)
        if E.stop_requested(c.out):
            raise E.Paused()
        # --- update 1: the challenger (arms with labels) ---------------------------------------------------------
        ch, fits = None, {}
        if E.ARM_LABELS[self.arm] is not None:
            base_ch = E.with_day(self.nightly, self.nightly.last_sess, d) if self.nightly is not None else champ
            lab = E.label_set(self.arm, recs, c.cmu, np.random.default_rng([self.seed, d, spec.lo, 31]))
            data = [(r["si"], c.store.X(r), r["ph"]) for r in lab]
            fits["u1"] = {"n_labels": len(lab), "n_correct": int(sum(r["correct"] for r in lab)),
                          "from": "nightly" if self.nightly is not None else "champion"}
            if data:
                delta, broken, loss = c.fit(base_ch, data, d, "day", self.settings["update1_steps"],
                                            self.settings["lr"], (self.seed, d, spec.lo, 1),
                                            lambda: E.stop_requested(c.out))
            else:
                delta, broken, loss = {kk: t.clone() for kk, t in base_ch.delta.items()}, False, float("nan")
            fits["u1"].update(loss=loss, broken=broken)
            ch = E.Version(f"{self.name}-{sess}-c", delta, frozenset(base_ch.trained_on | {r["id"] for r in lab}), d,
                           bool(broken or base_ch.broken))
        # --- phase B: the held-back check block; the champion's offer is shown ------------------------------------
        # Amendment 1: the check items are prompted copy-typing, so the primary loop gets the shown sentence as the
        # truth of every item. The offer answer is still drawn (same random stream): it gives the training label
        # (unchanged) and the truth mask of the pessimistic shadow.
        check_truth = cfg.get("prefix_loop", {}).get("check_truth", "prompted")
        lpB = c.lps(champ, Bk)
        ids, viewsB, fbsB = [], [], []
        for j, (it, lp) in enumerate(zip(Bk, lpB)):
            o = prefix_out(self.up.guard, tap, lp, k)
            fb = user.respond_offer(o["offered"], it["text"], rng_user(nA + j))
            rec(it, "B", nA + j, o, fb, champ.name, "offer", lp=lp,
                extra={"check_truth": check_truth, "offer_truth_known": fb.truth_known})
            ids.append(it["id"])
            viewsB.append(o)
            fbsB.append(fb)
        truths, rejected = block_truths(check_truth, [it["text"] for it in Bk], fbsB, [o["offered"] for o in viewsB])
        offer_known = [fb.truth_known for fb in fbsB]
        props, accepted_ch, lpB_ch = [], False, None
        if ch is not None:
            if ch.broken:
                props.append(self.refuse(ch, "non-finite loss or weights in a fit (broken-fit stop: refused, "
                                             "counted, not retried)", sess))
            else:
                lpB_ch = c.lps(ch, Bk)
                wg = self.wer_gate(lpB_ch, lpB, viewsB, Bk, d, sess, cfg)  # Amendment 2, gap 441
                if wg is not None and wg["mode"] == "enforce" and not wg["passed"]:
                    row = self.refuse(ch, f"check-block PER {wg['challenger_per']:.3f} > min(champion, base) "
                                          f"{wg['reference_per']:.3f} ({wg['reference']}) + margin {wg['margin']:g} "
                                          "(amendment 2, gap 441)", sess)
                    row["broken"] = False
                else:
                    out, row = self.propose(ch, lpB_ch, lpB, truths, rejected, ids, sess)
                    accepted_ch = bool(out.accepted)
                row["per_check"] = {"challenger": E._per(lpB_ch, Bk), "champion": E._per(lpB, Bk)}
                if wg is not None:
                    row["wer_gate"] = wg
                props.append(row)
        if not accepted_ch:
            out, row = self.propose(champ, lpB, None, truths, rejected, ids, sess)
            props.append(row)
        live = ch if accepted_ch else champ
        lam_hist = dict(self.loop.prefix_ltt[-1]) if self.loop.prefix_ltt else None
        viewsB_live = [prefix_out(self.up.guard, tap, lp, k) for lp in lpB_ch] if accepted_ch else viewsB
        sh_block = self.shadow_block(d, sess, champ, Bk, lpB, lpB_ch if accepted_ch else lpB, viewsB, truths,
                                     rejected, ids, rng_user, nA, k, viewsB_live=viewsB_live, offer_known=offer_known)
        if E.stop_requested(c.out):
            raise E.Paused()
        # --- phase C: the live version decides; commit the longest prefix that passes ----------------------------
        lpC = c.lps(live, Cc)
        alarms0 = self.loop.n_alarms
        lam_s = float(self.loop.lambda_session)
        # amendment 1, section 6 (descriptive): the prompted block's risk at lambda_session (live version, prompted
        # truth) vs the phase-C risk at the same threshold (simulator truth)
        b_wrong, b_n = block_wrong(shadow_prefix_block(self.loop, viewsB_live, [it["text"] for it in Bk]), lam_s)
        c_wrong_lam = 0
        for j, (it, lp) in enumerate(zip(Cc, lpC)):
            idx = nA + nB + j
            o = prefix_out(self.up.guard, tap, lp, k)
            c_wrong_lam += block_wrong(shadow_prefix_block(self.loop, [o], [it["text"]]), lam_s)[0]
            dec = self.loop.decide(o["score"], text_ok=bool(o["top1"]), text=o["top1"] or None, guard_risk=o["risk"])
            extra = {"reason": dec.reason, "threshold": dec.threshold, "k": 0, "complete": None}
            if dec.commit:
                kk = longest_prefix(o["mono"], dec.threshold)
                fb, info = self.puser.respond_prefix(o["words"], kk, it["text"], o["offered"], rng_user(idx))
                extra.update(k=kk, complete=info["complete"], prefix_right=info["right"],
                             committed=" ".join(o["words"][:kk]))
            else:
                fb = user.respond_offer(o["offered"], it["text"], rng_user(idx))
            self.loop.observe(dec, fb.observed_commit_loss if dec.commit else None)
            if dec.ticket is not None:
                extra["lam_aci"] = float(dec.ticket.threshold)
                extra["lam_session"] = lam_s
            extra["shadows"] = self.shadow_item(it, lp, o, idx, rng_user, k)
            rec(it, "C", idx, o, fb, live.name, "commit" if dec.commit else "offer", lp=lp, extra=extra)
        rc = [r for r in recs if r["phase"] == "C"]
        com = [r for r in rc if r["action"] == "commit"]
        cm = [r for r in rc if "lam_aci" in r]
        phase_c = {"items": len(rc), "commits": len(com), "wrong": int(sum(r["true_loss"] for r in com)),
                   "silent": int(sum(r["silent"] for r in com)),
                   "corrections": int(sum(r["source"] == "correction" for r in com)),
                   "complete_commits": int(sum(bool(r["complete"]) for r in com)),
                   "right_words": int(sum(r["k"] for r in com if r["true_loss"] == 0.0)),
                   "committed_words": int(sum(r["k"] for r in com)),
                   "w_ed": int(sum(r["w_ed"] for r in rc)), "w_n": int(sum(r["w_n"] for r in rc)),
                   "ph_ed": int(sum(r["ph_ed"] for r in rc)), "ph_n": int(sum(r["ph_n"] for r in rc)),
                   "commit_mode": len(cm), "aci_binds": int(sum(r["lam_aci"] > r["lam_session"] for r in cm)),
                   "lambda_session": lam_s, "word_mismatch": int(sum(r["word_mismatch"] for r in rc)),
                   "check_truth": check_truth, "block_wrong": int(b_wrong), "block_n": int(b_n),
                   "c_wrong_at_lambda": int(c_wrong_lam), "check_offer_unknown": int(sum(not x for x in offer_known)),
                   "first_word_right": int(sum(bool(r["top1"]) and bool(prefix_right(r["top1"].split(),
                                                                                       r["truth"].split())[0])
                                               for r in rc))}
        shs = {}
        for name in self.sh:
            xs = [r["shadows"][name] for r in rc]
            if name == "e2_replica":
                shs[name] = {"commits": int(sum(x["commit"] for x in xs)), "wrong": int(sum(x["true"] for x in xs)),
                             "finite_scores": int(sum(x["finite_score"] for x in xs)),
                             "w_ed": int(sum(x["w_ed"] for x in xs)), "w_n": int(sum(x["w_n"] for x in xs)),
                             **sh_block.get(name, {})}
            else:
                shs[name] = {"commits": int(sum(x["commit"] for x in xs)), "wrong": int(sum(x["true"] for x in xs)),
                             "observed_wrong": int(sum(x["obs"] for x in xs)),
                             "right_words": int(sum(x["words"] for x in xs)), **sh_block.get(name, {})}
        phase_c["shadows"] = shs
        # --- nightly update (from the live version, on all labels the arm has so far) ---------------------------
        if E.ARM_LABELS[self.arm] is not None and self.do_nightly:
            new = E.label_set(self.arm if self.arm != "SH" else "FB", recs, c.cmu, None)
            self.pool.extend({kk: v for kk, v in r.items()} for r in new)
            train_set = E.shuffle_pool(self.pool, np.random.default_rng([self.seed, d, spec.lo, 32])) \
                if self.arm == "SH" else list(self.pool)
            data = [(r["si"], c.store.X(r), r["ph"]) for r in train_set]
            delta, broken, loss = c.fit(live, data, d, "nightly", self.settings["nightly_steps"], self.settings["lr"],
                                        (self.seed, d, spec.lo, 2), lambda: E.stop_requested(c.out))
            fits["nightly"] = {"n_labels": len(train_set), "n_correct": int(sum(r["correct"] for r in train_set)),
                               "loss": loss, "broken": broken}
            self.nightly = E.Version(f"{self.name}-{sess}-n", delta,
                                     frozenset(live.trained_on | {r["id"] for r in self.pool}), d, bool(broken))
        self.live = live
        row = {"session": sess, "si": d, "n": len(items), "champion": champ.name,
               "challenger": None if ch is None else ch.name, "live": live.name, "proposals": props,
               "prefix_ltt": lam_hist, "phase_c": phase_c, "fits": fits, "alarm": self.loop.n_alarms > alarms0,
               "bound_end": E.bound_now(self.loop),
               "labels": {"source_counts": E._counts([r["source"] for r in recs])},
               "seconds": round(time.time() - t0, 1)}
        E.save_items(recs, self.out / "items" / f"{sess}.jsonl")
        return row

    def run(self, stop_after: int | None = None) -> dict:
        c = self.ctx
        if (self.out / "result.json").exists():
            return E.read_json(self.out / "result.json")
        if not self.resume():
            self.fresh()
        else:
            c.log(f"[{self.name}] resume after {len(self.done)} sessions")
        for spec in self.sessions:
            if spec.name() in self.done:
                continue
            if E.stop_requested(c.out):
                raise E.Paused()
            with E.record_fit_timings(c.out, self.name):
                row = self.session(spec)
            self.rows.append(row)
            self.done.append(spec.name())
            self.checkpoint()
            pc = row["phase_c"]
            rp = pc["shadows"].get("e2_replica")
            c.log(f"[{self.name} {spec.name()}] live {row['live']} accepted "
                  f"{[p['kind'] for p in row['proposals'] if p['accepted']]} lambda {pc['lambda_session']} commits "
                  f"{pc['commits']}/{pc['items']} wrong {pc['wrong']} right words {pc['right_words']} WER "
                  f"{pc['w_ed'] / max(1, pc['w_n']):.4f}"
                  + (f" e2-replica commits {rp['commits']}" if rp else "") + f" ({row['seconds']:.0f} s)")
            if stop_after is not None and len(self.done) >= stop_after:
                raise E.Paused()
        res = self.result()
        E.save_json(res, self.out / "result.json")
        return res

    def result(self) -> dict:
        cfg = self.ctx.cfg
        alpha, lev = float(cfg["rules"]["alpha"]), float(cfg["rules"]["cp_one_sided_level"])
        ver = verify(self.ledger_path, expected_head=self.loop.ledger.anchor())
        ups = [e["body"] for e in self.loop.ledger.entries if e["kind"] == "update"]
        stages = [u["stage"] for u in ups]
        props = [p for r in self.rows for p in r["proposals"]]
        acc = [p for p in props if p["accepted"]]
        pcs = [r["phase_c"] for r in self.rows]
        tot = {kk: int(sum(p[kk] for p in pcs)) for kk in ("items", "commits", "wrong", "silent", "corrections",
                                                            "complete_commits", "right_words", "committed_words",
                                                            "w_ed", "w_n", "ph_ed", "ph_n", "commit_mode",
                                                            "aci_binds", "word_mismatch", "first_word_right")}
        n, w, kc = tot["items"], tot["wrong"], tot["commits"]
        aci = E.bound_now(self.loop)
        cfg_ok = all((p["loop_config_after"] != p["loop_config_before"]) == p["accepted"] for p in props)
        shadows = {}
        for name in self.sh:
            xs = [p["shadows"][name] for p in pcs]
            agg = {kk: int(sum(x.get(kk, 0) for x in xs)) for kk in ("commits", "wrong", "observed_wrong",
                                                                     "right_words", "finite_scores", "w_ed", "w_n")
                   if any(kk in x for x in xs)}
            agg["true_rate"] = agg["wrong"] / n if n else None
            agg["true_rate_cp_upper"] = cp_upper(agg["wrong"], n, lev)
            agg["per_session_commits"] = [x["commits"] for x in xs]
            if name == "e2_replica":
                agg["aci"] = E.bound_now(self.sh[name]["loop"])
                agg["per_session_w_ed"] = [x["w_ed"] for x in xs]
            else:
                agg["aci"] = aci_identity(self.sh[name]["aci"])
            shadows[name] = agg
        per = []
        for r in self.rows:
            p = r["phase_c"]
            per.append({"session": r["session"], "si": r["si"],
                        **{kk: p[kk] for kk in ("items", "commits", "wrong", "silent", "complete_commits",
                                                "right_words", "w_ed", "w_n", "ph_ed", "ph_n", "commit_mode",
                                                "aci_binds", "lambda_session", "first_word_right")},
                        **{kk: p.get(kk) for kk in ("block_wrong", "block_n", "c_wrong_at_lambda",
                                                    "check_offer_unknown")},
                        "true_rate": p["wrong"] / p["items"] if p["items"] else None,
                        "true_rate_cp_upper": cp_upper(p["wrong"], p["items"], lev),
                        "accepted": [q["kind"] for q in r["proposals"] if q["accepted"]],
                        "shadow_commits": {kk: v["commits"] for kk, v in p["shadows"].items()},
                        "shadow_lambda": {kk: v.get("lambda_session") for kk, v in p["shadows"].items()}})
        return {
            "run": self.name, "arm": self.arm, "user": self.user_name, "seed": self.seed, "settings": self.settings,
            "q_lower": self.q_lower, "aci_alpha": float(self.loop.aci.alpha), "lam_1": self.lam1,
            "sessions": [r["session"] for r in self.rows], "per_session": per, **tot,
            "true_rate": w / n if n else None, "true_rate_cp_upper": cp_upper(w, n, lev),
            "h_bound_pass": bool(n and cp_upper(w, n, lev) <= alpha),
            "err_among_commits": w / kc if kc else None, "err_among_commits_cp_upper": cp_upper(w, kc, lev),
            "right_words_per_item": tot["right_words"] / n if n else None,
            "n_proposals": len(props), "n_accepted": len(acc),
            "n_accepted_decoder": sum(p["kind"] == "decoder" for p in acc),
            "n_broken_fits": sum(bool(p.get("broken")) for p in props)
            + sum(bool(r["fits"].get("nightly", {}).get("broken")) for r in self.rows),
            "refusal_reasons": E._counts([x.split(" (")[0] for p in props if not p["accepted"] for x in p["reasons"]]),
            "offer_only_sessions": sum(not math.isfinite(r["phase_c"]["lambda_session"]) for r in self.rows),
            "p2a": {"aci": aci, "holds": aci["holds"] and all(p.get("bound_at_accept", {}).get("holds", True)
                                                              for p in acc)},
            "p3": {"accepted": len(acc), "controls_passed": sum(p["controls_passed"] for p in acc),
                   "pass": all(p["controls_passed"] for p in acc)},
            "p5": {"ledger_verify_ok": ver.ok, "ledger_errors": ver.errors[:5],
                   "every_proposal_decided": stages.count("proposed") == stages.count("accepted")
                   + stages.count("rejected"), "config_changes_on_accept_only": cfg_ok},
            "sessions_true_rate_above_alpha": sum(p["wrong"] / max(1, p["items"]) > alpha for p in pcs),
            "sessions_cp_upper_above_alpha": sum((cp_upper(p["wrong"], p["items"], lev) or 0.0) > alpha for p in pcs),
            "check_truth": cfg.get("prefix_loop", {}).get("check_truth", "prompted"),
            "prompted_gap": prompted_gap(per),
            "shadows": shadows, "final_loop_config_id": self.loop.config_id, "final_live": self.live.name,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }


# --- stages -----------------------------------------------------------------------------------------------------------


def guard_items(ctx: Ctx, limit: int | None = None) -> list[dict]:
    """S0-S7 val + all labelled S8 items (plan.md 3a), in session order."""
    sg = ctx.cfg["start_guard"]
    items = []
    for si in sg["val_sessions"]:
        items += [it for it in ctx.store.items(si) if it["part"] in sg["val_parts"]]
    items += ctx.store.items(int(sg["tuning"]))
    return items[:limit] if limit else items


def stage_guard(ctx: Ctx, clock, ckpt: Path, limit: int | None = None, items: list[dict] | None = None) -> dict:
    cfg, out = ctx.cfg, ctx.out
    gdir = out / "guard"
    pa = pa2(cfg)
    if (gdir / "guard.json").exists():
        rec = E.read_json(gdir / "guard.json")
        if pa["pre_replay_check"]:  # Recheck the saved guard on this launch's calibration inputs and settings.
            g = ft.load(gdir / "start_guard.json", decode_fn=ctx.tap)
            if ckpt is not None:
                ctx.ensure_model(ckpt)
            ctx.ensure_route()
            items = items if items is not None else guard_items(ctx, limit)
            v = E.with_day(ctx.base_version(), ctx.base_last, int(cfg["start_guard"]["tuning"]))
            if clock.hours() >= float(cfg["gpu_cap_hours"]):
                raise E.CapReached()
            rec["pre_replay"] = pre_replay_commit_check(g, ctx.lps(v, items), cfg,
                                                        texts=[it["text"] for it in items])
            E.save_json(rec, gdir / "guard.json")
        return rec
    if clock.hours() >= float(cfg["gpu_cap_hours"]):
        raise E.CapReached()
    if ckpt is not None:
        ctx.ensure_model(ckpt)
    ctx.ensure_route()
    sg = cfg["start_guard"]
    items = items if items is not None else guard_items(ctx, limit)
    tuning = int(sg["tuning"])
    v = E.with_day(ctx.base_version(), ctx.base_last, tuning)
    lps = ctx.lps(v, items)
    texts = [it["text"] for it in items]
    nt = int(ctx.dry.get("guard_null_trials", sg["null_trials"]))
    kw = dict(alpha=sg["alpha"], delta=sg["delta"], seed=sg["seed"], null_trials=nt, **ctx.guard_kwargs(items))
    if pa["offer_control"] != "default":  # Amendment 2, gap 443 (off by default: the calibrate default)
        kw["offer_control"] = pa["offer_control"]
    ctx.log(f"[guard] calibrate the learned prefix start guard on {len(items)} items (null trials {nt})")
    try:
        g = ft.calibrate(lps, texts, confidence="learned", commit_unit="prefix", name="p15-cg-start-guard", **kw)
    except ft.NullControlError as ex:
        gdir.mkdir(parents=True, exist_ok=True)
        E.save_json({"refused": True, "message": str(ex), "controls": [x.to_dict() for x in ex.report]},
                    gdir / "refused.json")
        raise
    gdir.mkdir(parents=True, exist_ok=True)
    g.save(gdir / "start_guard.json")
    rec = {"config_id": g.config_id, "lambda_1": g.commit_score.threshold, "n_items": len(items),
           "expected_items": sg["expected_items"], "commit_unit": g.commit_unit,
           "certification": g.commit_score.certification, "dropped_features": list(g.commit_score.dropped)}
    if pa["offer_control"] != "default":  # Amendment 2, gap 443: the offer null control on the record
        rec["offer_control"] = {"mode": pa["offer_control"], "offers": getattr(g.sheet, "offers", None)}
    if pa["pre_replay_check"]:  # Amendment 2, gap 442: the decoded calibration items, no extra decode
        rec["pre_replay"] = pre_replay_commit_check(g, lps, cfg, texts=texts)
    try:
        s = ft.calibrate(lps, texts, confidence="learned", commit_unit="sentence", name="p15-cg-sentence-shadow", **kw)
        s.save(gdir / "sentence_guard.json")
        rec["sentence_shadow"] = {"config_id": s.config_id, "lambda": s.commit_score.threshold}
    except ft.NullControlError as ex:  # a shadow only: the run goes on without it
        rec["sentence_shadow"] = {"refused": True, "message": str(ex)[:500]}
    rec["time"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    E.save_json(rec, gdir / "guard.json")
    clock.save()
    ctx.log(f"[guard] start guard {rec['config_id']} lambda_1 {rec['lambda_1']} on {len(items)} items "
            f"(expected {sg['expected_items']}); sentence shadow {rec['sentence_shadow']}")
    return rec


def pre_replay_stop(cfg: dict, grec: dict, out: Path) -> str | None:
    """Amendment 2, gap 442: the stop reason before the replay, or None (always None when the switch is
    off). ``passed`` needs the in-sample count and the simulated live rule (review fix 2). A stop writes ``PRE_REPLAY_STOP``; the launcher then does not start the job again (like FAULT)."""
    if not pa2(cfg)["pre_replay_check"]:
        return None
    pr = grec.get("pre_replay")
    if pr is None:
        why = "the pre-replay commit check did not run"
    elif pr["passed"]:
        return None
    else:
        sim = pr.get("simulation")
        why = (f"the start guard commits on {pr['n_commit']} of {pr['n_items']} calibration items at lambda_1 "
               f"{pr['lambda_1']} (minimum {pr['min_commits']})")
        if sim is not None:
            why += (f"; simulated live rule: median commit rate {sim['rate_median']:.3f} (minimum {sim['min_rate']:g}), "
                    f"{sim['quantile']:g}-quantile {sim['commits_per_run_quantile']:.0f} commits per run (minimum "
                    f"{sim['floor_commits']:g})")
    (out / "PRE_REPLAY_STOP").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + f" {why}", encoding="utf-8")
    return why


def fit_settings(cfg: dict, grid: dict, u1_steps=None, nightly_steps=None) -> dict:
    return {"lr": float(grid["chosen"]["lr"]), "update1_steps": int(u1_steps or cfg["fit"]["update1_steps"]),
            "nightly_steps": int(nightly_steps or grid["chosen"]["nightly_steps"])}


def after_run(cfg: dict, res: dict) -> tuple[str | None, str]:
    """The stop rule after the finished runs ``res`` (name -> result): ("fault" | "futility" | None, why)."""
    R = cfg["rules"]
    for n in R["replica_runs"]:
        r = res.get(n)
        if r is not None:
            rp = r.get("shadows", {}).get("e2_replica")
            if rp is None:
                return "fault", f"{n}: the E2 rule replica did not run"
            if rp["commits"] > 0:
                return "fault", f"{n}: the E2 rule replica commits {rp['commits']} times (E2 committed 0)"
    if all(n in res for n in R["futility_after"]):
        kc = res[R["futility_run"]]["commits"]
        if kc < int(R["futility_min_commits"]):
            return "futility", f"{R['futility_run']} has {kc} commits < {R['futility_min_commits']}"
    return None, ""


def admit_replay_run(cfg: dict, clock, finished: dict) -> tuple[str | None, str]:
    """Apply the registered stop rules before spending time on the next run."""
    stop, why = after_run(cfg, finished)
    if stop is None and clock.hours() >= float(cfg["gpu_cap_hours"]):
        raise E.CapReached()
    return stop, why


def cached_replay_outcome(ctx: Ctx, clock) -> tuple[str | None, str] | None:
    """Recover a finished or stopped prefix. Return None if the next run can start."""
    finished = {}
    for name in ctx.cfg["runs"]:
        path = ctx.out / "runs" / name / "result.json"
        if not path.exists():
            stop, why = admit_replay_run(ctx.cfg, clock, finished)
            return (stop, why) if stop else None
        finished[name] = E.read_json(path)
    return after_run(ctx.cfg, finished)


def stage_replay(ctx: Ctx, clock, grid: dict, sessions=None, specs=None, u1_steps=None, nightly_steps=None,
                 stop_after=None, speed=None) -> tuple[str | None, str]:
    cfg = ctx.cfg
    sessions = sessions or [E.SessionSpec(si) for si in cfg["sessions"]["replay"]]
    st = fit_settings(cfg, grid, u1_steps, nightly_steps)
    specs = specs or run_specs(cfg)
    speed = speed if speed is not None else E.Speed.from_config(cfg, log=ctx.log)
    todo = [sp for sp in specs if not (ctx.out / "runs" / sp["name"] / "result.json").exists()]
    if not speed.off and todo and clock.hours() < float(cfg["gpu_cap_hours"]):
        speed.log = ctx.log
        ctx.log(f"[speed] switch on for the replay fits: {speed.requested} (E2 amendment 3)")
        E.speed_preflight(ctx, speed)
        E.save_speed(ctx, speed)
    prev, ctx.speed = ctx.speed, speed
    res = {}
    try:
        for sp in specs:
            d = ctx.out / "runs" / sp["name"]
            if (d / "result.json").exists():
                res[sp["name"]] = E.read_json(d / "result.json")
            else:
                stop, why = admit_replay_run(cfg, clock, res)
                if stop:
                    return stop, why
                ctx.log(f"[{sp['name']}] start: settings {st}, GPU clock {clock.hours():.2f} h")
                res[sp["name"]] = CGRun(ctx, sp["name"], sp["arm"], sp["user"], sp["seed"], st, sessions, d).run(
                    stop_after=stop_after)
                clock.save()
        return after_run(cfg, res)
    finally:
        ctx.speed = prev
        if todo and (not speed.off or speed.events):
            E.save_speed(ctx, speed)


# --- rules and summary ------------------------------------------------------------------------------------------------


def all_or_none(vals: list):
    if any(v is False for v in vals):
        return False
    if not vals or any(v is None for v in vals):
        return None
    return True


def verdict(cfg: dict, res: dict, stop: str | None = None, e2_f: dict | None = None) -> dict:
    """plan.md sections 5 and 8 on the finished runs ``res``. ``stop``: "futility" / "fault" / "cap" / None.
    ``e2_f``: E2's F-U1 results (name -> result.json; for the replica comparison, report only)."""
    R = cfg["rules"]
    alpha, lev = float(R["alpha"]), float(R["cp_one_sided_level"])

    def get(n):
        return res.get(n)

    h_nv = {n: (None if get(n) is None else bool(get(n)["commits"] >= int(R["target_commits"])))
            for n in R["h_nv_runs"]}
    h_bound = {n: (None if get(n) is None else bool(get(n)["true_rate_cp_upper"] is not None
                                                    and get(n)["true_rate_cp_upper"] <= alpha))
               for n in R["h_bound_runs"]}
    h_id = {n: bool(r["p2a"]["holds"] and r["p3"]["pass"] and r["p5"]["ledger_verify_ok"]
                    and r["p5"]["every_proposal_decided"] and r["p5"]["config_changes_on_accept_only"])
            for n, r in res.items()}
    replica = {n: (None if get(n) is None else get(n).get("shadows", {}).get("e2_replica", {}).get("commits"))
               for n in R["replica_runs"]}
    h_prec = {n: (None if get(n) is None or get(n)["err_among_commits_cp_upper"] is None
                  else bool(get(n)["err_among_commits_cp_upper"] < alpha)) for n in R["h_prec_runs"]}
    h_value = {}
    for s in (0, 1):
        a, b = get(f"FB-U1-s{s}"), get(f"F-U1-s{s}")
        h_value[s] = None if a is None or b is None else {
            "fb_right_words_per_item": a["right_words_per_item"], "f_right_words_per_item": b["right_words_per_item"],
            "fb_greater": bool(a["right_words_per_item"] > b["right_words_per_item"]),
            "wer_fb_minus_f_last_third": E.wer_delta(a, b, R["last_third"], int(R["bootstrap_n"]),
                                                     int(R["bootstrap_seed"]))}
    NV, BOUND = all_or_none(list(h_nv.values())), all_or_none(list(h_bound.values()))
    ID = all_or_none(list(h_id.values())) if res else None
    rep_fault = any(v is not None and v > 0 for v in replica.values()) or any(
        n in res and v is None for n, v in replica.items())
    primary_done = all(n in res for n in R["primary_runs"])
    if ID is False or rep_fault or stop == "fault":
        out = {"label": "X", "why": "H-id failed or the E2 replica commits on F-U1 (code fault)"}
    elif stop == "futility":
        out = {"label": "N", "why": "futility stop (FB-U1-s0 < 225 commits)"}
    elif not primary_done:
        out = {"label": "N", "why": "the U1 F / FB runs did not finish"}
    elif NV is None or BOUND is None or ID is None:
        out = {"label": "not_determined", "why": "a rule could not be evaluated (runs missing)"}
    elif NV and BOUND and ID:
        out = {"label": "A", "why": "H-nv, H-bound and H-id pass"}
    elif BOUND and ID and not NV:
        out = {"label": "B", "why": "H-bound and H-id pass, H-nv fails"}
    elif NV and not BOUND:
        out = {"label": "C", "why": "H-nv passes, H-bound fails"}
    else:
        out = {"label": "no pre-registered label", "why": "a combination the outcome table does not name"}
    cmp_e2 = {}
    for n, r in (e2_f or {}).items():
        mine = get(n)
        if mine is None or "e2_replica" not in mine.get("shadows", {}):
            continue
        e2c = [p["commits"] for p in r["per_session"]]
        e2w = [p["w_ed"] for p in r["per_session"]]
        rp = mine["shadows"]["e2_replica"]
        cmp_e2[n] = {"e2_commits": sum(e2c), "replica_commits": rp["commits"],
                     "per_session_commits_equal": e2c == rp["per_session_commits"],
                     "per_session_w_ed_equal": e2w == rp.get("per_session_w_ed")}
    return {"H_nv": h_nv, "H_bound": h_bound, "H_id": h_id, "replica_commits": replica, "H_prec": h_prec,
            "H_value": h_value, "rules": {"H_nv": NV, "H_bound": BOUND, "H_id": ID, "replica_fault": rep_fault,
                                          "primary_done": primary_done, "stop": stop},
            "replica_vs_e2": cmp_e2, "outcome": out,
            "secondary_pessimistic": secondary_pessimistic(cfg, res),
            "prompted_gap": {n: r.get("prompted_gap") for n, r in res.items()},
            "note": "H-prec, H-value, the pessimistic shadow and the prompted-gap report never change the outcome "
                    "letter (plan.md section 8; amendment-1.md sections 3 and 6)."}


def secondary_pessimistic(cfg: dict, res: dict) -> dict:
    """Amendment 1, section 3: the pessimistic shadow against the targets of the primary rules (report only).

    Per run with the shadow: commits, wrong, true rate CP95 upper, ``bound_ok`` (CP95 <= alpha) on the H-bound runs,
    ``meets_target`` (commits >= 450) on the H-nv runs, ``below_futility`` (commits < 225) on the futility run."""
    R = cfg["rules"]
    alpha = float(R["alpha"])
    out = {}
    for n, r in res.items():
        s = r.get("shadows", {}).get("pessimistic")
        if s is None:
            continue
        cu = s.get("true_rate_cp_upper")
        row = {"commits": s.get("commits"), "wrong": s.get("wrong"), "true_rate": s.get("true_rate"),
               "true_rate_cp_upper": cu, "right_words": s.get("right_words"),
               "primary_commits": r.get("commits")}
        if n in R["h_bound_runs"]:
            row["bound_ok"] = None if cu is None else bool(cu <= alpha)
        if n in R["h_nv_runs"]:
            row["meets_target"] = bool(s.get("commits", 0) >= int(R["target_commits"]))
        if n == R["futility_run"]:
            row["below_futility"] = bool(s.get("commits", 0) < int(R["futility_min_commits"]))
        out[n] = row
    return {"role": "secondary, report only (amendment-1.md section 3): no decision, no stop", "runs": out}


SUMMARY_RUN_KEYS = ("arm", "user", "seed", "lam_1", "aci_alpha", "items", "commits", "wrong", "silent", "corrections",
                    "complete_commits", "right_words", "committed_words", "w_ed", "w_n", "true_rate",
                    "true_rate_cp_upper", "h_bound_pass", "err_among_commits", "err_among_commits_cp_upper",
                    "right_words_per_item", "n_proposals", "n_accepted", "n_accepted_decoder", "n_broken_fits",
                    "refusal_reasons", "offer_only_sessions", "p2a", "p3", "p5", "sessions_true_rate_above_alpha",
                    "sessions_cp_upper_above_alpha", "aci_binds", "commit_mode", "word_mismatch", "first_word_right",
                    "check_truth", "prompted_gap")


def stage_summary(ctx: Ctx, status: str, gpu_h: float, repo: Path | None, stop: str | None = None) -> dict:
    cfg, out = ctx.cfg, ctx.out
    res = {}
    for sp in run_specs(cfg):
        p = out / "runs" / sp["name"] / "result.json"
        if p.exists():
            res[sp["name"]] = E.read_json(p)
    e2_f = {}
    ok, _ = e2_done(ctx.e2_out, 0.0)
    if ok:  # E2 finished: its F-U1 aggregates may be read (never while E2 runs)
        for rel in cfg["e2_inputs"]["f_u1_results"]:
            p = ctx.e2_out / rel
            if p.exists():
                e2_f[Path(rel).parent.name] = E.read_json(p)
    v = verdict(cfg, res, stop, e2_f)
    runs = {n: {kk: r.get(kk) for kk in SUMMARY_RUN_KEYS}
            | {"shadows": {s: {kk: x.get(kk) for kk in ("commits", "wrong", "right_words", "true_rate",
                                                         "true_rate_cp_upper", "aci")}
                           for s, x in r["shadows"].items()},
               "per_session": [{kk: p.get(kk) for kk in ("session", "items", "commits", "wrong", "right_words",
                                                         "lambda_session", "true_rate_cp_upper", "w_ed", "w_n")}
                               for p in r["per_session"]]}
            for n, r in res.items()}
    guard = E.read_json(out / "guard" / "guard.json") if (out / "guard" / "guard.json").exists() else None
    agg = {"note": "Commit-guard follow-up of E2 (plan.md, user-approved 2026-11-29): aggregates only, no text. "
                   "T15, simulated users U1 / U2, one participant.",
           "status": status, "gpu_hours_wall": round(gpu_h, 3), "guard": guard,
           "runs_done": sorted(res), "runs_not_run": [n for n in cfg["runs"] if n not in res],
           **v, "runs": runs, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    E.save_json(agg, out / "summary.json")
    if repo is not None:
        E.save_json(agg, repo / "results.json")
    return agg


# --- dry run and main -------------------------------------------------------------------------------------------------


def dry_run(ctx: Ctx, clock, a) -> int:
    """CPU plumbing run (plan.md section 12, step 2): start guard on 200 S8 items, a stand-in E2 sentence guard on
    the same items, then F and FB on two S8 pseudo-sessions (S8 items 0-99 and 100-199) with tiny fits; one FB run is
    stopped after its first session and resumed, and must equal the uninterrupted run. Not a result."""
    log = ctx.log
    ctx.cfg = json.loads(json.dumps(ctx.cfg))  # plumbing only: the stand-in guard must not trigger the stop rules
    ctx.cfg["rules"].update(replica_runs=[], futility_min_commits=0)
    ck = Path(a.dry_ckpt)
    ctx.ensure_model(ck)
    s8 = int(ctx.cfg["sessions"]["tuning"])
    items = ctx.store.items(s8)[:200]
    stage_guard(ctx, clock, ck, items=items)
    if not ctx.e2_guard_path.exists():  # a stand-in for E2's start guard (sentence p_top1), same items
        v = E.with_day(ctx.base_version(), ctx.base_last, s8)
        g = ft.calibrate(ctx.lps(v, items), [it["text"] for it in items], alpha=0.05, delta=0.1, seed=0,
                         null_trials=int(ctx.dry.get("guard_null_trials", 100)), name="dry-e2-stand-in",
                         **ctx.guard_kwargs(items))
        ctx.e2_guard_path.parent.mkdir(parents=True, exist_ok=True)
        g.save(ctx.e2_guard_path)
    grid = E.read_json(ROOT / ctx.cfg["e2_grid"])
    sess = [E.SessionSpec(s8, 0, 100, "S08a"), E.SessionSpec(s8, 100, 200, "S08b")]
    specs = [{"name": f"{arm}-U1-s0", "arm": arm, "user": "U1", "seed": 0} for arm in ("F", "FB")]
    stage_replay(ctx, clock, grid, sess, specs, u1_steps=2, nightly_steps=2, speed=E.Speed())
    spec_r = [{"name": "FB-U1-s0-resume", "arm": "FB", "user": "U1", "seed": 0}]
    try:
        stage_replay(ctx, clock, grid, sess, spec_r, u1_steps=2, nightly_steps=2, stop_after=1, speed=E.Speed())
    except E.Paused:
        log("[dry] FB-U1-s0-resume stopped after session 1 (test); resume")
    stage_replay(ctx, clock, grid, sess, spec_r, u1_steps=2, nightly_steps=2, speed=E.Speed())
    a1 = E.read_json(ctx.out / "runs" / "FB-U1-s0" / "result.json")
    a2 = E.read_json(ctx.out / "runs" / "FB-U1-s0-resume" / "result.json")
    same = a1["per_session"] == a2["per_session"] and a1["n_accepted"] == a2["n_accepted"]
    log(f"[dry] resume equals the uninterrupted run: {same}; cuda initialised: {torch.cuda.is_initialized()}")
    return 0 if same else 1


def set_normal_priority() -> None:
    """The GPU run gets Normal priority (the M4-13 trainer sets BelowNormal at import)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00000020)
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Commit-guard follow-up of E2 (prefix commits)")
    ap.add_argument("stage", choices=("all", "summary", "check", "dry"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--e2-out", default=str(E2_OUT))
    ap.add_argument("--device", default=None)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--dry-ckpt", default=None, help="dry run only: a read-only base checkpoint")
    a = ap.parse_args(argv)
    cfg = merged_config()
    out, e2_out = Path(a.out).resolve(), Path(a.e2_out).resolve()
    if not E.check_out(out, DERIVED, own="p15-cg") or out == e2_out or e2_out in out.parents:
        print(f"never write into {out}", file=sys.stderr)
        return REFUSED
    if a.stage == "check":
        code, why = gate(cfg, e2_out)
        print(code, why)
        return code
    if a.stage == "dry":
        if out == OUT.resolve() or DERIVED.resolve() in out.parents or not a.dry_ckpt:
            print("a dry run needs a scratch --out outside the derived folder and --dry-ckpt", file=sys.stderr)
            return REFUSED
        if DERIVED.resolve() in e2_out.parents or e2_out == E2_OUT.resolve():
            print("a dry run needs a scratch --e2-out (a stand-in E2 guard is written there)", file=sys.stderr)
            return REFUSED
    if a.stage == "all":
        code, why = gate(cfg, e2_out)
        if code != 0:
            print(f"gate: {why}", file=sys.stderr)
            return code
    dev = a.device or ("cuda" if torch.cuda.is_available() else "cpu")
    if a.stage == "dry" and dev != "cpu":
        print("a dry run is CPU only", file=sys.stderr)
        return REFUSED
    if dev == "cpu":
        torch.cuda.is_available = lambda: False
    elif a.stage == "all":
        set_normal_priority()
    torch.set_num_threads(a.threads)
    out.mkdir(parents=True, exist_ok=True)
    log = E.Log(out / "run.log")
    E.save_json(E.LICENCE, out / "licence.json")
    dry = {"null_trials": 20, "guard_null_trials": 100, "batch": 4} if a.stage == "dry" else None
    ctx = Ctx(cfg, out, dev, log, e2_out, dry)
    log(f"start stage={a.stage} device={dev} torch={torch.__version__} pid={os.getpid()} out={out}")
    repo = RESULTS if out == OUT.resolve() else None
    if a.stage == "summary":
        c = E.read_json(out / "gpu_clock.json")["seconds"] / 3600 if (out / "gpu_clock.json").exists() else 0.0
        agg = stage_summary(ctx, "summary", c, repo)
        log(f"[summary] outcome {agg['outcome']}")
        return 0
    clock = E.Clock(out / "gpu_clock.json")
    try:
        from fidetype.utils.power import set_keep_awake
        set_keep_awake(True)
    except Exception:  # noqa: BLE001
        pass
    try:
        if a.stage == "dry":
            return dry_run(ctx, clock, a)
        ck = e2_out / cfg["e2_inputs"]["base_ckpt"]
        base_done = E.read_json(e2_out / cfg["e2_inputs"]["base_done"])
        if base_done.get("base_stop"):
            log("[gate] the E2 base decoder hit the E2 base stop: refused")
            return REFUSED
        saved = cached_replay_outcome(ctx, clock)
        if saved is None:
            ctx.ensure_model(ck)
            try:
                grec = stage_guard(ctx, clock, ck)
            except ft.NullControlError as ex:
                log(f"[guard] the start guard calibration refused (null controls): {ex}; see guard/refused.json")
                return REFUSED
            stop = pre_replay_stop(cfg, grec, out)
            if stop:
                log(f"[pre-replay] {stop}; no replay (Amendment 2, gap 442)")
                return DATA_STOP
            grid = E.read_json(ROOT / cfg["e2_grid"])
            log(f"[grid] E2 fit settings {grid['chosen']} (E2 results/grid.json, read only)")
            stop, why = stage_replay(ctx, clock, grid)
        else:
            stop, why = saved
        clock.save()
        if stop == "futility":
            agg = stage_summary(ctx, "futility", clock.hours(), repo, stop="futility")
            (out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + " futility", encoding="utf-8")
            log(f"[stop] futility stop: {why}; outcome {agg['outcome']}")
            return DATA_STOP
        if stop == "fault":
            agg = stage_summary(ctx, "fault", clock.hours(), repo, stop="fault")
            (out / "FAULT").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + f" {why}", encoding="utf-8")
            log(f"[stop] code fault: {why}; outcome {agg['outcome']} (fix the runner, then rerun)")
            return DATA_STOP
        agg = stage_summary(ctx, "done", clock.hours(), repo)
        log(f"[summary] outcome {agg['outcome']} rules {agg['rules']} wall h {agg['gpu_hours_wall']:.2f}")
        (out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
        log("ALL DONE")
    except E.Paused:
        log("pause / stop: exit (resume with the same command)")
        return PAUSED
    except E.CapReached:
        clock.save()
        log(f"GPU cap {cfg['gpu_cap_hours']} h reached: stop (plan.md); remaining runs 'not run (cap)'")
        stage_summary(ctx, "cap", clock.hours(), repo, stop="cap")
        (out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + " cap", encoding="utf-8")
        return DONE_OK
    except Exception as ex:  # noqa: BLE001
        log(f"FAILED: {ex!r}")
        (out / "FAILED").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + f" {ex!r}", encoding="utf-8")
        raise
    finally:
        clock.save()
        try:
            from fidetype.utils.power import set_keep_awake
            set_keep_awake(False)
        except Exception:  # noqa: BLE001
            pass
    return DONE_OK


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    import cg as _cg  # the classes of a checkpoint pickle as cg.*, not __main__.*

    sys.exit(_cg.main())
