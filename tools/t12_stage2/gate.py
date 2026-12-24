"""P15-03 phase B only. One PhaseB per ReplayOptimizer and simulated user.

Supply the two pinned byte strings from stage2._source, the S7 start guard
(with its NBestTap), and an admitted lookup predict(version, key) returning
cropped native log probabilities. After optimizer.begin, call select once.
Use result.live with up.guard and loop for C, then pass the B observations
followed by C to optimizer.finish(live=result.live). Keep results private.
"""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha1
from itertools import groupby
import json
import math

import numpy as np
from fidetype.trust.adaptive import _null_item
from fidetype.trust.bandit_risk import ipw_slack

if __package__:
    from . import labels, s7, stage2 as s
else:
    import labels
    import s7
    import stage2 as s


@dataclass(frozen=True, repr=False)
class Check:
    key: s.Item
    bins: int
    words: str
    phones: tuple[int, ...]


@dataclass(frozen=True, repr=False)
class Selection:
    live: object
    observations: tuple
    shown: tuple
    rejected: tuple
    proposals: tuple
    unknown: dict
    external_rule: dict | None
    plan_test_shadow: dict | None
    per_check: dict | None
    control_draws: dict


def _counts(rows, matrices):
    edits = total = 0
    for r, lp in zip(rows, matrices, strict=True):
        hyp = [int(i) for i, _ in groupby(lp.argmax(axis=1)) if i != 0]
        edits += s7.edit_distance(r.phones, hyp)
        total += len(r.phones)
    return edits, total


class _ObservedUpdater(s7.TrustGuardUpdater):
    """Keep private evidence without consuming extra user or control draws."""

    def _null_items(self, g, inputs, null_inputs):
        # Mirror only the SDK's first draw on a copy to identify each pair.
        indices = deepcopy(self.rng).integers(0, len(inputs), size=self.null_trials)
        sets = super()._null_items(g, inputs, null_inputs)
        draws = {}
        for name, values in zip(("uniform", "shuffled"), sets[:2]):
            rows = []
            for i, value in zip(indices, values, strict=True):
                args = _null_item(value)
                rows.append((self.loop.check_ids[i], args, self.loop._would_commit(*args)))
            draws[name] = tuple(rows)
        self.draws[self.loop.version] = draws
        return sets


