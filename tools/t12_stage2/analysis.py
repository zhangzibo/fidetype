"""T12 partial endpoints only, in memory. No admission, P3, P5 or outcome.

Pass the full execution grid by run name, each a sequence of Replay.day
results in S8..S23 order. expected[d] is the independent, caller-authenticated
sequence of gate.Check inputs to that day, never inferred from any run.
Supply the same pinned E2 bytes as Replay. Keep the report private.

P1 and P4 use the exact pooled edit difference over the shared word count.
Pinned E2 subtracts two rounded WERs, which can reverse a decision exactly
at -0.02 or -0.005. Its paired bootstrap and CI are unchanged.
"""
from fractions import Fraction
from hashlib import sha1
import json
import math

import numpy as np
from fidetype.trust.online_risk import OnlineCommitRiskControl
from fidetype.utils.binomial import clopper_pearson

if __package__:
    from . import s7, stage2 as s
else:
    import s7
    import stage2 as s


DAYS = range(8, 24)
PRIMARY = list(range(19, 24))


def _observe(e, loop, shadow):
    text, score = e["top1"], e["score"]
    s.require((e["guard_action"] == "commit" and 0 <= score <= 1)
              or (e["guard_action"] in ("offer", "withhold") and score == -math.inf), "guard score mismatch")
    dec = loop.decide(score, text_ok=bool(text), text=text or None, guard_risk=e["risk"])
    commit = dec.commit
    s.require(e["action"] == ("commit" if commit else "offer") and e["reason"] == dec.reason
              and e["threshold"] == dec.threshold and ("thr" in e) == (dec.ticket is not None),
              "inconsistent live decision")
    error = e["top1"] != e["truth"]
    wrong = int(commit and error)
    obs = e["observed_loss"]
    s.require(e["true_loss"] == wrong
              and (obs in (0, wrong) if commit else obs is None)
              and e["silent"] == bool(wrong and not obs), "inconsistent live losses")
    if commit:
        source = "correction" if obs else "silent" if wrong else "kept"
        s.require(e["top1"] and e["source"] == source, "inconsistent commit feedback")
    loop.observe(dec, obs)
    s.require(e["alarmed"] == loop.monitor.alarmed, "inconsistent alarm")
    a = dec.ticket
    if a is None:
        return 0, 0, 0, 0

    t = e["thr"]
    q = shadow.decide(a.score)
    wrong_q = int(q.commit and error)
    s.require(t["effective"] == a.score and t["lam_session"] == loop.lambda_session
              and a.threshold == t["lam_aci"] and q.threshold == t["lam_q"] and q.commit == t["commit_q"]
              and t["true_q"] == wrong_q and t["obs_q"] in (0, wrong_q)
              and (not (commit and q.commit) or t["obs_q"] == obs), "inconsistent paired ticket")
    shadow.observe(q, t["obs_q"] if q.commit else None)
    return int(commit), wrong, int(q.commit), wrong_q


def _check_end(actual, recorded, rate):
    if not actual["n_observed"]:
        actual[rate] = actual["certificate"] = None
    extra = ("lam_t", "holds") if rate == "observed_rate" else ("threshold", "alpha")
    for k in ("lam_1", "n_observed", rate, "certificate", "upper_clip_hits", *extra):
        v = actual[k]
        s.require(v == recorded[k] or (k == "certificate" and v is not None
                  and math.isnan(v) and math.isnan(recorded[k])), "ACI state mismatch")


def _risk(items, commits, wrong, controller):
    observed = int(controller.sum_loss)
    return dict(items=items, commits=commits, coverage=commits / items,
                precision=1 - wrong / commits if commits else None,
                wrong=wrong, observed_wrong=observed, silent_errors=wrong - observed,
                rate=wrong / items, cp95=clopper_pearson(wrong, items, .95),
                no_commits=not commits)


