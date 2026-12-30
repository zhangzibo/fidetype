"""Generated trial counts and the pinned public aggregate only. No decoder or calibration."""
from dataclasses import replace
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys

import pytest
from fidetype.benchmark.safe_wpm import controls_from_sheet, guarantee_from_sheet, safe_wpm

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import paired as p  # noqa: E402


def token(i):
    return sha256(str(i).encode()).hexdigest()


def spread(total, n):
    q, r = divmod(total, n)
    return [q + 1] * r + [q] * (n - r)


# Invent counts with the published marginal totals, including the 17 rewrites.
words = spread(504, 87) + spread(4675 - 504, 614)
chars = spread(22706, 684)
chars[257:257] = spread(580, 17)
roster = tuple(p.Trial(token(i), token(i + 2000), ph, w, c, bins)
               for i, (ph, w, c, bins) in enumerate(zip(spread(19765, 701), words, chars, spread(654859, 701))))
units = tuple(map(token, range(701, 1423)))
split = units[:180], units[180:451], units[451:]


def scored(arm):
    rows = arm.rows
    s = arm.sheet
    report = safe_wpm([r.commit != "none" for r in rows], [r.commit == "correct" for r in rows],
                      words, chars, [r.trial.bins / 50 for r in rows], guarantee=guarantee_from_sheet(s),
                      controls=controls_from_sheet(s), metric_version="0.1", timing=p.TIMING)
    return replace(arm, result=dict(report, config_id=s["config_id"]))


def arm(centered=False, *, correct=None, wrong=None):
    pe, we, raw, exact = (2200, 800, 300, 310) if centered else (2392, 879, 256, 257)
    if correct is None:
        correct = 100 if centered else 87
    if wrong is None:
        wrong = 8 if centered else 17
    edits = [0] * raw + spread(we, 701 - raw)
    rows = tuple(p.Row(t, e, edits[i], i < raw, i < exact,
                       "correct" if i < correct else "wrong" if exact <= i < exact + wrong else "none")
                 for i, (t, e) in enumerate(zip(roster, spread(pe, 701))))
    key = token(5000 + centered)
    sheet = dict(config_id=key[:16], input_kind="logits", seed=0, n_items=722, n_fit=180,
                 n_policy=271, n_ltt=271, n_ltt_min=45, feasible=True, alpha=.05, delta=.1,
                 method="Learn then Test, exact binomial p-values, fixed-sequence grid 1.00 -> 0.00 step 0.01, "
                        "combined with the policy-grid threshold by max",
                 commit_gate=dict(min_chars=1, min_words=0, max_guard_risk=1.0),
                 lambda_hat=.73, commit_threshold=.73, ltt_wrong_commits=4, ltt_commits=42,
                 ltt_gate_blocked=11, null_max_commit_rate=.05,
                 controls=[dict(name=name, n=300, n_commit=15 if centered else 0, allowed=15, passed=True)
                           for name in ("uniform", "shuffled")])
    return scored(p.Arm("centered" if centered else "causal", 0, (1., 1., 12, 3),
                        key, key, split, sheet, {}, rows))


def compare(b, a=None):
    return p.compare(a or arm(), b, roster=roster)


def test_original_and_offline_paired():
    b = arm(True)
    report = compare(b)
    a, c = report["causal"], report["centered_offline"]
    assert (a["future_ms"], c["future_ms"]) == (0, 80)
    assert a["safe_wpm"] == pytest.approx(2.2253170716630644, abs=1e-14)
    assert a["target_4_02"]["exact_fraction"] == pytest.approx(.662291618)
    assert (a["raw_exact"], a["sorted_exact"]) == (256, 257)
    assert c["guard"]["status"] == "certified"
    assert c["guard"]["controls"]["commit_rate_zeros"] == .05
    speed = sum(words[:100]) * 60 / (654859 / 50 + 16 + 120 / 152 * sum(chars[310:318]))
    assert c["target_4_02"]["exact_fraction"] == pytest.approx(310 / 701 * 4.02 / speed)
    assert report["centered_minus_causal"] == pytest.approx(dict(
        per=-192 / 19765, wer=-79 / 4675, exact_fraction=53 / 701, raw_fraction=44 / 701,
        safe_wpm=speed - 2.2253170716630644), abs=1e-14)
    public = json.dumps(report, allow_nan=False)
    assert all(k not in public for k in (roster[0].unit, roster[-1].reference, units[0],
                                         b.checkpoint_sha256, b.sheet["config_id"]))


