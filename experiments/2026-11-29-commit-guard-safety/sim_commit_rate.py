"""CPU-only synthetic estimate of the commit rate of candidate commit rules (P15 commit-guard follow-up of E2).

SYNTHETIC DATA ONLY. This script reads no recording, no E2 output and no file under bci-data. Its numbers are
design aids for plan.md, not results. It uses the library functions of ``fidetype.trust`` read only (LTT, prefix
LTT, ACI); it changes no library file.

Model (one simulated replay, 36 sessions with the E2 session sizes S9-S44 from run.log):
- one item = one sentence of m words (1 + Poisson(5), clip 1..14);
- word j of item i is right with probability q_ij = sigmoid(mu_s + 1.0 z_i + 0.8 e_ij); mu_s drifts down over the
  sessions (the E2 late sessions are worse than the early ones);
- the decoder confidence of word j is c_ij = sigmoid(logit(q_ij) + N(0, 0.8)) (informative, not perfect);
- the complete prefix claims the whole sentence: it is right only if all words are right and the length is right
  (probability 0.9);
- prefix score of prefix k = min(c_i1..c_ik) (the monotone running minimum, as ``monotone_prefix_scores``);
- sentence score = 0.9 * prod(c_ij) (a calibrated-like whole-sentence probability).

Rules (each one is an independent controller on the same item stream; frozen decoder, phase A = 24 items):
- ``e2``: the E2 rule. Sentence score, but -inf unless the start guard commits (score >= commit_p 0.3); block LTT on
  a 45-item check block of the same -inf scores; ACI target alpha, start 0.3.
- ``sent``: sentence score with the -inf path fixed (the score is always passed); block LTT on 45 items; ACI target
  alpha * q_lower.
- ``prefix45``: prefix commits; prefix LTT on the 45-item check block; ACI target alpha * q_lower.
- ``prefix_prop``: as prefix45, check block n_B = max(45, min(135, floor(0.5 (n - 24)))).
- ``prefix_res``: as prefix45, LTT on a held-out reservoir: the check blocks of this session and the 3 sessions
  before it (at most 180 items; they never train in the real design).
- ``prefix_test``: threshold = max(start LTT threshold on 279 tuning items, ACI); the 45-item block only tests the
  start threshold (block_test, gamma 0.1) and a rejected session is offer-only.

Run:  python sim_commit_rate.py [--seeds 2] [--out file.json]
Set HIP_VISIBLE_DEVICES=-1 and CUDA_VISIBLE_DEVICES=-1 first (the script uses no GPU, but the rule is project wide).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fidetype.trust.commit_score import longest_prefix, ltt_prefix_threshold  # noqa: E402
from fidetype.trust.online_risk import OnlineCommitRiskControl  # noqa: E402
from fidetype.trust.session_risk import binomial_upper_pvalue  # noqa: E402

#: E2 session sizes S9..S44 (labelled items per session; phase-C count + 69 from the E2 run.log).
E2_SESSION_SIZES = (201, 262, 209, 300, 197, 283, 107, 167, 199, 95, 125, 80, 242, 262, 248, 156, 165, 248, 216, 219,
                    187, 287, 294, 364, 150, 135, 115, 217, 206, 209, 128, 210, 83, 125, 194, 94)
GRID = tuple(round(1.0 - 0.01 * i, 2) for i in range(101))  # 1.00 -> 0.00, as P5-24
ALPHA, DELTA, GAMMA, ETA = 0.05, 0.1, 0.1, 0.05
N_A, N_B = 24, 45
RULES = ("e2", "sent", "prefix45", "prefix_prop", "prefix_res", "prefix_test")


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def cp_upper(k: int, n: int, level: float = 0.05) -> float:
    """One-sided Clopper-Pearson upper bound (1 - level) of a binomial rate."""
    if n == 0:
        return 1.0
    if k >= n:
        return 1.0
    from scipy.stats import beta

    return float(beta.ppf(1.0 - level, k + 1, n - k))


def make_item(rng: np.random.Generator, mu: float) -> dict:
    m = int(np.clip(1 + rng.poisson(5), 1, 14))
    z = rng.normal()
    lg = mu + 1.0 * z + 0.8 * rng.normal(size=m)
    q = sigmoid(lg)
    right_w = rng.random(m) < q
    conf = sigmoid(lg + 0.8 * rng.normal(size=m))
    length_ok = bool(rng.random() < 0.9)
    pre_right = np.cumprod(right_w).astype(bool)
    pre_right[-1] = bool(pre_right[-1] and length_ok)
    return {"m": m, "right": pre_right, "pscore": np.minimum.accumulate(conf),
            "sent": float(0.9 * np.prod(conf)), "words_right": int(right_w.sum())}


def mu_for_accuracy(acc: float, n: int = 20000, seed: int = 123) -> float:
    """mu such that the mean word accuracy of make_item is about ``acc`` (bisection on a fixed sample)."""
    rng = np.random.default_rng(seed)
    z = rng.normal(size=n)[:, None]
    e = rng.normal(size=(n, 1))
    lo, hi = -4.0, 4.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        a = float(sigmoid(mid + 1.0 * z + 0.8 * e).mean())
        lo, hi = (mid, hi) if a < acc else (lo, mid)
    return 0.5 * (lo + hi)


def make_stream(seed: int, acc: float, drift: float = 0.6, sizes=E2_SESSION_SIZES) -> list[list[dict]]:
    """One session per entry of ``sizes``; the session mean logit falls linearly by ``drift`` over the sessions."""
    rng = np.random.default_rng([seed, 7])
    mu0 = mu_for_accuracy(acc)
    out = []
    S = len(sizes)
    for s, n in enumerate(sizes):
        mu_s = mu0 + drift * (0.5 - s / max(1, S - 1)) + 0.2 * rng.normal()
        out.append([make_item(rng, mu_s) for _ in range(n)])
    return out


def item_scores(it: dict, unit: str, e2: bool) -> np.ndarray:
    """Monotone prefix scores of the item as the rule sees them. Sentence units: one 'prefix' (the complete one)."""
    if unit == "prefix":
        return it["pscore"]
    s = it["sent"]
    if e2 and s < 0.3:
        s = -math.inf
    return np.array([s])


def item_right(it: dict, unit: str) -> np.ndarray:
    return it["right"] if unit == "prefix" else np.array([bool(it["right"][-1])])


def ltt(items: list[dict], unit: str, e2: bool) -> float:
    r = ltt_prefix_threshold([item_scores(i, unit, e2) for i in items], [item_right(i, unit) for i in items],
                             ALPHA, DELTA, GRID)
    return float(r["threshold"])


def block_rejects(items: list[dict], unit: str, thr: float) -> bool:
    """block_test (exact binomial) of H0: R_session(thr) <= alpha; True = reject = offer-only."""
    wrong = 0
    for it in items:
        k = longest_prefix(item_scores(it, unit, False), thr)
        wrong += int(k > 0 and not bool(item_right(it, unit)[k - 1]))
    return binomial_upper_pvalue(wrong, len(items), ALPHA) <= GAMMA


CHECK_TRUTH = ("known", "pessimistic")


def mask_block(block: list[dict], rng: np.random.Generator, p_in_list: float = 0.15,
               p_retype: float = 0.3) -> list[dict]:
    """Amendment 1, secondary rule: the check block as an offer-feedback user labels it. The truth is known if the
    top-1 text is right (the user accepts it), or if the truth is elsewhere in the offered list (``p_in_list``), or
    if the user retypes it (``p_retype``, U1 0.3). Else the truth stays unknown and every prefix counts as wrong."""
    out = []
    for it in block:
        known = bool(it["right"][-1]) or rng.random() < p_in_list or rng.random() < p_retype
        out.append(it if known else dict(it, right=np.zeros_like(it["right"])))
    return out


def run_rule(rule: str, stream: list[list[dict]], tuning: list[dict], p_notice: float, q_lower: float,
             seed: int, check_truth: str = "known") -> dict:
    """``check_truth``: "known" = the check block has full truth (prompted copy-typing, amendment 1 primary; the
    plan.md section 4 table); "pessimistic" = :func:`mask_block` (amendment 1 secondary)."""
    if check_truth not in CHECK_TRUTH:
        raise ValueError(f"check_truth must be one of {CHECK_TRUTH}")
    unit = "sentence" if rule in ("e2", "sent") else "prefix"
    e2 = rule == "e2"
    rng_m = np.random.default_rng([seed, 77, RULES.index(rule)])
    lam_start = 0.3 if e2 else ltt(tuning, unit, False)
    aci = OnlineCommitRiskControl(alpha=ALPHA if e2 else ALPHA * q_lower, method="aci", eta=ETA,
                                  lam_init=lam_start if math.isfinite(lam_start) else None)
    rng = np.random.default_rng([seed, 99, RULES.index(rule)])
    reservoir: list[list[dict]] = []
    n_c = commits = wrong = obs_wrong = words = offer_only = 0
    for sess in stream:
        n = len(sess)
        nb = max(N_B, min(135, (n - N_A) // 2)) if rule == "prefix_prop" else N_B
        if n < N_A + nb + 1:
            nb = N_B
        block, phase_c = sess[N_A:N_A + nb], sess[N_A + nb:]
        if check_truth == "pessimistic":
            block = mask_block(block, rng_m)
        if rule == "prefix_res":
            reservoir = (reservoir + [block])[-4:]
            lam_s = ltt([x for b in reservoir for x in b], unit, False)
        elif rule == "prefix_test":
            lam_s = -math.inf if (math.isfinite(lam_start) and not block_rejects(block, unit, lam_start)) else math.inf
        else:
            lam_s = ltt(block, unit, e2)
        if not math.isfinite(lam_s) or lam_s > 1.0:
            if lam_s != -math.inf:
                offer_only += 1
                n_c += len(phase_c)
                continue
        for it in phase_c:
            n_c += 1
            sc = item_scores(it, unit, e2)
            s1 = float(sc[0])
            eff = s1 if s1 >= lam_s else -math.inf
            tk = aci.decide(eff)
            if not tk.commit:
                aci.observe(tk, None)
                continue
            thr = max(lam_s, tk.threshold)
            k = longest_prefix(sc, thr)
            bad = int(k > 0 and not bool(item_right(it, unit)[k - 1]))
            seen = int(bad and rng.random() < p_notice)
            aci.observe(tk, float(seen))
            commits += 1
            wrong += bad
            obs_wrong += seen
            words += (k if unit == "prefix" else it["m"]) * (1 - bad)
    rep = aci.report()
    return {"rule": rule, "phase_c_items": n_c, "commits": commits, "commit_rate": commits / max(1, n_c),
            "wrong": wrong, "observed_wrong": obs_wrong, "true_rate": wrong / max(1, n_c),
            "true_rate_cp95": cp_upper(wrong, n_c), "err_among_commits": wrong / commits if commits else None,
            "err_among_commits_cp95": cp_upper(wrong, commits) if commits else None,
            "right_words_committed": words, "offer_only_sessions": offer_only, "lam_start": lam_start,
            "aci_identity_holds": bool(rep["n_observed"] == 0 or rep["mean_loss"] <= rep["certificate"] + 1e-12)}


def simulate(seeds: int = 2, accs=(0.45, 0.60, 0.75), p_notice: float = 0.9, q_lower: float = 0.82,
             rules=RULES, check_truths=("known",)) -> list[dict]:
    rows = []
    for acc in accs:
        for seed in range(seeds):
            stream = make_stream(seed, acc)
            rng_t = np.random.default_rng([seed, 8])
            mu_t = mu_for_accuracy(acc) + 0.3  # the tuning day S8 is before the drift
            tuning = [make_item(rng_t, mu_t) for _ in range(279)]
            for ct in check_truths:
                for rule in rules:
                    r = run_rule(rule, stream, tuning, p_notice, q_lower, seed, ct)
                    rows.append({"word_accuracy": acc, "seed": seed, "check_truth": ct, **r})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--accs", type=float, nargs="+", default=[0.45, 0.60, 0.75])
    ap.add_argument("--rules", nargs="+", default=list(RULES), choices=RULES)
    ap.add_argument("--check-truth", nargs="+", default=["known"], choices=CHECK_TRUTH,
                    help="known = prompted check block (amendment 1 primary); pessimistic = amendment 1 secondary")
    ap.add_argument("--out", type=str, default=None)
    a = ap.parse_args(argv)
    rows = simulate(a.seeds, tuple(a.accs), rules=tuple(a.rules), check_truths=tuple(a.check_truth))
    print(f"{'acc':>5} {'seed':>4} {'truth':<11} {'rule':<12} {'phC':>5} {'commits':>7} {'rate':>6} {'wrong':>5} "
          f"{'trueR':>6} {'cp95':>6} {'errC':>6} {'errCcp95':>8} {'words':>6} {'offerOnly':>9}")
    for r in rows:
        ec = "-" if r["err_among_commits"] is None else f"{r['err_among_commits']:.3f}"
        ecu = "-" if r["err_among_commits_cp95"] is None else f"{r['err_among_commits_cp95']:.3f}"
        print(f"{r['word_accuracy']:>5.2f} {r['seed']:>4} {r['check_truth']:<11} {r['rule']:<12} "
              f"{r['phase_c_items']:>5} {r['commits']:>7} "
              f"{r['commit_rate']:>6.3f} {r['wrong']:>5} {r['true_rate']:>6.4f} {r['true_rate_cp95']:>6.4f} "
              f"{ec:>6} {ecu:>8} {r['right_words_committed']:>6} {r['offer_only_sessions']:>9}")
    if a.out:
        Path(a.out).write_text(json.dumps({"note": "SYNTHETIC design aid, not a result", "rows": rows}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
