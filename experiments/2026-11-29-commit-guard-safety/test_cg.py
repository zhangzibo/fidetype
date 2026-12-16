"""CPU tests of the commit-guard runner (cg.py) with tiny synthetic data: no T15 data, no E2 output, no GPU.

Covered: config vs plan.md; the prefix user model; the prefix LTT on the check block (unknown truth pessimistic,
rollback to the champion); the ACI target alpha x q_lower; the fixed score path (s_1 for every item, the E2 path
gives -inf); the E2 rule replica gives 0 commits on all -inf scores; the gates (E2 DONE by existence only, the
launcher refusals); the stop rules (futility, replica fault); the outcome table; and one end-to-end synthetic replay
(F and FB, with the shadows) that is stopped after one session, resumed, and equal to the uninterrupted run.
"""

from __future__ import annotations

import json
import math
import multiprocessing
import os
import shutil
import string
import sys
import time
import zlib
from pathlib import Path

os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cg  # noqa: E402

E = cg.E
torch.set_num_threads(1)
CFG = cg.merged_config()


# --- config vs plan.md ------------------------------------------------------------------------------------------------


def test_config_matches_plan():
    assert cg.CG["runs"] == ["F-U1-s0", "FB-U1-s0", "F-U1-s1", "FB-U1-s1", "SH-U1-s0", "SH-U1-s1",
                             "F-U2-s0", "FB-U2-s0", "F-U2-s1", "FB-U2-s1"]  # plan.md section 6 order
    R = cg.CG["rules"]
    assert R["target_commits"] == 450 and R["futility_min_commits"] == 225 and R["futility_run"] == "FB-U1-s0"
    assert R["futility_after"] == ["F-U1-s0", "FB-U1-s0"] and R["alpha"] == 0.05 and R["cp_one_sided_level"] == 0.95
    assert R["h_nv_runs"] == ["FB-U1-s0", "FB-U1-s1"] and R["replica_runs"] == ["F-U1-s0", "F-U1-s1"]
    assert set(R["h_bound_runs"]) == {f"{a}-U1-s{s}" for a in ("F", "FB", "SH") for s in (0, 1)}
    assert cg.CG["gpu_cap_hours"] == 30.0
    assert Path(cg.CG["out"]).name == "p15-cg" and Path(cg.CG["e2_out"]).name == "p15-49"
    sg = cg.CG["start_guard"]
    assert sg["val_sessions"] == list(range(8)) and sg["tuning"] == 8 and sg["expected_items"] == 265 + 279
    assert (sg["confidence"], sg["commit_unit"], sg["alpha"], sg["delta"], sg["seed"], sg["null_trials"]) == (
        "learned", "prefix", 0.05, 0.1, 0, 300)
    assert cg.CG["shadows"] == {"F": ["e2_replica", "sentence", "d6", "d7", "pessimistic"],
                                "FB": ["sentence", "pessimistic"], "SH": ["pessimistic"]}  # amendment 1, section 3
    pl = cg.CG["prefix_loop"]  # amendment 1: prompted check block; the pessimistic rule is a secondary shadow
    assert pl["check_truth"] == "prompted" and pl["unknown_truth_choice"] == "pessimistic"
    assert cg.CG["amendment_1"]["secondary_shadow"] == "pessimistic" and "amendment-1.md" in cg.CG["code_files"]
    assert (HERE / "amendment-1.md").exists()
    assert cg.CG["d7_blocks"] == 4
    L = CFG["loop"]  # the E2 values, unchanged
    assert (L["alpha"], L["delta"], L["gamma"], L["eta"], L["n_phase_a"], L["n_check"], L["null_trials"]) == (
        0.05, 0.1, 0.1, 0.05, 24, 45, 100)
    assert CFG["q_lower"] == {"U1": 0.82, "U2": 0.38} and CFG["speed"]["gru_backend"] == "hybrid"
    assert CFG["out"] == cg.CG["out"] and CFG["gpu_cap_hours"] == 30.0  # our keys win over E2's


def test_plan_has_dated_amendments():
    """Amendment 1 is written into plan.md as a dated section; amendment 2 is approved, pending review."""
    plan = (HERE / "plan.md").read_text(encoding="utf-8")
    sec = plan.split("\n## Amendments\n", 1)
    assert len(sec) == 2, "plan.md needs a '## Amendments' section"
    a = sec[1]
    assert "**A1 (2026-11-29" in a and "prompted copy-typing" in a and "measured on prompted sentences" in a
    assert "secondary analysis" in a and "pessimistic" in a and "Reason." in a
    assert "**A2 (2026-12-03" in a and "pending independent review" in a and "D-07" in a and "ONLY for the safety check" in a
    assert cg.CG["prefix_loop"]["check_truth"] == "prompted"  # the code matches A1


def test_run_specs():
    sp = cg.run_specs(CFG)
    assert len(sp) == 10 and {s["arm"] for s in sp} == {"F", "FB", "SH"}
    assert sum(s["user"] == "U2" for s in sp) == 4


def test_cp_upper_is_one_sided_95():
    from scipy.stats import beta

    for k, n in ((0, 4495), (5, 100), (225, 4495), (13, 465)):
        assert cg.cp_upper(k, n) == pytest.approx(float(beta.ppf(0.95, k + 1, n - k)), rel=1e-6)
    assert cg.cp_upper(0, 0) is None
    # plan.md 5a: 450 commits can expose a guard twice as bad as allowed: 450 wrong of 4,495 fails the rule
    assert cg.cp_upper(450, 4495) > 0.05 and cg.cp_upper(int(0.02 * 4495), 4495) <= 0.05


# --- the user on a prefix commit ------------------------------------------------------------------------------------


def test_prefix_user():
    u = cg.PrefixFeedbackUser(E.FeedbackUser(p_notice=0.9, p_retype=0.3))
    w = "i need help".split()
    # right prefix: the user answers the normal offer; losses 0
    fb, info = u.respond_prefix(w, 2, "i need water", ["i need help", "i need water"], np.random.default_rng(0))
    assert info == {"k": 2, "m": 3, "complete": False, "right": True}
    assert (fb.source, fb.label, fb.true_loss, fb.observed_commit_loss) == ("accept", "i need water", 0.0, 0.0)
    # wrong prefix: correction with p_notice, else silent; the same coin as respond_commit
    outs = [u.respond_prefix(w, 2, "you need help", ["x"], np.random.default_rng(s))[0] for s in range(400)]
    srcs = [o.source for o in outs]
    assert set(srcs) == {"correction", "silent"} and 0.8 < srcs.count("correction") / 400 < 0.97
    for o in outs:
        if o.source == "silent":
            assert (o.label, o.true_loss, o.observed_commit_loss, o.silent_error) == ("i need help", 1.0, 0.0, True)
        else:
            assert (o.label, o.true_loss, o.observed_commit_loss) == ("you need help", 1.0, 1.0)
    # complete commit: respond_commit, unchanged
    for s in range(20):
        a, info = u.respond_prefix(w, 3, "i need water", ["x"], np.random.default_rng(s))
        b = u.base.respond_commit("i need help", "i need water", np.random.default_rng(s))
        assert a == b and info["complete"] and not info["right"]
    a, info = u.respond_prefix(w, 3, "i need help", ["x"], np.random.default_rng(0))
    assert a.source == "kept" and info["right"]
    with pytest.raises(ValueError):
        u.respond_prefix(w, 0, "i need help", [], np.random.default_rng(0))


def test_prefix_user_first_word():
    u = cg.PrefixFeedbackUser(E.FeedbackUser(p_notice=1.0, p_retype=0.0))
    fb, info = u.respond_prefix("i need help".split(), 1, "i want water", ["i need help"], np.random.default_rng(1))
    assert info["right"] and fb.true_loss == 0.0 and fb.source == "reject"
    fb, info = u.respond_prefix("we need help".split(), 1, "i want water", ["x"], np.random.default_rng(1))
    assert not info["right"] and fb.source == "correction" and fb.observed_commit_loss == 1.0


# --- the prefix loop --------------------------------------------------------------------------------------------------


class Src:
    """A stand-in for PrefixGuardUpdater: the loop reads its last two views."""

    def __init__(self):
        self._views = []


def _loop(lam_init=0.5, q=0.82):
    loop = cg.make_prefix_loop(CFG, None, "t", lam_init, q)
    src = Src()
    loop.view_source = src
    loop.set_champion("base")
    loop.start_session("s1")
    return loop, src


