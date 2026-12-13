"""Native, pull-driven P4 sources. Hardware acquisition is deferred until start().

Raw sources need a matching local Fidetype live key-window model. The receiver
emits decoder input events; the collector's own trust processor decides. A gap
or early stop cuts the subscription, without flushing a partial segment.

Binding: validate_device(adapter, options) at config check, then construct
DeviceReceiver(name, adapter, log, options=options, base_dir=config.base_dir,
stream_id=optional_id). Relative paths are resolved against the config directory.
One receiver opens one stream. File replay supports speed=0 (unpaced, default)
or a positive multiple of the source clock. Raw acquisition uses fixed windows
and segment_s; raw samples and label/keypress annotations never become text.
BCI2000 accepts loopback P3Speller selections, and has no transport end marker.
"""

import io
import json
import math
import select
import socket
import time
from collections import Counter, deque
from contextlib import ExitStack, suppress
from decimal import Decimal, InvalidOperation
from pathlib import Path

import numpy as np

from fidetype import __version__
from fidetype.adapters import registry
from fidetype.collector.config import ConfigError
from fidetype.collector.receivers import STATUS, Receiver, status
from fidetype.live.runner import LiveDecoder, hypothesis_record
from fidetype.writer import MODALITIES, StreamWriter, stream_meta


_PROFILES = {"consumer-devices-brainflow": "brainflow", "consumer-devices-lsl": "lsl"}
_BOARD_CONNECTION = {"serial_port", "mac_address", "ip_address", "ip_port", "serial_number", "other"}
_EMG = {"kt-semg", "toronto-semg", "emg2qwerty"}
_RAW = {"brainflow", "openvibe-lsl", "lsl-signal-source", "mne-raw", "synthetic-typist", *_PROFILES, *_EMG}
_OPTIONS = {
    "brainflow": {"board_id", "kind", *_BOARD_CONNECTION},
    "consumer-devices-brainflow": {"profile", *_BOARD_CONNECTION},
    "consumer-devices-lsl": {"profile", "stream_name"},
    "openvibe-lsl": {"stream_name"},
    "lsl-signal-source": {"stream_name"},
    "mne-raw": {"path"},
    "synthetic-typist": set(),
    "bci2000-speller": {"port", "decoder_version"},
    "b2t25": {"path", "trial"},
    "willett-handwriting": {"path", "trial"},
    **{name: {"path"} for name in _EMG},
    "spanishbcbl-meg": {"path", "subject", "session", "frame_period_s", "run_name", "checkpoint"},
}


def validate_device(adapter, options):
    """Validate a device receiver without opening files, resolving outlets or starting a board."""
    if not isinstance(adapter, str) or not isinstance(options, dict):
        raise ConfigError("device receiver needs an adapter id and an options table")
    entries = {row["id"]: row for row in registry.collect() if row["status"] != "planned"}
    file_reader = adapter in entries and entries[adapter]["kind"] == "file-reader"
    if adapter not in entries or (not file_reader and adapter not in _OPTIONS):
        raise ConfigError(f"unsupported collector device adapter: {adapter!r}")
    required = {"path"} if file_reader else _OPTIONS[adapter] - (_BOARD_CONNECTION | {"kind"})
    allowed = set(required) if file_reader else set(_OPTIONS[adapter])
    if adapter in _PROFILES:
        required = {"profile"}
    if file_reader or adapter in _RAW:
        required = required | {"model", "segment_s"}
        allowed.update(required)
    if "path" in required or adapter == "synthetic-typist":
        allowed.add("speed")
    if required - options.keys() or options.keys() - allowed:
        raise ConfigError(f"{adapter}: required options {sorted(required)}, allowed options {sorted(allowed)}")
    for key, val in options.items():
        if key == "speed":
            ok = type(val) in (int, float) and math.isfinite(val) and val >= 0
        elif key in ("segment_s", "frame_period_s"):
            ok = type(val) in (int, float) and math.isfinite(val) and val > 0
        elif key in ("port", "ip_port", "board_id", "trial"):
            ok = type(val) is int
            if key in ("port", "ip_port"):
                ok = ok and 0 <= val <= 65535
            if key == "trial":
                ok = ok and val >= 0
        else:
            ok = isinstance(val, str) and bool(val.strip())
        if not ok:
            raise ConfigError(f"{adapter}: invalid {key}")
    if adapter in _PROFILES:
        from fidetype.devices.profiles import get_profile

        try:
            profile = get_profile(options["profile"])
        except KeyError as exc:
            raise ConfigError("unknown device profile") from exc
        if not profile.reachable or profile.path != _PROFILES[adapter]:
            raise ConfigError("device profile unavailable for this acquisition path")
    return entries[adapter]