def test_projection_limits():
    assert compare(arm(True, correct=0))["centered_offline"]["target_4_02"] == dict(
        status="undefined", exact_fraction=None)
    assert compare(arm(True, correct=1))["centered_offline"]["target_4_02"]["status"] == "out_of_range"


@pytest.mark.parametrize("change", [
    dict(lookahead_bins=False), dict(lookahead_bins=4), dict(smoothing="causal"),
    dict(word_recipe=(1, 1, 8, 3)), dict(word_recipe=(1.2, 1, 12, 3)),
    dict(calibrated_checkpoint_sha256=token(5000)),
    dict(checkpoint_sha256=token(5000), calibrated_checkpoint_sha256=token(5000)),
    dict(split=split[::-1]), dict(rows=()),
])
def test_incompatible_arm(change):
    with pytest.raises(ValueError):
        compare(replace(arm(True), **change))


@pytest.mark.parametrize("change", [
    dict(seed=1), dict(n_fit=181), dict(n_policy=270), dict(n_ltt=271.0),
    dict(feasible=False), dict(method="other"), dict(commit_gate={}), dict(input_kind="nbest"),
    dict(confidence={"unit": "prefix"}), dict(alpha=.1), dict(delta=.05),
    dict(ltt_wrong_commits=30), dict(ltt_gate_blocked=230), dict(commit_threshold=float("nan")),
    dict(config_id=token(5000)[:16]), dict(controls=[]),
])
def test_bad_calibration(change):
    b = arm(True)
    b.sheet.update(change)
    with pytest.raises(ValueError):
        compare(b)


@pytest.mark.parametrize("change", [
    dict(n_commit=-1), dict(n_commit=16), dict(n_commit=True), dict(n=299), dict(allowed=16),
    dict(passed=False), dict(name="uniform"), dict(n_offer=286),
])
def test_bad_nulls(change):
    b = arm(True)
    b.sheet["controls"][1].update(change)
    with pytest.raises(ValueError):
        compare(b)


@pytest.mark.parametrize("change", [
    dict(value=float("inf")), dict(status="vacuous"), dict(status="not-certified"),
    dict(alpha=.05 + 1e-14), dict(definition="safe-wpm/0.2"), dict(calibration="other"),
    dict(timing="speech only"),
    dict(correction_rule={}), dict(n_commits=0), dict(controls={}), dict(config_id="stale"),
])
def test_bad_report(change):
    b = arm(True)
    b.result.update(change)
    with pytest.raises(ValueError):
        compare(b)


@pytest.mark.parametrize("key", ["minutes_neural", "minutes_correction", "committed_correct_words"])
def test_recomputed_but_inconsistent_report(key):
    b = arm(True)
    s = b.result
    s[key] += 1
    s["value"] = s["committed_correct_words"] / (s["minutes_neural"] + s["minutes_correction"])
    with pytest.raises(ValueError):
        compare(b)


@pytest.mark.parametrize("correct,wrong", [(0, 0), (100, 36)])
def test_vacuous_or_above_alpha(correct, wrong):
    with pytest.raises(ValueError):
        compare(arm(True, correct=correct, wrong=wrong))


def test_canonical_order_shared_corruption_and_overlap():
    a, b = arm(), arm(True)
    for rows in (b.rows[:-1], b.rows[::-1], b.rows[:-1] + b.rows[:1]):
        with pytest.raises(ValueError):
            compare(replace(b, rows=rows))
    with pytest.raises(ValueError):
        compare(replace(b, rows=b.rows[::-1]), replace(a, rows=a.rows[::-1]))
    for key in (units[0], roster[0].unit):
        parts = split[:2] + (split[2][:-1] + (key,),)
        with pytest.raises(ValueError):
            compare(replace(b, split=parts), replace(a, split=parts))