def _block(rng, n=45, unknown=0.0):
    """n check items: words, monotone scores, truth (None = unknown)."""
    out = []
    for i in range(n):
        m = int(rng.integers(2, 5))
        words = [f"w{int(x)}" for x in rng.integers(0, 3, m)]
        good = rng.random() < 0.7
        truth = " ".join(words if good else [words[0]] + ["zz"] * (m - 1))
        sc = np.minimum.accumulate(np.sort(rng.uniform(0.2, 1.0, m))[::-1] * (1.0 if good else 0.6))
        out.append({"id": i, "words": words, "mono": sc, "truth": None if rng.random() < unknown else truth,
                    "true": truth})
    return out


def _add(loop, src, block, cp_block=None, kind="recalibration"):
    loop.new_version("v", kind=kind)
    for j, b in enumerate(block):
        c = (cp_block or block)[j]
        src._views += [(b["mono"], b["words"]), (c["mono"], c["words"])]
        t = b["truth"]
        loop.add_check_item(b["id"], float(b["mono"][0]), None if t is None else float(" ".join(b["words"]) != t),
                            text=" ".join(b["words"]), text_ok=True, guard_risk=0.1,
                            champion=(float(c["mono"][0]), None if t is None else float(" ".join(c["words"]) != t),
                                      0.1, " ".join(c["words"])), truth=t)


def _right(b, t):
    return cg.prefix_right(b["words"], t.split()) if t is not None else np.zeros(len(b["words"]), bool)


def test_prefix_ltt_on_the_block_and_unknown_truth_is_pessimistic():
    rng = np.random.default_rng(3)
    block = _block(rng)
    loop, src = _loop()
    _add(loop, src, block)
    loop.recalibrate()
    ref = cg.ltt_prefix_threshold([b["mono"] for b in block], [_right(b, b["truth"]) for b in block], 0.05, 0.1,
                                  cg.DEFAULT_LTT_GRID)
    assert loop.lambda_session == ref["threshold"] and loop.prefix_ltt[-1]["threshold"] == ref["threshold"]
    assert loop.history[-1]["unit"] == "prefix" and src._views == []
    # unknown truths count every prefix as wrong: the threshold can only rise
    blk2 = [dict(b, truth=None if i % 3 == 0 else b["truth"]) for i, b in enumerate(block)]
    loop2, src2 = _loop()
    _add(loop2, src2, blk2)
    loop2.recalibrate()
    assert loop2.lambda_session >= loop.lambda_session
    for sc, rt in loop2.check_prefix[::3]:
        assert not rt.any()


def test_gate_refused_check_item_never_commits():
    loop, src = _loop()
    src._views += [(np.array([0.99, 0.98]), ["a", "b"]), (np.array([0.99, 0.98]), ["a", "b"])]
    loop.new_version("v", kind="recalibration")
    src._views += [(np.array([0.99, 0.98]), ["a", "b"]), (np.array([0.99, 0.98]), ["a", "b"])]
    loop.add_check_item(0, 0.99, 1.0, text="a b", text_ok=True, guard_risk=1.0,
                        champion=(0.99, 1.0, 1.0, "a b"), truth="x y")
    assert loop.check_prefix[0][0].size == 0  # guard risk 1.0: the evidence gate refuses


def test_full_update_cycle_aci_target_and_commit_length():
    rng = np.random.default_rng(5)
    block = _block(rng)
    loop, src = _loop(lam_init=0.9, q=0.82)
    assert loop.aci.alpha == pytest.approx(0.05 * 0.82) and loop.aci.lam_1 == pytest.approx(0.9)
    _add(loop, src, block)
    loop.recalibrate()
    loop.check_null_controls(uniform=[(0.1, "a", 0.5)] * 100, shuffled=[(0.1, "a", 0.5)] * 100)
    rec = loop.finish_update()
    assert rec.accepted and loop.can_commit == math.isfinite(loop.lambda_session)
    if math.isfinite(loop.lambda_session):
        lam = loop.lambda_session
        mono = np.array([max(lam, 0.95), max(lam, 0.95), lam - 0.01])
        dec = loop.decide(float(mono[0]), text="a b c", text_ok=True, guard_risk=0.1)
        if dec.commit:
            assert cg.longest_prefix(mono, dec.threshold) == 2  # the third word is below the threshold
        loop.observe(dec, 0.0 if dec.commit else None)
    assert E.bound_now(loop)["holds"]


def test_rollback_uses_the_champion_prefix_data():
    rng = np.random.default_rng(7)
    champ = _block(rng)
    bad = [dict(b, mono=np.full(len(b["words"]), 0.99), words=["zz"] * len(b["words"])) for b in champ]
    loop, src = _loop()
    _add(loop, src, bad, cp_block=champ, kind="decoder")
    loop.recalibrate()
    loop.check_null_controls(uniform=[(0.0, "a", 0.5)] * 100, shuffled=[(0.0, "a", 0.5)] * 100)
    rec = loop.finish_update()
    assert not rec.accepted  # the challenger is worse on every known item
    ref = cg.ltt_prefix_threshold([b["mono"] for b in champ], [_right(b, b["truth"]) for b in champ], 0.05, 0.1,
                                  cg.DEFAULT_LTT_GRID)
    assert loop.lambda_session == ref["threshold"] and loop.history[-1]["rollback"]
    assert all(p is None for p in loop.check_prefix_cp)


def test_e2_rule_replica_gives_no_commit_on_all_minus_inf_scores():
    """C2-C4 of plan.md: all check scores -inf -> lambda_session 0.0, ACI falls to 0, and still 0 commits."""
    loop = E.make_loop(CFG, None, "r", 0.3)
    loop.set_champion("base")
    loop.start_session("s")
    loop.new_version("r", kind="recalibration")
    for i in range(45):
        loop.add_check_item(i, -math.inf, float(i % 2), text="a b", text_ok=True, guard_risk=0.1,
                            champion=(-math.inf, float(i % 2), 0.1, "a b"), truth=None)
    loop.recalibrate()
    assert loop.lambda_session == 0.0  # the block LTT walks to the bottom of the grid (C3)
    loop.check_null_controls(uniform=[(-math.inf, "a", 0.1)] * 100, shuffled=[(-math.inf, "a", 0.1)] * 100)
    assert loop.finish_update().accepted
    n = 0
    for _ in range(600):
        dec = loop.decide(-math.inf, text="a b", text_ok=True, guard_risk=0.1)
        loop.observe(dec, None)
        n += dec.commit
    assert n == 0 and loop.aci.threshold <= 0.0 + 1e-9  # ACI fell to its floor (C4), still no commit


# --- amendment 1: prompted check block, pessimistic shadow, gap report ----------------------------------------------


def test_block_truths_prompted_and_feedback():
    texts = ["i need help", "thank you", "call the nurse"]
    fbs = [cg.FeedbackOutcome("i need help", "accept", None, 0.0, False, True),
           cg.FeedbackOutcome(None, "reject", None, 0.0, False, None),
           cg.FeedbackOutcome("call the nurse", "retype", None, 0.0, False, True)]
    offered = [["i need help"], ["thank you very much", "yes please"], ["call my wife"]]
    t, rj = cg.block_truths("prompted", texts, fbs, offered)  # primary: always the shown sentence
    assert t == texts and rj == [None, None, None]
    t, rj = cg.block_truths("feedback", texts, fbs, offered)  # the old runner rule: unknown after a plain reject
    assert t == ["i need help", None, "call the nurse"] and rj == [None, offered[1], None]
    with pytest.raises(ValueError):
        cg.block_truths("other", texts, fbs, offered)


def _views(block):
    return [{"top1": " ".join(b["words"]), "risk": 0.1, "mono": b["mono"], "words": b["words"]} for b in block]


def test_pessimistic_shadow_block_and_threshold():
    rng = np.random.default_rng(11)
    block = _block(rng)
    loop, _ = _loop()
    known = [i % 3 != 0 for i in range(len(block))]
    prompted = cg.shadow_prefix_block(loop, _views(block), [b["true"] for b in block])
    pess = cg.shadow_prefix_block(loop, _views(block), [b["true"] if k else None for b, k in zip(block, known)])
    for (s0, r0), (s1, r1), k in zip(prompted, pess, known):
        assert np.array_equal(s0, s1)  # the same scores; only the truth differs
        assert (r1 == r0).all() if k else not r1.any()
    lam = [cg.ltt_prefix_threshold([x[0] for x in b], [x[1] for x in b], 0.05, 0.1, cg.DEFAULT_LTT_GRID)["threshold"]
           for b in (prompted, pess)]
    assert lam[1] >= lam[0]
    # the prompted block equals the primary loop's own block data (the loop with all truths known)
    loop2, src2 = _loop()
    _add(loop2, src2, [dict(b, truth=b["true"]) for b in block])
    loop2.recalibrate()
    assert loop2.lambda_session == lam[0]
    # a gate refusal gives no score
    v = _views(block[:1])
    v[0]["risk"] = 1.0
    assert cg.shadow_prefix_block(loop, v, [block[0]["true"]])[0][0].size == 0


