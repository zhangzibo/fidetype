"""Adaptive (online) risk control on the drop-in guard (P5-02).

The drop-in guard (:func:`fidetype.trust.calibrate`) fixes ``commit_p``
once. Its guarantee needs exchangeable data. Live use is not
exchangeable: the signal drifts within a session and between days, and
the decoder can change. This module puts the existing online
controllers behind the drop-in API, so the same guard can adapt its
COMMIT threshold from the user's feedback::

    import fidetype.trust as ft

    guard = ft.calibrate(cal_inputs, cal_texts, ...)      # offline, as before
    og = guard.online("aci")                               # or "aci_window", "window", "bandit"
    r, tk = og.decide(x)                                   # r: a TrustResult (commit / offer / withhold)
    ...
    og.feedback(tk, final_text)                            # the user's final text, or None if unknown
    print(og.report()["certificate"])                      # long-run bound, any sequence
    for s in og.policy_sheets(): print(s)                  # offline sheet(s) + the online sheet

No new statistics: the controllers are
:class:`~fidetype.trust.online_risk.OnlineCommitRiskControl` (methods
``"aci"``, ``"aci_window"``, ``"window"``; M2 / P15-02) and
:class:`~fidetype.trust.bandit_risk.BanditCommitRiskControl` (method
``"bandit"``; P15-04). This module only connects them to the guard.

=================  ==========================================================  ======================
method             guarantee                                                   feedback it needs
=================  ==========================================================  ======================
``"aci"``          mean wrong-commit loss <= alpha + (lam_end - lam_1)/(eta T)  the loss of each
                   for ANY sequence (Gibbs & Candes 2021)                      decision (commit labels)
``"aci_window"``   mean loss <= alpha + (alpha_1 - alpha_end)/(gamma T), any   full feedback for the
                   sequence; window CRC at an adaptive level                   window
``"window"``       approximate only (weighted CRC)                             full feedback
``"bandit"``       (G1) marginal or (G2) precision ACI, any sequence; with     shown-only feedback
                   ``explore > 0`` also the (G3) anytime IPW audit
=================  ==========================================================  ======================

How a decision is made. On a posterior guard the score is calibrated
``p_top1``. On a learned sentence guard it is the frozen sentence score.
The ordinary commit eligibility checks run at cutoff zero. If a gate blocks a commit,
the score is ``-inf``. The controller commits iff ``score >= threshold``.
Otherwise the decision is the policy's own no-commit decision (OFFER,
OFFER_WORDS, ASK or ABSTAIN) on the same inputs; with ``"bandit"`` a
withheld item can be shown as an OFFER for exploration (never a commit).

Floor (``floor=True``, default). The online threshold never goes below
the offline threshold for the chosen score. The online policy then commits a
subset of the offline commits. The marginal wrong-commit bound retains its
original exchangeability assumptions. The method's own feedback requirements
and validity are in its online sheet. An infinite offline floor disables commits.
With ``floor=False`` only the online method's guarantee applies.

Audit rows below the floor (``"bandit"``). A commit score below the floor
becomes ``-inf`` before the controller sees it. So the (G3) audit row of a
grid threshold lam < floor is the bound for "commit iff p >= floor", not for
threshold lam on the raw score. :meth:`OnlineGuard.report` marks these rows
in ``audit["floored"]`` and sets their numbers to None; they are not bounds
for lam.

Exploration coins (``"bandit"``). The default ``seed=None`` draws fresh OS
entropy. The (G3) probability is over the coins, so the coins must be
unpredictable to whatever produces the data. Use a fixed seed only for
replays and tests (the repo is public).

Licence: our own code, Apache-2.0.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Literal

from fidetype.trust.policy import Action, Decision

__all__ = ["OnlineGuard", "online", "ONLINE_METHODS"]

ONLINE_METHODS = ("aci", "aci_window", "window", "bandit")
OnlineGuardMethod = Literal["aci", "aci_window", "window", "bandit"]


class OnlineGuard:
    """A drop-in guard whose COMMIT threshold follows an online controller (module docstring).

    Make it with :meth:`fidetype.trust.dropin.TrustGuard.online` or :func:`online`. Decisions go
    into the audit log of the wrapped guard (with an ``online`` record).

    The guard's configuration is read once, here. After a decoder update that swaps the guard's
    configuration (:class:`~fidetype.trust.update_hooks.TrustGuardUpdater`), make a new online guard
    (the ACI certificate restarts with it).
    """

    def __init__(self, guard: Any, controller: Any, *, method: str, floor: float) -> None:
        from fidetype.trust.dropin import TrustGuard

        self.guard = guard
        self.controller = controller
        self.method = method
        #: The lowest threshold (the offline ``commit_p`` with ``floor=True``, else -inf).
        self.floor = float(floor)
        self.learned = guard.commit_score is not None
        self._config = guard.config
        self._g0 = None if self.learned else TrustGuard(
            guard.config.with_policy(commit_p=0.0), guard._codec, None, guard._user_decode,
            guard.audit_text, halluc_gate=guard.halluc_gate, grounding=guard.grounding)
        self._hi = guard.config.with_policy(commit_p=math.inf).build().policy
        self._offer_k = int(guard.config.policy.get("offer_max_k", 3))
        self.n_decisions = 0

    @property
    def threshold(self) -> float:
        """The current COMMIT threshold (commit iff the commit score >= threshold)."""
        return float(self.controller.threshold)

    def _check_learned_config(self) -> None:
        if self.learned and self.guard.config is not self._config:
            raise ValueError("the frozen guard changed; start a new online controller for the new guard")

    def decide(self, x: Any, *, utterance_id: str | None = None, frame_times: Any = None) -> tuple[Any, Any]:
        """Return a decision and feedback ticket. A rejected frame clock gets no controller ticket."""
        from fidetype.trust.dropin import _learned_reason, _norm_text, _user_reason

        self._check_learned_config()
        if self.learned and self.method == "bandit" and self.controller.explore and self.guard.offer_gates:
            raise ValueError("bandit exploration with an offer gate cannot guarantee the declared show probability")
        events, stream = self.guard._codec.events(x)
        integrity = self.guard._check_times(frame_times, 0 if stream is None else len(stream.log_probs))
        if integrity is not None and not integrity.ok:
            # A corrupt input must never be selected for bandit exploration or adaptation.
            result = self.guard.decide(x, utterance_id=utterance_id, frame_times=frame_times)
            return result, None
        if self.learned:
            # The native layer of this guard always returns its no-commit fallback.
            # Use its captured decoder output for the same features as offline.
            fallback = self.guard._run_layer(self.guard._layer, events)
            sd0, raw_score = self.guard._learned_commit(fallback, events, threshold=0.0)
            self.guard._last_score = raw_score
            self.guard._offer_gate_why = None
            self.guard.last_offer_features = None
            why = self.guard._grounding_violation(sd0)
            if why is not None:
                sd0 = fallback
        else:
            sd0, why = self._g0._final_gated(events)
            raw_score = float(sd0.inputs.p_top1)
        inputs = sd0.inputs
        can = sd0.decision.action == Action.COMMIT
        score = raw_score if can else -math.inf
        if score < self.floor:
            score = -math.inf
        top1 = inputs.texts[0] if inputs.texts else None
        if self.learned and top1 is not None:
            top1 = _norm_text(top1)
        thr = self.threshold
        bandit = self.method == "bandit"
        d_hi = None
        # Window updates need the loss of the fallback even when this item commits.
        if not can or score < thr or (self.learned and self.method in ("window", "aci_window")):
            if self.learned:
                d_hi = self.guard._apply_offer_gate(fallback if can else sd0, events).decision
            else:
                d_hi = self._hi.decide(inputs, final_attempt=True) if can else sd0.decision
        if bandit:
            offered = (d_hi.action in (Action.OFFER, Action.OFFER_WORDS)) if d_hi is not None else True
            tk = self.controller.decide(score, offered, top1)
        else:
            ow = d_hi is not None and d_hi.action == Action.OFFER_WORDS
            tk = self.controller.decide(score, top1, ow)
        if tk.commit:
            d = sd0.decision
            if self.learned:
                self.guard._offer_gate_why = None
                d = replace(d, reason=f"learned commit score {raw_score:.2f} >= {thr:.2f}")
                if self.guard.collect_offer_features:
                    self.guard.last_offer_features = self.guard._offer_features(sd0, events)
        elif bandit and tk.explore:
            d = Decision(Action.OFFER, tuple(inputs.texts[:self._offer_k]), "exploration: offer (bandit audit)")
        else:
            if d_hi is None:  # the controller moved between the check and decide (not expected)
                d_hi = self._hi.decide(inputs, final_attempt=True)
            d = d_hi
        effective = max(thr, self.floor) if self.learned else thr
        sd = replace(sd0, decision=d, provenance={**sd0.provenance, "config_id": self.guard.config_id,
                                                  "commit_threshold": effective if math.isfinite(effective) else None})
        r = self.guard._result(sd, why if (why is not None and not tk.commit) else None, integrity=integrity)
        if self.learned:
            reason = r.reason if why or self.guard._offer_gate_why else _learned_reason(
                d.reason, raw_score, effective, float(inputs.p_top1), float(inputs.guard_risk))
        else:
            reason = r.reason if why is not None and not tk.commit else _user_reason(
                d.reason, float(inputs.p_top1), float(inputs.guard_risk), thr)
        r = replace(r, reason=reason, config_id=self.guard.config_id, seq=self.guard._seq)
        record = {"method": self.method, "threshold": _jf(thr), "ticket": tk.id,
                  "score": _jf(score), "explore": bool(getattr(tk, "explore", False))}
        extra = {"online": record}
        if self.learned:
            record["score_kind"] = "learned"
            extra["commit_score"] = raw_score
        self.guard._log(r, events, utterance_id, extra)
        self.n_decisions += 1
        return r, tk

    def feedback(self, ticket: Any, truth: str | None) -> float | None:
        """Feed back the user's final text for a ticket (None: unknown / not shown). Returns the loss used."""
        from fidetype.trust.dropin import _norm_text

        if ticket is None:
            return None
        if self.controller._pending.get(ticket.id) is not ticket:
            raise KeyError("feedback requires the pending ticket issued by this online controller")
        t = None if truth is None else _norm_text(truth)
        if self.method == "bandit":
            if not ticket.shown or t is None:
                return self.controller.observe(ticket, None)
            return self.controller.observe(ticket, float(ticket.top1 is None or ticket.top1 != t))
        ctrl = self.controller
        if t is None:
            f = ctrl.B if (ticket.fallback_offer_words and ctrl.missing == "pessimistic") else 0.0
            return ctrl.observe(ticket, None, f)
        c = float(ticket.top1 is None or ticket.top1 != t)
        return ctrl.observe(ticket, c, c if ticket.fallback_offer_words else 0.0)

    def report(self) -> dict[str, Any]:
        """The controller report (realised rate, certificate, threshold), plus the floor and the method."""
        rep = dict(self.controller.report())
        mask_floor = math.isfinite(self.floor) or (self.learned and self.floor == math.inf)
        if self.method == "bandit" and mask_floor and "audit" in rep:
            a = dict(rep["audit"])
            fl = [g < self.floor for g in a["grid"]]
            for k, v in a.items():
                if k != "grid" and isinstance(v, list) and len(v) == len(fl):
                    a[k] = [None if f else x for f, x in zip(fl, v)]
            a["floored"] = fl
            a["floored_note"] = (f"rows with grid threshold < floor {self.floor:g} are floored: scores below the "
                                 "floor never reach the controller, so these rows are not bounds for that threshold")
            rep["audit"] = a
        rep["floor"] = self.floor
        rep["online_method"] = self.method
        rep["base_config_id"] = self._config.config_id if self.learned else self.guard.config_id
        if self.learned:
            rep["commit_score"] = "learned"
        return rep

    def policy_sheets(self) -> list[Any]:
        """The sheets of the wrapped guard (offline bounds) plus the online sheet (P5-02)."""
        from fidetype.trust import guarantee_sheet as G

        self._check_learned_config()
        base = G.policy_sheets(self.guard) if self.guard.sheet is not None else []
        scope = f"live decisions of guard {self.guard.config_id} ({self.n_decisions} so far)"
        fl = self.floor if math.isfinite(self.floor) else None
        if self.method == "bandit":
            s = G.sheet_from_bandit(self.controller, scope=scope, config_id=self.guard.config_id, floor=fl)
        else:
            s = G.sheet_from_online(self.controller, scope=scope, config_id=self.guard.config_id, floor=fl)
        if self.learned:
            s = replace(s, method=s.method + " on the frozen learned sentence commit score",
                        status={**s.status, "commit_score": "learned", "floor": _jf(self.floor)})
            if self.guard.sheet is not None and self.guard.sheet.precision:
                s = replace(s, not_guaranteed=s.not_guaranteed + (
                    "Offline precision applies to the fixed policy. Adaptive selection changes the population "
                    "of committed items, even when the online controller uses the offline floor.",))
            if self.floor != -math.inf:
                s = replace(s, assumptions=s.assumptions + (
                    "The offline learned-score floor retains a subset of the offline commits. Its marginal "
                    "wrong-commit bound requires the original exchangeability assumptions.",))
                if self.floor == math.inf and self.method == "bandit":
                    s = replace(s, not_guaranteed=s.not_guaranteed + (
                        "Every finite audit grid row is below the infinite offline floor.",))
            else:
                s = replace(s, not_guaranteed=s.not_guaranteed + (
                    "The offline LTT bound does not extend to decisions below its learned-score threshold.",))
        elif fl is not None:
            s = replace(s, assumptions=s.assumptions + (
                f"The online threshold never goes below the offline commit_p {fl:g}, so the offline sheet(s) "
                "still hold under their own assumptions.",))
        return base + [s]

    def __repr__(self) -> str:
        return f"OnlineGuard(method={self.method!r}, threshold={self.threshold:g}, base={self.guard.config_id!r})"


