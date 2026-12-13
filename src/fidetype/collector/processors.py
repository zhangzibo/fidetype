"""Processors of the collector (FEP-0006 section 4): ``process(items) -> items``.

Each processor keeps its own state per stream. Order in a pipeline:
``validate`` -> ``trust`` -> ``thin`` / ``redact`` (the configuration
loader enforces that ``redact`` comes after ``trust``).

Loss rule (spec GEN-8, LSL-G2, WS-Q5): an input event that a processor
cannot accept is replaced by a ``gap`` status. The trust processor then
drops the open utterance **without** a final decision and drops the
frames up to the next boundary. No processor drops an input event and
lets the utterance go on as if nothing happened.
"""

from __future__ import annotations

import collections
import copy
import hashlib
import hmac
import json
import math
from time import monotonic_ns
from typing import Any, Callable

import numpy as np

from fidetype.adapters import ws as W
from fidetype.collector.receivers import STATUS, Item, status
from fidetype.commits import mark_complete
from fidetype.trust.content import REASON_PREFIX as GATE_REASON

SEGMENT_UNITS = ("utterance", "word", "trial")
SCORE_SEMANTICS = ("calibrated_prob", "uncalibrated_prob", "power", "strength", "none")
SQ_UNITS = ("index", "snr_db", "impedance_ohm", "other")


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


class Processor:
    type = "processor"

    def __init__(self, name: str, log: Callable[[str], None]) -> None:
        self.name = name
        self.log = log
        self.counts: dict[str, int] = {"items_in": 0, "items_out": 0}

    def start(self) -> None:
        pass

    def process(self, items: list[Item]) -> list[Item]:
        self.counts["items_in"] += len(items)
        out = self._process(items)
        self.counts["items_out"] += len(out)
        return out

    def _process(self, items: list[Item]) -> list[Item]:
        return items

    def finish(self) -> list[Item]:
        return []

    def stats(self) -> dict[str, Any]:
        return {"type": self.type, **self.counts}


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def header_errors(ev: dict[str, Any], level: str = "core") -> list[str]:
    """The MUST-level header errors from the conformance suite (``fidetype.conformance``).

    The header is checked as a stream with zero frames, so only the header checks can fail.
    """
    from fidetype.conformance.checks import run_checks
    from fidetype.conformance.io import RawStream

    hdr = {k: v for k, v in ev.items() if k != "type"}
    vocab = hdr.get("vocab")
    V = len(vocab) if isinstance(vocab, list) else 0
    raw = RawStream(format="jsonl", header=hdr, log_probs=np.zeros((0, V)), frame_times=np.zeros(0))
    return [f"[{r.check_id}, spec {r.clause}] {r.message}" for r in run_checks(raw)
            if r.outcome == "fail" and r.blocks(level)]


def decision_errors(ev: dict[str, Any]) -> list[str]:
    """The format errors of one ``trust_decision`` (the FEP-0001 conformance profile, TD-F1 ... TD-F3, TD-8, TD-9)."""
    from fidetype.conformance.profiles.fep0001 import td_format_errors

    return [e.removeprefix("line ?: ") for e in td_format_errors(ev)]


#: P7-07: input event types of the intent (FEP-0003) and control (FEP-0005) profiles.
PROFILE_EVENT_TYPES = ("intent", "intent_feedback", "control", "control_enable", "pointer")
#: P7-07: decisions and profile events that the profile checks look back on, per stream / session (bounded memory).
PROFILE_WINDOW = 512


def _at_line(errs: list[str], n: int) -> list[str]:
    """The errors of the profile checks that name line ``n`` (the current event), without the line prefix."""
    pre = f"line {n}: "
    return [e[len(pre):] for e in errs if e.startswith(pre)]


def profile_header_errors(ev: dict[str, Any]) -> list[str]:
    """FEP3-DECL, FEP3-VOCAB and FEP5-DECL of one header (the conformance profile functions, P7-07)."""
    from fidetype.conformance.profiles import fep0003 as f3
    from fidetype.conformance.profiles import fep0005 as f5

    h = [{**ev, "_line": 1}]
    return _at_line(f3.decl_errors(h) + f3.vocab_errors(h) + f5.decl_errors(h), 1)


def profile_event_errors(header: dict[str, Any], window: list[dict[str, Any]], ev: dict[str, Any], n: int) -> list[str]:
    """FEP3-INTENT / -FEEDBACK and FEP5-CONTROL / -ENABLE of the event ``ev`` (line ``n``) after ``window``."""
    from fidetype.conformance.profiles import fep0003 as f3
    from fidetype.conformance.profiles import fep0005 as f5

    evs = [{**header, "_line": 0}, *window, {**ev, "_line": n}]
    return _at_line(f3.intent_errors(evs) + f3.feedback_errors(evs) + f5.control_errors(evs) + f5.enable_errors(evs), n)


def profile_decision_errors(window: list[dict[str, Any]], ev: dict[str, Any], n: int) -> list[str]:
    """An intent or control ``trust_decision`` (line ``n``): its profile format (FEP3-TD-FORMAT, FEP5-TD-FORMAT) and
    the order and safety rules (FEP3-TD-FINAL, FEP3-SAFETY, FEP5-TD-ORDER, FEP5-SAFETY) after ``window``."""
    from fidetype.conformance.profiles import fep0003 as f3
    from fidetype.conformance.profiles import fep0005 as f5

    cur = {**ev, "_line": n}
    fmt = f3.td_intent_format_errors(cur) if ev.get("profile") == "intent" else f5.td_control_format_errors(cur)
    evs = [*window, cur]
    seq = f3.td_final_errors(evs) + f3.safety_errors(evs) + f5.td_order_errors(evs) + f5.safety_errors(evs)
    return list(dict.fromkeys(_at_line(fmt, n) + _at_line(seq, n)))


class _VState:
    def __init__(self) -> None:
        self.header_ok = False
        self.V = 0
        self.last_t = -math.inf
        self.ended = False
        self.header: dict[str, Any] = {}
        self.window: collections.deque[dict[str, Any]] = collections.deque(maxlen=PROFILE_WINDOW)
        self.line = 1


