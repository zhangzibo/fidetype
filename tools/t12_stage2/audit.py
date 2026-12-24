"""P3/P5 for one complete Replay run. No signals, decoding, persistence or outcome rule.

Supply the same pinned E2 sources as Replay and a separately retained SDK anchor.
The ledger binds the decisions and thresholds, not the underlying decoder outputs.
Contradictory or incomplete evidence raises ValueError before returning any report.
"""
from hashlib import sha1, sha256
import json
import math

import numpy as np
from fidetype.trust.adaptive import GuardedUpdateLoop, UpdateRecord
from fidetype.trust.bandit_risk import ipw_slack
from fidetype.trust.provenance import ProvenanceLedger, canonical_json, verify
from fidetype.trust.risk_control import DEFAULT_LTT_GRID
from fidetype.utils.binomial import binom_cdf

if __package__:
    from . import labels, s7, stage2 as s
else:
    import labels
    import s7
    import stage2 as s


def _check(ok):
    if not ok:
        raise ValueError("incomplete or inconsistent T12 update evidence")


def _entries(ledger, anchor):
    entries = ledger.entries if isinstance(ledger, ProvenanceLedger) else ledger
    _check(type(entries) in (list, tuple) and entries and type(anchor) is dict)
    genesis = entries[0]["body"]
    _check(type(anchor.get("seq")) is int and anchor == dict(ledger_id=genesis["ledger_id"], seq=entries[-1]["seq"], hash=entries[-1]["hash"]))
    _check(verify(entries, expected_head=anchor).ok and genesis["id_mode"] == "hash"
           and genesis["text_hash_alg"] == "sha256" and all(e["kind"] == "update" for e in entries[1:]))
    return entries[1:]


def _day(day, name, d, arm, checks, simulator, seed, uid):
    events = day.events
    _check(day.run_name == name and len(events) >= 70)
    observations = []
    previous = (-1, -1)
    for j, (event, row) in enumerate(zip(events, checks, strict=True)):
        part, i = event["part"], event["i"]
        key = (s.PARTS.index(part), i)
        _check(type(i) is int and i >= 0 and key > previous and event["id"] == (d, part, i) == row.key
               and event["si"] == d and event["idx"] == j and type(event["n_bins"]) is int
               and event["n_bins"] == row.bins and event["truth"] == row.words
               and type(event["ph_n"]) is int and event["ph_n"] == len(row.phones) > 0
               and event["phase"] == ("A" if j < 24 else "B" if j < 69 else "C"))
        previous = key
        if arm == "CR":
            _check(event["holdout"] is bool(np.random.default_rng([seed, d, j, 33]).random() < .33))
        top, offered = event["top1"], event["offered"]
        _check((not top or offered[0] == top) and (j >= 24 or event["shown"] == "cp"))
        rng = np.random.default_rng([seed, uid, d, j])
        if event["action"] == "commit":
            _check(j >= 69)
            fb = simulator.respond_commit(top, row.words, rng)
        else:
            _check(event["action"] == "offer")
            fb = simulator.respond_offer(offered, row.words, rng)
        _check(event["label"] == fb.label and event["truth_known"] is fb.truth_known and event["source"] == fb.source)
        observations.append(labels.Observation(row.key, row.bins, fb.label, top, row.phones if arm == "OR" else None))
    records = day.selection["proposals"]
    _check(records and all(type(r) is UpdateRecord for r in records))
    switched = arm != "F" and records[0].accepted
    suffixes = ("r",) if arm == "F" else ("c",) if switched else ("c", "r")
    _check(tuple(r.version for r in records) == tuple(f"{name}-S{d:02d}-{x}" for x in suffixes))
    _check(all(e["shown"] == ("ch" if switched else "cp") for e in events[69:]))
    draws = day.selection["control_draws"]
    _check(draws.keys() == {r.version for r in records if r.n_check})
    return records, draws, observations