def _jf(x: float) -> float | str:
    return x if math.isfinite(x) else ("inf" if x > 0 else "-inf")


def online(guard: Any, method: OnlineGuardMethod = "aci", *, alpha: float | None = None, floor: bool = True,
           eta: float = 0.05, gamma: float = 0.005, window: int | None = 200, decay: float | None = None,
           missing: Literal["skip", "pessimistic"] = "skip", target: Literal["marginal", "precision"] = "marginal",
           rule: Literal["aci", "cs", "max"] = "aci", explore: float = 0.0, delta: float | None = None,
           lam_init: float | None = None, seed: int | None = None) -> OnlineGuard:
    """Wrap a calibrated :class:`~fidetype.trust.dropin.TrustGuard` in an online controller.

    Parameters
    ----------
    method
        ``"aci"`` (default), ``"aci_window"``, ``"window"`` or ``"bandit"`` (see the module table).
    alpha
        Allowed rate (default: the guard's alpha). ``"bandit"`` with ``target="precision"``: the
        allowed error rate among commits.
    floor
        Keep the online threshold at or above the guard's offline ``commit_p`` (default True).
    eta, gamma, window, decay, missing
        Controller settings (:class:`~fidetype.trust.online_risk.OnlineCommitRiskControl`).
    target, rule, explore, delta
        ``"bandit"`` only (:class:`~fidetype.trust.bandit_risk.BanditCommitRiskControl`; ``delta``
        defaults to the guard's delta). ``explore > 0`` shows withheld items as an OFFER at that rate
        and turns on the audit.
    lam_init
        Start threshold. Default: the offline ``commit_p`` if finite, else "never commit" (ACI then
        lowers it while the losses stay below alpha).
    seed
        ``"bandit"``: seed of the exploration coins. None (default): fresh OS entropy. The (G3) audit
        needs coins that the data source cannot predict; pass a fixed seed only for replays and tests.
    """
    from fidetype.trust.bandit_risk import BanditCommitRiskControl
    from fidetype.trust.online_risk import OnlineCommitRiskControl

    if method not in ONLINE_METHODS:
        raise ValueError(f"method must be one of {ONLINE_METHODS}, not {method!r}")
    if guard.commit_unit != "sentence":
        raise ValueError("online feedback requires a sentence commit score; prefix commits need a prefix loss")
    if guard.commit_score is not None and guard.offer_gates and method == "bandit" and explore > 0:
        raise ValueError("bandit exploration with an offer gate cannot guarantee the declared show probability")
    if guard.commit_score is not None and method == "bandit" and explore > 0 and guard.config.policy.get("offer_max_k", 3) < 1:
        raise ValueError("bandit exploration needs offer_max_k >= 1 to show the ticket's candidate")
    if method != "bandit" and (target != "marginal" or rule != "aci" or explore != 0.0):
        raise ValueError("target, rule and explore are for method='bandit' only")
    a = float(guard.alpha if alpha is None else alpha)
    c0 = float(guard.commit_score.threshold if guard.commit_score is not None
               else guard.config.policy.get("commit_p", math.inf))
    fl = c0 if floor else -math.inf
    start = lam_init if lam_init is not None else (c0 if math.isfinite(c0) else None)
    lam_min = max(0.0, fl) if math.isfinite(fl) else 0.0
    if floor and not math.isfinite(c0):
        lam_min, start = 0.0, None  # the floor removes every commit; the score check in decide() does it
    if method == "bandit":
        ctrl = BanditCommitRiskControl(alpha=a, target=target, rule=rule, explore=float(explore),
                                       delta=float(guard.delta if delta is None else delta), eta=eta,
                                       lam_init=start, lam_min=lam_min, seed=seed)
    else:
        ctrl = OnlineCommitRiskControl(alpha=a, method=method, window=window, decay=decay, eta=eta, gamma=gamma,
                                       lam_init=start, lam_min=lam_min, missing=missing)
    return OnlineGuard(guard, ctrl, method=method, floor=fl)