class ValidateProcessor(Processor):
    """Check each item against the spec; cut the utterance on an invalid input event.

    Input events (per stream): the header with the conformance suite's core checks; frames with the
    reference frame reader (FRM-1 ... FRM-4, strictly increasing ``t``); ``segment_end`` (SEG-4,
    SEG-5); ``hypothesis`` (HYP-1); ``signal_quality`` (SQ-1). Decisions: the FEP-0001 format
    checks and, per session, TD-5 (``seq`` increases), TD-6 / TD-7 (one final per utterance, nothing
    after it). A ``trust_decision`` inside an input stream (after its header, before ``end``) is an
    invalid input event (TD-4, TD-14; P14-20); decisions of a stream without a header are a decision log.

    Intent (FEP-0003) and control (FEP-0005) profiles (P7-07): the header declarations (FEP3-DECL,
    FEP3-VOCAB, FEP5-DECL), the ``intent``, ``intent_feedback``, ``control``, ``control_enable`` and
    ``pointer`` events (FEP3-INTENT, FEP3-FEEDBACK, FEP5-CONTROL, FEP5-ENABLE) and the intent and
    control decisions (format, order and safety rules). The processor calls the rule functions of the
    conformance profiles (:mod:`fidetype.conformance.profiles`) on the newest ``PROFILE_WINDOW`` profile
    events of the stream (or decisions of the session), so the rules are the same as in ``nts-conform``.

    ``on_invalid = "cut"`` (default): an invalid input event becomes a ``gap`` status; an invalid
    header drops the stream until the next valid header (status ``lost``); an invalid decision is
    dropped. ``"log"``: count and log, pass the item on unchanged (for debugging only).
    """

    type = "validate"

    def __init__(self, name: str, log: Callable[[str], None], on_invalid: str = "cut", level: str = "core") -> None:
        super().__init__(name, log)
        self.on_invalid = on_invalid
        self.level = level
        self.streams: dict[str, _VState] = {}
        self.sessions: dict[str, dict[str, Any]] = {}
        self._td_line = 0
        self.counts.update(invalid_headers=0, invalid_events=0, invalid_decisions=0, dropped_no_header=0)
        self._logged: set[tuple[str, str]] = set()

    def _note(self, sid: str, what: str, errs: list[str]) -> None:
        key = (sid, what)
        if key not in self._logged:  # one log line per stream and kind (no flood)
            self._logged.add(key)
            self.log(f"processors.{self.name}: stream {sid}: invalid {what}: {errs[0]}"
                     + (f" (+{len(errs) - 1} more)" if len(errs) > 1 else ""))

    def event_errors(self, st: _VState, ev: dict[str, Any]) -> list[str]:
        from fidetype.trust.streaming import StreamEventError, frame_row

        typ = ev["type"]
        if typ == "frame":
            t = ev.get("t")
            if not _num(t):
                return ["frame needs a finite numeric t (4.2)"]
            if not t > st.last_t:
                return [f"frame t {t} does not increase (last {st.last_t}; WS-K2 / 5.1)"]
            try:
                frame_row(ev, st.V)
            except StreamEventError as e:
                return [f"{e} (FRM-1 ... FRM-4)"]
            return []
        if typ == "segment_end":
            errs = []
            if "t" in ev and not (_num(ev["t"]) and ev["t"] >= (st.last_t if math.isfinite(st.last_t) else -math.inf)):
                errs.append("segment_end t must be finite and not before the last frame (SEG-4)")
            if "unit" in ev and ev["unit"] not in SEGMENT_UNITS:
                errs.append(f"segment_end unit {ev['unit']!r} is not one of {list(SEGMENT_UNITS)} (SEG-5)")
            return errs
        if typ == "hypothesis":
            errs = []
            if not isinstance(ev.get("id"), str):
                errs.append("hypothesis id must be a string (HYP-1)")
            if not isinstance(ev.get("is_final"), bool):
                errs.append("hypothesis is_final must be a boolean (HYP-1)")
            if ev.get("score_semantics") not in SCORE_SEMANTICS:
                errs.append("hypothesis score_semantics is missing or unknown (HYP-1)")
            nb = ev.get("nbest")
            if not isinstance(nb, list) or not all(isinstance(i, dict) and isinstance(i.get("text"), str) for i in nb):
                errs.append("hypothesis nbest must be a list of items with a string text (HYP-1)")
            return errs
        if typ == "signal_quality":
            v, u = ev.get("value"), ev.get("unit")
            if not _num(ev.get("t")) or not _num(v) or u not in SQ_UNITS or (u == "index" and not 0 <= v <= 1):
                return ["signal_quality needs a numeric t and value, a known unit, and an index in [0, 1] (SQ-1)"]
        return []

    def _decision(self, sid: str, ev: dict[str, Any]) -> list[str]:
        sess = ev.get("session", sid)
        st = self.sessions.setdefault(str(sess), {"seq": -1, "final_utts": set(),
                                                  "window": collections.deque(maxlen=PROFILE_WINDOW)})
        self._td_line += 1
        n = self._td_line
        if ev.get("profile") in ("intent", "control"):
            errs = profile_decision_errors(list(st["window"]), ev, n)
        else:
            errs = decision_errors(ev)
        st["window"].append({**ev, "_line": n})
        seq, utt = ev.get("seq"), ev.get("utterance")
        if _int(seq):
            if seq <= st["seq"]:
                errs.append(f"seq {seq} does not increase in session (TD-5)")
            else:
                st["seq"] = seq
        if _int(utt):
            if utt in st["final_utts"]:
                errs.append(f"a decision for utterance {utt} after its final decision (TD-6 / TD-7)")
            elif ev.get("is_final") is True:
                st["final_utts"].add(utt)
                if len(st["final_utts"]) > 4096:  # bounded memory: keep the newest utterance ids
                    st["final_utts"] = set(sorted(st["final_utts"])[-2048:])
        return errs

    def _process(self, items: list[Item]) -> list[Item]:
        out: list[Item] = []
        for sid, ev in items:
            typ = ev.get("type")
            if typ == STATUS:
                if ev.get("status") in ("lost", "closed", "replaced"):
                    self.streams.pop(sid, None)
                out.append((sid, ev))
                continue
            if typ == "trust_decision":
                inp = self.streams.get(sid)
                if inp is not None and inp.header_ok:
                    # TD-4 / TD-14 (P14-20): a decision inside an input stream (after its header). It is refused
                    # like any invalid input event; after ``end`` it is ignored like every other event (A5).
                    if not inp.ended:
                        from fidetype.trust.streaming import TD_INPUT_MESSAGE

                        self.counts["invalid_events"] += 1
                        self._note(sid, typ, [TD_INPUT_MESSAGE])
                        if self.on_invalid == "cut":
                            out.append(status(sid, "gap", f"invalid {typ} event"))
                            continue
                    out.append((sid, ev))
                    continue
                errs = self._decision(sid, ev)
                if errs:
                    self.counts["invalid_decisions"] += 1
                    self._note(sid, "trust_decision", errs)
                    if self.on_invalid == "cut":
                        continue
                out.append((sid, ev))
                continue
            st = self.streams.setdefault(sid, _VState())
            if typ == "header":
                errs = header_errors(ev, self.level) + profile_header_errors(ev)
                if errs:
                    self.counts["invalid_headers"] += 1
                    self._note(sid, "header", errs)
                    if self.on_invalid == "cut":
                        had_stream = st.header_ok
                        self.streams[sid] = _VState()
                        if had_stream:
                            out.append(status(sid, "lost", "invalid header"))
                        continue
                ns = _VState()
                ns.header_ok, ns.V = True, len(ev.get("vocab") or [])
                ns.header = ev
                self.streams[sid] = ns
                out.append((sid, ev))
                continue
            if not st.header_ok and self.on_invalid == "cut":
                self.counts["dropped_no_header"] += 1
                continue
            errs = self.event_errors(st, ev) if not st.ended else []
            if typ in PROFILE_EVENT_TYPES and not st.ended:
                st.line += 1
                errs += profile_event_errors(st.header, list(st.window), ev, st.line)
                if not errs:
                    st.window.append({**ev, "_line": st.line})
            if errs:
                self.counts["invalid_events"] += 1
                self._note(sid, typ, errs)
                if self.on_invalid == "cut":
                    out.append(status(sid, "gap", f"invalid {typ} event"))
                    continue
            elif typ == "frame":
                st.last_t = float(ev["t"])
            elif typ == "end":
                st.ended = True
            out.append((sid, ev))
        return out


