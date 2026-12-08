"""Where the typing page gets its decisions from.

Each source has ``name``, ``describe()`` and ``run(session, stop)``. The
server runs ``run`` in a thread; it adds decisions to the
:class:`~fidetype.typing_ui.session.TypingSession` until the input ends or
``stop`` is set.

- :class:`DemoSource`: made-up sentences and made-up decoder output (no
  signal, no data files). The trust guard is real: a prefix guard that is
  calibrated on made-up utterances when the source starts (about 5 s). It
  shows every kind of decision: full commits, prefix commits, offers and
  abstentions.
- :class:`DecisionLogSource`: a decision log (JSON Lines of
  ``trust_decision`` events), for example ``fidetype live
  --decisions-out``. With ``follow`` it waits for new lines, like
  ``tail -f``.
- :class:`CollectorSource`: decisions from the collector's loopback WebSocket exporter.
- :class:`StreamSource`: an NTS input stream file through a saved trust
  guard (the same rules as the collector's ``guard`` processor).
- :class:`LiveSource`: the ``fidetype live`` decoder (synthetic signal,
  LSL, BrainFlow or a recording file) with its model and trust guard.
"""

from __future__ import annotations

import json
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from fidetype.commits import mark_complete
from fidetype.typing_ui.session import TypingSession

__all__ = ["DemoSource", "DecisionLogSource", "CollectorSource", "StreamSource", "LiveSource", "demo_guard", "demo_nbest"]


def _sleep(stop: threading.Event, seconds: float) -> bool:
    """Sleep up to ``seconds``; True if ``stop`` was set."""
    return stop.wait(seconds) if seconds > 0 else stop.is_set()


# ---------------------------------------------------------------------------
# demo: made-up decoder output, real prefix guard
# ---------------------------------------------------------------------------

#: The made-up sentences of the demo (short requests, as an AAC user may type them).
DEMO_PHRASES = ("yes please", "thank you", "i am thirsty", "call my wife", "turn on the light", "i need help",
                "open the window", "good morning", "how are you", "more water please")
_DEMO_WORDS = sorted({w for p in DEMO_PHRASES for w in p.split()})


def demo_nbest(text: str, rng: np.random.Generator) -> list[tuple[str, float]]:
    """A made-up 4-best list for ``text``: the truth first or not, with a random noise level.

    Half of the lists have a competitor that differs only in the last word,
    so that a prefix guard has a reason to commit only the first words.
    """
    noise = rng.uniform(0.0, 1.0)
    others = [p for p in DEMO_PHRASES if p != text]
    cands = [text] + [str(p) for p in rng.choice(others, size=3, replace=False)]
    if rng.random() < 0.5:
        w = text.split()
        w[-1] = str(rng.choice([x for x in _DEMO_WORDS if x != w[-1]]))
        cands[1] = " ".join(w)
    gap = 6.0 * (1.0 - noise)
    scores = [0.0] + [float(-gap * rng.uniform(0.5, 1.5)) for _ in range(3)]
    if rng.random() < 0.3 * noise:
        scores[1] = 0.5
    order = np.argsort(scores)[::-1]
    return [(cands[i], scores[i]) for i in order]


def _demo_noise(rng: np.random.Generator) -> list[tuple[str, float]]:
    """A made-up n-best list with no signal: four unrelated sentences with almost equal scores."""
    return [(str(p), float(-rng.uniform(0.0, 0.5))) for p in rng.choice(DEMO_PHRASES, size=4, replace=False)]


def demo_guard(n: int = 300, seed: int = 0) -> Any:
    """The demo's prefix guard: calibrated on ``n`` made-up n-best lists (deterministic for ``seed``)."""
    import fidetype.trust as ft

    rng = np.random.default_rng(seed)
    texts = [str(rng.choice(DEMO_PHRASES)) for _ in range(n)]
    xs = [demo_nbest(t, rng) for t in texts]
    nulls = [_demo_noise(rng) for _ in range(60)]
    return ft.calibrate(xs, texts, null_inputs=nulls, null_trials=60, decoder_name="typing-ui-demo",
                        modality="emg", confidence="learned", commit_unit="prefix")


