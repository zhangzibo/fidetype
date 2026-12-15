"""Multi-user compatibility, label nulls and diagnostics."""

from __future__ import annotations

import hashlib
import json
import math

import numpy as np
import pytest

import fidetype.trust as ft
from fidetype.trust import dropin as D
from fidetype.trust import user_check as U
from test_trust_dropin import LEXICON, PHRASES, VOCAB, fake_logits, nbest_data, noise_nbest
from trust_user_data import _cal, _users_data


@pytest.fixture(scope="module")
def leak():
    return _cal("leak")


@pytest.fixture(scope="module")
def signal():
    return _cal("signal")


def _digest(g, tmp_path) -> str:
    p = tmp_path / "g.json"
    g.save(p)
    body = json.loads(p.read_text(encoding="utf-8"))
    body["sheet"].pop("created_utc", None)
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def _nb_guard(*, n=200, data_seed=3, **kw):
    xs, ts = nbest_data(n, data_seed)
    rng = np.random.default_rng(9)
    nulls = [noise_nbest(rng) for _ in range(100)]
    return D.calibrate(xs, ts, null_inputs=nulls, seed=5, null_trials=50, **kw), xs, ts


def test_config_ids_pinned_to_the_parent_commit(tmp_path):
    """Values from the code at 83da5d1 (before users= existed)."""
    g0, _, _ = _nb_guard()
    g1, _, _ = _nb_guard(users=None)
    assert g0.config_id == g1.config_id == "tcfg-e2c493219795d790"
    assert _digest(g0, tmp_path) == _digest(g1, tmp_path)
    assert "users" not in g0.sheet.to_dict() and g0.sheet.users is None
    rng = np.random.default_rng(3)
    t2 = [str(rng.choice(PHRASES)) for _ in range(200)]
    gx = ft.calibrate([fake_logits(t, rng) for t in t2], t2, vocab=VOCAB, blank="_", lexicon=LEXICON,
                      null_trials=40, decoder_name="test-ctc")
    assert gx.config_id == "tcfg-320799cb7f75e253"


def test_learned_config_id_pinned_to_the_parent_commit():
    """Keep the original clip-bound regression pin."""
    gl, _, _ = _nb_guard(confidence="learned")
    assert gl.config_id == "tcfg-1650ed684df81d0c"


@pytest.mark.parametrize("n, data_seed, expected", [
    (160, 11, "tcfg-32417dfb67e05578"),
    (240, 19, "tcfg-381c24f78ae49708"),
])
def test_learned_config_id_across_datasets(n, data_seed, expected, tmp_path):
    """Use the same pins on every OS. Only the generated calibration data vary."""
    guard, _, _ = _nb_guard(n=n, data_seed=data_seed, confidence="learned")
    assert guard.commit_score is not None and any(guard.commit_score.coef)
    assert guard.config_id == expected
    path = tmp_path / "learned.json"
    guard.save(path)
    restored = ft.load(path)
    assert restored.config_id == expected
    assert restored.commit_score.to_dict() == guard.commit_score.to_dict()


@pytest.mark.parametrize("conf", ["p_top1", "learned"])
def test_check_changes_no_decision_and_no_config_id(conf, tmp_path):
    g0, xs, ts = _nb_guard(confidence=conf)
    users = [i % 4 for i in range(len(xs))]
    g, _, _ = _nb_guard(confidence=conf, users=users)
    assert g.config_id == g0.config_id and g.sheet.commit_threshold == g0.sheet.commit_threshold
    assert [g._decide_quiet(x).action for x in xs] == [g0._decide_quiet(x).action for x in xs]
    u = g.sheet.users
    assert u["n_users"] == 4 and u["bound"] == "pooled" and "per_user" not in u
    # the score-level view reproduces the guard's own LTT step (p_top1: lambda_hat, before the max with the
    # policy-grid threshold; learned: the certified threshold and the in-sample commits)
    if conf == "learned":
        assert u["check"]["real_threshold"] == g.commit_score.threshold
        assert u["check"]["real_commits"] == g.sheet.ltt_commits
    else:
        assert u["check"]["real_threshold"] == g.sheet.lambda_hat
        assert u["check"]["real_commits"] >= g.sheet.ltt_commits
    # the block is saved and loaded with the guard; the sheet text names it
    p = tmp_path / "g.json"
    g.save(p)
    assert ft.load(p).sheet.users == json.loads(json.dumps(u))
    assert "user check" in str(g.sheet)
    off, _, _ = _nb_guard(confidence=conf, users=users, user_check="off")
    assert "check" not in off.sheet.users and off.config_id == g0.config_id