# ---------------------------------------------------------------------------
# trust
# ---------------------------------------------------------------------------


class _CollectorTrustRunner(W.WSTrustRunner):
    """:class:`fidetype.adapters.ws.WSTrustRunner` (the loss rules) for any receiver.

    Streams that come from a WebSocket receiver keep the ``ws`` record of the reference server.
    Streams from other receivers get a plain ``trust_decision`` (no ``ws`` record).
    """

    def __init__(self, *a: Any, **kw: Any) -> None:
        super().__init__(*a, **kw)
        self.ws_streams: set[str] = set()

    def handle(self, items: Any) -> list[Any]:
        items = list(items)
        for sid, ev in items:
            if "ws_seq" in ev or "ws_t_recv" in ev:
                self.ws_streams.add(sid)
        return super().handle(items)

    def _emit(self, sid: str, d: Any, trigger: dict[str, Any] | None) -> Any:
        if sid in self.ws_streams:
            return super()._emit(sid, d, trigger)
        ev = d.to_event(include_text=self.include_text)
        if self.sink is not None:
            self.sink(ev)
        self.summary.decisions += 1
        if d.final:
            self.summary.final_decisions += 1
            self.utt[sid] = {"frames": 0, "gaps": 0}
        return d


#: The rules version that the collector stamps on every ``trust_decision`` (spec 6.1, VER-1, TD-F3).
DECISION_SPEC_VERSION = "1.0"


def blank_safe_config(cfg: Any, name: str = "trust", log: Callable[[str], None] | None = None) -> Any:
    """Return a trust configuration that can never COMMIT a blank text (TD-9, a MUST NOT for 1.x decisions).

    - A ``trust`` policy without a commit gate, or with a gate that allows an empty text
      (``min_chars = 0`` and ``min_words = 0``), gets the commit gate with ``min_chars = 1``
      (M2-18; the other gate fields stay). The copy has a new ``config_id``; the decisions carry it.
    - An ``always_commit`` policy can COMMIT an empty text and has no gate: refused (ValueError).
    """
    from dataclasses import replace

    from fidetype.trust.content import CommitGate

    if cfg.policy_class != "trust":
        raise ValueError(f"policy_class {cfg.policy_class!r} can commit a blank text; the collector stamps "
                         f"spec_version {DECISION_SPEC_VERSION!r} on its decisions and TD-9 forbids that. "
                         "Use a 'trust' policy")
    gate = cfg.gate
    if gate is not None and (gate.min_chars >= 1 or gate.min_words >= 1):
        return cfg
    new_gate = CommitGate(1, 0, None) if gate is None else replace(gate, min_chars=1)
    out = replace(cfg, commit_gate=new_gate.to_dict())
    if log is not None:
        log(f"processors.{name}: commit gate min_chars = 1 added (no blank COMMIT, TD-9 for spec_version "
            f"{DECISION_SPEC_VERSION}); config_id {cfg.config_id} -> {out.config_id}")
    return out


#: Actions whose ``shown`` lists candidates for the user (TD-12).
OFFER_ACTIONS = ("OFFER", "ASK", "OFFER_WORDS")
#: Text added to ``reason`` when the collector drops blank candidates (TD-12).
BLANK_REASON = "TD-12: blank candidates dropped"


def drop_blank_candidates(ev: dict[str, Any]) -> tuple[dict[str, Any], int, bool]:
    """Remove blank texts (spec 1.4) from ``shown`` of a text OFFER, ASK or OFFER_WORDS (TD-12, NTS 1.0 RC2).

    Returns ``(event, dropped, abstained)``. The event is a new dict only when something changed.
    When no candidate is left, an OFFER or OFFER_WORDS becomes ``ABSTAIN`` with ``shown = []``: TD-9
    says that a decision that shows no text is an ABSTAIN, and an OFFER without ``shown`` would look
    like a privacy log (TD-10), where the text exists but is hidden. An ASK stays an ASK (it asks the
    user to try again; it needs no candidate). ``reason`` gets :data:`BLANK_REASON`.
    """
    sh = ev.get("shown")
    if ev.get("action") not in OFFER_ACTIONS or ev.get("profile") in ("intent", "control") or not isinstance(sh, list):
        return ev, 0, False
    keep = [x for x in sh if not (isinstance(x, str) and not x.strip())]
    dropped = len(sh) - len(keep)
    if not dropped:
        return ev, 0, False
    out = dict(ev)
    out["shown"] = keep
    abstained = not keep and ev.get("action") in ("OFFER", "OFFER_WORDS")
    if abstained:
        out["action"] = "ABSTAIN"
    why = BLANK_REASON + ("; no candidate left: ABSTAIN" if abstained else "")
    out["reason"] = f"{ev['reason']}; {why}" if isinstance(ev.get("reason"), str) and ev["reason"] else why
    return out, dropped, abstained