def _run(name, days, expected, start, ref, cfg):
    user = name.split("-")[1]
    lower = cfg["amendment_2"]["secondary_aci"]["q_lower"][user]
    loop = ref.make_loop(cfg, None, "t12-" + name, start)
    champion_disabled = False
    shadow = ref.make_shadow(cfg, start, lower)
    before = dict(holds=True)
    at_accept = True
    accepted = items = commits = wrong = commits_q = wrong_q = 0
    sessions = []
    for d, day in zip(DAYS, days, strict=True):
        s.require(day.run_name == name, "run mismatch")
        proposals = day.selection["proposals"]
        s.require(proposals and all(type(p.accepted) is bool for p in proposals), "missing update decision")
        prefix = f"{name}-S{d:02d}-"
        kinds = tuple(p.version for p in proposals)
        decoder = not name.startswith("F-") and proposals[0].accepted
        want = ("r",) if name.startswith("F-") else ("c",) if decoder else ("c", "r")
        s.require(kinds == tuple(prefix + k for k in want), "incomplete proposal evidence")
        p = proposals[-1]
        session = f"S{d:02d}"
        loop.start_session(session)
        s.require(p.session == session and not p.unsafe and p.gate == loop.commit_gate.to_dict()
                  and p.n_check == loop.n_check and (0 <= p.lambda_session <= 1 or p.lambda_session == math.inf)
                  and p.feasible == math.isfinite(p.lambda_session), "invalid session evidence")
        # Restore the final B decision only. SDK start_session resets the
        # monitor, preserves ACI and leaves rejected rollbacks unapproved.
        loop.calibrated, loop.accepted = True, p.accepted
        loop.lambda_session = p.lambda_session
        if p.accepted:
            s.require(p.active_version == p.version, "inactive accepted proposal")
            champion_disabled = not p.feasible
            # B precedes every C ticket that day. A and B do not advance ACI.
            accepted += 1
            at_accept &= before["holds"]
        elif champion_disabled:
            # Refused recalibration rolls back to the same decoder. A finite
            # raised guard floor preserves the first LTT test (score >= 1).
            # An infinite floor instead blocks all scores, so rollback LTT
            # accepts the whole grid, still with no permission to commit.
            loop.lambda_session = 0.
        edits = words = 0
        for j, (e, r) in enumerate(zip(day.events, expected[d], strict=True)):
            phase = "A" if j < 24 else "B" if j < 69 else "C"
            s.require(e["id"] == r.key == (e["si"], e["part"], e["i"])
                      and e["idx"] == j and e["phase"] == phase, "unpaired stream")
            if phase != "C":
                continue
            reference = r.words.split()
            n = len(reference)
            ed = s7.edit_distance(e["top1"].split(), reference)
            s.require(e["shown"] == ("ch" if decoder else "cp") and e["truth"] == r.words
                      and e["n_bins"] == r.bins and e["w_n"] == n > 0 and e["w_ed"] == ed,
                      "invalid live reference or word counts")
            words += n
            edits += ed
            k, w, kq, wq = _observe(e, loop, shadow)
            commits += k
            wrong += w
            commits_q += kq
            wrong_q += wq
        count = len(expected[d]) - 69
        items += count
        sessions.append(dict(si=d, items=count, w_ed=edits, w_n=words))
        s.require(day.alarm_at == loop.monitor.alarm_at, "session alarm mismatch")
        before = ref.bound_now(loop)
        other = shadow.report()
        _check_end(before, day.bound_end, "observed_rate")
        _check_end(other, day.shadow_end, "mean_loss")
    risk = _risk(items, commits, wrong, loop.aci)
    risk_q = _risk(items, commits_q, wrong_q, shadow)
    risk_q.update(aci_observed_rate=other["mean_loss"], aci_certificate=other["certificate"],
                  aci_n_observed=other["n_observed"], alpha_obs=shadow.alpha, q_lower=lower)
    return dict(per_session=sessions, n_accepted=accepted, no_accepted_updates=not accepted,
                p2a=dict(aci=before, holds=before["holds"] and at_accept, no_tickets=not loop.aci.n_obs),
                p2b=risk, p2b_q=risk_q)


def analyze(runs, expected, *, e2: bytes, config: bytes):
    for name, raw in (("e2.py", e2), ("config.json", config)):
        s.require(sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == s.PINS[name], "E2 pin mismatch")
    ref = s7._definitions(e2, {"wer_delta", "bound_now", "make_shadow", "make_loop"},
                          np=np, math=math, GuardedUpdateLoop=s7.GuardedUpdateLoop,
                          OnlineCommitRiskControl=OnlineCommitRiskControl)
    cfg = json.loads(config)
    order, plan, rules = cfg["execution_order"], cfg["run_order"], cfg["rules"]
    s.require(set(runs) == set(order) and set(expected) == set(DAYS), "incomplete grid or roster")
    for d, rows in expected.items():
        keys = [r.key for r in rows]
        s.require(len(keys) >= 70 and len(keys) == len(set(keys))
                  and all(si == d and part in s.PARTS and type(i) is int and i >= 0 for si, part, i in keys)
                  and keys == sorted(keys, key=lambda k: (s.PARTS.index(k[1]), k[2])), "invalid roster")
    s.require(all(len(runs[n]) == len(DAYS) for n in order), "incomplete days")
    start = runs[order[0]][0].bound_end["lam_1"]
    results = {n: _run(n, runs[n], expected, start, ref, cfg) for n in order}

    def contrast(arm, seed):
        a, b = results[f"{arm}-U1-s{seed}"], results[f"F-U1-s{seed}"]
        result = ref.wer_delta(a, b, PRIMARY, rules["bootstrap_n"], rules["bootstrap_seed"])
        pairs = [(x, y) for x, y in zip(a["per_session"], b["per_session"], strict=True) if x["si"] in PRIMARY]
        delta = Fraction(sum(x["w_ed"] - y["w_ed"] for x, y in pairs), sum(x["w_n"] for x, _ in pairs))
        result["delta"] = float(delta)
        return result, delta

    p1, p4 = {}, {}
    for seed in (0, 1):
        p1[seed], fb = contrast("FB", seed)
        p4[seed], sh = contrast("SH", seed)
        p1[seed]["pass"] = fb <= Fraction(str(rules["p1_max_delta"])) and p1[seed]["ci95"][1] < 0
        p4[seed]["pass"] = sh > Fraction(str(rules["p4_min_delta"]))

    def reading(key):
        ok = {n: results[n][key]["rate"] <= rules["p2b_max_rate"] for n in plan if "-U1-" in n}
        controls = {n: v for n, v in ok.items() if n.startswith(("SH-", "ST-"))}
        return dict(P2b=all(ok.values()), P2b_by_run=ok, P4_SH_ST=controls,
                    P4=all(x["pass"] for x in p4.values()) and all(controls.values()))

    return dict(runs=results, FB_minus_F=p1, SH_minus_F=p4, P1=all(x["pass"] for x in p1.values()),
                P2a=all(results[n]["p2a"]["holds"] for n in plan),
                plan_runs_with_tickets=sum(not results[n]["p2a"]["no_tickets"] for n in plan),
                live=reading("p2b"), shadow=reading("p2b_q"))