def _max_edits(bins, length):
    # A collapsed CTC hypothesis cannot have more symbols than frames.
    return max(length, (bins - 32) // 4 + 1)


def _edits(rate, n):
    _check(type(rate) is float and math.isfinite(rate) and rate >= 0)
    edits = round(rate * n)
    _check(rate == edits / n)
    return edits


def _ipw(ref, rule, block, pi, shadow):
    # The unshown outputs are absent. Check feasibility against shown outcomes,
    # then expand only the sufficient contingency counts for the pinned E2 test.
    diff, w, b = (rule[k] for k in ("n_diff", "worse_seen", "better_seen"))
    _check(all(type(v) is int and v >= 0 for v in (diff, w, b)) and w + b <= diff <= 45)
    right = [e["shown"] for e in block if e["truth_known"] and e["top1"] == e["truth"]]
    _check(w <= right.count("cp") and b <= right.count("ch") and diff - w - b <= 45 - len(right))
    _check(w <= shadow["worse"] - shadow["n_unknown"] and b <= shadow["better"]
           and shadow["worse"] + shadow["better"] <= diff
           and (shadow["passed_by"] == "identical top-1") is (diff == 0))
    rows = []
    for side, count in (("cp", w), ("ch", b)):
        rows.extend([dict(shown=side, cp="cp", ch="ch", truth=side)] * count)
    exposed = sum(e["shown"] == "ch" for e in block)
    remaining = ["cp"] * (45 - exposed - w) + ["ch"] * (exposed - b)
    rows.extend(dict(shown=z, cp="cp", ch="ch" if j < diff - w - b else "cp", truth=None)
                for j, z in enumerate(remaining))
    return ref.ipw_challenger_test(rows, pi)


def _external(day, ref, loop, arm, key, pi, fit, inherited):
    sel = day.selection
    rec = sel["proposals"][0]
    broken = rec.reasons == ("non-finite fit",)
    _check(not inherited or broken)
    _check(not broken or (arm != "F" and not rec.n_check and (inherited or fit.examples)))
    valid = arm != "F" and not broken
    _check(all(("learning" in e) == valid for e in day.events[69:]))
    rule, per, shadow = sel["external_rule"], sel["per_check"], sel["plan_test_shadow"]
    block = day.events[24:69]
    shown = tuple("ch" if valid and pi and np.random.default_rng([*key, j, 41]).random() < pi else "cp"
                  for j in range(24, 69))
    _check(shown == sel["shown"] == tuple(e["shown"] for e in block))
    _check(sel["rejected"] == tuple(None if e["truth_known"] else e["offered"] for e in block))
    if not valid:
        _check(rule is per is shadow is None)
        return
    n = sum(e["ph_n"] for e in block)
    _check(per.keys() == {"champion", "challenger"})
    _check(all(type(e["ph_ed"]) is int and 0 <= e["ph_ed"] <= _max_edits(e["n_bins"], e["ph_n"]) for e in block))
    for side, field in (("cp", "champion"), ("ch", "challenger")):
        total = _edits(per[field], n)
        visible = sum(e["ph_ed"] for e in block if e["shown"] == side)
        unseen = sum(_max_edits(e["n_bins"], e["ph_n"]) for e in block if e["shown"] != side)
        _check(visible <= total <= visible + unseen)
    if arm not in ("CR", "FBX"):
        _check(rule is shadow is None)
        return

    # The plan test is descriptive here. It need not agree with the external rule.
    w, b, u = (shadow[k] for k in ("worse", "better", "n_unknown"))
    _check(all(type(v) is int and v >= 0 for v in (w, b, u)) and u <= w and w + b <= 45
           and u <= sum(not e["truth_known"] for e in block))
    ni = binom_cdf(w, w + b, .5 + loop.challenger_margin) if w + b else 1.
    p = binom_cdf(w, 45, loop.challenger_margin_abs)
    value = min(1., 2 * min(ni, p))
    passed = ("noninferior" if ni <= p else "few worse items") if value <= loop.challenger_level else None
    if shadow["passed_by"] == "identical top-1":
        _check(w == b == 0)
        passed = "identical top-1"
    _check(shadow["p_value"] == value and shadow["passed_by"] == passed and shadow["refused"] is (passed is None))
    if arm == "CR":
        n = sum(len(x.phones) for x in fit.validation)
        ch = _edits(rule["challenger_per"], n) if n else 0
        cp = _edits(rule["champion_per"], n) if n else 0
        _check(max(ch, cp) <= sum(_max_edits(x.bins, len(x.phones)) for x in fit.validation))
        expected = dict(ref.card_rule(ch, n, cp, n), val_items=len(fit.validation))
    else:
        expected = _ipw(ref, rule, block, pi, shadow)
    _check(canonical_json(rule) == canonical_json(expected) and expected["passed"] is bool(rec.n_check))


def _controls(loop, rec, draws, block, rng):
    # Replay the updater's paired selection and advance its RNG past both sets
    # of synthetic controls. No signal or hypothesis is regenerated here.
    _check(draws.keys() == {"uniform", "shuffled"} and len(rec.controls) == 2)
    selected = [block[i] for i in rng.integers(0, 45, size=100)]
    frames = [(e["n_bins"] - 32) // 4 + 1 for e in selected]
    for n in frames:
        rng.standard_normal((n, 41))
    for n in frames:
        rng.permutation(n)

    flags = []
    for kind, result in zip(("uniform", "shuffled"), rec.controls, strict=True):
        rows = draws[kind]
        _check(len(rows) == 100)
        commits = []
        for (key, args, recorded), event in zip(rows, selected, strict=True):
            score, text, ok, risk = args
            _check(key == event["id"] and type(score) is float and (score == -math.inf or 0 <= score <= 1)
                   and (text is None or type(text) is str) and ok is bool(text)
                   and type(risk) is float and math.isfinite(risk))
            flag = loop._would_commit(score, text, ok, risk)
            _check(recorded is flag)
            commits.append(flag)
        _check(type(result.n_commit) is int and (result.name, result.n, result.allowed, result.n_commit)
               == (kind, 100, 5, sum(commits)))
        flags.append(commits)
    u, h = flags
    return sum(u), sum(h), sum(a and b for a, b in zip(u, h, strict=True))


def _ledger_pair(loop, rec, pair, guard, thresholds, trained):
    proposal, decision = pair
    p, z = proposal["body"], decision["body"]
    uid = f"{loop.ledger_chain}/{rec.index}"
    for body in (p, z):
        _check(body["update_id"] == uid and body["chain"] == loop.ledger_chain
               and body["parent_config_id"] == loop.config_id)
    _check(p["stage"] == "proposed" and p["config_id"] is None and z["config_id"] == rec.config_id
           and z["stage"] == ("accepted" if rec.accepted else "rejected"))
    info = p["details"]
    keys = sorted(map(repr, trained))
    _check(type(info["n_trained_on"]) is int and info["n_trained_on"] == len(keys)
           and info["trained_on_sha256"] == sha256(json.dumps(keys).encode()).hexdigest())
    _check(info["origin"] == "new_version" and info["version"] == loop._lid(rec.version)
           and info["session"] == loop._lid(rec.session) and info["champion"] == loop._lid(loop.champion)
           and info["alpha"] == loop.alpha and info["delta"] == loop.delta and info["unsafe"] is False
           and info.get("kind", "decoder") == loop.version_kind)
    details = rec.to_dict()
    for field in ("session", "version", "champion_before", "active_version"):
        details[field] = loop._lid(getattr(rec, field))
    hooks = z["details"]["hooks"]
    _check(canonical_json(z["details"]) == canonical_json(dict(details, hooks=hooks)))
    if rec.n_check:
        hook = hooks["trust_guard"]
        _check(len(hooks) == 1 and hook["guard_swapped"] is rec.accepted)
        before = hook["guard_config_before" if rec.accepted else "guard_config_id"]
        _check(type(before) is str and before and (guard is None or guard == before))
        guard = hook["guard_config_after"] if rec.accepted else before
        _check(type(guard) is str and guard)
        if rec.accepted:
            p = hook["commit_p"]
            _check(hook.keys() == {"guard_swapped", "guard_config_before", "guard_config_after", "commit_p"})
            _check((type(p) is float and 0 <= p <= 1) or p == "inf")
            _check(float(p) >= rec.lambda_session and thresholds.setdefault(guard, p) == p)
        else:
            _check(hook.keys() == {"guard_swapped", "guard_config_id"})
    else:
        _check(hooks == {})
    return guard


def audit_run(days, ledger, *, expected_anchor, cmu, roster, e2: bytes, config: bytes):
    """Audit S08 through S23, including vacuous P3.

    Supply independent CMU and ordered (Session, checks) pairs as used by Replay.day.
    Reconstruct eligible item sets from recorded offers and actions. This cannot
    verify model fitting, unshown outputs or the underlying Card validation edits.
    """
    try:
        return _audit(days, ledger, expected_anchor, cmu, roster, e2, config)
    except (AttributeError, LookupError, TypeError, ValueError, OverflowError):
        raise ValueError("incomplete or inconsistent T12 update evidence") from None


def _audit(days, ledger, expected_anchor, cmu, roster, e2, config):
    for key, raw in (("e2.py", e2), ("config.json", config)):
        _check(sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == s.PINS[key])
    cfg = json.loads(config)
    _check(len(days) == 16 and days[0].run_name in cfg["execution_order"])
    name = days[0].run_name
    arm, user, seed = name.split("-")
    seed, uid = int(seed[1:]), int(user[1:])
    history = labels.ReplayLabels(arm, seed, cmu)
    simulator = s7.FeedbackUser(**cfg["users"][user])
    pi = cfg["arms"][arm].get("exposure_p", 0.)
    rng = np.random.default_rng(1000 * seed + 10 * uid + list(cfg["arms"]).index(arm))
    entries = _entries(ledger, expected_anchor)
    ref = s7._definitions(e2, {"make_loop", "card_rule", "norm", "ipw_challenger_test"},
                          GuardedUpdateLoop=GuardedUpdateLoop, ipw_slack=ipw_slack)
    # ACI is not used for nulls. Restore each pre-rollback session threshold.
    loop = ref.make_loop(cfg, ProvenanceLedger(), "t12-" + name, None)
    loop.set_champion("base")
    guard, thresholds = None, {}
    live = night = frozenset()
    inherited = False
    accepted = passed = tested = uniform = shuffled = both = 0
    for d, (day, (row, checks)) in enumerate(zip(days, roster, strict=True), 8):
        records, draws, obs = _day(day, name, d, arm, checks, simulator, seed, uid)
        fit = history.begin(row, obs[:24])
        candidate = night | fit.trained_on
        _external(day, ref, loop, arm, (seed, uid, d), pi, fit, inherited)
        for rec in records:
            j = len(loop.updates)
            _check(rec.index == j and rec.session == f"S{d:02d}" and rec.champion_before == loop.champion
                   and rec.parent_config_id == loop.config_id and rec.unsafe is False and not rec.notes
                   and rec.gate == loop.commit_gate.to_dict() and rec.accepted is (not rec.reasons))
            loop.session, loop.version = rec.session, rec.version
            loop.version_kind = "decoder" if rec.version.endswith("-c") else "recalibration"
            loop.lambda_session = rec.lambda_session
            _check(type(rec.lambda_session) is float and rec.lambda_session in (*DEFAULT_LTT_GRID, math.inf)
                   and rec.feasible is (math.isfinite(rec.lambda_session) and rec.lambda_session <= loop.score_max)
                   and rec.active_version == (rec.version if rec.accepted else loop.champion))
            trained = candidate if loop.version_kind == "decoder" else live
            guard = _ledger_pair(loop, rec, entries[2 * j:2 * j + 2], guard, thresholds, trained)
            if rec.n_check:
                test = rec.challenger_test
                _check(rec.n_check == test.n == 45 and test.rule == loop.version_kind
                       and test.method == loop.challenger_test and test.level == loop.challenger_level
                       and (test.margin, test.margin_abs) == (loop.challenger_margin, loop.challenger_margin_abs)
                       and not (rec.accepted and test.refused))
                u, h, paired = _controls(loop, rec, draws[rec.version], day.events[24:69], rng)
                tested += 1
                if rec.accepted:
                    _check(rec.config_id == loop._new_config_id() and rec.config_id != loop.config_id)
                    loop.config_id, loop.champion = rec.config_id, rec.version
                    live = trained
                    accepted += 1
                    passed += max(u, h) <= 5
                    uniform += u
                    shuffled += h
                    both += paired
            else:
                # Only a broken fit or the registered external rule can skip the SDK controls.
                rule = day.selection["external_rule"]
                _check(loop.version_kind == "decoder" and not rec.accepted and not rec.controls
                       and rec.challenger_test is None and rec.lambda_session == math.inf)
                if rule is None:
                    _check(day.selection["per_check"] is None and rec.reasons == ("non-finite fit",))
                else:
                    _check(rule["test"] == {"CR": "card", "FBX": "ipw"}.get(arm)
                           and rule["passed"] is False and rec.reasons == (f"refused by {rule['test']} rule",))
            _check(rec.config_id == loop.config_id)
            loop.updates.append(rec)
        pool = history.finish(obs[24:])
        if arm == "F":
            _check(day.nightly_broken is None)
        else:
            _check(type(day.nightly_broken) is bool and (not day.nightly_broken or pool.examples))
            inherited = day.nightly_broken
            night = live | pool.trained_on
    n = len(loop.updates)
    _check(len(entries) == 2 * n)
    return {"p3": {"accepted": accepted, "controls_passed": passed, "pass": passed == accepted,
                   "vacuous": not accepted, "tested": tested, "accepted_pairs": 100 * accepted,
                   "uniform_commits": uniform, "shuffled_commits": shuffled, "both_committed": both},
            "p5": {"ledger_verify_ok": True, "every_proposal_decided": True,
                   "config_changes_on_accept_only": True, "proposals": n, "decisions": n,
                   "accepted": accepted, "rejected": n - accepted}}