class TrustProcessor(Processor):
    """The streaming trust layer (:class:`fidetype.trust.streaming.StreamingTrustLayer`), one session per stream.

    Input: NTS events and status items. Output: ``trust_decision`` events only (TD-4: decisions are
    output, they never go back into an input stream). Loss rules from the reference runner: a
    ``gap``, ``lost`` or ``replaced`` status drops the open utterance without a decision; after a gap
    the frames up to the next boundary are dropped too. At shutdown an open utterance is dropped.

    Every decision gets ``spec_version: "1.0"``. The trust configuration then must never COMMIT a
    blank text (TD-9 is a MUST NOT for 1.x): :func:`blank_safe_config` adds the commit gate when
    the configuration has none. A gated COMMIT becomes an OFFER whose candidates can be blank:
    :func:`drop_blank_candidates` removes them (TD-12) and turns an OFFER with no candidate left
    into an ABSTAIN. The provenance ledger (option ``ledger``) keeps the trust layer's own decision;
    ``reason`` of the emitted decision names the TD-12 step.
    """

    type = "trust"

    def __init__(self, name: str, log: Callable[[str], None], config_path: Any, decoder: str = "none",
                 max_attempts: int = 2, route: str = "auto", min_signal_quality: float | None = None,
                 declaration_check: str = "warn", ledger: Any = None) -> None:
        super().__init__(name, log)
        from fidetype.trust.frozen import FrozenTrustConfig
        from fidetype.trust.streaming import StreamingConfig, StreamingTrustLayer, frame_decoder

        self.cfg = blank_safe_config(FrozenTrustConfig.load(config_path), name, log)
        self.layer = StreamingTrustLayer(
            self.cfg, decode_fn=frame_decoder(decoder), ledger=ledger,
            streaming=StreamingConfig(max_attempts=max_attempts, route=route, min_signal_quality=min_signal_quality,
                                      declaration_check=declaration_check))
        self._out: list[Item] = []
        self.counts.update(gated_commits=0, blank_candidates_dropped=0, blank_offers_abstained=0)
        self.runner = _CollectorTrustRunner(self.layer, sink=self._sink, include_text=True,
                                            log=lambda m: log(f"processors.{name}: {m}"))

    @property
    def config_id(self) -> str:
        return self.cfg.config_id

    def _sink(self, ev: dict[str, Any]) -> None:
        ev = {"type": ev["type"], "spec_version": DECISION_SPEC_VERSION, **ev}  # spec 6.1, VER-1, TD-F3
        if str(ev.get("reason", "")).startswith(GATE_REASON):
            self.counts["gated_commits"] += 1
        ev, dropped, abstained = drop_blank_candidates(ev)  # TD-12
        self.counts["blank_candidates_dropped"] += dropped
        self.counts["blank_offers_abstained"] += abstained
        self._out.append((str(ev.get("session", "")), ev))

    def _process(self, items: list[Item]) -> list[Item]:
        self._out = []
        self.runner.handle(items)
        out, self._out = self._out, []
        return out

    def finish(self) -> list[Item]:
        for sid in list(self.layer.sessions):
            if self.runner._pending(sid):
                self.runner.abort(sid, "collector stopped inside an utterance")
        return []

    def stats(self) -> dict[str, Any]:
        s = self.runner.summary
        return {**super().stats(), "config_id": self.cfg.config_id, "decisions": s.decisions,
                "final_decisions": s.final_decisions, "events": s.events, "rejected_events": s.rejected_events,
                "aborted_utterances": s.aborted_utterances, "skipped_after_gap": s.skipped_after_gap,
                "sessions": len(self.layer.sessions)}


# ---------------------------------------------------------------------------
# redact
# ---------------------------------------------------------------------------


class RedactProcessor(Processor):
    """Remove decoded text from the output (SEC-7, TD-10, PRV-2).

    ``trust_decision.shown`` is removed. ``mode = "hmac"`` replaces it with ``shown_hmac`` (HMAC-SHA256
    hex per text, with the key from the environment variable ``key_env``), so an auditor who has the
    key can check a text without the log holding it. Each changed decision gets ``redaction``.
    With ``hypothesis_text = true`` (default) the ``text`` of each n-best item of a ``hypothesis``
    event is treated the same way (when input events pass through to an exporter).
    The key never appears in an output; ``key_id`` (optional) names it.
    """

    type = "redact"

    def __init__(self, name: str, log: Callable[[str], None], mode: str = "drop", key: bytes | None = None,
                 key_id: str | None = None, hypothesis_text: bool = True) -> None:
        super().__init__(name, log)
        if mode == "hmac" and not key:
            raise ValueError(f"processors.{name}: mode 'hmac' needs a non-empty key")
        self.mode = mode
        self._key = key
        self.key_id = key_id
        self.hypothesis_text = hypothesis_text
        self.counts.update(redacted_decisions=0, redacted_hypotheses=0)

    def _mac(self, text: str) -> str:
        return hmac.new(self._key or b"", text.encode("utf-8"), hashlib.sha256).hexdigest()

    def _record(self) -> dict[str, Any]:
        rec: dict[str, Any] = {"mode": "drop" if self.mode == "drop" else "hmac-sha256"}
        if self.key_id and self.mode == "hmac":
            rec["key_id"] = self.key_id
        return rec

    def _process(self, items: list[Item]) -> list[Item]:
        out: list[Item] = []
        for sid, ev in items:
            typ = ev.get("type")
            if typ == "trust_decision" and "shown" in ev:
                ev = dict(ev)
                shown = ev.pop("shown")
                if self.mode == "hmac" and isinstance(shown, list):
                    ev["shown_hmac"] = [self._mac(s) for s in shown if isinstance(s, str)]
                ev["redaction"] = self._record()
                self.counts["redacted_decisions"] += 1
            elif typ == "hypothesis" and self.hypothesis_text and isinstance(ev.get("nbest"), list):
                ev = copy.deepcopy(ev)
                for it in ev["nbest"]:
                    if isinstance(it, dict) and "text" in it:
                        t = it.pop("text")
                        if self.mode == "hmac" and isinstance(t, str):
                            it["text_hmac"] = self._mac(t)
                ev["redaction"] = self._record()
                self.counts["redacted_hypotheses"] += 1
            out.append((sid, ev))
        return out


# ---------------------------------------------------------------------------
# privacy (P5-04)
# ---------------------------------------------------------------------------