def test_users_and_groups_are_separate_options():
    g0, xs, ts = _nb_guard(groups=nbest_data(200, 3)[1])
    g, _, _ = _nb_guard(groups=ts, users=[i % 3 for i in range(len(xs))])
    assert g.config_id == g0.config_id and g.config.recipe["split"] == g0.config.recipe["split"]


def test_b1_type_leak_is_flagged(leak):
    g = leak[0]
    c = g.sheet.users["check"]
    assert c["real_commits"] >= 1 and c["verdict"] == "user" and c["p_user"] > U.P_USER_MAX
    assert c["nw_commits_median"] > c["np_commits_median"]
    assert any(w.startswith("user check FAILED") for w in g.sheet.warnings)


def test_b1_type_leak_refused_in_refuse_mode():
    with pytest.raises(ft.NullControlError, match="user_check='refuse'"):
        _cal("leak", user_check="refuse")


def test_real_within_user_signal_passes(signal):
    g = signal[0]
    c = g.sheet.users["check"]
    assert c["verdict"] == "pass" and c["p_user"] <= U.P_USER_MAX
    assert not any(w.startswith("user check") for w in g.sheet.warnings)


def test_label_null_on_arrays():
    rng = np.random.default_rng(0)
    users = np.repeat(np.arange(4), 150)
    base = np.array([0.2, 0.45, 0.7, 0.98])[users]
    w = rng.random(users.size) > base  # wrong top-1 at 1 - base rate
    s = base + rng.normal(0.0, 0.01, users.size)  # the score is the user only
    r = U.user_label_null(s, w, None, users.tolist(), 0.05, 0.1, seed=1, n_runs=100)
    assert r["verdict"] == "user" and r["p_leak"] < U.P_LEAK_MAX
    z = rng.uniform(0.0, 1.0, users.size)
    r2 = U.user_label_null(z, rng.random(users.size) > z, None, users.tolist(), 0.05, 0.1, seed=1, n_runs=100)
    assert r2["verdict"] == "pass"
    r3 = U.user_label_null(np.full(10, -np.inf), np.zeros(10, bool), None, [0] * 5 + [1] * 5, 0.05, 0.1, n_runs=5)
    assert r3["verdict"] == "no commits"
    assert U.user_label_null(s, w, None, users.tolist(), 0.05, 0.1, seed=1, n_runs=100) == r  # deterministic