@pytest.mark.parametrize("change", [
    dict(phone_edits=-1), dict(phone_edits=2000), dict(word_edits=2000), dict(word_edits=False),
    dict(raw_exact=True), dict(sorted_exact=0),
    dict(commit="correct"), dict(trial=replace(roster[-1], bins=500)),
    dict(trial=replace(roster[-1], reference=token(0))),
])
def test_bad_last_trial(change):
    b = arm(True)
    with pytest.raises(ValueError) as error:
        compare(replace(b, rows=b.rows[:-1] + (replace(b.rows[-1], **change),)))
    assert roster[-1].unit not in str(error.value)
    assert error.value.__context__ is None


def test_historical_endpoints_cannot_drift():
    a = arm()
    for change in (dict(phone_edits=0), dict(word_edits=1, raw_exact=False), dict(sorted_exact=False)):
        with pytest.raises(ValueError):
            compare(arm(True), replace(a, rows=a.rows[:200] + (replace(a.rows[200], **change),) + a.rows[201:]))
    with pytest.raises(ValueError):
        compare(arm(True), arm(correct=86))

    b = arm()
    b.sheet["controls"][0]["n_commit"] = 1
    with pytest.raises(ValueError):
        compare(arm(True), scored(b))


def test_inconsistent_raw_vs_sorted_and_counts():
    b = arm(True)
    bad = replace(b.rows[0], sorted_exact=False)
    with pytest.raises(ValueError):
        compare(replace(b, rows=(bad,) + b.rows[1:]))
    b.result["controls"]["passed"] = 1
    with pytest.raises(ValueError):
        compare(b)


def test_unrounded_json_receipt_matches_in_memory_sdk():
    b = arm(True)
    assert compare(replace(b, result=json.loads(json.dumps(b.result)))) == compare(b)


def test_no_wrong_commits_requires_zero_correction():
    b = arm(True, wrong=0)
    assert compare(b)["centered_offline"]["guard"]["minutes_correction"] == 0
    b.result["minutes_correction"] = 1e-14
    with pytest.raises(ValueError):
        compare(b)


@pytest.mark.parametrize("lam,threshold", [
    (.695, .70), (.69, .73), (.73, .731), (.73, .70), (.29, .29),
    (.69, 1.01), (False, .30), (.73, True),
])
def test_impossible_threshold_pair(lam, threshold):
    b = arm(True)
    b.sheet.update(lambda_hat=lam, commit_threshold=threshold)
    with pytest.raises(ValueError):
        compare(b)


@pytest.mark.parametrize("lam,threshold", [(.69, .70), (.73, .73), (.29, .30), (.88, .98)])
def test_original_grid_max(lam, threshold):
    b = arm(True)
    b.sheet.update(lambda_hat=lam, commit_threshold=threshold)
    assert compare(b)["centered_offline"]["guard"]["status"] == "certified"


def test_pinned_aggregate_compatible_with_generated_counts():
    # Same public blob as comparison.baseline(). No historical trial rows.
    path = Path(__file__).resolve().parents[2] / "experiments/2026-11-16-p14-05-safe-wpm/results/safe-wpm.json"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == "a6b93319683d6c68ccdc4750e853f6ad0dfc075a"
    result = json.loads(raw)["stages"]["t15-m4-13"]["result"]
    a = arm()
    a.sheet["config_id"] = result["config_id"]
    actual = compare(arm(True), replace(a, result=result))["causal"]
    assert actual["guard"]["ci"] is result["ci"] is None
    assert actual["guard"]["controls"] == result["controls"]
    assert actual["null_commits"] == {"uniform": 0, "shuffled": 0}
    assert actual["safe_wpm"] == pytest.approx(result["value"], abs=1e-12)


@pytest.mark.parametrize("missing", [False, True])
def test_null_interval_is_required(missing):
    a = arm()
    if missing:
        del a.result["ci"]
    else:
        a.result["ci"] = [0., 1.]
    with pytest.raises(ValueError):
        compare(arm(True), a)