class PrivacyProcessor(Processor):
    """Filter header ``meta`` keys and decoded text per a privacy policy (P5-04, SEC-3 … SEC-7).

    ``policy``: a :class:`fidetype.trust.privacy.PrivacyPolicy` (the built-in default if None). Each
    ``header`` event gets the filtered ``meta`` (keep / drop / hash per key; a kept string that looks like an
    e-mail address, a phone number or an IP address is dropped when ``scan_pii`` is on). With ``text`` =
    ``drop`` or ``hash`` the decoded text of ``trust_decision.shown`` and of each ``hypothesis`` n-best item is
    removed or replaced by its HMAC (``shown_hmac`` / ``text_hmac``, as the ``redact`` processor), and the
    event gets ``redaction`` with the policy id. The key comes from an environment variable; it never
    appears in an output.

    ``subject_index`` (P5-15): a JSON Lines file. For each header whose input ``meta`` names a
    ``subject.id``, one line ``{"schema": "fidetype.subject-index/1.0", "session": <stream id>,
    "subject": "h:" + HMAC-SHA256(key, subject.id)[:32]}`` is appended (before the policy filters the
    meta). An erasure request (:func:`fidetype.trust.erasure.erase_outputs`) finds the subject's sessions
    there, also when the policy drops ``subject.id`` from the stream.
    """

    type = "privacy"

    def __init__(self, name: str, log: Callable[[str], None], policy: Any = None, key: bytes | None = None,
                 key_id: str | None = None, subject_index: Any = None) -> None:
        super().__init__(name, log)
        from fidetype.trust.privacy import PrivacyPolicy

        self.policy = policy if policy is not None else PrivacyPolicy()
        if self.policy.needs_key and not key:
            raise ValueError(f"processors.{name}: the privacy policy hashes values but no key was given")
        self._key = key
        self.key_id = key_id
        if subject_index is not None and not key:
            raise ValueError(f"processors.{name}: subject_index needs a key (the index holds HMAC codes)")
        self.subject_index = subject_index
        self.counts.update(headers=0, meta_kept=0, meta_dropped=0, meta_hashed=0, meta_pii_dropped=0,
                           text_decisions=0, text_hypotheses=0)
        if subject_index is not None:
            self.counts.update(index_lines=0, index_no_subject=0)

    def _index(self, sid: str, meta: dict[str, Any]) -> None:
        from pathlib import Path

        from fidetype.trust.erasure import index_line, subject_code

        sub = meta.get("subject.id")
        if not isinstance(sub, str) or not sub:
            self.counts["index_no_subject"] += 1
            return
        assert self._key is not None
        p = Path(self.subject_index)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(index_line(sid, subject_code(sub, self._key))) + "\n")
        self.counts["index_lines"] += 1

    def _record(self) -> dict[str, Any]:
        rec: dict[str, Any] = {"mode": "drop" if self.policy.text == "drop" else "hmac-sha256",
                               "policy_id": self.policy.id}
        if self.key_id and self.policy.text == "hash":
            rec["key_id"] = self.key_id
        return rec

    def _process(self, items: list[Item]) -> list[Item]:
        out: list[Item] = []
        txt = self.policy.text
        for sid, ev in items:
            typ = ev.get("type")
            if typ == "header" and "meta" in ev:
                if not isinstance(ev["meta"], dict):
                    raise ValueError("privacy: header meta must be an object")
                if self.subject_index is not None:
                    self._index(sid, ev["meta"])
                ev = dict(ev)
                ev["meta"], n = self.policy.apply_meta(ev["meta"], self._key)
                self.counts["headers"] += 1
                for k, v in n.items():
                    self.counts[f"meta_{k}"] += v
            elif txt != "keep" and typ == "trust_decision" and "shown" in ev:
                ev = dict(ev)
                shown = ev.pop("shown")
                if txt == "hash" and isinstance(shown, list):
                    ev["shown_hmac"] = [self.policy.text_value(t, self._key) for t in shown if isinstance(t, str)]
                ev["redaction"] = self._record()
                self.counts["text_decisions"] += 1
            elif txt != "keep" and typ == "hypothesis" and isinstance(ev.get("nbest"), list):
                ev = copy.deepcopy(ev)
                for it in ev["nbest"]:
                    if isinstance(it, dict) and "text" in it:
                        t = it.pop("text")
                        if txt == "hash" and isinstance(t, str):
                            it["text_hmac"] = self.policy.text_value(t, self._key)
                ev["redaction"] = self._record()
                self.counts["text_hypotheses"] += 1
            out.append((sid, ev))
        return out


# ---------------------------------------------------------------------------
# thin
# ---------------------------------------------------------------------------


class RateLimitProcessor(Processor):
    """Forward at most one provisional text decision per interval across this pipeline."""

    type = "rate_limit"

    def __init__(self, name: str, log: Callable[[str], None], interval_ms: int) -> None:
        super().__init__(name, log)
        self.interval_ns = interval_ms * 1_000_000
        self.next_preview_ns: int | None = None
        self.counts["dropped_provisional"] = 0

    def _process(self, items: list[Item]) -> list[Item]:
        out = []
        for item in items:
            ev = item[1]
            if (ev.get("type") == "trust_decision" and ev.get("profile", "text") == "text"
                    and ev.get("is_final") is False):
                now = monotonic_ns()
                if self.next_preview_ns is not None and now < self.next_preview_ns:
                    self.counts["dropped_provisional"] += 1
                    continue
                self.next_preview_ns = now + self.interval_ns
            out.append(item)
        return out


class ThinProcessor(Processor):
    """Drop provisional decisions that carry no news; never drop a final decision or an input event.

    ``keep_provisional = "changes"`` (default): keep a provisional decision only when its action or
    its shown texts differ from the last kept provisional decision of the same utterance. ``"none"``:
    drop every provisional decision (consumers MUST NOT act on them, TD-1). ``"all"``: keep all.
    """

    type = "thin"

    def __init__(self, name: str, log: Callable[[str], None], keep_provisional: str = "changes") -> None:
        super().__init__(name, log)
        self.keep = keep_provisional
        self.last: dict[tuple[str, Any], tuple[Any, Any]] = {}
        self.counts.update(dropped_provisional=0)

    def _process(self, items: list[Item]) -> list[Item]:
        out: list[Item] = []
        for sid, ev in items:
            if ev.get("type") != "trust_decision" or self.keep == "all":
                out.append((sid, ev))
                continue
            key = (str(ev.get("session", sid)), ev.get("utterance"))
            if ev.get("is_final") is True:
                self.last.pop(key, None)
                out.append((sid, ev))
                continue
            sig = (ev.get("action"), tuple(ev.get("shown") or ()), tuple(ev.get("shown_hmac") or ()))
            if self.keep == "none" or self.last.get(key) == sig:
                self.counts["dropped_provisional"] += 1
                continue
            self.last[key] = sig
            if len(self.last) > 4096:
                self.last.pop(next(iter(self.last)))
            out.append((sid, ev))
        return out


# ---------------------------------------------------------------------------
# segment (P3-02 segmenter)
# ---------------------------------------------------------------------------

#: Keys of the WebSocket binding (FEP-0004) and private keys of the collector. They are not NTS fields:
#: a processor that passes input events on to an exporter removes them (:func:`strip_binding_keys`).
BINDING_KEY_PREFIXES = ("ws_", "_fidetype")
#: Receive stamps that a segmenter copies onto a segment_end it adds (latency of the added boundary).
STAMP_KEYS = ("ws_t_recv", "ws_t_sent", "_fidetype_t_recv")


