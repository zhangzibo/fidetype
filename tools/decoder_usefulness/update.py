"""One synthetic P11 arm-P decoder proposal, using the current SDK defaults.

The caller supplies the reviewed p11_bound module, independent complete
stage_prompts roster, ownership, track roles and immutable per-version pins
(including the input-shuffle producer's receipts). The caller must verify
checkpoint lineage, no prior training/tuning on either held session, actual
permutations and the check allocation independently. No source authentication,
registration or certification here. Whole validation sessions are reserved
for the check so their shuffled frames cannot enter either calibration.
"""
from dataclasses import dataclass
from hashlib import sha256
import re

import numpy as np

from fidetype import trust
from fidetype.adapters import emg2qwerty as emg
from fidetype.trust.adaptive import GuardedUpdateLoop
from fidetype.trust.dropin import TrustGuard
from fidetype.trust.provenance import ProvenanceLedger, verify
from fidetype.trust.update_hooks import TrustGuardUpdater


@dataclass(frozen=True, repr=False)
class Stream:
    """Generated reader.Exports and independent bindings, keyed as in p11_bound."""
    weights: dict
    exports: dict
    bindings: dict
    shuffled: dict
    control_receipts: dict


def _require(ok):
    if not ok:
        raise ValueError("inconsistent generated P11 update evidence")


def _paired(sessions, streams, roster, role, p11):
    xs = ([], [])
    labels, rows = [], []
    for i, user, session in sessions:
        prompts = roster[session]
        _require(prompts)
        refs = {r["unit"]: r["codes"] for r in prompts}
        frames = streams[0].bindings[session]["n_frames"]
        for batch, stream in zip(xs, streams):
            export, binding = stream.exports[session], stream.bindings[session]
            _require(export.prompts == prompts and type(binding["n_frames"]) is int
                     and binding["n_frames"] == frames)
            matrices, texts = p11.reader._windows(export, session, role, i, stream.weights[user],
                                                  binding, refs)
            _require(len(matrices) == len(texts) == len(prompts))
            batch.extend(matrices)
        labels.extend(texts)
        rows.extend(prompts)
    return xs, labels, rows


def _pick(rows):
    indices = sorted(np.random.default_rng(0).choice(len(rows), min(300, len(rows)), replace=False))
    return [rows[i] for i in indices]


def _nulls(stream, rows, users, p11):
    return [p11.checked_control(stream.shuffled[r["unit"]], stream.control_receipts[r["unit"]],
                                r, stream.weights[users[r["i"]]]) for r in rows]


def _calibrate(xs, labels, nulls, weights):
    # Include the ordered checkpoint identities in the frozen config ID.
    tag = sha256("".join(weights).encode()).hexdigest()
    return trust.calibrate(xs, labels, alpha=.05, delta=.1, input_kind="logits",
                           vocab=emg.key_ctc_vocab(), blank=0, input_scale="log_probs",
                           frame_period=.01, null_inputs=nulls, null_trials=300, seed=0,
                           decoder_name="fidetype-p11-01-crt+e2q-key-writer", decoder_version="1",
                           modality="emg", name="p11-09-P-" + tag, audit_text=False)


def _controls(results):
    _require([c.name for c in results] == ["uniform", "shuffled", "user"])
    return {c.name: dict(n=c.n, commits=c.n_commit, passed=c.passed) for c in results}


def _utility(routes, labels):
    counts = dict(commit=0, offer=0, withhold=0)
    wrong = 0
    for (guard, x), text in zip(routes, labels, strict=True):
        decision = guard._decide_quiet(x)
        counts[decision.action] += 1
        wrong += decision.action == "commit" and decision.text != text
    n = counts["commit"]
    return dict(items=len(labels), **counts, wrong_commits=wrong, zero_commits=n == 0,
                precision=(n - wrong) / n if n else None)