def _check_cyton_packets(path):
    """Check the raw index before the GUI reader casts it to int and infers its stride."""
    strides = {"Cyton": 1, "OpenBCI_GUI$BoardCytonSerial": 1,
               "Cyton+Daisy": 2, "OpenBCI_GUI$BoardCytonSerialDaisy": 2}
    board = columns = previous = None
    steps = Counter()
    with path.open(encoding="utf-8", errors="replace") as source:
        for line in source:
            if line.startswith("%"):
                key, _, value = line.partition("=")
                if key.strip("% \t") == "Board":
                    if board is not None:
                        raise ValueError("duplicate OpenBCI board declaration")
                    board = value.strip()
                continue
            if not line.strip():
                continue
            fields = [field.strip() for field in line.split(",")]
            if columns is None:
                columns = fields
                if columns.count("Sample Index") != 1:
                    raise ValueError("expected one OpenBCI Sample Index")
                index = columns.index("Sample Index")
                continue
            if len(fields) != len(columns):
                raise ValueError("incomplete OpenBCI row")
            if previous is None and "Timestamp" in columns:
                if not math.isfinite(float(fields[columns.index("Timestamp")])):
                    raise ValueError("invalid initial OpenBCI timestamp")
            try:
                value = Decimal(fields[index])
            except InvalidOperation:
                raise ValueError("invalid OpenBCI packet counter") from None
            if not value.is_finite() or not 0 <= value <= 255 or value != int(value):
                raise ValueError("invalid OpenBCI packet counter")
            current = int(value)
            if previous is not None:
                steps[(current - previous) % 256] += 1
            previous = current
    stride = strides.get(board)
    if stride is None or previous is None:
        raise ValueError("expected packet evidence from a declared Cyton or Cyton+Daisy board")
    # Isolated drops retain the native reader's gap signal. A tie or a different
    # dominant step means its inferred clock cannot be used for this board.
    if any(count >= steps[stride] for step, count in steps.items() if step != stride):
        raise ValueError("packet stride conflicts with declared OpenBCI board")


def _lsl_meta(description):
    """Only licence declarations cross from an untrusted inlet description to NTS."""
    from fidetype.trust.licence import licence_meta

    if "data.licence" not in description and "data.research_only" not in description:
        return {}
    flag = str(description.get("data.research_only", False)).lower()
    if flag not in ("true", "false"):
        raise ValueError("invalid research-only declaration on the LSL source")
    return licence_meta(description.get("data.licence"), research_only=flag == "true")


