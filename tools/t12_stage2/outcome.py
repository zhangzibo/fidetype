"""Private in-memory T12 outcome table, with no admission or execution path.

evaluate takes complete Replay.day sequences keyed by run name, matching
ledgers and separately retained anchor dicts keyed by the same names.
roster is the authenticated sequence of (Session, ordered checks) used in
Replay.day. Supply the same CMU, pinned source bytes, terminal base status
and metrics, and independently retained S7 screen flags and eligible count.
Use evaluate_with_screen for a completed screen with a private receipt.
Only a cap may omit a suffix of execution_order. A cap before the base
has status=metrics=None. A refused calibration has no screen flags.

The caller authenticates inputs, stop reasons, grid and anchors. This does
not verify the fit or decode, grant admission or provide a safety claim.
Contradictions raise rather than being treated as unfinished runs.
"""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha1
import json
import math

import numpy as np
from fidetype.trust.online_risk import OnlineCommitRiskControl

if __package__:
    from . import analysis, audit, replay, s7, stage2 as s
else:
    import analysis
    import audit
    import replay
    import s7
    import stage2 as s


class _Frozen(dict):
    # The SDK's canonical_json requires a dict for the external rule.
    def _deny(self, *args, **kwargs):
        raise TypeError("immutable replay evidence")

    __setitem__ = __delitem__ = __ior__ = clear = pop = popitem = setdefault = update = _deny


def _freeze(x):
    if isinstance(x, dict):
        return _Frozen((k, _freeze(v)) for k, v in x.items())
    if isinstance(x, (list, tuple)):
        return tuple(map(_freeze, x))
    if isinstance(x, audit.UpdateRecord):
        return replace(x, gate=_freeze(x.gate))
    return x


def _snapshot(day):
    s.require(type(day) is replay.Day and type(day.events) is tuple and all(type(e) is dict for e in day.events)
              and type(day.selection) is type(day.bound_end) is type(day.shadow_end) is dict,
              "expected Replay.day evidence")
    return replace(day, events=_freeze(day.events), selection=_freeze(day.selection),
                   bound_end=_freeze(day.bound_end), shadow_end=_freeze(day.shadow_end))


def _stop(status, metrics, refused, flags, n_s7, capped):
    if capped and status is metrics is None:
        s.require(not refused and flags is n_s7 is None, "S7 before base")
        return "cap before base"
    s.require(status is not None and metrics is not None, "missing terminal base evidence")
    try:
        s.check_terminal(status, metrics)
    except ValueError as exc:
        if exc.args != ("base stop",):
            raise
        s.require(not refused and flags is n_s7 is None, "S7 after base stop")
        return "base stop"
    if refused or (capped and flags is None):
        s.require(flags is n_s7 is None, "unexpected screen evidence")
        return "calibration refusal" if refused else "cap before screen"
    s.require(flags is not None, "missing S7 screen")
    try:
        s.pre_replay(tuple(flags), n_s7)
    except ValueError as exc:
        if exc.args != ("insufficient calibration commits",):
            raise
        return "S7 commit floor"
    return None


