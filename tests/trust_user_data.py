"""Shared generated multi-user inputs and per-bound refit comparison."""

from __future__ import annotations

import numpy as np
import pytest

import fidetype.trust as ft
from test_trust_dropin import PHRASES


def _item(rng, right: bool, conf: float):
    truth = str(rng.choice(PHRASES))
    others = [str(p) for p in rng.choice([p for p in PHRASES if p != truth], size=3, replace=False)]
    top = truth if right else others[0]
    rest = [others[0] if right else truth, others[1], others[2]]
    gap = 0.5 + 6.0 * float(np.clip(conf, 0.0, 1.0))
    return [(top, 0.0)] + [(t, float(-gap * rng.uniform(0.8, 1.2))) for t in rest], truth


def _users_data(case: str, seed: int, m: int, k: int = 4):
    rng = np.random.default_rng(seed)
    xs, ts, us = [], [], []
    for u in range(k):
        for _ in range(m):
            if case == "leak":  # B1 type: the margin and the base rate depend on the user only
                b = np.linspace(0.2, 0.95, k)[u]
                conf, right = b + rng.normal(0.0, 0.05), rng.random() < b
            else:  # within-user signal, no user effect ("bad": the last user is overconfident)
                z = rng.uniform(0.2, 1.0)
                conf, right = z, rng.random() < (0.6 * z if (case == "bad" and u == k - 1) else z)
            x, t = _item(rng, bool(right), float(conf))
            xs.append(x)
            ts.append(t)
            us.append(f"user-{u}")
    perm = rng.permutation(len(xs))
    nulls = [[(str(p), float(-rng.uniform(0.0, 0.5))) for p in rng.choice(PHRASES, size=4, replace=False)]
             for _ in range(100)]
    return [xs[i] for i in perm], [ts[i] for i in perm], [us[i] for i in perm], nulls


def _cal(case: str, seed: int = 11, m: int = 200, **kw):
    xs, ts, us, nulls = _users_data(case, seed, m)
    return ft.calibrate(xs, ts, users=us, null_inputs=nulls, null_trials=60, seed=seed, **kw), xs, ts, us


def check_full_recipe_matches_final_per_user_guard(bound):
    xs, truth, users, nulls = _users_data("bad", 11, 200 if bound == "each" else 280)
    kw = dict(seed=11, users=users, null_inputs=nulls, null_trials=60)

    def refit(wrong, user_bound=bound):
        texts = [row[int(w)][0] for row, w in zip(xs, wrong)]
        return ft.calibrate(xs, texts, user_check="off", user_bound=user_bound, **kw)

    guard = ft.calibrate(xs, truth, user_bound=bound, user_refit=refit, user_refit_runs=1, **kw)
    block = guard.sheet.users
    assert block["full_recipe"]["real_commits"] == block["per_user"]["ltt_commits"]
    with pytest.raises(ValueError, match="unchanged labels"):
        ft.calibrate(xs, truth, user_bound=bound, user_refit=lambda w: refit(w, "pooled"), user_refit_runs=1, **kw)