def test_four_item_users_without_user_effect_are_not_partial():
    """Users of 4 items, a score with real within-item signal and no user effect. NW keeps about a quarter of the
    real labels (one fixed point per user), so NW > NP holds for ANY grouping of these sizes. The old p_leak
    (NW vs NP) said "partial"; the rank test against random groups of the same sizes does not."""
    rng = np.random.default_rng(7)
    n = 400
    users = np.repeat(np.arange(n // 4), 4)
    z = rng.uniform(0.0, 1.0, n)
    w = rng.random(n) > z
    r = U.user_label_null(z, w, None, users.tolist(), 0.05, 0.1, seed=3, n_runs=100)
    assert r["p_leak_np"] < U.P_LEAK_MAX  # the old statistic: a false "partial"
    assert r["p_leak"] >= U.P_LEAK_MAX and r["verdict"] == "pass"
    assert r["small_users"] is False and r["nw_fixed_share"] == 0.25
    # (0.25 is the limit: four-item users are not flagged as small; see the three-item test below)


def test_three_item_users_are_small_and_the_fail_message_says_so():
    """B1-type leak data split into users of 3 items: most labels stay in place under the within-user null, so
    the output flags small users, the fail message notes the weak test, and the sheet shows the new partial rule."""
    xs, ts, us, nulls = _users_data("leak", 11, 150)
    seen: dict[str, int] = {}
    small = []
    for u in us:
        i = seen.get(u, 0)
        seen[u] = i + 1
        small.append(f"{u}-{i // 3}")
    g = ft.calibrate(xs, ts, users=small, null_inputs=nulls, null_trials=60, seed=11)
    c = g.sheet.users["check"]
    assert c["small_users"] is True and c["nw_fixed_share"] > U.FIXED_SHARE_WARN
    assert c["partial_rule"] == "random-groups"
    assert c["verdict"] == "user"
    fail = [w for w in g.sheet.warnings if w.startswith("user check FAILED")]
    assert len(fail) == 1 and "the users are small" in fail[0] and "this test is weak" in fail[0]
    text = str(g.sheet)
    assert "random groups of the same sizes" in text and "p_leak_np" in text


def test_sheet_lines_of_an_old_users_block():
    """A sheet saved before the random-groups rule (no partial_rule key) still prints, with p_leak marked old."""
    old = {"n_users": 4, "n_users_ltt": 4, "check_mode": "warn", "bound": "pooled",
           "check": {"verdict": "partial", "real_commits": 9, "nw_commits_median": 8.0, "p_user": 0.01,
                     "np_commits_median": 3.0, "p_leak": 0.001, "n_runs": 200}}
    lines = D._user_lines(old)
    assert "old rule" in lines[1] and "random groups" not in " ".join(lines)


def test_label_blind_and_mixed_user_signal():
    users = np.repeat(np.arange(4), 120)
    # The small fixed set of eligible commits passes even when every label there is wrong.
    scores = np.full(len(users), -np.inf)
    scores[::80] = .95
    wrong = np.arange(len(users)) % 2 == 0
    blind = U.user_label_null(scores, wrong, None, users, .05, .1)
    assert blind["verdict"] == "label-blind" and not blind["refusal_recommended"]
    assert blind["p_pool"] == 1 and blind["p_within_association"] > U.P_USER_MAX

    rng = np.random.default_rng(7)
    base = np.array([.35, .55, .75, .9])[users]
    z = rng.beta(base * 6, (1 - base) * 6)
    mixed = U.user_label_null(z, rng.random(len(z)) > z, None, users, .05, .1)
    assert mixed["p_within_association"] <= U.P_USER_MAX and not mixed["refusal_recommended"]


def test_mwu_matches_scipy():
    sp = pytest.importorskip("scipy.stats")
    rng = np.random.default_rng(4)
    for _ in range(5):
        a = rng.integers(0, 8, 60).astype(float)
        b = rng.integers(0, 7, 50).astype(float)
        ref = sp.mannwhitneyu(a, b, alternative="greater", method="asymptotic", use_continuity=True).pvalue
        assert U.mwu_greater_p(a, b) == pytest.approx(ref, rel=1e-9, abs=1e-12)
    assert U.mwu_greater_p([1.0, 1.0], [1.0]) == 1.0


def test_input_checks():
    xs, ts = nbest_data(60, 1)
    nulls = [noise_nbest(np.random.default_rng(2)) for _ in range(30)]
    kw = dict(null_inputs=nulls, null_trials=20)
    with pytest.raises(ValueError, match="need users"):
        ft.calibrate(xs, ts, user_bound="each", **kw)
    with pytest.raises(ValueError, match="need users"):
        ft.calibrate(xs, ts, user_check="refuse", **kw)
    with pytest.raises(ValueError, match="one entry per input"):
        ft.calibrate(xs, ts, users=[0] * 59, **kw)
    with pytest.raises(ValueError, match="user_bound must be"):
        ft.calibrate(xs, ts, users=[0] * 60, user_bound="every", **kw)
    with pytest.raises(ValueError, match="sentence commits only"):
        ft.calibrate(xs, ts, users=[0] * 60, confidence="learned", commit_unit="prefix", **kw)
    with pytest.raises(ValueError):
        U.per_user_thresholds([0.5] * 4, [False] * 4, None, [0, 0, 1, 1], 0.05, 0.1, "pooled")
    assert math.isinf(U.certified(np.zeros(3), np.ones(3, bool), np.zeros(3, bool), 0.05, 0.1)[0])