def strip_binding_keys(ev: dict[str, Any]) -> dict[str, Any]:
    """The event without the ``ws`` record and ``ws_*`` keys (FEP-0004 binding fields) and private keys."""
    def drop(k: str) -> bool:
        return k == "ws" or k.startswith(BINDING_KEY_PREFIXES)

    if not any(drop(k) for k in ev):
        return ev
    return {k: v for k, v in ev.items() if not drop(k)}


class _SegState:
    def __init__(self, V: int = 0, blank: int | None = None) -> None:
        self.V = V
        self.blank = blank
        self.frames = 0  # frames since the last boundary
        self.nonblank = 0  # frames since the last boundary whose top token is not blank
        self.blank_run = 0
        self.last_t: float | None = None


class SegmenterProcessor(Processor):
    """Add ``segment_end`` events to a frame stream that has no (or too few) boundaries (P3-02).

    Causal rules; each one is optional (none set: the processor passes items on unchanged):

    - ``pause_s``: the time between two frames is more than ``pause_s`` -> a boundary after the
      earlier frame (``t`` of that frame). It fires when the next frame arrives.
    - ``blank_frames``: ``blank_frames`` frames in a row whose top token is the blank (``blank_id``),
      after at least one non-blank frame -> a boundary at the last of them.
    - ``max_frames``: the open segment reached ``max_frames`` frames -> a boundary.

    A ``segment_end`` from the source passes through and starts a new segment. At ``end`` an open
    segment with a non-blank frame gets a boundary before ``end``. A ``gap``, ``lost`` or ``closed``
    status resets the state (the guard drops a cut segment). The added event is
    ``{"type": "segment_end", "t": ..., "unit": "utterance", "reason": "segmenter: ..."}``; it
    carries the receive stamps (``ws_t_recv``, ``ws_t_sent``, ``_fidetype_t_recv``) of the frame that caused it, so the
    latency counts from that frame. Exporters never see these stamps (:func:`strip_binding_keys`).
    """

    type = "segment"

    def __init__(self, name: str, log: Callable[[str], None], pause_s: float | None = None,
                 blank_frames: int | None = None, max_frames: int | None = None, unit: str = "utterance") -> None:
        super().__init__(name, log)
        self.pause_s = pause_s
        self.blank_frames = blank_frames
        self.max_frames = max_frames
        self.unit = unit
        self.streams: dict[str, _SegState] = {}
        self.counts.update(added_boundaries=0, source_boundaries=0)

    def _boundary(self, sid: str, st: _SegState, t: float | None, why: str, trigger: dict[str, Any]) -> Item:
        ev: dict[str, Any] = {"type": "segment_end", "unit": self.unit, "reason": f"segmenter: {why}"}
        if t is not None:
            ev["t"] = t
        for k in STAMP_KEYS:
            if k in trigger:
                ev[k] = trigger[k]
        st.frames = st.nonblank = st.blank_run = 0
        self.counts["added_boundaries"] += 1
        return sid, ev

    def _process(self, items: list[Item]) -> list[Item]:
        from fidetype.trust.streaming import StreamEventError, frame_row

        out: list[Item] = []
        for sid, ev in items:
            typ = ev.get("type")
            if typ == STATUS:
                st = self.streams.get(sid)
                if st is not None and ev.get("status") in ("gap", "lost", "replaced", "closed"):
                    st.frames = st.nonblank = st.blank_run = 0
                    st.last_t = None
                out.append((sid, ev))
                continue
            if typ == "header":
                b = ev.get("blank_id")
                self.streams[sid] = _SegState(len(ev.get("vocab") or []), b if _int(b) else None)
                out.append((sid, ev))
                continue
            st = self.streams.get(sid)
            if st is None:
                out.append((sid, ev))
                continue
            if typ == "frame":
                t = float(ev["t"]) if _num(ev.get("t")) else None
                if (self.pause_s is not None and st.frames and t is not None and st.last_t is not None
                        and t - st.last_t > self.pause_s):
                    out.append(self._boundary(sid, st, st.last_t, f"pause > {self.pause_s:g} s", ev))
                out.append((sid, ev))
                st.frames += 1
                st.last_t = t
                is_blank = False
                if st.blank is not None and self.blank_frames is not None:
                    try:
                        is_blank = int(np.argmax(frame_row(ev, st.V))) == st.blank
                    except (StreamEventError, ValueError):
                        is_blank = False
                if is_blank:
                    st.blank_run += 1
                else:
                    st.blank_run = 0
                    st.nonblank += 1
                if self.blank_frames is not None and st.nonblank and st.blank_run >= self.blank_frames:
                    out.append(self._boundary(sid, st, t, f"{self.blank_frames} blank frames", ev))
                elif self.max_frames is not None and st.frames >= self.max_frames:
                    out.append(self._boundary(sid, st, t, f"{self.max_frames} frames", ev))
                continue
            if typ == "segment_end":
                st.frames = st.nonblank = st.blank_run = 0
                self.counts["source_boundaries"] += 1
            elif typ == "end" and st.nonblank:
                out.append(self._boundary(sid, st, st.last_t, "end of stream", ev))
            out.append((sid, ev))
        return out


# ---------------------------------------------------------------------------
# guard (the drop-in trust guard, P14-03 / P5-01 / P5-02, in the collector)
# ---------------------------------------------------------------------------


class _GState:
    def __init__(self, header: dict[str, Any]) -> None:
        self.vocab = list(header.get("vocab") or [])
        self.vocab_type = header.get("vocab_type")
        self.rows: list[np.ndarray] = []
        self.times: list[float] = []
        self.nbest: list[Any] | None = None
        self.utterance = 0
        self.skip = False  # after a gap: drop frames up to the next boundary
        from fidetype.trust.licence import stream_licence

        sl = stream_licence(header.get("meta") if isinstance(header.get("meta"), dict) else None)
        #: FEP-0010: research_only of the stream's licence keys (None: the header declares none).
        self.research_only = None if sl is None else bool(sl["research_only"])


def _norm_text(t: str | None) -> str:
    return " ".join(str(t or "").split()).lower()


