"""Multi-user refits of learned scores and control policies."""

from __future__ import annotations

import pytest

import fidetype.trust as ft
from trust_user_data import _users_data


def test_calibrate_full_recipe_relearns_confidence_on_null_labels():
    xs, truth, users, nulls = _users_data("bad", 3, 75)
    top = [row[0][0] for row in xs]
    kw = dict(confidence="learned", alpha=.05, delta=.1, seed=3, null_inputs=nulls, null_trials=40)
    fitted = []

    def refit(wrong):
        texts = [t if (first != t) == w else (row[1][0] if w else first)
                 for row, first, t, w in zip(xs, top, truth, wrong)]
        assert [first != t for first, t in zip(top, texts)] == wrong.tolist()
        guard = ft.calibrate(xs, texts, **kw)
        fitted.append(guard.config_id)
        return guard

    guard = ft.calibrate(xs, truth, users=users, user_refit=refit, user_refit_runs=2, **kw)
    report = guard.sheet.users["full_recipe"]
    assert fitted[0] == guard.config_id and len(fitted) == 5 and len(set(fitted)) > 1
    assert report["real_commits"] == guard.sheet.ltt_commits and report["n_runs"] == 2
    assert "full-recipe refits" in str(guard.sheet)


@pytest.mark.parametrize("change_on_call", [1, 2])
def test_full_recipe_rejects_changed_control_design(change_on_call):
    xs, truth, users, nulls = _users_data("bad", 3, 50)
    kw = dict(seed=3, null_trials=30, null_max_commit_rate=.05, null_inputs={"lag": nulls})
    calls = 0

    def refit(wrong):
        nonlocal calls
        calls += 1
        controls = kw if calls != change_on_call else dict(kw, null_trials=1, null_max_commit_rate=.9,
                                                            null_inputs={"lag": nulls[:2]})
        return ft.calibrate(xs, [row[int(w)][0] for row, w in zip(xs, wrong)], **controls)

    with pytest.raises(ValueError, match="unchanged labels|changed the split, user bound or controls"):
        ft.calibrate(xs, truth, users=users, user_refit=refit, user_refit_runs=1, **kw)


@pytest.mark.parametrize("outer_mode", ["refuse", "warn"])
def test_full_recipe_checks_actual_offer_refusal_policy(outer_mode):
    xs, truth, users, flat = _users_data("bad", 3, 50)
    # Row 28 commits on the original fit and is offered on both permuted fits.
    controls = [xs[28]] * 60 + flat[:40]
    kw = dict(seed=3, null_trials=30, null_max_commit_rate=.8, null_inputs=controls)
    calls = 0

    def refit(wrong):
        nonlocal calls
        calls += 1
        mode = outer_mode if calls == 1 else "refuse"
        return ft.calibrate(xs, [row[int(w)][0] for row, w in zip(xs, wrong)], offer_control=mode, **kw)

    options = dict(users=users, user_refit=refit, user_refit_runs=1, offer_control=outer_mode, **kw)
    if outer_mode == "warn":
        with pytest.raises(ValueError, match="refused full-recipe refit changed its null controls"):
            ft.calibrate(xs, truth, **options)
    else:
        report = ft.calibrate(xs, truth, **options).sheet.users["full_recipe"]
        for arm in ("within", "pooled"):
            assert report[arm]["refused_runs"] == 1 and report[arm]["max_commits"] == 0