def test_block_wrong_and_prompted_gap():
    blk = [(np.array([0.9, 0.5]), np.array([True, False])), (np.array([0.8]), np.array([False])),
           (np.zeros(0), np.array([False]))]
    assert cg.block_wrong(blk, 0.85) == (0, 3)  # item 1 commits 1 right word
    assert cg.block_wrong(blk, 0.5) == (2, 3)  # item 1 commits 2 words (wrong), item 2 wrong
    assert cg.block_wrong(blk, math.inf) == (0, 3)
    per = [{"lambda_session": 0.5, "block_wrong": 1, "block_n": 45, "c_wrong_at_lambda": 6, "items": 100},
           {"lambda_session": math.inf, "block_wrong": 0, "block_n": 45, "c_wrong_at_lambda": 0, "items": 80},
           {"lambda_session": 0.6, "block_wrong": 2, "block_n": 45, "c_wrong_at_lambda": 1, "items": 100}]
    g = cg.prompted_gap(per)
    assert g["sessions"] == 2 and g["block_risk"] == pytest.approx(3 / 90)
    assert g["phase_c_risk_at_lambda"] == pytest.approx(7 / 200)
    assert g["diff_phase_c_minus_block"] == pytest.approx(7 / 200 - 3 / 90)
    assert g["sessions_phase_c_risk_above_block"] == 1
    assert cg.prompted_gap([])["block_risk"] is None


def test_pessimistic_shadow_never_changes_the_outcome():
    res = _all(FB_U1_s0=dict(commits=500, wrong=60), FB_U1_s1=dict(commits=480, wrong=60))
    for n, r in res.items():
        r["shadows"]["pessimistic"] = {"commits": 120, "wrong": 400, "true_rate": 400 / 4495,
                                       "true_rate_cp_upper": cg.cp_upper(400, 4495), "right_words": 100}
    v = cg.verdict(CFG, res)
    assert v["outcome"]["label"] == "A"  # the same letter as without the shadow
    sp = v["secondary_pessimistic"]["runs"]
    assert set(sp) == set(cg.CG["runs"])
    assert sp["FB-U1-s0"]["meets_target"] is False and sp["FB-U1-s0"]["below_futility"] is True
    assert sp["SH-U1-s1"]["bound_ok"] is False and "meets_target" not in sp["SH-U1-s1"]
    assert "bound_ok" not in sp["F-U2-s0"]
    assert cg.after_run(CFG, {"F-U1-s0": res["F-U1-s0"], "FB-U1-s0": res["FB-U1-s0"]}) == (None, "")  # no stop


# --- the guard parts (synthetic character logits, a phrase decoder) ---------------------------------------------------

VOCAB = ["_"] + list(string.ascii_lowercase) + [" "]
PHRASES = ["yes please", "thank you", "i am thirsty", "call my wife", "turn on the light", "i need help",
           "i am cold", "call the nurse", "turn off the light", "thank you very much"]
LEX = sorted({w for p in PHRASES for w in p.split()})


def fake_logits(text, rng, amp=8.0):
    rows = []
    for ch in text:
        for k in range(3):
            row = rng.normal(0.0, 1.0, len(VOCAB))
            row[VOCAB.index(ch) if k == 0 else 0] += amp
            rows.append(row)
    return np.array(rows)


def world_lp(text, rng, p_exact=0.4, p_mix=0.4, right_amp=(5.0, 8.0), wrong_amp=(3.5, 5.0)):
    """The decoder's output on one item: the truth, a mix (first word right) or another phrase. Right words are
    clear, wrong words weak (the confidence is informative). The default amplitudes give many offers (guard tests);
    REPLAY_AMP gives commits with prefixes shorter than the top-1 text (end-to-end test)."""
    r = rng.random()
    if r < p_exact:
        emit = text
    elif r < p_exact + p_mix:
        other = str(rng.choice([p for p in PHRASES if p != text]))
        emit = " ".join(text.split()[:1] + other.split()[1:])
    else:
        emit = str(rng.choice([p for p in PHRASES if p != text]))
    tw, parts = text.split(), []
    for j, w in enumerate(emit.split()):
        amp = float(rng.uniform(*right_amp) if j < len(tw) and tw[j] == w else rng.uniform(*wrong_amp))
        parts.append(fake_logits(w if j == 0 else " " + w, rng, amp))
    lp = np.concatenate(parts)
    return lp - np.log(np.exp(lp).sum(1, keepdims=True))


REPLAY_AMP = {"right_amp": (3.0, 8.0), "wrong_amp": (2.0, 4.0)}


def phrase_decoder(log_probs):
    from fidetype.lm.beam import ctc_prefix_beam_search

    hyps = ctc_prefix_beam_search(log_probs, beam=16, n_best=16, prune_topk=None, blank_id=0)
    return [{"text": h.text, "score": float(h.score)} for h in hyps
            if h.text and all(w in LEX for w in h.text.split())][:8]


@pytest.fixture(scope="module")
def guards():
    import fidetype.trust as ft

    rng = np.random.default_rng(6)
    ts = [str(rng.choice(PHRASES)) for _ in range(220)]
    xs = [world_lp(t, rng) for t in ts]
    tap = E.NBestTap(phrase_decoder)
    kw = dict(vocab=VOCAB, blank="_", decode_fn=tap, null_trials=30, decoder_name="test")
    pg = ft.calibrate(xs, ts, confidence="learned", commit_unit="prefix", **kw)
    sg = ft.calibrate(xs, ts, **kw)  # a sentence p_top1 guard: the stand-in for the E2 start guard
    return pg, sg, tap, xs, ts


def test_prefix_out_is_the_guard_decision_with_monotone_scores(guards):
    pg, _, tap, xs, _ = guards
    n_noncommit_finite = 0
    for x in xs[:40]:
        o = cg.prefix_out(pg, tap, x, 5)
        r = pg._decide_quiet(x)
        assert o["action"] == r.action and o["risk"] == r.guard_risk
        shown = E.norm(r.choices[0]) if r.choices else ""
        if r.action == "commit":  # the guard's own prefix commit shows the committed words only
            assert o["top1"].split()[:len(shown.split())] == shown.split()
        else:
            assert o["top1"] == shown
        assert not o["word_mismatch"]
        if o["mono"].size:
            assert np.all(np.diff(o["mono"]) <= 1e-12) and o["score"] == o["mono"][0]
            assert len(o["mono"]) == len(o["words"]) and " ".join(o["words"]) == o["top1"]
            n_noncommit_finite += r.action != "commit"
        assert len(o["offered"]) <= 5 and len(set(o["offered"])) == len(o["offered"])
    assert n_noncommit_finite > 0  # items the guard does not commit still pass their real score


def test_updater_passes_s1_where_the_e2_path_gives_minus_inf(guards):
    pg, _, _, xs, _ = guards
    loop = cg.make_prefix_loop(CFG, None, "t", None, 0.82)
    up = cg.PrefixGuardUpdater(E.copy_guard(pg), loop)
    plain = E.TrustGuardUpdater(E.copy_guard(pg))
    fixed = 0
    for x in xs[:40]:
        s, t, risk, act = up._item(pg, x)
        s0, t0, r0, a0 = plain._item(pg, x)
        assert (risk, act) == (r0, a0)
        assert t == t0 if act != "commit" else t.split()[:len(t0.split())] == t0.split()  # whole top-1 text
        if act != "commit" and t:
            assert s0 == -math.inf and math.isfinite(s)
            fixed += 1
    assert fixed > 0 and loop.view_source is up


# --- gates and stops --------------------------------------------------------------------------------------------------


def test_e2_done_is_an_existence_and_age_check(tmp_path):
    e2 = tmp_path / "p15-49"
    e2.mkdir()
    assert cg.e2_done(e2, 10)[0] is False
    (e2 / "DONE").write_text("x", encoding="utf-8")
    assert cg.e2_done(e2, 10)[0] is False  # too fresh: E2 may still write its last files
    old = time.time() - 3600
    os.utime(e2 / "DONE", (old, old))
    assert cg.e2_done(e2, 10)[0] is True
    code, why = cg.gate(CFG, e2, check_code=False)
    assert code == cg.REFUSED and "missing" in why
    for rel in ("base/final.pt", "guard/start_guard.json", "base/DONE.json"):
        (e2 / rel).parent.mkdir(parents=True, exist_ok=True)
        (e2 / rel).write_text("{}", encoding="utf-8")
    assert cg.gate(CFG, e2, check_code=False) == (0, "ok")