class GuardProcessor(Processor):
    """The drop-in trust guard (:class:`fidetype.trust.dropin.TrustGuard`) as a collector processor.

    One decision per segment (``segment_end``, ``end``, or a closed stream with content). The guard
    comes from ``guard`` (a saved guard, :func:`fidetype.trust.load`) or from ``profile`` (a
    per-user profile, :class:`fidetype.trust.personal.PersonalTrust`: the profile's guard plus its
    drift tests). ``online`` (``"aci"``, ``"aci_window"``, ``"window"``, ``"bandit"``) puts the
    online controller of :meth:`TrustGuard.online` on top; :meth:`feedback` gives it the user's
    final text.

    Input of a segment, by the guard's input kind (the same parts as ``fidetype live``):

    - ``nbest``: the last final ``hypothesis`` of the segment; without one, key frames
      (``vocab_type = "key"``) go through the key beam search
      (:func:`fidetype.live.runner.nbest_of_frames`).
    - ``logits``: the frames of the segment as one ``(T, V)`` log-probability matrix. The stream's
      vocabulary must be the guard's vocabulary.

    Loss rules as the ``trust`` processor: ``gap``, ``lost`` and ``replaced`` drop the open segment
    without a decision; after a gap the frames up to the next boundary are dropped.

    Output: ``trust_decision`` events (``spec_version "1.0"``, ``session`` = stream id,
    ``utterance`` and ``seq`` count per stream, ``is_final = true``), TD-12 applied as in the trust
    processor. ``passthrough = true`` also passes the input events on (``ws_*`` binding keys
    removed), so an exporter can write the NTS input stream next to the decision log (TD-11: two
    files). The guard's in-memory audit log keeps the last ``audit_keep`` records (bounded memory).
    """

    type = "guard"

    def __init__(self, name: str, log: Callable[[str], None], guard_path: Any = None, profile_path: Any = None,
                 online: str | None = None, online_options: dict[str, Any] | None = None,
                 passthrough: bool = False, save_profile: bool = False, audit_keep: int = 1024,
                 guard: Any = None, check_frame_times: bool = False, corrections: bool = False,
                 recalibrate_every: int | None = None) -> None:
        super().__init__(name, log)
        import fidetype.trust as ft

        self.personal: Any = None
        if guard is not None:
            self.guard = guard
        elif profile_path is not None:
            from fidetype.trust.personal import PersonalTrust

            self.personal = PersonalTrust.load(profile_path, profile_path=profile_path if save_profile else None)
            self.guard = self.personal.guard
        elif guard_path is not None:
            self.guard = ft.load(guard_path)
        else:
            raise ValueError(f"processors.{name}: give 'guard' or 'profile'")
        self.correction_channel = None
        self.correction_profile = None
        if corrections:
            if self.personal is None or online:
                raise ValueError("corrections require a profile without an online controller")
            self.correction_profile = self.personal.profile
            self.correction_path = self.personal.profile_path
            self.recalibrate_every = recalibrate_every
            self.personal = None  # only the bound session may drive the profile's monitors
        self.online: Any = None
        if online:
            self.online = self.guard.online(online, **dict(online_options or {}))
        self.kind = self.guard.input_kind
        self.check_frame_times = check_frame_times
        if check_frame_times and self.kind != "logits":
            raise ValueError(f"processors.{name}: check_frame_times requires a logits guard")
        if self.kind == "nbest":  # import the key beam search now, not inside the first decision (latency)
            import fidetype.live.runner  # noqa: F401
        vocab = getattr(self.guard._codec, "vocab", None)
        self.guard_vocab = list(vocab.tokens) if self.kind == "logits" and vocab is not None else None
        self.passthrough = passthrough
        self.audit_keep = int(audit_keep)
        self.streams: dict[str, _GState] = {}
        # One cursor per session that emitted a decision (previously just seq).
        self.cursors: dict[str, tuple[int, int]] = {}
        self._cut_before_first: dict[str, int] = {}
        self.tickets: dict[tuple[str, int], Any] = {}
        self.results: dict[tuple[str, int], Any] = {}
        self.counts.update(decisions=0, commits=0, prefix_commits=0, offers=0, withholds=0, aborted_segments=0,
                           skipped_after_gap=0,
                           empty_segments=0, unusable_segments=0, blank_candidates_dropped=0)
        self._logged: set[str] = set()

    @property
    def config_id(self) -> str:
        return self.guard.config_id

    def _once(self, key: str, msg: str) -> None:
        if key not in self._logged:
            self._logged.add(key)
            self.log(f"processors.{self.name}: {msg}")

    def _retire(self, sid: str, st: _GState) -> None:
        if sid in self.cursors:
            self.cursors[sid] = (self.cursors[sid][0], st.utterance)
        elif st.utterance:
            # No final or feedback key exists yet for these discarded segments.
            self._cut_before_first[sid] = st.utterance
            if len(self._cut_before_first) > 4096:
                self._cut_before_first.pop(next(iter(self._cut_before_first)))
        self.streams.pop(sid, None)

    def _input(self, sid: str, st: _GState) -> Any:
        """The guard input of the open segment, or None (logged once) when the segment cannot be used."""
        if self.kind == "nbest":
            if st.nbest:
                return st.nbest
            if st.rows and st.vocab_type == "key":
                from fidetype.adapters.kt_semg import KEY_VOCAB
                from fidetype.live.runner import nbest_of_frames

                if st.vocab != list(KEY_VOCAB):
                    self._once(f"keys:{sid}", f"stream {sid}: key frames need the 32-key KT-sEMG vocabulary")
                    return None
                return nbest_of_frames(np.vstack(st.rows), np.asarray(st.times))
            self._once(f"nb:{sid}", f"stream {sid}: an n-best guard needs a final hypothesis or key frames")
            return None
        if not st.rows:
            return None
        if self.guard_vocab is not None and st.vocab != self.guard_vocab:
            self._once(f"vocab:{sid}", f"stream {sid}: the stream vocabulary is not the guard's vocabulary")
            return None
        return np.vstack(st.rows)

    def _decide(self, sid: str, st: _GState, out: list[Item]) -> None:
        if not st.rows and not st.nbest:
            self.counts["empty_segments"] += 1
            return
        # Even the profile loaded at startup may contain a previous user's update.
        # A corrections-enabled processor has no public fallback decision guard.
        if self.correction_profile is not None and (
                self.correction_channel is None or not self.correction_channel._active_for(sid)):
            st.rows, st.times, st.nbest = [], [], None
            st.utterance += 1
            return
        x = self._input(sid, st)
        timing = {"frame_times": st.times} if self.check_frame_times else {}
        st.rows, st.times, st.nbest = [], [], None
        utt = st.utterance
        st.utterance += 1
        if x is None:
            self.counts["unusable_segments"] += 1
            return
        uid = f"{sid}#{utt}"
        if self.online is not None:
            r, tk = self.online.decide(x, utterance_id=uid, **timing)
            if tk is not None:
                self.tickets[(sid, utt)] = tk
            if self.personal is not None and tk is not None:
                self.personal.monitor.update_score(float(r.p_top1) if math.isfinite(r.p_top1) else -math.inf)
        elif self.personal is not None:
            r = self.personal.decide(x, utterance_id=uid, **timing)
        else:
            r = self.guard.decide(x, utterance_id=uid, **timing)
        if r.event.get("integrity", {}).get("ok", True):
            self.results[(sid, utt)] = r
        for d in (self.tickets, self.results):
            while len(d) > 4096:
                d.pop(next(iter(d)))
        alog = self.guard.audit_log
        if len(alog) > self.audit_keep:
            del alog[: len(alog) - self.audit_keep]
        seq = self.cursors.get(sid, (0, 0))[0]
        self.cursors[sid] = (seq + 1, st.utterance)
        ev = {"type": "trust_decision", "spec_version": DECISION_SPEC_VERSION, **dict(r.event)}
        ev.update(session=sid, seq=seq, utterance=utt, is_final=True, final_attempt=True, config_id=r.config_id)
        ev = mark_complete(ev)  # a COMMIT says if it is full (complete = true) or a prefix (fidetype.commits)
        ev.setdefault("attempt", 1)
        if st.research_only is not None:  # FEP-0010 (TD-15): the audit key input.research_only
            inp = ev.get("input") if isinstance(ev.get("input"), dict) else {}
            ev["input"] = {**inp, "research_only": st.research_only}
        ev, dropped, _ = drop_blank_candidates(ev)  # TD-12
        self.counts["blank_candidates_dropped"] += dropped
        self.counts["decisions"] += 1
        self.counts[{"commit": "commits", "offer": "offers"}.get(r.action, "withholds")] += 1
        self.counts["prefix_commits"] += ev.get("action") == "COMMIT" and ev.get("complete") is False
        if self.correction_channel is not None and self.correction_channel.session == sid:
            self.correction_channel._observe(ev)
        out.append((sid, ev))

    def feedback(self, session: str, utterance: int, truth: str | None) -> None:
        """The user's final text for one decision (None: unknown). Feeds the online controller and the profile."""
        if self.correction_profile is not None:
            channel = self.correction_channel
            if channel is None or not channel._delivering_feedback(session):
                raise ValueError("this profile receives settled feedback through its correction channel")
        key = (session, utterance)
        tk = self.tickets.pop(key, None)
        r = self.results.pop(key, None)
        if tk is not None and self.online is not None:
            self.online.feedback(tk, truth)
        if r is not None and self.personal is not None:
            if self.online is None:
                self.personal.feedback(r, truth)
            else:  # the profile's risk drift test still sees the observed loss
                wrong = r.action == "commit" and truth is not None and _norm_text(r.text) != _norm_text(truth)
                self.personal.monitor.update_loss(float(wrong))

    def _process(self, items: list[Item]) -> list[Item]:
        from fidetype.trust.streaming import StreamEventError, frame_row

        out: list[Item] = []
        for sid, ev in items:
            typ = ev.get("type")
            if typ == STATUS:
                s = ev.get("status")
                st = self.streams.get(sid)
                if s in ("lost", "replaced", "closed"):
                    self._end_corrections(sid)
                if st is not None and s in ("gap", "lost", "replaced"):
                    if st.rows or st.nbest:
                        self.counts["aborted_segments"] += 1
                        st.utterance += 1
                    st.rows, st.times, st.nbest = [], [], None
                    st.skip = s == "gap"
                    if s != "gap":
                        self._retire(sid, st)
                elif st is not None and s == "closed":
                    if (st.rows or st.nbest) and not st.skip:
                        self._decide(sid, st, out)
                    self._retire(sid, st)
                continue
            if typ == "trust_decision":
                continue  # TD-4: decisions are output; an input decision is not passed on
            if self.passthrough:
                out.append((sid, strip_binding_keys(ev)))
            if typ == "header":
                old = self.streams.get(sid)
                if old is not None:
                    self._end_corrections(sid)
                if old is not None and (old.rows or old.nbest):
                    self._decide(sid, old, out)
                st = _GState(ev)
                if old is not None:
                    st.utterance = old.utterance
                else:
                    # A final is keyed by (session, utterance) for every guard.
                    st.utterance = (self.cursors[sid][1] if sid in self.cursors
                                    else self._cut_before_first.pop(sid, 0))
                self.streams[sid] = st
                continue
            st = self.streams.get(sid)
            if st is None:
                if typ == "end":
                    self._end_corrections(sid)
                continue
            if typ == "frame":
                if st.skip:
                    self.counts["skipped_after_gap"] += 1
                    continue
                try:
                    st.rows.append(frame_row(ev, len(st.vocab)))
                    if self.check_frame_times:
                        timestamp = ev.get("t")
                        st.times.append(float(timestamp) if _num(timestamp) else math.nan)
                    else:
                        st.times.append(float(ev["t"]) if _num(ev.get("t")) else float(len(st.times)))
                except (StreamEventError, ValueError, TypeError):
                    self.counts["aborted_segments"] += 1
                    st.rows, st.times, st.nbest, st.skip = [], [], None, True
            elif typ == "hypothesis":
                nb = ev.get("nbest")
                if not st.skip and ev.get("is_final") is True and isinstance(nb, list) and nb:
                    st.nbest = [{k: v for k, v in it.items() if k in ("text", "score", "char_confidences")}
                                for it in nb if isinstance(it, dict) and isinstance(it.get("text"), str)] or None
            elif typ in ("segment_end", "end"):
                if st.skip:
                    st.skip = False
                    st.rows, st.times, st.nbest = [], [], None
                else:
                    self._decide(sid, st, out)
                if typ == "end" and self.correction_profile is not None:
                    self._end_corrections(sid)
                    self._retire(sid, st)
        return out

    def _end_corrections(self, sid: str) -> None:
        channel = self.correction_channel
        if channel is not None and channel.session == sid:
            channel._retire()

    def finish(self) -> list[Item]:
        if self.correction_channel is not None:
            self.correction_channel._retire()
        for st in self.streams.values():
            if st.rows or st.nbest:
                self.counts["aborted_segments"] += 1  # stopped inside a segment: no decision
        self.streams.clear()
        return []

    def stats(self) -> dict[str, Any]:
        s = {**super().stats(), "config_id": self.config_id, "input_kind": self.kind,
             "online": None if self.online is None else self.online.method,
             "profile": self.personal is not None or self.correction_profile is not None, "sessions": len(self.cursors)}
        if self.online is not None:
            thr = self.online.threshold
            s["online_threshold"] = thr if math.isfinite(thr) else None
        return s