class PhaseB:
    def __init__(self, run, user, start_guard, *, e2: bytes, config: bytes):
        # Extract only the registered functions, with no runner setup or I/O.
        for name, raw in (("e2.py", e2), ("config.json", config)):
            s.require(sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == s.PINS[name], "E2 pin mismatch")
        self.ref = ref = s7._definitions(e2, {"norm", "guard_out", "copy_guard", "make_loop", "lam_init_of",
                                            "card_rule", "ipw_challenger_test", "plan_test_shadow", "unknown_split"},
                                        np=np, math=math, TrustGuard=s7.TrustGuard, ipw_slack=ipw_slack,
                                        GuardedUpdateLoop=s7.GuardedUpdateLoop)
        self.cfg = cfg = json.loads(config)
        self.run, self.live, self.day = run, run.live, 8
        self.arm, self.seed = run.labels.arm, run.labels.seed
        self.name = f"{self.arm}-{user}-s{self.seed}"
        s.require(self.name in cfg["execution_order"], "unregistered run")
        self.uid = {"U1": 1, "U2": 2}[user]
        self.user = s7.FeedbackUser(**cfg["users"][user])
        self.start = ref.copy_guard(start_guard)
        self.loop = ref.make_loop(cfg, s7.ProvenanceLedger(), "t12-" + self.name, ref.lam_init_of(self.start))
        seed = 1000 * self.seed + 10 * self.uid + list(cfg["arms"]).index(self.arm)
        self.up = _ObservedUpdater(ref.copy_guard(self.start), self.loop, seed=seed,
                                   null_trials=cfg["loop"]["null_trials"], champion_version="base")

    def select(self, check, predict):
        run, ref, d = self.run, self.ref, self.day
        s.require(run.phase == "BC" and run.labels.day_index == d and run.live is self.live,
                  "expected day proposal from the selected live version")
        # The pending label transaction binds both the exact stream and the
        # cumulative Card buffer, including current A. Do not accept a subset.
        stream, _, held = run.labels._pending
        ids = stream[24:69]
        check = tuple(check)
        s.require(tuple(r.key for r in check) == ids and all(r.phones and r.words and r.words == ref.norm(r.words)
                                                            for r in check), "invalid check block")
        cp, ch = self.live, run.challenger
        s.require(not cp.broken and (ch is None) == (self.arm == "F"), "invalid day versions")
        for v in (cp, ch):
            if v is not None:
                s.require(v.trained_on.isdisjoint(r.key for r in held)
                          and all(8 <= k[0] < d or (v is ch and k in stream[:24]) for k in v.trained_on),
                          "training provenance overlaps held or unavailable items")

        def outputs(version, rows):
            return [s7._checked(predict(version, r.key), r.bins) for r in rows]

        def decode(guard, matrices):
            return [ref.guard_out(guard, guard._user_decode, lp, 5) for lp in matrices]

        cp_lp = outputs(cp, check)
        valid = ch is not None and not ch.broken
        pi = self.cfg["arms"][self.arm].get("exposure_p", 0.)
        ch_lp = outputs(ch, check) if valid and pi else None
        candidate = ref.copy_guard(self.start)
        ch_out = decode(candidate, ch_lp) if valid and pi else None
        cp_out = decode(self.up.guard, cp_lp)
        shown, truths, rejected, obs = [], [], [], []
        for j, (r, champion) in enumerate(zip(check, cp_out), 24):
            key = [self.seed, self.uid, d, j]
            expose = valid and pi and np.random.default_rng(key + [41]).random() < pi
            out = ch_out[j - 24] if expose else champion
            fb = self.user.respond_offer(out["offered"], r.words, np.random.default_rng(key))
            shown.append("ch" if expose else "cp")
            truths.append(r.words if fb.truth_known else None)
            rejected.append(None if fb.truth_known else out["offered"])
            obs.append(labels.Observation(r.key, r.bins, fb.label, out["top1"],
                                          r.phones if self.arm == "OR" else None))
        if valid and ch_out is None:
            ch_lp = outputs(ch, check)
            ch_out = decode(candidate, ch_lp)
        unknown = ref.unknown_split([dict(known=truths[i] is not None, shown=shown[i],
                                          cp_right=cp_out[i]["top1"] == r.words,
                                          ch_right=ch_out[i]["top1"] == r.words if valid else None)
                                     for i, r in enumerate(check)])

        rule = shadow = per = None
        if valid:
            per = {}
            for name, matrices in (("champion", cp_lp), ("challenger", ch_lp)):
                edits, n = _counts(check, matrices)
                per[name] = edits / n
            if self.arm == "CR":
                ce, cn = _counts(held, outputs(cp, held))
                he, hn = _counts(held, outputs(ch, held))
                rule = dict(ref.card_rule(he, hn, ce, cn), val_items=len(held))
            elif self.arm == "FBX":
                items = [dict(shown=z, ch=x["top1"], cp=y["top1"], truth=t)
                         for z, x, y, t in zip(shown, ch_out, cp_out, truths)]
                rule = ref.ipw_challenger_test(items, pi)
            if rule is not None:
                shadow = ref.plan_test_shadow(self.cfg, ch_out, cp_out, truths, rejected)

        session = f"S{d:02d}"
        name = f"{self.name}-{session}"
        first = len(self.loop.updates)
        common = dict(session=session, check_ids=ids, check_rejected=rejected)
        self.up.draws = {}
        self.day = None  # never retry a partially applied SDK transaction
        accepted = False
        if ch is not None:
            if ch.broken or (rule is not None and not rule["passed"]):
                self.loop.start_session(session)
                self.loop.new_version(name + "-c", ch.trained_on)
                self.loop.reject_proposal("non-finite fit" if ch.broken else f"refused by {rule['test']} rule")
            else:
                # CR / FBX replace only the paired test. The SDK still runs
                # block LTT, both nulls and the ledger as a decoder proposal.
                accepted = self.up.propose(ref.copy_guard(self.start), ch_lp, truths, kind="decoder",
                                           champion_inputs=cp_lp if rule is None else None,
                                           version=name + "-c", trained_on=ch.trained_on, **common).accepted
        if not accepted:
            self.up.propose(ref.copy_guard(self.start), cp_lp, truths, kind="recalibration",
                            version=name + "-r", trained_on=cp.trained_on, **common)
        self.live = ch if accepted else cp
        self.day = d + 1
        return Selection(self.live, tuple(obs), tuple(shown), tuple(rejected), tuple(self.loop.updates[first:]),
                         unknown, rule, shadow, per, self.up.draws)