class _InputDecoder(LiveDecoder):
    """Expose the native collect-mode n-best at its boundary, before any trust decision."""

    def _decide(self, t_end):
        super()._decide(t_end)
        if self.collected:
            candidates, start, last = self.collected.pop()
            self.writer.write_hypothesis(hypothesis_record(candidates, f"u{self.stats.decisions - 1}", start, last))
            self.writer.segment_end(max(t_end, self._last_frame_t))

    def finish_input(self):
        self._due_frames()
        self._due_segments(final=True)

    def feed_samples(self, chunk):
        from fidetype.live.sources import Chunk

        times = np.asarray(chunk.times)
        if (len(times) != len(chunk.samples) or not np.all(np.isfinite(times))
                or np.any(np.diff(times) <= 0) or (len(times) and times[0] <= self.t_now)
                or not np.all(np.isfinite(chunk.samples))):
            raise ValueError("invalid device sample chunk")
        # Drain large hardware polls before the finite feature window evicts undecoded samples.
        block = max(1, self.cap // 2)
        start = 0
        while start < len(times):
            # Let the native decoder close each due segment before it sees later frames.
            boundary = self.next_seg if self.next_seg is not None else float(times[start]) + self.segment_s
            due = np.searchsorted(times, boundary + self.model.post_s, side="left")
            stop = min(start + block, int(due) + 1, len(times))
            self.feed(Chunk(chunk.samples[start:stop], times[start:stop]))
            self.stats.frame_ms.clear()
            self.stats.frame_added_ms.clear()
            start = stop


class _WristSession:
    """Read only the current EMG chunk, keeping the recording's original relative clock."""

    def __init__(self, session):
        from fidetype.adapters import emg2qwerty as emg
        from fidetype.trust.licence import licence_meta

        self.session = session
        self.position = 0
        self.info = {"channels": emg.N_CHANNELS, "sample_rate": emg.SAMPLE_RATE_HZ, "modality": "emg",
                     "meta": licence_meta(emg.LICENCE)}

    def start(self):
        pass

    def poll(self, timeout):
        from fidetype.live.sources import Chunk

        lo = self.position
        if lo == self.session.n_samples:
            return None
        hi = min(lo + 256, self.session.n_samples)
        times = self.session.times
        # Each wrist channel shares the same acquisition clock. Do not decode across missing samples.
        if np.any(np.diff(times[max(0, lo - 1):hi]) * self.info["sample_rate"] >= 1.5):
            raise ValueError("discontinuous wrist recording")
        self.position = hi
        return Chunk(self.session.read_emg(lo, hi), times[lo:hi] - self.session.t0)

    def close(self):
        self.session.close()


class DeviceReceiver(Receiver):
    type = "device"

    def __init__(self, name, adapter, log, *, options, base_dir, stream_id=None):
        super().__init__(name, log)
        if stream_id is not None and (not isinstance(stream_id, str) or not stream_id.strip()):
            raise ConfigError("device stream_id must be a nonempty string")
        self.entry = validate_device(adapter, options)
        self.adapter = adapter
        self.options = dict(options)
        self.base = Path(base_dir)
        self.sid = stream_id or f"{name}-0"
        self.resources = ExitStack()
        self.buffer = io.StringIO()
        self.pending = deque()
        self.first_t = None
        self.wall_start = None
        self.source = self.decoder = self.writer = self.events = self.sock = None
        self.counts["cut_streams"] = 0

    def _open_raw(self):
        from fidetype.live import sources

        o = self.options
        if self.adapter in _PROFILES:
            from fidetype.devices.connect import open_source

            connect = {k: o[k] for k in _BOARD_CONNECTION | {"stream_name"} if k in o}
            return open_source(o["profile"], trial_s=0, **connect)
        if self.entry["kind"] == "file-reader":
            path = self.base / o["path"]
            if self.adapter == "openbci-gui":
                _check_cyton_packets(path)
            _, source = registry.open_file_source(path, self.adapter, speed=0)
            return source
        if self.adapter in _EMG:
            from fidetype.adapters import emg2qwerty, kt_semg, toronto_semg
            from fidetype.trust.licence import licence_meta

            path = self.base / o["path"]
            if self.adapter == "emg2qwerty":
                return _WristSession(emg2qwerty.Session(path))
            if self.adapter == "kt-semg":
                recording = kt_semg.read_emg_csv(path)
                return sources.ArraySource(recording.emg, recording.sample_rate, speed=0, modality="emg",
                                           meta=licence_meta(kt_semg.LICENCE))
            recording = toronto_semg.read_rhd(path)
            if np.any(np.diff(recording.timestamps) != 1):
                raise ValueError("discontinuous amplifier sample counters")
            return sources.ArraySource(recording.amplifier_uv.T, recording.sample_rate, speed=0,
                                       t0=recording.t0_s, modality="emg", meta=licence_meta(toronto_semg.LICENCE))
        if self.adapter == "mne-raw":
            from mne.io import read_raw_fif
            from fidetype.adapters.mne_raw import MNERawSource

            raw = read_raw_fif(self.base / o["path"], preload=False, verbose=False)
            self.resources.callback(raw.close)
            return MNERawSource(raw)
        if self.adapter == "brainflow":
            connect = {k: o[k] for k in _BOARD_CONNECTION if k in o}
            return sources.BrainFlowSource(o["board_id"], kind=o.get("kind", "eeg"), trial_s=0, **connect)
        if self.adapter == "synthetic-typist":
            return sources.SyntheticSource(n_utterances=1, speed=0)
        return sources.LSLSource(name=o["stream_name"], markers="none", max_reconnects=0)

    def _open_trial(self):
        from fidetype.demo import stream_events

        path = self.base / self.options["path"]
        if self.adapter == "b2t25":
            from fidetype.adapters import b2t25

            stream = b2t25.trial_stream(b2t25.load_copytask(path)[self.options["trial"]])
        elif self.adapter == "spanishbcbl-meg":
            from fidetype.adapters import spanishbcbl_meg as meg

            logits = np.load(path, allow_pickle=False, mmap_mode="r")
            if not isinstance(logits, np.ndarray):
                logits.close()
                raise ValueError("expected one NPY matrix of SpanishBCBL decoder log probabilities")
            opts = {k: self.options[k] for k in ("frame_period_s", "subject", "session", "run_name", "checkpoint")}
            stream = meg.segment_stream(logits, **opts)
        else:
            from fidetype.adapters import willett_handwriting as wh

            session = wh.load_sentences(path)
            index = self.options["trial"]
            if index not in session.closed_loop_trials():
                raise ValueError("expected an included, closed-loop handwriting trial")
            stream = wh.trial_stream(session, index)
        stream.validate()
        events = stream_events(stream)
        header = next(events)
        if stream.latency is not None:
            header["latency"] = stream.latency
        self.events = events
        self.buffer.write(json.dumps(header, allow_nan=False) + "\n")

    def start(self):
        if self.counts["streams"] or self.done:
            raise RuntimeError("device receiver already started or stopped")
        o = self.options
        try:
            if self.adapter == "bci2000-speller":
                self.sock = self.resources.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
                self.sock.bind(("127.0.0.1", o["port"]))
                self.sock.setblocking(False)
                meta = stream_meta(modality="eeg", language="und", decoder_name="BCI2000 P3SpellerTask",
                                   decoder_version=o["decoder_version"], stream_id="auto",
                                   adapter_name=self.adapter, adapter_version=__version__)
                self.writer = StreamWriter(self.buffer, vocab=[], blank_id=None, source="BCI2000 P3Speller", meta=meta)
            elif self.adapter in ("b2t25", "willett-handwriting", "spanishbcbl-meg"):
                self._open_trial()
            else:
                from fidetype.adapters.kt_semg import KEY_VOCAB
                from fidetype.live.model import load_model

                model = load_model(o["model"] if o["model"].startswith("builtin:") else self.base / o["model"])
                if not (math.isfinite(model.hop_s) and model.hop_s > 0 and model.sample_rate > 0
                        and math.isfinite(model.sample_rate) and model.pre_s >= 0 and model.post_s >= 0):
                    raise ConfigError("invalid device model clock")
                warning = model.preprocessing_warning(None)
                if warning:
                    self.log(warning)
                self.source = self._open_raw()
                self.resources.callback(self.source.close)
                info = self.source.info
                if self.adapter in ("openvibe-lsl", "lsl-signal-source", "consumer-devices-lsl"):
                    if info["modality"] not in MODALITIES:
                        raise ValueError("invalid LSL modality")
                    extra = _lsl_meta(self.source.inlet.info().fidetype)
                    if self.adapter == "consumer-devices-lsl":
                        extra["fidetype.device_profile"] = o["profile"]
                else:
                    extra = dict(info.get("meta", {}))
                if o["segment_s"] < 1 / model.sample_rate:
                    raise ConfigError("device segment must span at least one sample")
                meta = stream_meta(modality=info["modality"], decoder_name=model.name, decoder_version=model.version,
                                   lookahead_s=model.post_s, weights_sha256=model.weights_sha256, stream_id="auto",
                                   adapter_name=self.adapter, adapter_version=__version__, extra=extra)
                self.writer = StreamWriter(self.buffer, vocab=list(KEY_VOCAB), vocab_type="key", blank_id=None,
                                           source=self.adapter, meta=meta, latency=model.post_s)
                self.decoder = _InputDecoder(model, None, self.source, timing="fixed", segment_s=o["segment_s"],
                                             buffer_s=max(10., 2 * (model.pre_s + model.post_s + model.hop_s)),
                                             writer=self.writer)
                try:
                    self.source.start()
                except Exception:
                    if self.adapter in ("brainflow", "consumer-devices-brainflow"):
                        # prepare_session may have succeeded before start_stream failed.
                        with suppress(Exception):
                            self.source.bridge.board.release_session()
                    raise
        except ImportError as exc:
            self._close_source()
            raise ConfigError(f"{self.adapter}: required adapter dependency unavailable") from exc
        except (IndexError, KeyError, ValueError) as exc:
            self._close_source()
            raise ConfigError(f"{self.adapter}: invalid device input or configuration") from exc
        except Exception:
            self._close_source()
            raise
        self.counts["streams"] = 1

    def _drain(self):
        rows = [(self.sid, json.loads(line)) for line in self.buffer.getvalue().split("\n") if line]
        self.buffer.seek(0)
        self.buffer.truncate()
        return rows

    def _close_source(self):
        try:
            self.resources.close()
        finally:
            self.events = self.decoder = self.source = self.writer = None

    def _poll_source(self, timeout):
        if self.buffer.tell():
            return self._drain()
        try:
            if self.sock is not None:
                from fidetype.toolkit_inputs.bci2000 import selection

                if select.select([self.sock], [], [], max(0, timeout))[0]:
                    text = selection(self.sock.recv(65535))
                    if text is not None:
                        self.writer.hypothesis([text], is_final=True, score_semantics="none")
                        self.writer.segment_end(unit="utterance")
                return self._drain()
            if self.events is not None:
                event = next(self.events, None)
                if event is not None:
                    return [(self.sid, event)]
                self.buffer.write('{"type":"end"}\n')
            else:
                chunk = self.source.poll(timeout)
                if self.adapter in ("brainflow", "consumer-devices-brainflow") and self.source.bridge.stats.jumps:
                    return self.finish()
                if chunk is not None:
                    if chunk.lost or chunk.gap is not None:
                        return self.finish()
                    self.decoder.feed_samples(chunk)
                    return self._drain()
                if getattr(self.source, "stop_reason", ""):
                    return self.finish()
                self.decoder.finish_input()
                self.writer.end()
            self._close_source()
            rows = self._drain()
        except Exception:
            # A decoder or acquisition failure can follow a partial chunk. Never flush it as a final segment.
            return self.finish()
        return [*rows, status(self.sid, "closed")]

    def poll(self, timeout):
        if self.done:
            return []
        deadline = time.monotonic() + max(0, timeout)
        if not self.pending:
            self.pending.extend(self._poll_source(max(0, timeout)))
        rows = []
        speed = self.options.get("speed", 0)
        while self.pending:
            item = self.pending[0]
            event = item[1]
            stamp = event.get("t", event.get("t_end"))
            if speed and stamp is not None:
                if self.first_t is None:
                    self.first_t, self.wall_start = stamp, time.monotonic()
                wait = (stamp - self.first_t) / speed - (time.monotonic() - self.wall_start)
                if wait > 0:
                    if not rows:
                        time.sleep(min(wait, max(0, deadline - time.monotonic())))
                    break
            rows.append(self.pending.popleft())
            if event["type"] != STATUS:
                self.counts["items"] += 1
            elif event["status"] == "closed":
                self.done = True
                self.counts["ended_streams"] += 1
        return rows

    def finish(self):
        if self.done or not self.counts["streams"]:
            return []
        self.done = True
        self.counts["cut_streams"] += 1
        self.pending.clear()
        self._close_source()
        return [status(self.sid, "lost", "device input cut")]

    def stop(self):
        self.finish()
