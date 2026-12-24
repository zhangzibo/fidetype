"""Private, in-memory T12 day replay. No ingestion, persistence or launch path.

Construct Replay once per fresh optimizer with the S7 start guard and PhaseB's
pinned source bytes. day(row, checks, predict) takes the complete admitted
stream of gate.Check objects. predict(version, key) receives no references.
Discard the run on interruption. Day evidence contains private simulator data.
"""
from dataclasses import dataclass
import math
from types import SimpleNamespace

import numpy as np
from fidetype.trust.online_risk import OnlineCommitRiskControl

if __package__:
    from . import gate, labels, s7, stage2 as s
else:
    import gate
    import labels
    import s7
    import stage2 as s


@dataclass(frozen=True, repr=False)
class Day:
    run_name: str
    events: tuple
    selection: dict
    alarm_at: int | None
    bound_end: dict
    shadow_end: dict
    nightly_broken: bool | None


def _errors(r, out, lp):
    words = r.words.split()
    edits, n = gate._counts((r,), (lp,))
    return dict(w_ed=s7.edit_distance(out["top1"].split(), words), w_n=len(words), ph_ed=edits, ph_n=n)


class Replay:
    def __init__(self, run, user, start_guard, *, e2, config):
        self.b = b = gate.PhaseB(run, user, start_guard, e2=e2, config=config)
        # PhaseB already checked both blob identities.
        ref = s7._definitions(e2, {"make_shadow", "bound_now"}, math=math,
                              OnlineCommitRiskControl=OnlineCommitRiskControl)
        self.bound = ref.bound_now
        q = b.cfg["amendment_2"]["secondary_aci"]["q_lower"][user]
        self.shadow = ref.make_shadow(b.cfg, b.ref.lam_init_of(b.start), q)
        self.ready = True

    def _rng(self, d, j):
        return np.random.default_rng([self.b.seed, self.b.uid, d, j])

    def _event(self, phase, j, r, shown, out, lp, fb, decision=None):
        d, part, i = r.key
        event = dict(id=r.key, si=d, part=part, i=i, n_bins=r.bins, phase=phase, idx=j, shown=shown,
                     action="commit" if decision and decision.commit else "offer", top1=out["top1"],
                     offered=out["offered"], score=out["score"], risk=out["risk"], guard_action=out["action"],
                     truth=r.words, source=fb.source, label=fb.label, label_correct=fb.label_correct,
                     truth_known=fb.truth_known, true_loss=fb.true_loss, observed_loss=fb.observed_commit_loss,
                     silent=fb.silent_error, **_errors(r, out, lp))
        if self.b.arm == "CR":
            event["holdout"] = bool(np.random.default_rng([self.b.seed, d, j, 33]).random() < .33)
        return event

    def _check(self, rows, predict, events):
        # Observe the actual offers and responses, including FBX. Do not
        # decode again under the possibly changed post-proposal guard.
        b = self.b
        original, user = b.ref.guard_out, b.user
        outputs, replies = {"cp": [], "ch": []}, []

        def capture(guard, tap, lp, k):
            out = original(guard, tap, lp, k)
            outputs["cp" if guard is b.up.guard else "ch"].append((out, lp))
            return out

        def respond(*args):
            replies.append(user.respond_offer(*args))
            return replies[-1]

        try:
            b.ref.guard_out = capture
            b.user = SimpleNamespace(respond_offer=respond)
            result = b.select(rows, predict)
        finally:
            b.ref.guard_out, b.user = original, user
        for i, (r, side, fb) in enumerate(zip(rows, result.shown, replies, strict=True)):
            out, lp = outputs[side][i]
            events.append(self._event("B", i + 24, r, side, out, lp, fb))
        return result

    def _live(self, r, j, out, lp, shown):
        b, loop = self.b, self.b.loop
        text = out["top1"]
        dec = loop.decide(out["score"], text_ok=bool(text), text=text or None, guard_risk=out["risk"])
        rng = self._rng(r.key[0], j)
        fb = (b.user.respond_commit(text, r.words, rng) if dec.commit
              else b.user.respond_offer(out["offered"], r.words, rng))
        loop.observe(dec, fb.observed_commit_loss if dec.commit else None)
        event = self._event("C", j, r, shown, out, lp, fb, dec)
        event.update(reason=dec.reason, threshold=dec.threshold, alarmed=loop.monitor.alarmed)
        if dec.ticket is not None:
            # The ticket already contains the session- and evidence-gated
            # score. The alarm triggered by this observation applies next item.
            ticket = dec.ticket
            other = self.shadow.decide(ticket.score)
            alt = None
            if other.commit:
                alt = fb if dec.commit else b.user.respond_commit(text, r.words, self._rng(r.key[0], j))
            self.shadow.observe(other, alt.observed_commit_loss if alt else None)
            event["thr"] = dict(lam_session=loop.lambda_session, lam_aci=ticket.threshold,
                                lam_q=other.threshold, effective=ticket.score, commit_q=other.commit,
                                true_q=alt.true_loss if alt else 0., obs_q=alt.observed_commit_loss if alt else 0.)
        return event

    def day(self, row, checks, predict):
        b = self.b
        run, d = b.run, b.day
        s.require(self.ready and run.phase == "A" and d == run.labels.day_index and run.live is b.live,
                  "expected fresh replay day")
        rows = tuple(checks)
        keys = s.items(d, row)
        s.require(len(keys) >= 70 and len(set(keys)) == len(keys) and tuple(r.key for r in rows) == keys
                  and all(type(r.bins) is int and r.bins >= 32 and r.words and r.words == b.ref.norm(r.words)
                          and r.phones for r in rows), "incomplete or reordered day")
        self.ready = False
        events = []

        def check_stop():
            stop = run.kw["stop"]
            if stop is not None and stop():
                raise InterruptedError("replay interrupted")

        def decode(version, r):
            lp = s7._checked(predict(version, r.key), r.bins)
            guard = b.up.guard
            return b.ref.guard_out(guard, guard._user_decode, lp, 5), lp

        def observation(r, event):
            return labels.Observation(r.key, r.bins, event["label"], event["top1"],
                                      r.phones if b.arm == "OR" else None)

        phase_a = []
        for j, r in enumerate(rows[:24]):
            out, lp = decode(run.live, r)
            fb = b.user.respond_offer(out["offered"], r.words, self._rng(d, j))
            events.append(self._event("A", j, r, "cp", out, lp, fb))
            phase_a.append(observation(r, events[-1]))
        check_stop()
        _, challenger, _ = run.begin(row, phase_a)
        selected = self._check(rows[24:69], predict, events)
        check_stop()
        shown = "ch" if selected.live is challenger else "cp"
        night = list(selected.observations)
        for j, r in enumerate(rows[69:], 69):
            out, lp = decode(selected.live, r)
            events.append(self._live(r, j, out, lp, shown))
            night.append(observation(r, events[-1]))

        # Descriptive learning view only, after every live decision is fixed.
        if challenger is not None and not challenger.broken:
            for r, event in zip(rows[69:], events[69:], strict=True):
                event["learning"] = ({k: event[k] for k in ("w_ed", "w_n", "ph_ed", "ph_n")}
                                     if shown == "ch" else _errors(r, *decode(challenger, r)))
        fitted = run.finish(night, live=selected.live)
        bound = self.bound(b.loop)
        cert = bound["certificate"]
        bound["g1_over_p_notice"] = cert / b.user.p_notice if math.isfinite(cert) else None
        # Keep proposal evidence without retaining model weights across days.
        evidence = {k: v for k, v in vars(selected).items() if k not in ("live", "observations")}
        shadow = self.shadow.report()
        for stats, field in ((bound, "observed_rate"), (shadow, "mean_loss")):
            if not stats["n_observed"]:
                stats[field] = stats["certificate"] = None
        self.ready = True
        return Day(b.name, tuple(events), evidence, b.loop.monitor.alarm_at, bound, shadow,
                   None if fitted is None else fitted.broken)