class DemoSource:
    """Made-up utterances through a real prefix guard (module docstring)."""

    name = "demo"
    pausable = True
    #: A replay or made-up input cannot react to a check prompt (no check items; docs/typing-ui.md).
    reacts_to_prompts = False

    def __init__(self, utterances: int = 12, seed: int = 7, speed: float = 1.0, loop: bool = False,
                 null_every: int = 5, *, log: Callable[[str], None] | None = None) -> None:
        self.utterances = int(utterances)
        self.seed = int(seed)
        self.speed = float(speed)
        self.loop = bool(loop)
        self.null_every = int(null_every)
        self.guard: Any = None
        self.log = log or (lambda m: None)

    def describe(self) -> str:
        return ("Demo: made-up sentences and made-up decoder output, no real signal. The trust guard is real "
                "(calibrated on made-up data when the page starts).")

    def _wait(self, session: TypingSession, stop: threading.Event, seconds: float) -> bool:
        session.wait_while_paused(stop)
        return _sleep(stop, seconds / self.speed if self.speed > 0 else 0.0)

    def run(self, session: TypingSession, stop: threading.Event) -> None:
        from fidetype.typing_ui.feedback import FeedbackWriter
        from fidetype.writer import StreamWriter, new_recording_id, stream_meta

        if not isinstance(session.feedback, FeedbackWriter):
            self._run(session, stop)
            return
        feedback = session.feedback.path
        meta = stream_meta(modality="emg", decoder_name="typing-ui-demo", decoder_version="1", stream_id=new_recording_id(),
                           extra={"fidetype.synthetic": True})
        # A feedback file can span runs. Give each run its own stream even if it repeats the same seed.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", delete=False,
                                         dir=feedback.parent, prefix="ft-", suffix=".demo.nts.jsonl") as f:
            with StreamWriter(f, vocab=[], blank_id=None, source="typing-ui-demo", meta=meta) as writer:
                self.log(f"demo scores for the feedback join: {f.name}")
                self._run(session, stop, writer, meta["stream.id"])

    def _run(self, session: TypingSession, stop: threading.Event, writer=None, stream_id: str | None = None) -> None:
        from fidetype.typing_ui.feedback_join import hypothesis_sha256
        from fidetype.writer import hypothesis_event

        session.set_source(self.name, "preparing", "Calibrating the demo trust guard (a few seconds) ...")
        if self.guard is None:
            self.guard = demo_guard()
        session.set_source(self.name, "running", self.describe())
        rng = np.random.default_rng(self.seed)
        i = 0
        while not stop.is_set() and (self.loop or i < self.utterances):
            null = self.null_every > 0 and i % self.null_every == self.null_every - 1
            if not null:
                x = demo_nbest(str(rng.choice(DEMO_PHRASES)), rng)
            elif (i // self.null_every) % 2 == 0:
                x = _demo_noise(rng)  # no signal, four unrelated guesses: the guard offers or refuses
            else:
                x = [("", 0.0)]  # no signal and no text: the guard refuses (withhold)
            # the decoder's guesses while the user "types": shown, never typed
            for k in (1, 3):
                session.set_candidates([t for t, _ in x[:k] if t])
                if self._wait(session, stop, 0.7):
                    return
            utterance = f"demo-{i}"
            if writer is None:
                r = self.guard.decide(x, utterance_id=utterance)
            else:
                hypothesis = hypothesis_event(x, id=utterance, is_final=True)
                writer.write_hypothesis(hypothesis)
                ref = {"hypothesis_id": utterance, "hypothesis_sha256": hypothesis_sha256(hypothesis),
                       "stream_id": stream_id, "stream_id_kind": "recording"}
                r = self.guard.decide(x, utterance_id=utterance, input_ref=ref)
            session.add_decision(mark_complete(r.event), reason=r.reason)
            i += 1
            if self._wait(session, stop, 1.4):
                return
        session.set_candidates([])
        session.set_source(self.name, "finished", f"{self.describe()} {i} utterances done.")


# ---------------------------------------------------------------------------
# decision log replay
# ---------------------------------------------------------------------------


class DecisionLogSource:
    """Replay a decision log; ``follow``: then wait for new lines (module docstring)."""

    name = "decision log"
    pausable = True
    #: A replay or made-up input cannot react to a check prompt (no check items; docs/typing-ui.md).
    reacts_to_prompts = False

    def __init__(self, path: str | Path, interval_s: float = 1.5, speed: float = 1.0, follow: bool = False,
                 poll_s: float = 0.25) -> None:
        self.path = Path(path)
        self.interval_s = float(interval_s)
        self.speed = float(speed)
        self.follow = bool(follow)
        self.poll_s = float(poll_s)
        self.bad_lines = 0

    def describe(self) -> str:
        return f"Decision log {self.path.name}" + (" (following new lines)" if self.follow else "")

    def _line(self, session: TypingSession, line: str) -> bool:
        """Add one line; True if it was a final decision."""
        if not line.strip():
            return False
        try:
            ev = json.loads(line)
        except ValueError:
            self.bad_lines += 1
            return False
        if not isinstance(ev, dict) or ev.get("type") != "trust_decision":
            return False
        return session.add_decision(ev) is not None

    def run(self, session: TypingSession, stop: threading.Event) -> None:
        session.set_source(self.name, "running", self.describe())
        wait = self.interval_s / self.speed if self.speed > 0 else 0.0
        n = 0
        with self.path.open("r", encoding="utf-8") as f:
            buf = ""
            while not stop.is_set():
                chunk = f.readline()
                if not chunk:
                    if not self.follow:
                        break
                    if _sleep(stop, self.poll_s):
                        return
                    continue
                buf += chunk
                if not buf.endswith("\n") and self.follow:
                    continue  # a line that the writer has not finished yet
                line, buf = buf, ""
                session.wait_while_paused(stop)
                if self._line(session, line):
                    n += 1
                    if _sleep(stop, wait):
                        return
            if buf and not stop.is_set() and self._line(session, buf):
                n += 1
        extra = f"; {self.bad_lines} lines were not JSON" if self.bad_lines else ""
        session.set_source(self.name, "finished", f"{self.describe()}: {n} decisions{extra}.")


# ---------------------------------------------------------------------------
# Collector WebSocket decisions
# ---------------------------------------------------------------------------


class _CollectorSession:
    """Send the existing decisions subscriber's events and connection status to the typing page."""

    def __init__(self, session: TypingSession) -> None:
        self.session = session

    def offer(self, event: dict[str, Any]) -> None:
        self.session.add_decision(event)

    def set_source_status(self, status: str) -> None:
        if status == "connected":
            self.session.set_source(status="running", detail="Connected to the collector.")
        else:
            self.session.set_source(status="starting", detail="Waiting for the collector to reconnect.")

    def bad_input(self) -> None:
        self.session.set_source(detail="Skipped an invalid collector message.")


class CollectorSource:
    name = "collector"
    pausable = False
    reacts_to_prompts = False  # The channel can carry a replay.

    def __init__(self, port: int) -> None:
        from fidetype.adapters.ws import PATH_DECISIONS

        self.url = f"ws://127.0.0.1:{port}{PATH_DECISIONS}"

    def describe(self) -> str:
        return f"Collector decisions from {self.url}"

    def run(self, session: TypingSession, stop: threading.Event) -> None:
        from fidetype.aac_bridge.sources import DecisionsWebSocketSource

        session.set_source(self.name, "starting", self.describe())
        subscriber = DecisionsWebSocketSource(self.url, log=lambda message: session.set_source(detail=message))
        subscriber.run(_CollectorSession(session), stop)


# ---------------------------------------------------------------------------
# NTS input stream through a saved guard
# ---------------------------------------------------------------------------


def _nbest_texts(ev: dict[str, Any]) -> list[str]:
    nb = ev.get("nbest")
    if not isinstance(nb, list):
        return []
    return [it["text"] for it in nb if isinstance(it, dict) and isinstance(it.get("text"), str)]


class StreamSource:
    """An NTS input stream file through a saved trust guard (module docstring).

    The decoder's hypotheses in the stream (final or not) are shown as
    uncommitted guesses until the guard decides. ``speed``: 1 = the
    stream's own time (key ``t``), 0 = as fast as possible.
    """

    name = "stream"
    pausable = True
    #: A replay or made-up input cannot react to a check prompt (no check items; docs/typing-ui.md).
    reacts_to_prompts = False

    def __init__(self, path: str | Path, guard: Any, speed: float = 1.0, max_wait_s: float = 3.0) -> None:
        self.path = Path(path)
        self.guard_spec = guard
        self.speed = float(speed)
        self.max_wait_s = float(max_wait_s)
        self.log: list[str] = []

    def describe(self) -> str:
        return f"Stream {self.path.name} through the trust guard"

    def _guard(self) -> Any:
        if not isinstance(self.guard_spec, (str, Path)):
            return self.guard_spec
        import fidetype.trust as ft

        return ft.load(self.guard_spec, audit_text=False)

    def run(self, session: TypingSession, stop: threading.Event) -> None:
        from fidetype.api import open_stream
        from fidetype.collector.processors import GuardProcessor
        from fidetype.collector.receivers import status

        session.set_source(self.name, "preparing", f"Loading the trust guard for {self.path.name} ...")
        proc = GuardProcessor("typing-ui", self.log.append, guard=self._guard())
        session.set_source(self.name, "running", f"{self.describe()} {proc.config_id}")
        sid = self.path.stem
        t_stream0: float | None = None
        t_wall0 = time.monotonic()
        n = 0

        def emit(items: list[Any]) -> None:
            nonlocal n
            for s, ev in items:
                if ev.get("type") != "trust_decision":
                    continue
                r = proc.results.get((s, ev.get("utterance")))
                session.add_decision(ev, reason=getattr(r, "reason", None))
                n += 1

        for ev in open_stream(self.path):
            if stop.is_set():
                return
            t = ev.get("t")
            if self.speed > 0 and isinstance(t, (int, float)) and not isinstance(t, bool):
                if t_stream0 is None:
                    t_stream0, t_wall0 = float(t), time.monotonic()
                due = t_wall0 + (float(t) - t_stream0) / self.speed
                if _sleep(stop, min(self.max_wait_s, due - time.monotonic())):
                    return
            if session.paused:
                paused_at = time.monotonic()
                session.wait_while_paused(stop)
                t_wall0 += time.monotonic() - paused_at
            if ev.get("type") == "hypothesis":
                session.set_candidates(_nbest_texts(ev))
            emit(proc.process([(sid, ev)]))
        emit(proc.process([status(sid, "closed")]))
        session.set_candidates([])
        notes = f" Notes: {'; '.join(self.log[:3])}" if self.log else ""
        session.set_source(self.name, "finished", f"{self.describe()}: {n} decisions.{notes}")


# ---------------------------------------------------------------------------
# fidetype live
# ---------------------------------------------------------------------------


class _StoppableSource:
    """A live source whose ``poll`` returns None (end) once ``stop`` is set."""

    def __init__(self, src: Any, stop: threading.Event) -> None:
        self._src = src
        self._stop = stop

    def __getattr__(self, name: str) -> Any:
        return getattr(self._src, name)

    def poll(self, timeout: float) -> Any:
        return None if self._stop.is_set() else self._src.poll(timeout)


class LiveSource:
    """The ``fidetype live`` decoder: ``argv`` are ``fidetype live`` options (``--source``, ``--model``, ...).

    ``--out FILE`` writes the NTS input stream (with the decoder's scored
    n-best lists) and the decision log (``--decisions-out FILE``; default
    with ``--out S.jsonl``: ``S.decisions.jsonl``; ``none`` turns it off),
    as with ``fidetype live``. Keep the stream if you save feedback: the
    feedback join (:mod:`fidetype.typing_ui.feedback_join`) finds each
    decision's scores in it. Other output options (``--publish``, ...) are not used
    here. A live signal cannot wait, so this source cannot be paused.
    """

    name = "live"
    pausable = False
    #: These transports can carry live input. An LSL outlet can also carry a recording.
    REACTIVE = ("lsl", "brainflow")

    def __init__(self, argv: Sequence[str] = (), log: Callable[[str], None] | None = None) -> None:
        self.argv = list(argv)
        self.log = log or (lambda m: None)

    @property
    def reacts_to_prompts(self) -> bool:
        """True if the ``--source`` can react to a check prompt (:data:`REACTIVE`)."""
        from fidetype.live.__main__ import _run_parser

        try:
            return _run_parser().parse_args(self.argv).source in self.REACTIVE
        except SystemExit:
            return False

    def describe(self) -> str:
        return "Live decode: " + (" ".join(self.argv) if self.argv else "--source synthetic")

    def run(self, session: TypingSession, stop: threading.Event) -> None:
        import fidetype.trust as ft
        from fidetype.live.__main__ import _open_source, _run_parser, decisions_path
        from fidetype.live.model import load_model, resolve_asset
        from fidetype.live.runner import LiveDecoder, make_writer
        from fidetype.live.synthetic import KEYPRESS

        a = _run_parser().parse_args(self.argv)
        if a.source == "lsl":
            session.untrusted_checks("LSL can carry a recording replayed with current timestamps")
        session.set_source(self.name, "preparing", f"Opening the {a.source} source ...")
        model = load_model(a.model)
        gspec = a.guard or (a.model if str(a.model).startswith("builtin:") else None)
        if gspec is None:
            raise ValueError("give --guard (a trust guard JSON calibrated for this model)")
        guard = ft.load(resolve_asset(gspec, ".guard.json"), audit_text=False)
        if a.source == "file" and not a.path:
            raise ValueError("--source file needs --path FILE")
        src = _open_source(a)
        timing = a.timing or ("fixed" if a.source == "brainflow" else model.timing)
        if a.source == "file" and not a.timing and timing == "markers" and \
                not any(m == KEYPRESS for _, m in (getattr(src, "markers", None) or [])):
            timing = "fixed"
        detector = None
        if timing == "detect":
            from fidetype.live.onset import load_onset

            detector = load_onset(a.onset or model.card.get("onset") or "envelope", model.sample_rate,
                                  model.channels)
        info = src.info
        dec_out = decisions_path(a.out, a.decisions_out)  # as `fidetype live`: S.decisions.jsonl by default
        writer = make_writer(a.out, model, info, guard, a.source, timing, dec_out) if a.out else None
        try:
            dec = LiveDecoder(model, guard, _StoppableSource(src, stop), timing=timing, hop_s=a.hop,
                              segment_s=a.segment_s, detector=detector, writer=writer,
                              offer_ranking=session.offer_ranking,
                              on_preview=lambda guess: session.set_candidates([guess]),
                              on_decision=lambda d: session.add_decision(d.event, reason=d.reason))
            session.set_source(self.name, "running", f"{self.describe()} (source {info['name']}, model "
                                                     f"{model.name}, guard {guard.config_id})")
            st = dec.run(duration_s=a.duration, max_decisions=a.max_decisions)
        finally:
            if writer is not None:
                writer.close()
        session.set_source(self.name, "finished",
                           f"{self.describe()}: stopped ({st.stop_reason}), {st.decisions} decisions.")