def _unknown(day, ref):
    # Only the shown output survives per item. An unknown truth implies
    # that output was wrong. Cross-check the retained simulator split
    # against exposure and the paired test, without guessing unshown text.
    sel = day.selection
    counts = sel["unknown"]
    block = day.events[24:69]
    shown = ref.unknown_split([dict(known=e["truth_known"], shown=e["shown"],
                                    cp_right=False, ch_right=None) for e in block])
    s.require(type(counts) is _Frozen and counts.keys() == shown.keys()
              and all(type(v) is int and v >= 0 for v in counts.values()), "invalid unknown split")
    lost, hidden = counts["lost_better"], counts["hidden_worse"]
    exposed = shown["unknown_challenger_shown"]
    shadow = sel["plan_test_shadow"]
    # The paired test includes unresolved pairs in worse. Subtract only
    # known wins and losses from the number of differing top-1 pairs.
    if sel["per_check"] is None:
        possible = unresolved = 0
    elif shadow is None:
        test = sel["proposals"][0].challenger_test
        unresolved = test.n_unknown
        known = test.better_only + test.worse_only - unresolved
        possible = shown["n_items"] - test.n_identical - known
    else:
        rule = sel["external_rule"]
        unresolved = shadow["n_unknown"]
        known = shadow["better"] + shadow["worse"] - unresolved
        # FBX records the exact count. CR only reports whether all agree.
        diff = rule["n_diff"] if rule["test"] == "ipw" else shown["n_items"]
        possible = 0 if shadow["passed_by"] == "identical top-1" else diff - known
    # A hidden regression needs an unresolved champion. A shown, rejected
    # champion is known wrong, so a lost improvement there uses a differing
    # tie. An empty champion top-1 was never offered and can be unresolved.
    blank = sum(not e["truth_known"] and e["shown"] == "cp" and not e["top1"] for e in block)
    rejected = shown["n_unknown"] - exposed - blank
    ties = possible - unresolved
    shown.update(lost_better=lost, hidden_worse=hidden, champion_right=hidden,
                 champion_wrong=shown["n_unknown"] - hidden)
    s.require(counts == shown and hidden <= exposed and lost <= shown["n_unknown"] - exposed
              and hidden <= unresolved <= exposed + blank
              and lost <= min(rejected, ties) + min(blank, unresolved - hidden)
              and lost + hidden <= possible, "inconsistent unknown split")
    return shown


def _descriptive(days, run, ref, cfg):
    arm, user, _ = days[0].run_name.split("-")
    unknown, external = {}, []
    mode = binds = bound_commits = 0
    for day, session in zip(days, run["per_session"], strict=True):
        split = _unknown(day, ref)
        unknown = ref.add_counts(unknown, split)
        tickets = [e for e in day.events[69:] if "thr" in e]
        binding = [e for e in tickets if e["thr"]["lam_aci"] > e["thr"]["lam_session"]]
        session.update(commit_mode=len(tickets), aci_binds=len(binding), check_unknown=split)
        mode += len(tickets)
        binds += len(binding)
        bound_commits += sum(e["action"] == "commit" for e in binding)
        sel = day.selection
        if sel["external_rule"] is not None:
            external.append((sel["external_rule"]["passed"], not sel["plan_test_shadow"]["refused"]))

    rule = dict(rule=cfg["arms"][arm].get("gate", "plan"))
    if external:
        rule.update(n_tested=len(external), n_passed=sum(p for p, _ in external),
                    n_plan_test_would_pass=sum(q for _, q in external),
                    n_both_pass=sum(p and q for p, q in external))
    notice = cfg["users"][user]["p_notice"]
    cert = run["p2a"]["aci"]["certificate"]
    adjusted = cert / notice if notice > 0 and cert is not None and math.isfinite(cert) else None
    run.update(check_unknown=unknown, external_rule=rule,
               noticing_adjusted_bound=dict(p_notice=notice, g1_over_p_notice=adjusted),
               binding=dict(commit_mode_items=mode, aci_binds_items=binds,
                            share_aci_binds=binds / mode if mode else None,
                            commits=run["p2b"]["commits"], aci_binds_commits=bound_commits,
                            note="aci binds = lambda_aci > lambda_session on a commit-mode phase-C item"))


def _table(e2, cfg, results, stop):
    # Use the pinned tri-state rules and precedence even on capped prefixes.
    # Match analysis.analyze's exact pooled comparison in place of subtracting
    # rounded WERs. Keep E2's paired resampling and percentile endpoints.
    original = s7._definitions(e2, {"wer_delta"}, np=np).wer_delta
    contrasts = []

    def delta(a, b, window, n_boot, seed):
        out = original(a, b, window, n_boot, seed)
        s.require(out["status"] == "done", "incomplete paired window")
        pairs = [(x, y) for x, y in zip(a["per_session"], b["per_session"], strict=True) if x["si"] in window]
        out["delta"] = Fraction(sum(x["w_ed"] - y["w_ed"] for x, y in pairs), sum(x["w_n"] for x, _ in pairs))
        contrasts.append(out)
        return out

    ref = s7._definitions(e2, {"verdict", "outcome", "all_or_none"}, wer_delta=delta)
    cfg["sessions"]["last_third"] = analysis.PRIMARY
    for key in ("p1_max_delta", "p4_min_delta"):
        cfg["rules"][key] = Fraction(str(cfg["rules"][key]))
    report = ref.verdict(cfg, results, {"base_stop": stop == "base stop"})
    for out in contrasts:
        out["delta"] = float(out["delta"])
    if stop in ("calibration refusal", "S7 commit floor"):
        for result in (report["outcome"], report["amendment_2"]["outcome_amendment_2"]):
            result["why"] = stop
    return report