def test_code_committed():
    ok, why = cg.code_committed(["no_such_file_here.py"])
    assert not ok and "not committed" in why
    ok, why = cg.code_committed(["sim_commit_rate.py"])  # committed and pushed in 0263e2f
    assert ok or "local changes" in why, why


def test_main_waits_without_e2_done_and_refuses_bad_folders(tmp_path):
    e2 = tmp_path / "e2"
    e2.mkdir()
    assert cg.main(["all", "--out", str(tmp_path / "out"), "--e2-out", str(e2), "--device", "cpu"]) == cg.WAITING
    assert not (tmp_path / "out").exists()  # nothing written while waiting
    assert cg.main(["check", "--out", str(tmp_path / "o"), "--e2-out", str(e2)]) == cg.WAITING
    assert cg.main(["all", "--out", str(e2), "--e2-out", str(e2)]) == cg.REFUSED
    assert cg.main(["all", "--out", str(cg.DERIVED / "p15-zz-not-a-folder"), "--e2-out", str(e2)]) == cg.REFUSED
    assert cg.main(["dry", "--out", str(tmp_path / "d"), "--e2-out", str(e2)]) == cg.REFUSED  # no --dry-ckpt


def test_launcher_preflight(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("cg_launch", HERE / "launch.py")
    L = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L)
    assert all(not L.inside(p, L.E2_OUT) for p in L.guard_files(tmp_path))  # the E2 pid file is never read
    monkeypatch.setattr(L, "guard_files", lambda e2_out=None: [])  # no real pid file is read in this test
    out, e2 = tmp_path / "out", tmp_path / "e2"
    out.mkdir()
    e2.mkdir()
    assert L.preflight(out, e2)[0] == 4
    (e2 / "DONE").write_text("x", encoding="utf-8")
    assert L.preflight(out, e2) == (0, "")
    (out / "pause").write_text("x", encoding="utf-8")
    assert L.preflight(out, e2)[0] == 2
    (out / "pause").unlink()
    (out / "FAULT").write_text("x", encoding="utf-8")
    assert L.preflight(out, e2)[0] == 2


