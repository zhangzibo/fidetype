"""Multi-user safety check and per-user bound of the drop-in calibration (P5-42).

A guard calibrated on a **pool** of users (or sessions) gets a bound on the wrong-commit rate of the pool. Two
things can go wrong when the users differ (B1, the pooled-guard check of 2026-11-25):

1. The commit score can carry **who the user is** (for example each user's base rate of right top-1 texts). Then
   the LTT step can certify commits of the "good" users with no evidence from the utterance itself.
2. One user can be above the bound while the pool meets it.

This module gives the two statistics that :func:`fidetype.trust.calibrate` uses with ``users=``. Both work on the
LTT items only, at the score level: item ``i`` has a fixed commit score ``s_i`` (``-inf``: the guard cannot commit
it at any threshold), a 0/1 label ``w_i`` ("the top-1 text is wrong") and an optional 0/1 flag ``o_i`` (the item
is an OFFER_WORDS decision at ``commit_p = inf``; its fallback loss is ``w_i`` then). The LTT step is
:func:`~fidetype.trust.risk_control.ltt_threshold` with exact binomial p-values on the grid 1.00 -> 0.00.

- :func:`user_label_null`: labels permuted **inside** each user (NW, keeps each user's base rate) and **over the
  pool** (NP). ``p_user`` tests "the real certificate is not larger than what each user's base rate alone gives".
  ``p_leak`` tests "the real users are special": the mean NW commits on the real users, ranked among the same mean
  on random groups of the same sizes (the user labels of the LTT items permuted). A direct NW-vs-NP comparison
  is not a valid test of user identity: NW leaves on average one label per user in place, so with small users it
  keeps much of the real labels, and NW on one fixed grouping scatters around a value of that grouping. Both make
  NW > NP for random groups too (the post-hoc label-null control of 2026-12-01). The old statistic stays in the
  output as ``p_leak_np`` (descriptive).
- :func:`per_user_thresholds`: the same LTT step on the items of each user (Mondrian LTT,
  :func:`~fidetype.trust.session_risk.mondrian_ltt`), each at level ``delta`` (``"each"``) or ``delta / K``
  (``"all"``, Bonferroni over the K users). The max of the user thresholds and the pooled threshold bounds the
  wrong-commit rate of every calibration user (a higher threshold only removes commits).

Our own implementation (numpy only).
"""

from __future__ import annotations

import math
from typing import Any, Callable, Hashable, Sequence

import numpy as np

from fidetype.trust.risk_control import DEFAULT_LTT_GRID, ltt_threshold

USER_CHECKS = ("off", "warn", "refuse")
USER_BOUNDS = ("pooled", "each", "all")
#: Permutation runs per null (NW and NP).
N_RUNS = 200
#: Cutoff for a null reaching the real count and for positive within-user association.
P_USER_MAX = 0.05
#: ``partial`` if the real users are special: rank p-value ``p_leak < P_LEAK_MAX`` (see :func:`user_label_null`).
P_LEAK_MAX = 0.01
#: Random groupings of the same sizes for ``p_leak``, and NW runs per grouping (and on the real users).
N_GROUPINGS = 200
N_GROUP_RUNS = 10
#: Above this expected share of labels that NW leaves in place (users / items), the within-user null is weak:
#: a large ``p_user`` can reflect the small user sizes.
FIXED_SHARE_WARN = 0.25
#: Tag of the permutation generator (with the calibration seed): the split and the controls do not change.
_RNG_TAG = 5042


