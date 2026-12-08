"""Per-user bounds for each user and their refit checks."""

from __future__ import annotations

import numpy as np

import fidetype.trust as ft
from fidetype.trust import dropin as D
from fidetype.trust import user_check as U
from trust_user_data import _cal, check_full_recipe_matches_final_per_user_guard


def test_per_user_bound_each(tmp_path):
    g0, xs, ts, us = _cal("bad")
    g, _, _, _ = _cal("bad", user_bound="each")
    p = g.sheet.users["per_user"]
    assert p["mode"] == "each" and p["level_per_user"] == 0.1 and p["n_users"] == 4
    assert g.sheet.commit_threshold >= g0.sheet.commit_threshold and g.config_id != g0.config_id
    assert g.config.recipe["user_bound"]["mode"] == "each" and "user_bound" not in g0.config.recipe
    assert g.sheet.ltt_commits <= g0.sheet.ltt_commits and p["ltt_commits"] == g.sheet.ltt_commits
    assert g.sheet.controls and all(c.passed for c in g.sheet.controls)
    # each user meets its own LTT bound at the final threshold (in-sample check of the construction)
    order = np.random.default_rng(11).permutation(len(xs))
    n_fit, n_pol, _ = D._split(len(xs))
    s, w, o = D._user_view(g, xs, ts, order[n_fit + n_pol:], None)
    uu = np.array([us[i] for i in order[n_fit + n_pol:]])
    for u in set(us):
        m = uu == u
        lam, _ = U.certified(s[m], w[m], o[m], 0.05, 0.1)
        assert g.sheet.commit_threshold >= lam
    q = tmp_path / "g.json"
    g.save(q)
    h = ft.load(q)
    assert h.config_id == g.config_id and [h._decide_quiet(x).action for x in xs[:50]] == \
        [g._decide_quiet(x).action for x in xs[:50]]
    assert any("Per-user bound" in a for a in g.sheet.assumptions)


def test_per_user_bound_learned_score():
    g0, _, _, _ = _cal("bad", confidence="learned")
    g, _, _, _ = _cal("bad", confidence="learned", user_bound="each")
    assert g.commit_score.threshold == g.sheet.commit_threshold >= g0.commit_score.threshold
    assert g.config.recipe["commit_score"]["certification"]["user_bound"]["mode"] == "each"


def test_full_recipe_matches_final_per_user_guard_each():
    check_full_recipe_matches_final_per_user_guard("each")