def evaluate_with_screen(runs, *, s7_session: s.Session, receipt: s7.ScreenReceipt, **kwargs):
    """Bind the private receipt to the independently verified S7 session in stream order."""
    s.require(type(s7_session) is s.Session and type(receipt) is s7.ScreenReceipt,
              "expected S7 session and S7 receipt")
    keys = s.items(7, s7_session)
    s.require(len(set(keys)) == len(keys) and type(receipt.keys) is tuple and receipt.keys == keys
              and all(type(k) is tuple and type(k[0]) is type(k[2]) is int and type(k[1]) is str
                      for k in receipt.keys)
              and type(receipt.flags) is tuple and len(receipt.flags) == len(keys),
              "incomplete or mismatched S7 receipt")
    return evaluate(runs, flags=receipt.flags, n_s7=len(keys), **kwargs)


def evaluate(runs, *, ledgers, anchors, roster, cmu, e2, config, status, metrics,
             flags=None, n_s7=None, calibration_refused=False, capped=False):
    for filename, raw in (("e2.py", e2), ("config.json", config)):
        s.require(type(raw) is bytes and sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == s.PINS[filename],
                  "E2 pin mismatch")
    cfg = json.loads(config)
    order = cfg["execution_order"]
    s.require(type(capped) is type(calibration_refused) is bool, "invalid stop evidence")
    stop = _stop(status, metrics, calibration_refused, flags, n_s7, capped)
    names = order[:len(runs)]
    s.require(set(names) == set(runs) == set(ledgers) == set(anchors), "incomplete or mismatched evidence")
    s.require(not names if stop else capped or names == order, "inconsistent stop or incomplete execution")
    results = {}
    if names:
        roster = tuple((row, tuple(checks)) for row, checks in roster)
        expected = {d: checks for d, (_, checks) in zip(analysis.DAYS, roster, strict=True)}
        cmu = _freeze(cmu)
        for d, (row, checks) in enumerate(roster, 8):
            s.require(s.items(d, row) == tuple(r.key for r in checks)
                      and all(r.phones and s7._phones(r.words, cmu) == r.phones for r in checks),
                      "roster or CMU mismatch")
        ref = s7._definitions(e2, {"bound_now", "make_shadow", "make_loop", "unknown_split", "add_counts"}, math=math,
                              GuardedUpdateLoop=s7.GuardedUpdateLoop, OnlineCommitRiskControl=OnlineCommitRiskControl)
        start = None
        for name in names:
            days = tuple(map(_snapshot, runs[name]))
            checked = audit.audit_run(days, ledgers[name], expected_anchor=anchors[name], cmu=cmu,
                                      roster=roster, e2=e2, config=config)
            if name == names[0]:
                start = days[0].bound_end["lam_1"]
            # analyze() requires all 24 runs. Use its same per-run calculation
            # here so every complete run also counts in a capped prefix.
            run = analysis._run(name, days, expected, start, ref, cfg)
            s.require(run["n_accepted"] == checked["p3"]["accepted"] == checked["p5"]["accepted"],
                      "inconsistent accepted counts")
            run["n_accepted_decoder"] = sum(p.accepted and p.version.endswith("-c")
                                            for day in days for p in day.selection["proposals"])
            _descriptive(days, run, ref, cfg)
            results[name] = {**run, **checked}

    report = _table(e2, cfg, results, stop)
    report["stop"] = stop or ("cap" if capped else None)
    report["unrun"] = order[len(names):]
    report["runs"] = results
    return report