def replay(incumbent, candidate, *, p11, splits, session_owners, track_roles, roster, check_sessions):
    """Generated only. Predeclare a strict nonempty subset of first held sessions
    for checking. Score the unchanged baseline and post-hook guard as in P15-02,
    never a claim of live loop permission. A refused incumbent calibration aborts.

    accepted and config_changed describe one pooled SDK gate. Coverage counts
    changed personal weight pins, those with paired check rows, and those
    actually switched. The SDK minimum applies to the changed pool, with no
    per-person guarantee. Supply check nulls sampled on that pool alone.
    """
    p11.check_splits(splits, session_owners)
    users = splits["test_users"]
    cal, check, held = [], [], []
    for i, user in enumerate(users):
        val, test = splits["personal"][user]["test"]
        _require(track_roles[val] == "val" and track_roles[test] == "test")
        (check if val in check_sessions else cal).append((i, user, val))
        held.append((i, user, test))
    _require(cal and check and set(check_sessions) == {s for _, _, s in check}
             and len(check_sessions) == len(check))
    sessions = set(splits["generic_test"])
    streams = incumbent, candidate
    _require(roster.keys() == sessions)
    for stream in streams:
        _require(stream.exports.keys() == stream.bindings.keys() == sessions
                 and stream.weights.keys() == set(users)
                 and all(re.fullmatch("[a-f0-9]{64}", w) for w in stream.weights.values()))
    (old, new), labels, rows = _paired(cal, streams, roster, "val", p11)
    (champ, challenger), truth, block = _paired(check, streams, roster, "val", p11)
    cal_ids, check_ids = ([r["unit"] for r in part] for part in (rows, block))
    ledger = ProvenanceLedger()
    loop = GuardedUpdateLoop(alpha=.05, delta=.1, ledger=ledger)
    _require(len(rows) >= 20 and len(set(cal_ids + check_ids)) == len(rows) + len(block))
    changed_users = {i for i, u in enumerate(users) if incumbent.weights[u] != candidate.weights[u]}
    # Keep the declared validation partition intact. Only changed decoders
    # contribute paired rows, the LTT sample size or the SDK null checks.
    all_checks = block
    keep = [k for k, r in enumerate(block) if r["i"] in changed_users]
    champ, challenger, truth, check_ids, block = (
        [part[k] for k in keep] for part in (champ, challenger, truth, check_ids, block))
    covered = {r["i"] for r in block}
    selected, fresh = _pick(rows), _pick(block)
    # A complete original control packet may also contain unused check
    # controls. Validate those receipts too, but never count them.
    supplied = fresh if len(candidate.shuffled) == len(selected) + len(fresh) else _pick(all_checks)
    for stream, required in ((incumbent, selected), (candidate, selected + supplied)):
        _require(stream.shuffled.keys() == stream.control_receipts.keys() == {r["unit"] for r in required})
    old_null = _nulls(incumbent, selected, users, p11)
    new_null = _nulls(candidate, selected, users, p11)
    _require([r["unit"] for r in supplied if r["i"] in covered] == [r["unit"] for r in fresh])
    check_null = [x for r, x in zip(supplied, _nulls(candidate, supplied, users, p11), strict=True)
                  if r["i"] in covered]

    base = _calibrate(old, labels, old_null, [incumbent.weights[u] for u in users])
    live = TrustGuard(base.config, base._codec, base.sheet, audit_text=False)
    loop.set_champion("incumbent", trained_on=cal_ids)
    hook = TrustGuardUpdater(live, loop, null_trials=300, seed=0)
    paired = candidate_controls = None
    insufficient = len(block) < loop.n_check
    if insufficient:
        loop.new_version("candidate", cal_ids)
        rec = loop.reject_proposal("insufficient paired check evidence for changed decoders")
    else:
        try:
            proposal = _calibrate(new, labels, new_null, [candidate.weights[u] for u in users])
        except trust.NullControlError as exc:
            candidate_controls = _controls(exc.report)
            loop.new_version("candidate", cal_ids)
            rec = loop.reject_proposal("calibration null refusal")
        else:
            candidate_controls = _controls(proposal.sheet.controls)
            rec = hook.propose(proposal, challenger, truth, champion_inputs=champ, check_ids=check_ids,
                               trained_on=cal_ids, version="candidate", kind="decoder",
                               null_inputs=check_null).record
            test = rec.challenger_test
            _require(test and test.n == len(block) and test.method == "noninferiority"
                     and test.rule == "decoder" and not rec.unsafe)
            paired = dict(n=test.n, refused=test.refused, worse=test.worse_only, better=test.better_only,
                          incumbent_wrong=test.champion_wrong, candidate_wrong=test.challenger_wrong)
    changed = live.config_id != base.config_id
    _require(changed == rec.accepted and verify(ledger.entries, expected_head=ledger.anchor()).ok)
    controls = _controls(rec.controls) if paired else None

    # No evaluation exports or references enter the proposal.
    applied = covered if rec.accepted else set()
    (before, after), refs, trials = _paired(held, streams, roster, "test", p11)
    baseline = _utility(((base, x) for x in before), refs)
    post = _utility(((live, y) if r["i"] in applied else (base, x)
                     for r, x, y in zip(trials, before, after, strict=True)), refs)
    coverage = dict(held_items=len(refs), paired_check_items=len(block))
    for name, ranks in (("changed", changed_users), ("paired", covered), ("applied", applied)):
        coverage[name + "_decoders"] = len(ranks)
        coverage[name + "_held_items"] = sum(r["i"] in ranks for r in trials)
    _require(rec.accepted or post == baseline)
    return dict(synthetic=True, coverage=coverage, calibration_items=len(rows), accepted=rec.accepted,
                config_changed=changed, insufficient_check=insufficient,
                incumbent_controls=_controls(base.sheet.controls),
                candidate_controls=candidate_controls, paired=paired, check_controls=controls,
                block_feasible=rec.feasible, block_commits=rec.n_block_commits,
                baseline=baseline, post_update=post)