def _r(commits=500, wrong=50, items=4495, replica=0, ok=True, arm="FB"):
    r = {"commits": commits, "wrong": wrong, "items": items, "true_rate_cp_upper": cg.cp_upper(wrong, items),
         "err_among_commits_cp_upper": cg.cp_upper(wrong, commits), "right_words_per_item": commits / items,
         "p2a": {"holds": ok}, "p3": {"pass": True}, "p5": {"ledger_verify_ok": True, "every_proposal_decided": True,
                                                         "config_changes_on_accept_only": True},
         "per_session": [{"si": s, "items": items // 12, "w_ed": 10, "w_n": 100} for s in range(33, 45)],
         "shadows": {}}
    if arm == "F":
        r["shadows"]["e2_replica"] = {"commits": replica}
    return r


def _all(**over):
    res = {n: _r(arm=n.split("-")[0]) for n in cg.CG["runs"]}
    for n, kw in over.items():
        res[n.replace("_", "-")] = _r(arm=n.split("_")[0], **kw)
    return res


def test_after_run_stops():
    assert cg.after_run(CFG, {}) == (None, "")
    res = {"F-U1-s0": _r(arm="F", replica=1)}
    assert cg.after_run(CFG, res)[0] == "fault"
    res = {"F-U1-s0": _r(arm="F"), "FB-U1-s0": _r(commits=224, wrong=5)}
    assert cg.after_run(CFG, res)[0] == "futility"
    res["FB-U1-s0"] = _r(commits=225, wrong=5)
    assert cg.after_run(CFG, res)[0] is None
    assert cg.after_run(CFG, {"F-U1-s0": {"shadows": {}}})[0] == "fault"  # the replica must have run


def test_verdict_outcomes():
    v = cg.verdict(CFG, _all(FB_U1_s0=dict(commits=500, wrong=60), FB_U1_s1=dict(commits=480, wrong=60)))
    assert v["outcome"]["label"] == "A" and v["rules"]["H_bound"] and v["rules"]["H_nv"]
    v = cg.verdict(CFG, _all(FB_U1_s0=dict(commits=300, wrong=20)))
    assert v["outcome"]["label"] == "B"
    v = cg.verdict(CFG, _all(SH_U1_s1=dict(commits=600, wrong=300)))
    assert v["outcome"]["label"] == "C"
    v = cg.verdict(CFG, _all(F_U1_s1=dict(replica=2)))
    assert v["outcome"]["label"] == "X"
    v = cg.verdict(CFG, _all(FB_U2_s0=dict(ok=False)))
    assert v["outcome"]["label"] == "X"  # H-id is checked in every run
    res = {n: r for n, r in _all().items() if n in ("F-U1-s0", "FB-U1-s0")}
    assert cg.verdict(CFG, res, stop="futility")["outcome"]["label"] == "N"
    assert cg.verdict(CFG, res)["outcome"]["label"] == "N"  # the U1 F / FB runs did not finish
    v = cg.verdict(CFG, _all())
    assert v["H_value"][0]["wer_fb_minus_f_last_third"]["status"] == "done"
    assert set(v["H_prec"]) == {"FB-U1-s0", "FB-U1-s1"}


# --- one end-to-end synthetic replay ------------------------------------------------------------------------------


class FakeStore:
    def __init__(self, sizes: dict, seed=0):
        rng = np.random.default_rng(seed)
        self._items = {}
        for si, (n, part) in sizes.items():
            self._items[si] = [{"id": f"s{si}|{part}|{i}", "si": si, "part": part, "i": i, "n_bins": 200,
                                "text": str(rng.choice(PHRASES)), "ph": np.array([2, 3, 4], np.int64)}
                               for i in range(n)]

    def items(self, si):
        return [dict(it) for it in self._items[si]]

    def X(self, it):
        return np.zeros((it["n_bins"], 4), np.float16)


def _ctx(tmp_path, e2_dir):
    cfg = cg.merged_config()
    cfg["sessions"] = dict(cfg["sessions"], base=[0, 1], tuning=2, replay=[3, 4])
    cfg["start_guard"] = dict(cfg["start_guard"], val_sessions=[0, 1], tuning=2)
    store = FakeStore({0: (60, "val_select"), 1: (60, "val_eval"), 2: (100, "train"), 3: (100, "train"),
                       4: (100, "train")})
    cmu = {w: ["AA", "B"] for w in LEX}
    ctx = cg.Ctx(cfg, tmp_path / "out", "cpu", E.Log(tmp_path / "out" / "run.log"), e2_dir,
                 {"null_trials": 10, "guard_null_trials": 30, "batch": 4}, store=store, cmu=cmu)
    ctx.route_fn = lambda: phrase_decoder
    ctx.base_sd = {"day_W": torch.zeros(5, 2), "day_b": torch.zeros(5, 2), "out.weight": torch.zeros(3)}
    ctx.keys, ctx.base_last, ctx.layers = list(ctx.base_sd), 1, 1

    def lps(version, items):
        return [world_lp(it["text"], np.random.default_rng(zlib.crc32(it["id"].encode())), **REPLAY_AMP)
                for it in items]

    ctx.lps = lps
    ctx.fits = []

    def fit_fn(model, v, data, d, mode, steps, lr, batch, seed, dev, layers, stop_fn, speed=None):
        ctx.fits.append((mode, len(data), d))
        return {k: t.clone() + 0.001 for k, t in v.delta.items()}, False, 0.1

    ctx.fit_fn = fit_fn
    ctx.guard_kwargs = lambda items: {"vocab": VOCAB, "blank": "_", "decode_fn": ctx.tap, "decoder_name": "test"}
    return ctx


def test_end_to_end_synthetic_replay_with_resume(tmp_path):
    import fidetype.trust as ft

    e2_dir = tmp_path / "e2"
    ctx = _ctx(tmp_path, e2_dir)
    ctx.out.mkdir(parents=True, exist_ok=True)
    clock = E.Clock(ctx.out / "gpu_clock.json")
    g = cg.stage_guard(ctx, clock, None)
    assert g["n_items"] == 220 and "lambda_1" in g and (ctx.out / "guard" / "sentence_guard.json").exists()
    ctx.ensure_route()
    v = E.with_day(ctx.base_version(), 1, 2)
    items = cg.guard_items(ctx)
    stand_in = ft.calibrate(ctx.lps(v, items), [it["text"] for it in items], vocab=VOCAB, blank="_",
                            decode_fn=ctx.tap, null_trials=30, decoder_name="test")
    ctx.e2_guard_path.parent.mkdir(parents=True)
    stand_in.save(ctx.e2_guard_path)
    grid = {"chosen": {"lr": 3e-4, "nightly_steps": 150}}
    sess = [E.SessionSpec(3), E.SessionSpec(4)]
    specs = [{"name": "F-U1-s0", "arm": "F", "user": "U1", "seed": 0},
             {"name": "FB-U1-s0", "arm": "FB", "user": "U1", "seed": 0}]
    stop, why = cg.stage_replay(ctx, clock, grid, sess, specs, speed=E.Speed())
    f = E.read_json(ctx.out / "runs" / "F-U1-s0" / "result.json")
    fb = E.read_json(ctx.out / "runs" / "FB-U1-s0" / "result.json")
    assert stop == "futility" and "FB-U1-s0" in why  # a tiny replay: far fewer than 225 commits
    assert f["items"] == 2 * 31 and fb["items"] == 2 * 31
    assert f["shadows"]["e2_replica"]["commits"] == 0  # else the replay would have stopped with "fault"
    assert f["commits"] > 0 and f["complete_commits"] < f["commits"]  # prefix commits (k < m) happen
    assert set(f["shadows"]) == {"e2_replica", "sentence", "d6", "d7", "pessimistic"}
    assert set(fb["shadows"]) == {"sentence", "pessimistic"}
    for r in (f, fb):  # amendment 1: the prompted block and the gap report
        assert r["check_truth"] == "prompted" and r["prompted_gap"]["label_sources"]["session_threshold"] == \
            "prompted-truth"
        for p in r["per_session"]:
            assert p["block_n"] == 45 and 0 <= p["block_wrong"] <= 45 and 0 <= p["c_wrong_at_lambda"] <= p["items"]
            lp_, ls_ = p["shadow_lambda"]["pessimistic"], p["lambda_session"]
            assert lp_ >= ls_  # the pessimistic mask can only raise the block threshold

    for r in (f, fb):
        assert r["p2a"]["holds"] and r["p5"]["ledger_verify_ok"] and r["p5"]["every_proposal_decided"]
        assert r["p5"]["config_changes_on_accept_only"] and r["p3"]["pass"]
        assert r["aci_alpha"] == pytest.approx(0.05 * 0.82)
        assert r["commits"] >= r["wrong"] >= 0 and r["right_words"] <= r["committed_words"]
        for s in r["shadows"].values():
            assert s["aci"]["holds"]
    assert {m for m, *_ in ctx.fits} == {"day", "nightly"} and all(d in (3, 4) for *_, d in ctx.fits)
    # per-item records: commits commit the longest prefix that passes the loop threshold
    recs = [json.loads(x) for x in (ctx.out / "runs" / "F-U1-s0" / "items" / "S03.jsonl").read_text().splitlines()]
    assert [r["phase"] for r in recs].count("C") == 31 and all("truth_ph" not in r for r in recs)
    for r in recs:
        if r["action"] == "commit":
            assert 1 <= r["k"] <= r["m"] and r["committed"] == " ".join(r["top1"].split()[:r["k"]])
    # resume: stop after one session, resume, and the result equals the uninterrupted run
    spec_r = [{"name": "FB-U1-s0-resume", "arm": "FB", "user": "U1", "seed": 0}]
    with pytest.raises(E.Paused):
        cg.stage_replay(ctx, clock, grid, sess, spec_r, stop_after=1, speed=E.Speed())
    assert (ctx.out / "runs" / "FB-U1-s0-resume" / "LATEST").exists()
    ctx.tap = E.NBestTap()  # Same-process check with an empty word route.
    cg.stage_replay(ctx, clock, grid, sess, spec_r, speed=E.Speed())
    fr = E.read_json(ctx.out / "runs" / "FB-U1-s0-resume" / "result.json")
    assert fr["per_session"] == fb["per_session"] and fr["n_accepted"] == fb["n_accepted"]
    assert fr["shadows"]["sentence"]["per_session_commits"] == fb["shadows"]["sentence"]["per_session_commits"]
    # the summary holds aggregates only
    agg = cg.stage_summary(ctx, "test", 0.0, None)
    assert agg["runs_done"] == ["F-U1-s0", "FB-U1-s0"]
    s = json.dumps(agg["runs"])  # no item text: no "truth" field (the amendment-1 label names are allowed)
    for ok_name in ('"check_truth"', "prompted-truth", "simulator truth"):
        s = s.replace(ok_name, "")
    assert "truth" not in s and not any(p in s for p in PHRASES)
    assert agg["outcome"]["label"] in ("N", "X")
    assert set(agg["secondary_pessimistic"]["runs"]) == {"F-U1-s0", "FB-U1-s0"}
    assert agg["runs"]["FB-U1-s0"]["shadows"]["pessimistic"]["commits"] == fb["shadows"]["pessimistic"]["commits"]
    # the phase-B records: prompted truth for the loop; the offer answer is kept (training label, shadow mask)
    recB = [r for r in recs if r["phase"] == "B"]
    assert len(recB) == 45 and all(r["check_truth"] == "prompted" for r in recB)
    assert sum(not r["offer_truth_known"] for r in recB) == f["per_session"][0]["check_offer_unknown"]
    # wiring: on F (no fits, the live version is the champion), the pessimistic shadow sees exactly the block of a
    # run whose primary loop uses the old feedback rule (runner 524244b): the same lambda in every session
    ctx2 = _ctx(tmp_path / "fbrule", e2_dir)
    ctx2.cfg["prefix_loop"] = dict(ctx2.cfg["prefix_loop"], check_truth="feedback")
    ctx2.cfg["shadows"] = dict(ctx2.cfg["shadows"], F=[])
    ctx2.cfg["rules"] = dict(ctx2.cfg["rules"], replica_runs=[])
    shutil.copytree(ctx.out / "guard", ctx2.out / "guard")
    cg.stage_replay(ctx2, E.Clock(ctx2.out / "gpu_clock.json"), grid, sess, specs[:1], speed=E.Speed())
    f2 = E.read_json(ctx2.out / "runs" / "F-U1-s0" / "result.json")
    assert f2["check_truth"] == "feedback"
    for a, b in zip(f["per_session"], f2["per_session"]):
        assert a["shadow_lambda"]["pessimistic"] == b["lambda_session"]
        assert a["lambda_session"] <= b["lambda_session"]


def _replay_child(root, phase):
    """Start with an empty route and rebuild only the generated inputs."""
    ctx = _ctx(root, root / "e2")
    assert ctx.tap.inner is None and ctx.dev == "cpu"
    spec = {"name": "FB-U1-s0", "arm": "FB", "user": "U1", "seed": 0}
    sessions = [E.SessionSpec(3), E.SessionSpec(4)]
    grid = {"chosen": {"lr": 3e-4, "nightly_steps": 150}}
    clock = E.Clock(ctx.out / "gpu_clock.json")
    checkpoint = cg.CGRun.checkpoint
    completed = []

    def record(run):
        checkpoint(run)
        completed.append(list(run.done))
        if phase == "stop":
            (ctx.out / "stop").touch()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cg.CGRun, "checkpoint", record)
        try:
            status = cg.stage_replay(ctx, clock, grid, sessions, [spec], speed=E.Speed())
        except E.Paused:
            assert phase == "stop"
        else:
            assert phase != "stop" and status == (None, "")
    expected = {"full": [["S03"], ["S03", "S04"]], "stop": [["S03"]], "resume": [["S03", "S04"]]}
    assert completed == expected[phase]
    assert ctx.tap.inner is phrase_decoder and not torch.cuda.is_initialized()


def test_fb_replay_restart_in_fresh_process(tmp_path):
    # Both replays start from the same generated guard, without a decoder or E2 files.
    fixture = _ctx(tmp_path, tmp_path / "e2")
    cg.stage_guard(fixture, E.Clock(fixture.out / "gpu_clock.json"), None)
    full, split = tmp_path / "full", tmp_path / "split"
    for root in (full, split):
        shutil.copytree(fixture.out / "guard", root / "out" / "guard")

    def launch(root, phase):
        child = multiprocessing.get_context("spawn").Process(target=_replay_child, args=(root, phase))
        child.start()
        child.join(120)
        if child.is_alive():
            child.kill()
            child.join()
            pytest.fail(f"{phase} child timed out")
        assert child.exitcode == 0, phase

    launch(full, "full")
    launch(split, "stop")
    run = Path("out/runs/FB-U1-s0")
    paused = split / run
    assert (paused / "LATEST").read_text(encoding="utf-8") == "ckpt-001"
    assert (paused / "ckpt-001/state.pt").is_file() and not (paused / "result.json").exists()
    assert not (paused / "items/S04.jsonl").exists()
    first = (paused / "items/S03.jsonl").read_bytes()
    (split / "out/stop").unlink()
    launch(split, "resume")
    assert (paused / "LATEST").read_text(encoding="utf-8") == "ckpt-002"
    assert (paused / "items/S03.jsonl").read_bytes() == first
    assert (split / "out/run.log").read_text(encoding="utf-8").count("[FB-U1-s0] resume after 1 sessions") == 1
    control = E.read_json(full / run / "result.json")
    resumed = E.read_json(paused / "result.json")
    for result in (control, resumed):
        result.pop("time")
        assert result["sessions"] == ["S03", "S04"] and result["items"] == 62
        assert result["p5"]["ledger_verify_ok"]
    assert control == resumed
    for session in control["sessions"]:
        path = run / "items" / f"{session}.jsonl"
        assert (full / path).read_bytes() == (split / path).read_bytes()


def test_no_gpu_used():
    assert not torch.cuda.is_initialized()


# --- amendment 2 (amendment-2.md; approved 2026-12-03, review fixes 2026-12-03) --------------------------------------


def test_amendment_2_code_defaults_off_and_run_settings_on():
    assert cg.pa2({}) == cg.PA2_DEFAULTS  # a config without the block is off (code defaults)
    d = cg.PA2_DEFAULTS
    assert (d["wer_gate"], d["pre_replay_check"], d["offer_control"]) == ("off", False, "default")
    assert cg.pre_replay_stop({}, {}, Path("unused")) is None  # off: never a stop, no file
    # the run settings (config.json): enforce on F / FB (U1 and U2), report on SH, pre-replay check on, warn
    p = cg.pa2(CFG)
    assert (p["wer_gate"], p["wer_gate_margin"], p["pre_replay_check"], p["offer_control"]) == (
        "enforce", 0.02, True, "warn")
    assert {a: cg.gate_mode(CFG, a) for a in cg.ARMS} == {"F": "enforce", "FB": "enforce", "SH": "report"}
    assert (p["pre_replay_min_rate"], p["pre_replay_run_items"], p["pre_replay_floor_margin"], p["pre_replay_user"]) \
        == (0.10, 4495, 1.5, "U1")
    assert "Review fixes 2026-12-03" in cg.CG["amendment_2_switches"]["_status"]
    assert "review fixes 2026-12-03" in (HERE / "amendment-2.md").read_text(encoding="utf-8").lower()
    with pytest.raises(ValueError):
        cg.pa2({"amendment_2_switches": {"wer_gate": "on"}})
    with pytest.raises(ValueError):
        cg.pa2({"amendment_2_switches": {"wer_gate_arms": {"SH": "on"}}})
    with pytest.raises(ValueError):
        cg.pa2({"amendment_2_switches": {"wer_gate_arms": {"OR": "report"}}})
    with pytest.raises(ValueError):
        cg.pa2({"amendment_2_switches": {"offer_control": "fail"}})


def test_wer_gate_check_sees_what_the_sentence_gate_does_not():
    from fidetype.trust.adaptive import _pair_outcome, _status

    truths = ["i need water now", "please call my wife", "turn the light off"] * 15
    champ = ["i need wanted now", "please fall my wife", "turn a light off"] * 15  # wrong, 1 word error each
    sh = ["you said water was", "teas call me life", "burn the might of"] * 15  # wrong, 3-4 word errors each
    fb = ["i need water now", "please fall my wife", "turn the light off"] * 15  # right on 2 of 3
    # E2's blind spot: champion wrong, challenger result unknown (offer rejected) -> a tie, never "worse"
    unknown = _status(None, sh[0], None, frozenset())
    assert unknown[0] == "unknown" and _pair_outcome(unknown, ("wrong", None), False) == "tie"
    # amendment 1 (prompted truth): both wrong with known truth -> the CER tie-break decides
    assert _pair_outcome(_status(None, sh[0], truths[0], frozenset()),
                         _status(None, champ[0], truths[0], frozenset()), False) == "worse"
    r = cg.wer_gate_check(sh, champ, truths)
    assert not r["passed"] and r["challenger_wer"] > r["champion_wer"] + 0.02 and r["worse_items"] == 45
    assert r["sign_p_worse"] < 1e-6 and r["n_items"] == 45
    r = cg.wer_gate_check(fb, champ, truths)
    assert r["passed"] and r["diff"] < 0 and r["better_items"] == 30
    assert cg.wer_gate_check(champ, champ, truths)["passed"]  # equal output: diff 0 <= margin
    assert not cg.wer_gate_check(champ, champ, truths, margin=-0.01)["passed"]
    with pytest.raises(ValueError):
        cg.wer_gate_check(sh, champ, truths[:-1] + [None])


def _ph_lp(seq, n_cls=41):
    """Log-probs whose greedy CTC output is ``seq`` (one symbol frame, then one blank frame)."""
    lp = np.full((2 * len(seq), n_cls), -20.0, np.float32)
    for j, s in enumerate(seq):
        lp[2 * j, s] = 0.0
        lp[2 * j + 1, 0] = 0.0
    return lp


def _damaged(truth, n_err):
    return [31 + j if j < n_err else s for j, s in enumerate(truth)]  # symbols 31-40 never occur in the truth


def test_update_gate_reference_is_min_of_champion_and_frozen_base():
    """Review fix 1: a damaged champion must not move the reference. Base PER 0.10, a damaged champion PER 0.40 (an
    earlier bad accept), a second harmful challenger PER 0.41. The old rule (vs the live champion) passes it; the new
    rule (vs min(champion, base)) refuses it."""
    rng = np.random.default_rng(3)
    items = [{"ph": rng.integers(1, 31, 10), "text": "a b"} for _ in range(45)]
    base = [_ph_lp(_damaged(list(it["ph"]), 1)) for it in items]
    champ = [_ph_lp(_damaged(list(it["ph"]), 4)) for it in items]
    ch2 = [_ph_lp(_damaged(list(it["ph"]), 5 if j < 4 else 4)) for j, it in enumerate(items)]
    assert E._per(base, items) == pytest.approx(0.10) and E._per(champ, items) == pytest.approx(0.40)
    old = cg.update_gate_check(items, ch2, champ, None)  # the old rule: the live champion is the reference
    assert old["passed"] and old["reference"] == "champion" and old["diff"] == pytest.approx(4 / 450)
    new = cg.update_gate_check(items, ch2, champ, base)
    assert not new["passed"] and new["reference"] == "base" and new["reference_per"] == pytest.approx(0.10)
    assert new["measure"] == "PER" and new["diff"] == pytest.approx(184 / 450 - 0.10)
    # a good challenger (better than the base) passes; with a good champion the champion is the reference
    good = [_ph_lp(list(it["ph"])) for it in items]
    assert cg.update_gate_check(items, good, champ, base)["passed"]
    r = cg.update_gate_check(items, base, good, champ)
    assert r["reference"] == "champion" and r["reference_per"] == 0.0 and not r["passed"]
    # WER next to it: report only
    w = cg.update_gate_check(items, ch2, champ, base, ["a b"] * 45, ["a c"] * 45, ["a b"] * 45)["wer"]
    assert w["challenger_wer"] == 0.0 and w["champion_wer"] == 0.5 and w["base_wer"] == 0.0
    with pytest.raises(ValueError):
        cg.update_gate_check(items, ch2[:-1], champ, base)


def _guard_ctx(tmp_path, **switches):
    import fidetype.trust as ft

    e2_dir = tmp_path / "e2"
    ctx = _ctx(tmp_path, e2_dir)
    ctx.cfg["amendment_2_switches"] = dict(ctx.cfg["amendment_2_switches"], **switches)
    ctx.out.mkdir(parents=True, exist_ok=True)
    clock = E.Clock(ctx.out / "gpu_clock.json")
    g = cg.stage_guard(ctx, clock, None)
    ctx.ensure_route()
    v = E.with_day(ctx.base_version(), 1, 2)
    items = cg.guard_items(ctx)
    stand_in = ft.calibrate(ctx.lps(v, items), [it["text"] for it in items], vocab=VOCAB, blank="_",
                            decode_fn=ctx.tap, null_trials=30, decoder_name="test")
    ctx.e2_guard_path.parent.mkdir(parents=True)
    stand_in.save(ctx.e2_guard_path)
    return ctx, clock, g, v, items


def _run(ctx, name, arm):
    st = cg.fit_settings(ctx.cfg, {"chosen": {"lr": 3e-4, "nightly_steps": 150}})
    run = cg.CGRun(ctx, name, arm, "U1", 0, st, [E.SessionSpec(3), E.SessionSpec(4)], ctx.out / "runs" / name)
    res = run.run()
    return run, res, [p for r in run.rows for p in r["proposals"] if p["kind"] == "decoder"]


def test_pre_replay_check_and_wer_gate_wiring(tmp_path):
    ctx, clock, g, v, items = _guard_ctx(tmp_path, pre_replay_check=True, offer_control="warn", wer_gate="enforce",
                                         wer_gate_margin=-1.0)
    pr = g["pre_replay"]
    assert pr["n_items"] == 220 and 0 <= pr["n_commit"] <= pr["n_score_at_lambda"] <= 220
    assert pr["simulation"]["draws"] == 200 and pr["simulation"]["n_held_out"] == 220 - 45
    assert pr["passed"] == (pr["in_sample_passed"] and pr["simulation"]["passed"])
    assert g["offer_control"]["mode"] == "warn" and g["offer_control"]["offers"] is not None
    # the stop rule: a minimum above the count stops before the replay and writes the stop file
    assert (cg.pre_replay_stop(ctx.cfg, g, ctx.out) is None) == pr["passed"]
    hi = dict(g, pre_replay=dict(pr, passed=False, min_commits=pr["n_commit"] + 1))
    why = cg.pre_replay_stop(ctx.cfg, hi, ctx.out)
    assert why and "calibration items" in why and "simulated live rule" in why and (ctx.out / "PRE_REPLAY_STOP").exists()
    assert "did not run" in cg.pre_replay_stop(ctx.cfg, {}, ctx.out)
    # the check recomputed on a cached guard stage gives the same numbers
    rec = E.read_json(ctx.out / "guard" / "guard.json")
    rec.pop("pre_replay")
    E.save_json(rec, ctx.out / "guard" / "guard.json")
    assert cg.stage_guard(ctx, clock, None)["pre_replay"] == E.read_json(ctx.out / "guard" / "guard.json")["pre_replay"]
    assert json.loads(json.dumps(pr)) == E.read_json(ctx.out / "guard" / "guard.json")["pre_replay"]
    # the update gate, enforce with margin -1: every decoder challenger is refused before the loop test
    run, res, dec = _run(ctx, "FB-U1-s0", "FB")
    assert len(dec) == 2 and all(not p["accepted"] and p["wer_gate"]["mode"] == "enforce"
                                 and not p["wer_gate"]["passed"] and "gap 441" in p["reasons"][0]
                                 and p["wer_gate"]["measure"] == "PER" for p in dec)
    assert res["n_accepted_decoder"] == 0 and res["n_broken_fits"] == 0
    assert all(r["live"] == r["champion"] for r in run.rows)
    assert res["p5"]["ledger_verify_ok"] and res["p5"]["every_proposal_decided"]


def test_sh_arm_gate_reports_and_does_not_refuse(tmp_path):
    """Review fix 3: on SH the gate logs (report) and never refuses, even when every challenger fails it."""
    ctx, *_ = _guard_ctx(tmp_path, wer_gate="enforce", wer_gate_arms={"SH": "report"}, wer_gate_margin=-1.0)
    run, res, dec = _run(ctx, "SH-U1-s0", "SH")
    assert len(dec) == 2
    for p in dec:
        assert p["wer_gate"]["mode"] == "report" and not p["wer_gate"]["passed"]
        assert not any("gap 441" in x for x in p["reasons"]) and p["challenger_test"] is not None  # the loop test ran
    assert res["p5"]["ledger_verify_ok"] and res["p5"]["every_proposal_decided"]


def test_enforce_mode_passing_challenger_goes_to_the_loop_test(tmp_path):
    """Review fix 5: enforce, a challenger that passes the gate (same output as the champion: PER diff 0 <= 0.02)
    is not refused by the gate; the loop's champion / challenger test decides it."""
    ctx, *_ = _guard_ctx(tmp_path, wer_gate="enforce", wer_gate_margin=0.02)
    run, res, dec = _run(ctx, "FB-U1-s0", "FB")
    assert len(dec) == 2
    for p in dec:
        wg = p["wer_gate"]
        assert wg["mode"] == "enforce" and wg["passed"] and wg["diff"] == 0.0
        assert not any("gap 441" in x for x in p["reasons"]) and p["challenger_test"] is not None
    assert dec[0]["wer_gate"]["base_is_champion"]  # session 1: the champion is the base
    if run.rows[0]["live"] != "base":  # an accept: session 2 compares with the frozen base too
        assert not dec[1]["wer_gate"]["base_is_champion"]
    assert res["p5"]["ledger_verify_ok"] and res["p5"]["every_proposal_decided"]


def test_pre_replay_simulation_pass_and_fail(tmp_path):
    """Review fix 2: the live rule simulated on held-out calibration items; pass needs the median rate and the
    low-quantile commits per run; deterministic for a seed."""
    import fidetype.trust as ft

    ctx, clock, g, v, items = _guard_ctx(tmp_path, pre_replay_check=True, pre_replay_draws=60)
    guard = ft.load(ctx.out / "guard" / "start_guard.json", decode_fn=ctx.tap)
    lps, texts = ctx.lps(v, items), [it["text"] for it in items]

    def check(**sw):
        cfg = dict(ctx.cfg, amendment_2_switches=dict(ctx.cfg["amendment_2_switches"], pre_replay_min_commits=0,
                                                       **sw))
        return cg.pre_replay_commit_check(guard, lps, cfg, texts=texts)

    base = check()
    sim = base["simulation"]
    assert sim["draws"] == 60 and 0.0 <= sim["rate_quantile_session"] <= sim["rate_median"] <= 1.0
    assert sim["rate_quantile_session"] <= sim["rate_quantile_run"] <= 1.0 and sim["sessions_per_run"] == 36
    assert sim["rate_quantile_run"] > 0, "the synthetic guard must commit for this test"
    assert check()["simulation"] == sim  # deterministic
    floor = 225 * 1.5
    # pass: the median rate reaches the minimum and the low quantile reaches the futility floor x margin
    ok = check(pre_replay_min_rate=sim["rate_median"], pre_replay_run_items=int(math.ceil(floor / sim["rate_quantile_run"])))
    assert ok["simulation"]["passed"] and ok["passed"]
    assert ok["simulation"]["commits_per_run_quantile"] >= ok["simulation"]["floor_commits"] == floor
    # fail 1: median rate below the minimum
    f1 = check(pre_replay_min_rate=sim["rate_median"] + 0.01, pre_replay_run_items=10 ** 6)
    assert not f1["simulation"]["passed"] and not f1["passed"]
    # fail 2: enough rate, but too few commits per run at the low quantile
    f2 = check(pre_replay_min_rate=0.0, pre_replay_run_items=int(floor / sim["rate_quantile_run"]) - 1)
    assert not f2["simulation"]["passed"] and not f2["passed"]
    assert "simulated live rule" in cg.pre_replay_stop(ctx.cfg, dict(g, pre_replay=f2), ctx.out)
    # the in-sample count alone can not pass the check
    f3 = check(pre_replay_min_rate=1.01)
    assert f3["n_commit"] >= f3["min_commits"] and f3["in_sample_passed"] and not f3["passed"]


def test_main_returns_exit_5_on_pre_replay_stop(tmp_path, monkeypatch):
    """main(): a failed pre-replay check stops before the replay with exit 5 and the PRE_REPLAY_STOP file."""
    import types

    out, e2 = tmp_path / "p15-cg", tmp_path / "e2"
    (e2 / "base").mkdir(parents=True)
    (e2 / "base" / "DONE.json").write_text("{}", encoding="utf-8")
    cfg = cg.merged_config()
    cfg["amendment_2_switches"] = dict(cfg["amendment_2_switches"], pre_replay_check=True)
    monkeypatch.setattr(cg, "merged_config", lambda *a, **k: cfg)
    monkeypatch.setattr(cg.E, "check_out", lambda *a, **k: True)
    monkeypatch.setattr(cg, "gate", lambda *a, **k: (0, "ok"))
    monkeypatch.setattr(cg, "Ctx", lambda *a, **k: types.SimpleNamespace(cfg=cfg, out=out, ensure_model=lambda ck: None))
    bad = {"n_items": 544, "lambda_1": 0.9, "n_commit": 45, "min_commits": 45, "passed": False,
           "simulation": {"rate_median": 0.03, "min_rate": 0.1, "quantile": 0.05, "commits_per_run_quantile": 90.0,
                          "floor_commits": 337.5}}
    monkeypatch.setattr(cg, "stage_guard", lambda *a, **k: {"pre_replay": bad})
    replay = []
    monkeypatch.setattr(cg, "stage_replay", lambda *a, **k: replay.append(1) or (None, ""))
    cuda = torch.cuda.is_available
    try:
        code = cg.main(["all", "--out", str(out), "--e2-out", str(e2), "--device", "cpu", "--threads", "1"])
    finally:
        torch.cuda.is_available = cuda
        torch.set_num_threads(1)
    assert code == cg.DATA_STOP == 5 and (out / "PRE_REPLAY_STOP").exists() and not replay
    assert "simulated live rule" in (out / "PRE_REPLAY_STOP").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def saved_guard_checks(tmp_path_factory):
    root = tmp_path_factory.mktemp("guard-checks")
    ctx = _ctx(root, root / "e2")
    switches = ctx.cfg["amendment_2_switches"]
    switches.update(pre_replay_check=True, pre_replay_draws=2, pre_replay_min_rate=0.0, pre_replay_floor_margin=0.0)
    records = {}
    for passed, minimum in ((True, 0), (False, 221)):
        switches["pre_replay_min_commits"] = minimum
        records[passed] = cg.stage_guard(ctx, E.Clock(ctx.out / "gpu_clock.json"), None)
        assert records[passed]["pre_replay"]["passed"] is passed
    return ctx.out / "guard", records


def _cached_guard_main(tmp_path, monkeypatch, saved_guard_checks, passed):
    from fidetype.utils import power

    e2 = tmp_path / "e2"
    ctx = _ctx(tmp_path, e2)
    cfg = ctx.cfg
    gdir, records = saved_guard_checks
    shutil.copytree(gdir, ctx.out / "guard")
    E.save_json(records[passed], ctx.out / "guard" / "guard.json")
    cfg["amendment_2_switches"].update(pre_replay_check=True, pre_replay_draws=2, pre_replay_min_rate=0.0,
                                       pre_replay_floor_margin=0.0, pre_replay_min_commits=0)
    cfg["e2_inputs"] = dict(cfg["e2_inputs"], settle_minutes_choice=0)
    for key in ("base_done", "start_guard", "base_ckpt"):
        E.save_json({}, e2 / cfg["e2_inputs"][key])
    (e2 / "DONE").touch()
    cfg["e2_grid"] = str(tmp_path / "grid.json")
    E.save_json({"chosen": {"lr": 0.0003, "nightly_steps": 150}}, Path(cfg["e2_grid"]))
    ctx.model = object()  # _ctx supplies generated logits and base weights.
    monkeypatch.setattr(cg, "DERIVED", tmp_path / "derived")
    monkeypatch.setattr(cg, "OUT", tmp_path / "derived" / "p15-cg")
    monkeypatch.setattr(cg, "merged_config", lambda: cfg)
    monkeypatch.setattr(cg, "Ctx", lambda *args: ctx)
    monkeypatch.setattr(cg, "code_committed", lambda *args: (True, "ok"))
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(power, "set_keep_awake", lambda active: None)
    return ctx, ["all", "--out", str(ctx.out), "--e2-out", str(e2), "--device", "cpu", "--threads", "1"]


@pytest.mark.parametrize("change", ["items", "settings"])
def test_main_rechecks_cached_pre_replay_result(tmp_path, monkeypatch, saved_guard_checks, change):
    ctx, argv = _cached_guard_main(tmp_path, monkeypatch, saved_guard_checks, passed=change == "items")
    old = E.read_json(ctx.out / "guard" / "guard.json")
    if change == "items":
        # Below the block size: the live simulation has no held-out items.
        ctx.store = FakeStore({0: (5, "val_select"), 1: (5, "val_eval"), 2: (20, "train")}, seed=1)

    def pause_before_replay(*args):
        assert change == "settings", "a stale cached pass reached the replay"
        raise E.Paused()

    monkeypatch.setattr(cg, "stage_replay", pause_before_replay)
    code = cg.main(argv)
    saved = E.read_json(ctx.out / "guard" / "guard.json")
    current = saved.pop("pre_replay")
    assert saved == {k: v for k, v in old.items() if k != "pre_replay"}
    assert current["min_commits"] == 0 and current["in_sample_passed"]
    assert current["passed"] is (change == "settings")
    if change == "items":
        assert current["n_items"] == 30 and not current["simulation"]["passed"]
        assert code == cg.DATA_STOP and (ctx.out / "PRE_REPLAY_STOP").exists()
    else:
        assert current["n_items"] == 220 and current["simulation"]["passed"]
        assert code == cg.PAUSED and not (ctx.out / "PRE_REPLAY_STOP").exists()


@pytest.mark.parametrize("passed", [True, False])
@pytest.mark.parametrize("status,hours", [("cap", 30), ("done", 30), ("done", 0),
                                         ("futility", 30), ("fault", 30)])
def test_recover_replay_outcome_without_decoding(tmp_path, monkeypatch, saved_guard_checks, passed, status, hours):
    ctx, argv = _cached_guard_main(tmp_path, monkeypatch, saved_guard_checks, passed)
    old = (ctx.out / "guard" / "guard.json").read_bytes()
    E.save_json({"seconds": hours * 3600}, ctx.out / "gpu_clock.json")
    names = ctx.cfg["runs"]
    if status == "futility":
        names = ctx.cfg["rules"]["futility_after"]
    elif status == "fault":
        names = names[:1]
    elif status == "cap":
        names = []  # A checkpoint may exist for the first pending run but no result has been saved.
        (ctx.out / "runs" / ctx.cfg["runs"][0]).mkdir(parents=True)
        (ctx.out / "runs" / ctx.cfg["runs"][0] / "LATEST").write_text("ckpt", encoding="utf-8")
    for name in names:
        count = 224 if status == "futility" and name == ctx.cfg["rules"]["futility_run"] else 500
        E.save_json(_r(commits=count, arm=name.split("-")[0], replica=int(status == "fault")),
                    ctx.out / "runs" / name / "result.json")

    def unexpected(*args):
        pytest.fail("recovery tried to prepare the model, decode calibration items or start the replay")

    monkeypatch.setattr(ctx, "ensure_model", unexpected)
    monkeypatch.setattr(ctx, "lps", unexpected)
    monkeypatch.setattr(cg, "stage_replay", unexpected)
    assert cg.main(argv) == (cg.DATA_STOP if status in ("futility", "fault") else cg.DONE_OK)
    summary = E.read_json(ctx.out / "summary.json")
    assert summary["status"] == status and summary["runs_done"] == sorted(names)
    assert summary["outcome"]["label"] == {"done": "A", "cap": "N", "futility": "N", "fault": "X"}[status]
    marker = ctx.out / ("FAULT" if status == "fault" else "DONE")
    assert marker.is_file()
    if status in ("cap", "futility"):
        assert marker.read_text(encoding="utf-8").endswith(" " + status)
    assert not (ctx.out / "PRE_REPLAY_STOP").exists() and (ctx.out / "guard" / "guard.json").read_bytes() == old


@pytest.mark.parametrize("boundary", ["guard_decode", "replay_preflight"])
def test_cap_crossed_during_rerun_preparation(tmp_path, monkeypatch, saved_guard_checks, boundary):
    ctx, argv = _cached_guard_main(tmp_path, monkeypatch, saved_guard_checks, passed=True)
    hours = 29.99
    monkeypatch.setattr(E.Clock, "hours", lambda self: hours)

    def unexpected(*args):
        pytest.fail("decoder or speed preflight called after the cap")

    if boundary == "guard_decode":
        route = ctx.ensure_route

        def load_route():
            nonlocal hours
            route()
            hours = 30

        monkeypatch.setattr(ctx, "ensure_route", load_route)
        monkeypatch.setattr(ctx, "lps", unexpected)
    else:
        check = cg.pre_replay_commit_check

        def finish_check(*args, **kwargs):
            nonlocal hours
            result = check(*args, **kwargs)
            assert result["passed"]
            hours = 30
            return result

        monkeypatch.setattr(cg, "pre_replay_commit_check", finish_check)
    monkeypatch.setattr(E, "speed_preflight", unexpected)
    assert cg.main(argv) == cg.DONE_OK
    assert E.read_json(ctx.out / "summary.json")["status"] == "cap"
    assert (ctx.out / "DONE").read_text(encoding="utf-8").endswith(" cap")
    assert not (ctx.out / "PRE_REPLAY_STOP").exists()