def _arrays(s: Sequence[float], w: Sequence[bool], o: Sequence[bool] | None,
            users: Sequence[Hashable]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    sv = np.asarray(s, dtype=np.float64)
    wv = np.asarray(w, dtype=bool)
    ov = np.zeros(sv.shape, bool) if o is None else np.asarray(o, dtype=bool)
    first: dict[Hashable, int] = {}
    uv = np.array([first.setdefault(u, len(first)) for u in users], dtype=np.int64)  # ids by first appearance
    if not (sv.shape == wv.shape == ov.shape == uv.shape) or sv.ndim != 1:
        raise ValueError("scores, labels, offer flags and users need one entry per item")
    return sv, wv, ov, uv


def certified(s: np.ndarray, w: np.ndarray, o: np.ndarray, alpha: float, delta: float) -> tuple[float, int]:
    """(threshold, certified commits) of the LTT step for labels ``w``. No certified threshold: (inf, 0)."""
    c = w.astype(np.float64)
    f = (w & o).astype(np.float64)
    r = ltt_threshold(s, c, alpha, delta, f, DEFAULT_LTT_GRID, pvalue="binomial")
    lam = float(r.threshold)
    return lam, (int(np.sum(s >= lam)) if math.isfinite(lam) else 0)


def mwu_greater_p(a: Sequence[float], b: Sequence[float]) -> float:
    """One-sided Mann-Whitney U p-value of "a is larger than b" (normal approximation, tie and continuity
    corrections). 1.0 if all values are equal."""
    x = np.asarray(a, dtype=np.float64)
    y = np.asarray(b, dtype=np.float64)
    n1, n2 = x.size, y.size
    if n1 == 0 or n2 == 0:
        return 1.0
    allv = np.concatenate([x, y])
    vals, inv, cnt = np.unique(allv, return_inverse=True, return_counts=True)
    upper = np.cumsum(cnt)
    avg_rank = upper - (cnt - 1) / 2.0
    r1 = float(avg_rank[inv[:n1]].sum())
    u = r1 - n1 * (n1 + 1) / 2.0
    n = n1 + n2
    tie = float(np.sum(cnt.astype(np.float64) ** 3 - cnt))
    var = n1 * n2 / 12.0 * ((n + 1) - tie / (n * (n - 1)))
    if var <= 0.0:
        return 1.0
    z = (u - n1 * n2 / 2.0 - 0.5) / math.sqrt(var)
    return float(0.5 * math.erfc(z / math.sqrt(2.0)))


def _permute_within(rng: np.random.Generator, w: np.ndarray, uv: np.ndarray) -> np.ndarray:
    out = w.copy()
    for u in np.unique(uv):
        idx = np.nonzero(uv == u)[0]
        out[idx] = w[rng.permutation(idx)]
    return out


def _random_groups(rng: np.random.Generator, uv: np.ndarray) -> np.ndarray:
    """Random groups of the same sizes: the user labels permuted over the items."""
    return uv[rng.permutation(uv.size)]


def _within_association(scores, wrong, users, rng, runs):
    """One-sided permutation test for higher scores on correct items within a user.

    Use centered midranks (twice their value, to compare integer statistics).
    A gated-out item has the lowest score (-inf). Constant scores give tied
    pairs. When all users have constant labels there are no comparable pairs.
    """
    ranks, labels = [], []
    comparable = False
    for user in np.unique(users):
        selected = users == user
        values = scores[selected]
        correct = ~wrong[selected]
        if not correct.any() or correct.all():
            continue
        comparable = True
        _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
        if len(counts) > 1:
            ranks.append((2 * counts.cumsum() - counts - len(values))[inverse])
            labels.append(correct)
    if not ranks:
        return 1.0 if comparable else None
    observed = sum(r @ c for r, c in zip(ranks, labels))
    extreme = sum(sum(r @ rng.permutation(c) for r, c in zip(ranks, labels)) >= observed
                  for _ in range(runs))
    return float((extreme + 1) / (runs + 1))


def user_label_null(s: Sequence[float], w: Sequence[bool], o: Sequence[bool] | None, users: Sequence[Hashable],
                    alpha: float, delta: float, *, seed: int = 0, n_runs: int = N_RUNS,
                    n_groupings: int = N_GROUPINGS, group_runs: int = N_GROUP_RUNS) -> dict[str, Any]:
    """The user-identity label null on the LTT items (module docstring). Returns a JSON-ready dict with the
    diagnostic verdict and the evidence used for refusal."""
    sv, wv, ov, uv = _arrays(s, w, o, users)
    if n_runs < 1 or n_groupings < 1 or group_runs < 1:
        raise ValueError("n_runs, n_groupings and group_runs must be >= 1")
    lam_real, k_real = certified(sv, wv, ov, alpha, delta)
    rng = np.random.default_rng([int(seed), _RNG_TAG])
    k_nw, k_np = [], []
    for _ in range(int(n_runs)):
        k_nw.append(certified(sv, _permute_within(rng, wv, uv), ov, alpha, delta)[1])
        k_np.append(certified(sv, wv[rng.permutation(wv.size)], ov, alpha, delta)[1])
    a_nw, a_np = np.array(k_nw), np.array(k_np)
    p_user = float((1 + np.sum(a_nw >= k_real)) / (n_runs + 1))
    p_leak_np = mwu_greater_p(a_nw, a_np)
    # p_leak: the real users against random groups of the same sizes (own generator: NW and NP above do not change)
    rng_g = np.random.default_rng([int(seed), _RNG_TAG, 1])
    m_real = float(np.mean([certified(sv, _permute_within(rng_g, wv, uv), ov, alpha, delta)[1]
                            for _ in range(int(group_runs))]))
    m_rand = []
    for _ in range(int(n_groupings)):
        ug = _random_groups(rng_g, uv)
        m_rand.append(float(np.mean([certified(sv, _permute_within(rng_g, wv, ug), ov, alpha, delta)[1]
                                     for _ in range(int(group_runs))])))
    a_rand = np.array(m_rand)
    p_leak = float((1 + np.sum(a_rand >= m_real)) / (n_groupings + 1))
    p_pool = float((1 + np.sum(a_np >= k_real)) / (n_runs + 1))
    p_assoc = _within_association(sv, wv, uv, np.random.default_rng([int(seed), _RNG_TAG, 2]), n_runs)
    user_effect = p_leak < P_LEAK_MAX and a_nw.mean() > a_np.mean()
    if k_real == 0:
        verdict = "no commits"
    elif p_user > P_USER_MAX:
        if p_pool > P_USER_MAX:
            verdict = "label-blind"
        elif user_effect:
            verdict = "user" if p_assoc is not None and p_assoc > P_USER_MAX else "partial"
        else:
            verdict = "unresolved"
    elif p_leak < P_LEAK_MAX:
        verdict = "partial"
    else:
        verdict = "pass"
    sizes = np.bincount(uv)
    fixed_share = float(sizes.size / sv.size)
    return {
        "method": ("label null on the LTT items at the score level: labels permuted inside each user (NW) and over "
                   f"all LTT items (NP), {n_runs} runs each; user identity: mean NW commits on the real users vs "
                   f"on {n_groupings} random groupings of the same sizes ({group_runs} NW runs each); the same LTT "
                   "step as the guard"),
        "rule": ("When NW reaches the real count, distinguish a pooled null that also reaches it "
                 "from a user effect supported by matched random groups. Refusal additionally needs an "
                 "estimable within-user rank test without significant positive association."),
        "user_effect": bool(user_effect), "p_pool": p_pool, "p_within_association": p_assoc,
        "refusal_recommended": verdict == "user",
        # "random-groups": p_leak compares the real users with random groups of the same sizes; sheets saved
        # before this rule have no key and a p_leak that compares within-user with pooled permutations
        "partial_rule": "random-groups",
        "n_runs": int(n_runs), "n_groupings": int(n_groupings), "group_runs": int(group_runs),
        "n_items": int(sv.size), "n_users": int(sizes.size),
        "items_per_user": [int(sizes.min()), int(sizes.max())],
        "nw_fixed_share": fixed_share, "small_users": bool(fixed_share > FIXED_SHARE_WARN),
        "real_threshold": _jf(lam_real), "real_commits": int(k_real),
        "nw_commits_median": float(np.median(a_nw)), "np_commits_median": float(np.median(a_np)),
        "nw_commits_max": int(a_nw.max()), "np_commits_max": int(a_np.max()),
        "nw_certified_runs": int(np.sum(a_nw > 0)), "np_certified_runs": int(np.sum(a_np > 0)),
        "nw_real_users_mean": m_real, "nw_random_groups_mean": float(a_rand.mean()),
        "p_user": p_user, "p_leak": p_leak, "p_leak_np": p_leak_np, "verdict": verdict,
    }


def full_recipe_user_null(wrong: Sequence[bool], users: Sequence[Hashable], *,
                          partitions: Sequence[Hashable], eligible: Sequence[bool],
                          refit: Callable[[np.ndarray], Any], seed: int = 0, n_runs: int = N_RUNS,
                          reference_guard: Any = None) -> dict:
    """Refit a caller's complete calibration recipe on each new set of correctness labels.

    Give one row per calibration item, including every tuning and LTT partition.
    `refit(wrong)` must start a fresh fit and return its TrustGuard. Keep inputs, partition
    membership, controls and fit seed fixed. Permutations leave ineligible rows alone.
    A refused null fit contributes zero usable commits; other fit errors propagate.
    """
    from fidetype.trust.dropin import NullControlError

    n = len(wrong)
    labels = np.asarray(wrong)
    mask = np.asarray(eligible)
    if (not n or type(n_runs) is not int or n_runs < 1 or labels.shape != (n,) or mask.shape != (n,)
            or labels.dtype != bool or mask.dtype != bool or len(users) != n or len(partitions) != n):
        raise ValueError("supply aligned boolean labels and eligibility, users and calibration partitions")
    real_guard = refit(labels.copy())
    real = real_guard.sheet

    def control_design(controls):
        return sorted((c.name, c.n, c.allowed) for c in controls)

    def recipe(sheet, bound=None):
        return (sheet.seed, sheet.alpha, sheet.delta, sheet.n_fit, sheet.n_policy, sheet.n_ltt,
                bound if bound is not None else (sheet.users or {}).get("bound", "pooled"),
                (sheet.offers or {}).get("mode", "off"),
                sheet.null_max_commit_rate, control_design(sheet.controls))

    if reference_guard is not None and (
        real_guard.config_id != reference_guard.config_id or real.ltt_commits != reference_guard.sheet.ltt_commits
        or real.ltt_wrong_commits != reference_guard.sheet.ltt_wrong_commits
        or recipe(real) != recipe(reference_guard.sheet)
    ):
        raise ValueError("full-recipe callback did not reproduce the original guard on unchanged labels")
    within = {}
    pooled = {}
    for i in np.flatnonzero(mask):
        within.setdefault((partitions[i], users[i]), []).append(i)
        pooled.setdefault(partitions[i], []).append(i)
    rng = np.random.default_rng([int(seed), _RNG_TAG, 3])
    report = {"method": "full-recipe refit", "n_runs": n_runs, "n_eligible": int(mask.sum()),
              "n_ltt": real.n_ltt, "real_commits": real.ltt_commits}
    for name, groups in (("within", within), ("pooled", pooled)):
        counts = []
        refused = 0
        for _ in range(n_runs):
            permuted = labels.copy()
            for indices in groups.values():
                permuted[indices] = rng.permutation(labels[indices])
            try:
                sheet = refit(permuted).sheet
            except NullControlError as error:
                if (error.sheet is None or recipe(error.sheet, error.user_bound) != recipe(real)
                        or control_design(error.report) != control_design(real.controls)):
                    raise ValueError("refused full-recipe refit changed its null controls") from error
                if error.cause == "user":
                    # A user diagnostic refusal is not a failed signal null.
                    raise
                allowed_offer = error.cause == "offer" and (real.offers or {}).get("mode") == "refuse"
                failed_commit = error.cause == "commit" and any(not c.passed for c in error.report)
                if not (allowed_offer or failed_commit):
                    raise ValueError("full-recipe refusal does not match the reference policy") from error
                refused += 1
                counts.append(0)
            else:
                if recipe(sheet) != recipe(real):
                    raise ValueError("full-recipe refit changed the split, user bound or controls")
                counts.append(sheet.ltt_commits)
        report[name] = {"refused_runs": refused, "median_commits": float(np.median(counts)),
                        "max_commits": int(max(counts)),
                        "p_reach_real": (1 + sum(c >= real.ltt_commits for c in counts)) / (1 + n_runs)}
    return report


def per_user_thresholds(s: Sequence[float], w: Sequence[bool], o: Sequence[bool] | None,
                        users: Sequence[Hashable], alpha: float, delta: float, mode: str) -> dict[str, Any]:
    """Per-user LTT thresholds (module docstring). ``mode`` is ``"each"`` or ``"all"``. Raises ``ValueError`` if a
    user has fewer LTT items than :func:`~fidetype.trust.session_risk.min_ltt_items` needs at its level."""
    from fidetype.trust.session_risk import min_ltt_items

    if mode not in ("each", "all"):
        raise ValueError(f"mode must be 'each' or 'all', not {mode!r}")
    sv, wv, ov, uv = _arrays(s, w, o, users)
    k = int(np.unique(uv).size)
    d_u = float(delta) if mode == "each" else float(delta) / k
    n_min = min_ltt_items(alpha, d_u)
    sizes = np.bincount(uv)
    short = int(np.sum(sizes < n_min))
    if short:
        raise ValueError(
            f"user_bound={mode!r} needs at least {n_min} LTT items per user (alpha {alpha:g}, level {d_u:.4g}); "
            f"{short} of {k} users have fewer (smallest: {int(sizes.min())}). The LTT part is "
            "37.5 % of the items of each user on average: give more labelled utterances per user, or use "
            "user_bound='each' (level delta per user) instead of 'all'.")
    lams = []
    for u in range(k):
        m = uv == u
        lams.append(certified(sv[m], wv[m], ov[m], alpha, d_u)[0])
    lam = np.array(lams)
    return {"mode": mode, "n_users": k, "level_per_user": d_u, "n_min_per_user": int(n_min),
            "ltt_items_per_user": [int(sizes.min()), int(sizes.max())],
            "threshold_max": _jf(float(lam.max())), "users_never": int(np.sum(~np.isfinite(lam))),
            "_thresholds": lams}


def _jf(x: float) -> float | str:
    return float(x) if math.isfinite(x) else "inf"
